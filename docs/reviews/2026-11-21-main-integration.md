# Integração de main — 21-11-2026

Integração autorizada pelo proprietário após publicar o trabalho local.
A worktree principal e os índices de outras sessões permanecem preservados.

## Ordem e decisões

- Fontes operacionais revistas de preserve/current-desktop, incluindo P0 PAM,
  correções netmap, tooling, health, Lua e preferências selecionadas.
- Correção de caches essenciais, integração PostgreSQL, revisões PIF,
  auditorias, receitas de hotplug e correção de arranque Dolphin incorporadas.
- Centro de Segurança integrado com CLI/TUI, preservando os percursos home,
  network e health. Mantida a política PAM alternativa corrigida e a receita
  Coucou atual; as versões antigas não substituem esses inputs.
- A branch histórica de Coucou traz caminhos HOME/system anteriores à migração
  para domains e o protótipo MochiSystem/fusão da barra. Os inputs atuais têm
  autoridade: pet-desktop e coucou-dms-environment já coincidem em bytes nas
  fontes migradas. Launcher/receita atuais e políticas parciais de configuração
  prevalecem sobre o snapshot antigo. Não reintroduzir pets.json, settings/session
  integrais, aliases duplicados nem writers da árvore legada. A variante antiga,
  incluindo os seus testes e protótipo, permanece integral no histórico do merge.

Este merge de fontes não aplica configurações à sessão, não reinicia serviços e
não realiza tarefas que dependem do SSD ausente. Evidência histórica e protótipos
não são promovidos a prova de funcionamento na estação atual.
