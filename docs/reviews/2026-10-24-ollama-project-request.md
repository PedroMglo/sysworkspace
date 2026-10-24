# Pedido externo de reinício do Ollama — 24-10-2026

A função format_ollama_apply_script da Stack inclui o pedido explícito de reinício
do Ollama global. O catálogo localizava a integração e o seu drop-in, mas não
projetava esse pedido em activation.request_routes. A fonte pública fixada foi
consultada como texto e o SHA256 coincidiu com a referência já registada; não se
importou o módulo, gerou o script ou executou o projeto. [Fonte, condição, impacto
e recuperação](../../domains/containers/AI-LOCAL.md#pedido-de-reinício-do-ollama-global--24-10-2026).

## Alteração e fronteiras

Uma relação may-request-restart, com scope reviewed-project-command e
effective=false, liga component:ai-local-stack ao serviço system Ollama. A
projeção existente de pedidos aceita agora esse caso apenas com componente
EXTERNAL e referências públicas fixadas ao seu repositório. Reutiliza a validação
repository/revision/path/sha256; hipóteses, estado efetivo, scope indevido ou
atribuições sem evidência não passam a pedidos declarados de projetos.

inspect mostra a condição e a referência; dependencies permite consultar o
impacto possível. Não há novo coletor, leitor do checkout externo, interpretação
de configurações privadas ou execução dos comandos citados. O pedido só existe
na fonte daquela revisão: execução histórica, script instalado, autorização,
resultado e todas as rotas possíveis continuam desconhecidos.

Ollama conserva activation.declared vazio, activation_intent=not-declared e a
autoridade de ativação por rever. Não se atribui à Stack o enablement completo do
daemon, a origem histórica ou o writer do fragmento/afinação sysworkspace. Não
se alteram membros, fontes de deployment, planos, requisitos, serviços, projetos,
modelos ou dados. Os mesmos 2472 recursos/245 referências/242 fontes conservam
11 domínios; há 2219 relações. A fila mantém 28 registos/27 em âmbito, incluindo
Ollama: esta evidência não foi usada para fechar artificialmente uma revisão.

## Validação e recuperação

A árvore 0f4f8430b295ddcf085f319b2185e0d598156915 passou:

- 77 testes dirigidos, incluindo cinco novos: fonte/condição, dono e referências
  obrigatórios, hipóteses/scopes, consulta real sem autoridade/adoção e retirada
  da relação sem alterar outras revisões ou seleção. Nenhum teste foi removido.
- Suite nativa: 1729 testes em 170,749 s, sem dispensas. Fedora 44 isolado:
  1729 em 127,213 s, com as mesmas 30 dispensas; restauro/idempotência/rollback
  HOME e 34 payloads construídos, sem aplicação system.
- check.py, Ruff, política de segurança, Gitleaks do índice/histórico, Bandit,
  Actionlint, Zizmor e ShellCheck pelos gates existentes, sem desativar controlos.
- Benchmark: restauro mediano 2,3989 s/diff 0,0639 s, dentro do contrato.

A CLI global em /tmp com SYSWORKSPACE_REPO explícito mostrou o pedido/impacto e
a autoridade ainda ausente. Executaram-se os dois leitores Python anteriores
da árvore d66fa85766edb7273323945a05d2598afe269235 contra os dados atuais:
aceitam a relação e omitem conservadoramente a projeção nova, mantendo membros,
enablement e revisão de autoridade. Isso não prova todos os leitores históricos.

Retirar só a relação remove esta projeção, sem alterar o anfitrião. Reverter uma
referência não reverte um reinício ou uma operação de projeto: usar os planos,
backups e recuperação do responsável. Não mudaram journals, locks, payloads ou
caminhos Linux. Após a árvore testada só se acrescentaram este relatório e a
entrada em VALIDATION. Relatórios ollama-project-request-* ficam privados em
local/. HEAD permanece 9d9808c; commits/push e a entrega integral continuam pendentes.
