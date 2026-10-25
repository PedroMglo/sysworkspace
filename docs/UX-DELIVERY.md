# Usabilidade: entrega da experiência diária

A orientação de 24-10-2026 promove a experiência diária a objetivo principal.
P1/P2 anteriores são uma baseline, não motivo para adiar a interface. A migração
local foi concluída operacionalmente e validada. Em 25-10-2026, o utilizador
retomou a entrega final junto da YubiKey, autorizando commits assinados,
publicação e adoção do código, sem aplicar grupos/configurações do Fedora.

Foram implementados e validados três incrementos funcionais:

1. Terminal navegável: abrir, pesquisar, compreender componentes, rever diferenças
   classificadas, consultar fontes/relações e operações. Sem TTY, saída estável e
   sem perguntas. Preservar CLI e JSON existentes.
2. Percursos completos de editar/planear/aplicar, adotar/versionar e recuperar,
   com seleção exata, três estados (referência Git, proposta, máquina), validação
   de concorrência, backups e os gestores existentes. Sem prometer rollback global.
3. Análise guiada por domínio e triagem com evidência, regressões e demonstração
   da experiência real. Sem inventar saúde total ou problemas por ausência de dados.

Textual é a interface principal; recolha/modelos e operações são independentes da
apresentação. A dependência é opcional e isolada no projeto; CLI técnica e
recuperação continuam acessíveis sem ela. Consultas não pedem sudo, não alteram
índice/Git/configurações e não fazem inventário a cada tecla. Dados observados têm
data, âmbito e indicação de cache. A pesquisa aproximada nunca escolhe uma escrita.

Testar interação a 80x24, teclado, ajuda/voltar/cancelar, resize, dados lentos e
texto sem cores. Os percursos de escrita usam HOME/Git temporários, incluindo
conflitos, alterações alheias, falha de assinatura e recuperação. Demonstração na
estação só de leitura; alterações críticas exigem consentimento específico.

Permanecem as exclusões AI Local/Symbiont e Coucou/Mochi, LinuxToys preservado,
dock física separada, privacidade, locks/journals e assinaturas/hooks. O guia
[DAILY-WORKFLOW](DAILY-WORKFLOW.md) distingue o que já está disponível das metas;
os exemplos antigos de propostas não são comandos implementados por este texto.


## Estado funcional da continuação

- Entrega 1 implementada: UI/TTY, resumo sem TTY, pesquisa, componente,
  fontes/relações, comparação HOME classificada e cache explícita.
- Entrega 2 implementada e validada no âmbito suportado: edição da fonte, plano avaliado, confirmação exata,
  captura seletiva, reposição de commit e recuperação de operação HOME.
  Versionamento focado implementado com prova explícita, hooks/assinatura nativos
  e testes de falha/concorrência, em repositórios descartáveis. A adoção de um RPM global já instalado também está
  implementada: intenção, origem/versão observadas, patch, confirmação e revisão
  Git focada. A preparação de instalação também resolve dependências pelo DNF
  e permite escolher origens/versões. Execução privilegiada seletiva, verificação
  RPM e continuação para adoção/versionamento estão implementadas e ensaiadas em
  raízes temporárias. Consulta/navegação e encerramento humano de revisões RPM
  implementados, separados de HOME. A revisão da experiência está documentada
  abaixo; publicação e adoção do código estão registadas no fecho desta entrega.
- Entrega 3 implementada e validada: análise rápida/por domínio, recolha incremental,
  classificação/evidência e encaminhamento para ações exatas implementados.
  Navegação/correção HOME e cancelamento ensaiados na interface. Cobertura dos
  seis percursos e do objetivo revista com evidência e limites; adoção global
  do código e validação real executadas no checkout canónico.

A decisão interna está na [ADR 0030](adr/0030-task-oriented-terminal.md). A
[revisão desta entrega](reviews/2026-10-24-terminal-experience.md) distingue testes,
demonstração só de leitura e limitações. A continuação está a ser registada em
commits focados e assinados, preservando o overlay de migração e outra sessão.

Evolução seguinte: [versionamento HOME validado](reviews/2026-10-25-native-versioning.md).

O contrato de adoção e seleção exata está na
[ADR 0032](adr/0032-global-package-intent.md). Uma descoberta nunca cria requisitos
e o plano legado de pacotes continua identificado como preview de argv.
[Resultados e limites desta etapa](reviews/2026-10-25-global-applications.md).

A preparação com DNF nativo está na
[ADR 0033](adr/0033-native-dnf-preparation.md). A resolução/descarga é isolada;
replay foi ensaiado numa raiz temporária assinada. O executor da
[ADR 0034](adr/0034-native-package-execution.md) já usa esse protocolo, mas esta
continuação foi disponibilizada no checkout canónico, sem instalar RPM no anfitrião.
[Validação desta etapa](reviews/2026-10-25-installation-preparation.md).

Execução e continuação da intenção:
[validação nativa e de interação](reviews/2026-10-25-native-installation-execution.md).
O catálogo/pesquisa são invalidados após adoção/edição/versionamento e recarregados
uma vez num worker; a finalidade do requisito vem do manifesto, sem cópia adicional.
O histórico RPM tem consulta CLI/TUI por operação exata, sem autenticação, logs
privados ou alegação de rollback. O encerramento humano usa exclusão nativa,
provas duráveis e token fresco; ver [ADR 0035](adr/0035-native-operation-review.md).
A análise guiada segue a [ADR 0036](adr/0036-guided-domain-analysis.md), antes da
revisão final e adoção global. Não certifica saúde, não usa cache para autorizar
escritas e não pede autenticação para sondas automáticas.
[Validação da pesquisa e do histórico](reviews/2026-10-25-native-history-and-search.md).
[Revisão de operações, provas e incidente de teste](reviews/2026-10-25-native-operation-review.md).
[Análise guiada, demonstração real só de leitura e validação](reviews/2026-10-25-guided-domain-analysis.md).

Quando falta a preparação privada de instalação, já há um percurso de decisão
nova ligado ao journal aplicado, com RPM atual e campos novamente escolhidos.
Não recupera nem inventa a intenção arquivada; ver
[ADR 0037](adr/0037-fresh-intent-after-installation.md).
A adoção no checkout canónico seguiu o [plano revisto](UX-ADOPTION.md). A
[publicação e validação efetivas](reviews/2026-10-25-ux-adoption.md) registam os
commits assinados, PR, transição Git normal e ensaios pelo comando global.

[Revisão dos requisitos, percursos e validação final](reviews/2026-10-25-daily-ux-acceptance.md).
A versão está disponível pelo comando global nesta estação. A entrega é da
experiência de gestão no âmbito suportado; não certifica saúde integral do Fedora,
nem conclui os acompanhamentos físicos/exclusões documentados.
