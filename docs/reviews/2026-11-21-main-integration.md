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

## Reconciliação dos históricos anteriores à migração

As branches históricas seguintes foram reunidas com resolução explícita a favor
das fontes atuais, depois de comparar os seus inputs/intenções:

- sistema/gestao-fedora: AudioPrivacy e audio-barra já coincidem com as fontes
  migradas; conservar o layout e os metadados selecionados atuais.
- fix/workspace-transicao: a correção de seleção de workspace está representada
  no Spatial atual; conservar também as otimizações de poupança posteriores.
- sistema/coucou-super-voz: conservar o fluxo atual de Super e a receita Coucou
  posterior, sem repor o snapshot antigo da aplicação ou do inventário RPM.
- preserve/preserved-desktop: o fragmento Fab já coincide com a fonte selecionada;
  manter fragmento e Python 3.13 de Fabric, em vez de capturar configuração inteira.
- fix/post-battery e fix/remote-access-power: os contratos atuais passam as guardas
  de fontes; preservar as folhas e hashes mais recentes em vez dos valores antigos.
- fix/dms-estabilidade: preservar os três inputs da variante de 22-10 em receita
  sem deployment. Não substituir o helper atual, que já suporta layouts DMS
  posteriores, por hooks incompatíveis ou impor uma política de energia antiga.
- codex/uninstall-ai-local-symbiont: aplicar a remoção dos quatro metadados de
  ferramentas Python e das duas unidades observadas; não parar serviços nem
  remover dados como efeito deste merge de fontes.

Azure CLI tem agora grupo dev, registo da aplicação e procedimento próprios.
O merge de históricos conserva as variantes no Git; não significa que todas as
variantes experimentais sejam configuração desejada ou tenham sido instaladas.
