# Proveniência selecionada de ferramentas pipx — 24-10-2026

O comando catt era um link global com origem não confirmada. A leitura selecionada
encontrou o layout padrão pipx e o recibo 0.6 do pacote principal catt 0.13.1.
A associação usa metadados do gestor existente; não se executaram pipx, Python
do ambiente ou a aplicação, nem se capturou código, dependências ou credenciais.
Não se instalou um gestor ou criou um inventário paralelo.

## Contrato e responsabilidades

O adaptador binary existente passa a reconhecer o link direto da conta, o destino
regular executável e o recibo limitado a 1 MiB. Só aceita schemas 0.5/0.6, pacote
principal sem suffix, ambiente correspondente, sem pacotes injetados ou exposição
de dependências e uma associação única de apps/app_paths. Layouts personalizados,
legados, system-wide e outros schemas continuam não confirmados, sem seguir
links para projetos ou procurar ambientes recursivamente.

O catálogo publica apenas pacote/versão/ambiente e registry=unknown. O recurso
observed-tool:pipx:catt, a relação datada e o [procedimento](../../domains/development/PIPX.md)
não acrescentam requisitos, fontes de instalação, targets ou outro writer.
Metadados não certificam bytes, autenticidade do recibo, histórico ou recuperação.
URLs, pip_args, intérprete e restantes campos privados permanecem fora do Git.

A captura selecionada conserva a data 07:05:58 UTC. A consulta posterior da CLI
global confirmou a associação com a restrição adicional, sem renovar artificialmente
a observação publicada. Todos os restantes nomes e datas foram preservados;
files/system/packages/tooling mantêm os hashes anteriores. São 2478 recursos,
2229 relações e 247 referências/244 fontes em onze domínios. A fila tem 22 registos
reportados/21 em âmbito: doze nomes, sete unidades e dois pacotes; Coucou excluído.
Este contador não prova configuração efetiva ou reconstrução integral.

## Validação e migração

A árvore db36669b2911cd873ce7f8ebb229183e28837a07 passou:

- 58 testes de proveniência, incluindo oito novos: recibos/privacidade, layouts,
  schemas, colisões/injeções, metadados ausentes/FIFO/links, ambientes redirecionados,
  associação pública, reabertura e ausência de instalação/targets desejados.
- 1749 testes nativos em 176,198 s, sem dispensas; Fedora 44 isolado: 1749 em
  133,134 s, com 30 dispensas desse ambiente, HOME/restauro/idempotência/rollback,
  launcher/checkout arbitrário e 34 payloads, sem aplicação system.
- check.py, Ruff dos três Python alterados, política, Gitleaks índice/histórico,
  Bandit, Actionlint, Zizmor e ShellCheck pelos gates existentes.
- Benchmark: restauro mediano 2,3943 s/diff 0,0632 s, dentro do contrato atual.

A primeira árvore 9b9ab0f passou também as duas suites. A revisão posterior
restringiu o âmbito de recibos para evitar colisões com aplicações injetadas/de
dependências; repetiram-se os testes e gates sobre a fonte final. Os primeiros
logs foram preservados. binary/inspect/paths/dependencies passaram pelo launcher
global em /tmp com SYSWORKSPACE_REPO explícito, sem executar a aplicação.

O leitor anterior da árvore f43883b aceita o snapshot anterior e recusa o provider
pipx novo; esta comparação executou apenas o contrato de observações anterior.
Código e novo registo observado devem atualizar/reverter juntos, sem interpretar
o tipo como npm ou desejado. Retirar o recibo reabre a proveniência; reverter
esta consulta não desinstala ou recupera programas, dados ou autenticação.
Journals, locks, destinos e recuperação dos gestores de escrita não mudam.

Acrescentou-se também a definição de greeter ao guia de autenticação, sem mudar
inputs PAM ou a política de login; a intenção para a divergência greetd continua
pendente. Depois da árvore testada só se acrescentaram este relatório e a entrada
de validação. Os relatórios pipx-* ficam em local/. HEAD continua 9d9808c, sem
commits, push ou aplicação nativa. P1, P2 e entrega assinada continuam abertos.
