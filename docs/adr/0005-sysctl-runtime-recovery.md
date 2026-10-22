# ADR 0005 — Recuperar os escalares sysctl com a configuração

Estado: implementado e provado na VM; alterações locais, sem commit por indicação
do utilizador. 20-10-2026.

## Problema e decisão

O ensaio real do grupo performance na VM encontrou uma lacuna: a aplicação e a
persistência após reboot funcionavam, mas remover os ficheiros no rollback e
repetir systemd-sysctl não repunha um parâmetro sem outra atribuição persistente.
O kernel conserva o último valor escrito. O cenário falhou na árvore
da019eaf098dbc03c7392ecf78867d47517fe1a5, após aplicação de vm.swappiness=20
sobre o valor inicial 60. Restaurar só os ficheiros não cumpre a recuperação.

Conservamos o gestor transacional existente. Para o restart de systemd-sysctl,
o lado privilegiado valida independentemente as atribuições numéricas dos inputs
geridos em /etc/sysctl.d e regista os valores efetivos antes de instalar ficheiros.
Os valores desejados derivam do payload das fontes; não há um manifesto paralelo.
Não se captura todo o sysctl nem se introduz um reconciliador permanente.

## Contrato

- O preflight exige escalares legíveis, sintaxe suportada, ausência de conflitos
  e disponibilidade do comando sysctl. Há limites de 64 chaves e 1 MiB por input.
  Os comentários UTF-8 são aceites; globs, vetores e exclusões exigem outro contrato.
- O journal v2 recebe o campo opcional sysctl_runtime na ação existente: ficheiros,
  before e desired. before cobre a união das chaves dos inputs anteriores e novos;
  after regista essa união após o restart e verifica apenas as atribuições desired.
  Os inputs anteriores são regulares, limitados e numéricos; symlinks na cadeia
  inteira são recusados antes de seguir ou copiar o destino. Não são lidos outros
  ficheiros sysctl nem promovidas políticas externas a intenção.
  O snapshot é criado pelo gestor root, antes dos ficheiros, nunca aceite do caller.
- O rollback verifica os ficheiros repostos e os valores atuais. Uma alteração
  posterior mantém o runtime e deixa rollback_incomplete.
  --force é a escolha explícita para repor o snapshot após rever o conflito.
- Só os escalares registados ainda diferentes são repostos diretamente, sem
  renovar globalmente systemd-sysctl. O ficheiro anterior pode declarar 30 enquanto
  o valor efetivo anterior era 50: ambos são recuperados, sem carregar 30 a meio
  nem confundir esse valor com alteração externa. Isto evita também reaplicar
  políticas sysctl alheias durante a recuperação.
  Cada escrita fica registada antes/depois e é confirmada por leitura; recover
  pode retomar uma interrupção durante a própria reposição.
- Com reboot comprovado, uma ação pendente também usa o snapshot anterior à
  instalação. Sem identidade de boot verificável, mantém-se o aviso de revisão
  do runtime. Valores anteriores não significam defaults do kernel ou precedência
  de todas as políticas externas. Uma escrita recusada continua recuperável.
  A remoção de uma atribuição não declara um default: regista o valor efetivo e
  protege-o no rollback. Se após reboot uma política externa mudar essa chave,
  o conflito exige revisão e eventual --force; não se adivinha o valor legítimo.

Os caminhos, locks, versão e tipos de ação antigos mantêm-se. Journals antigos
sem snapshot continuam a recuperar ficheiros e a reaplicar o serviço; reportam a
limitação do histórico sysctl em recovery_warnings. Usar o gestor atualizado para
recuperar transações novas: versões antigas ignoram o snapshot e só oferecem a
garantia anterior. Não se migram ou reescrevem históricos existentes.

## Prova e limites

A árvore 4ea374681bf9d5499b23d08b63cf1912352c7a8c passou o cenário performance:
dois ficheiros reais, valores efetivos, idempotência, labels SELinux, três boots,
dois reboots, rollback e recover após interrupção antes da ação. O runtime inicial
foi recuperado em ambos os casos; novas aplicações ficaram bloqueadas durante a
transação interrompida. A imagem base ficou intacta e o QEMU terminou.

Os testes em raiz temporária cobrem conflitos de ficheiro/runtime, --force,
falha parcial, interrupção durante a reposição, snapshot fornecido indevidamente,
valores indisponíveis e recuperação legada. Não há prova de falha física de disco,
troca de kernel/hardware ou recuperação integral. Não houve aplicação ao anfitrião.
O cenário journald/HOME continua separado e mantém a sua seleção por omissão.

A árvore 04d77cb2dbfcbb839d1de0f21e7794aeea84d5e2 alargou a prova real a ficheiros
anteriores em 30/125 com runtime em 50/140, e à remoção de uma atribuição. A VM
recuperou separadamente ambos, além dos três arranques e recuperação pendente já
descritos. A suite passou 724 testes, incluindo interrupção durante a reposição
com ficheiro anterior, conflitos numa chave retirada e rejeição de inputs antigos
privados/externos. A prova não cobre todas as políticas globais nem remoção de
ficheiros do manifesto: esta última requer um contrato próprio de eliminação.

## Fonte única por parâmetro

A atribuição repetida de vm.swappiness foi retirada da fonte
99-sys-config-performance.conf; a fonte dedicada 99-swappiness.conf mantém a
autoridade. O segundo ficheiro gere vfs_cache_pressure. Os valores desejados,
destinos, metadados e protocolo do gestor permanecem os mesmos. Cada recurso
sysctl tem agora uma única origem, sem exigir remover um ficheiro ou introduzir
outro gestor para esta correção.

Havia um problema funcional de precedência: uma edição só no ficheiro dedicado
podia ficar sobreposta pela atribuição repetida do segundo ficheiro. A construção
do catálogo passa a recusar duplicações, mesmo iguais, na intenção atual. O parser
privilegiado continua a aceitar repetições históricas iguais, necessárias para
recuperar ficheiros/transações anteriores; não se reescrevem journals.
O ensaio da VM altera só a fonte dedicada para um valor diferente, confirma o
kernel e faz rollback, além das provas anteriores. Trata-se de configuração no
Git e de um ensaio descartável, sem aplicar essa alteração ao anfitrião.

O gestor ainda não declara a ausência de ficheiros retirados do manifesto.
Retirar uma entrada não elimina o destino. Uma futura remoção física exige
contrato próprio com verificação de identidade/tipo/atributos, protocolo de
compatibilidade, backup e prova de interrupção/rollback. Essa capacidade não é
presumida nem foi acrescentada para resolver esta duplicação.
Precedência: [sysctl.d upstream](https://www.freedesktop.org/software/systemd/man/latest/sysctl.d.html).
