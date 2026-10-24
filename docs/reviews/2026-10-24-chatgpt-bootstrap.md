# ChatGPT: bootstrap opcional e observação histórica — 24-10-2026

O grupo manual chatgpt declara uma instalação DNF opcional. Os dois sources
públicos ficam fisicamente no domínio development, ligados por repository_sources
em packages.json. Defaults e --todos não selecionam o grupo; não há alvos HOME,
instalação na estação, importação de confiança ou novo gestor de aplicações.
[Contrato, fontes e recuperação](../../domains/development/CHATGPT-DESKTOP.md).

## Decisão e limites

O diretório legado de chaves entra sempre nos planos. Acrescentar-lhe a chave
OpenAI afetaria grupos não selecionados. O mapa por componente mantém uma única
cópia autoritativa e acrescenta a chave apenas quando o repo é selecionado.
Catálogo e relação bootstrap-key derivam desse mapa. O motor privilegiado existente
conserva create-or-verify, journal schema=3, lock, rollback e recover; DNF/RPM
conserva instalação, dependências, versões e updates vendor.
[ADR e alternativas](../adr/0028-component-repository-bootstrap.md).

O source da chave reproduz a confiança nativa observada. Assinaturas do repomd
e do RPM global selecionado em cache passaram sob essa chave em keyrings/DB
privados temporários. Não foi autenticada independentemente a autoridade oficial
da chave. HTTP 403 continua a impedir verificar a disponibilidade remota local.
A versão instalada, o RPM em cache e o primary são diferentes; nenhum checksum
foi atribuído à versão errada. O RPM foi preservado só em local/artifacts, 0600.
O revisor de candidatos mantém 512 MiB e não suporta esse artefacto maior.

O alias observed-package:chatgpt continua a resolver a consulta anterior. A decisão
publicada e a sua data ficam separadas da declaração condicional, com presença
atual não verificada na projeção offline. A nova declaração não prova que uma
instalação foi efetuada, que a origem histórica era o canal atual ou que um perfil
privado é recuperável. Captura e política histórica não foram reescritas.

## Validação

A árvore c261e4e0f13d279cdf299bcbe2ac5a873450ba92 passou:

- 106 testes dirigidos, incluindo onze novos: seleção de chaves, partilha,
  conflitos, caminhos/symlinks/FIFO/limite, compatibilidade antiga, transação e
  recuperação isoladas, consulta histórica e guardas da variante VM.
- Suite nativa: 1794 testes em 212,579 s, sem dispensas. Fedora 44 isolado:
  1794 em 150,805 s, com as mesmas 30 dispensas. HOME restore/idempotência/
  rollback, checkout arbitrário, launcher e 35 payloads system construídos;
  sem aplicação privilegiada no contentor.
- check.py, Ruff estrito dos dez Python alterados, política de segurança,
  Gitleaks índice/histórico, Bandit, Actionlint, Zizmor e ShellCheck pelos gates
  existentes. Benchmark: restore mediano 3,4292 s/diff 0,0645 s, dentro do contrato.
- Cinquenta planos, normal/locked dos 25 grupos anteriores, iguais à baseline;
  defaults e --todos iguais. O leitor f6bab9e recusa o source novo ausente do
  caminho legado antes de executar comandos. Os gestores system, helpers
  comuns source/path, manifest system, journals e locks não mudaram.
- A CLI global em /tmp com SYSWORKSPACE_REPO explícito passou inspect do alias,
  paths do componente e os previews plan/test. Os defaults e o grupo ChatGPT
  não selecionam pré-requisitos manuais de Coucou; apps-extra/--todos selecionam.

A VM chatgpt-repository, run c9aabad87256470fbc4ee68a8671bd21, passou três
boots/dois reboots com SELinux enforcing: dois ficheiros criados, owner/mode/
labels, idempotência sem trocar inodes, rollback da baseline e recuperação
interrompida com preservação de um ficheiro idêntico independente. O fixture
partilhado verifica também aliases de chave e recusa de alvo alterado. Não houve
DNF, importação de chave ou instalação ChatGPT nesse ensaio; não é prova da
transação de pacote ou do conjunto de defaults acrescentado por --grupo.
Imagem base intacta, processo terminado e credenciais temporárias do ensaio
removidas. Não se usaram identidades pessoais ou YubiKey.

## Estado de entrega

São 2489 recursos/2250 relações, 252 referências/249 fontes únicas em onze
domínios. A fila tem 16 revisões brutas/15 sem Coucou: oito nomes e sete unidades.
O ponto ChatGPT do conjunto original de 16 tem agora política declarativa
condicional, bootstrap ensaiado e limites explícitos; os outros quinze mantêm
as revisões abertas. Não basta baixar o contador para cumprir a condição Git.
P1 e a auditoria final P2 continuam abertas. A autorização atual permite commits
assinados/push quando as dezasseis revisões originais estiverem fechadas com
validação; essa condição ainda não se verifica. HEAD permanece 9d9808c.

Após a árvore testada só se atualizaram este relatório, VALIDATION e o texto
corrente de DELIVERY. Relatórios privados chatgpt-repository-* conservam os
resultados. Não houve alterações persistentes à configuração ativa do Fedora.
