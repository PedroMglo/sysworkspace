# Prompt: revisão independente de UX, funcionalidades e recursos

Trabalha como um engenheiro independente de desktop Linux, com experiência em
UX, QML/Qt, Hyprland e desempenho. Avalia esta estação com uma visão de fora.
Questiona as decisões existentes e sustenta as conclusões com observação,
reprodução e medições. Analisa e implementa melhorias justificadas, incluindo
os pequenos pormenores que afetam o uso diário.

## Ponto de partida

- Repositório: `https://github.com/PedroMglo/sysworkspace`.
- Checkout local habitual: `/home/pmglo/sysworkspace`.
- Trabalho a rever: PR de `sistema/widget-ia` para `main`. Parte do HEAD desse
  PR, ou da versão integrada em `main` se o PR já tiver sido fundido. Confirma
  o estado remoto e o SHA efetivamente analisado.
- Ambiente: estação Fedora com Hyprland, DankMaterialShell (DMS), Quickshell,
  PipeWire/WirePlumber e WezTerm. Descobre as versões e o hardware efetivos.
- O repositório gere fontes e manifestos da estação. A configuração ativa
  reside nos caminhos normais do HOME e pode diferir das fontes.

Começa por ler `AGENTS.md`, `docs/WORKSTATION.md`, `docs/ARCHITECTURE.md`,
`docs/SECURITY.md` e `/home/pmglo/.codex/context/sysworkspace.md` quando existir.
Consulta as instruções aplicáveis ao teu ambiente. Confirma o estado Git e
preserva alterações de outras sessões; usa uma branch/worktree própria quando
necessário. Os testes e os relatórios anteriores servem como referências a
verificar. Forma o teu próprio diagnóstico a partir da implementação atual.

## Objetivo e âmbito

Quero um desktop coerente, fácil de compreender e usar, funcional e com baixo
consumo de CPU, RAM, GPU, energia, disco e rede. A revisão abrange os fluxos
geridos por este repositório, com prioridade na barra superior, no painel IA e
nas alterações do PR. Segue as integrações relevantes quando encontrares uma
causa fora desses componentes. Prioriza pelo impacto real no utilizador.

1. **UX e apresentação:** verifica hierarquia, densidade, tamanhos e rótulos de
   botões, filtros, pesquisa, estados, feedback e descoberta de ações. Observa
   listas extensas, nomes compridos, estados vazios, erros, carregamento,
   deslocamento, dimensões de popups, vários ecrãs e escalas. Testa teclado,
   foco, contraste, tooltips e consistência com o desktop. Cada controlo deve
   produzir um resultado compreensível; as ações relevantes devem estar
   acessíveis no contexto da entidade selecionada.
2. **Funcionalidade e informação:** percorre os fluxos completos. Confirma que
   contagens, nomes, relações, capacidades, utilização e disponibilidade
   correspondem às fontes reais. Distingue zero, desconhecido, desatualizado,
   não instalado e indisponível. Preserva informação útil ao simplificar a UI.
   Verifica recuperação de falhas, cliques repetidos, concorrência, atualização
   durante a interação e coerência depois de uma ação.
3. **Recursos:** mede antes de alterar. Compara repouso com painéis fechados,
   abertura, uso normal, listas grandes e fecho. Observa os processos principais
   e auxiliares, frequência/duração das consultas, leituras de ficheiros/SQLite,
   subprocessos, rede, renderização, capturas e memória. Avalia ciclos de
   polling, trabalho repetido, delegados recriados, timers, caches, subscrições,
   timeouts e cancelamento. Privilegia mecanismos nativos e atualizações por
   evento quando forem adequados. Mantém a monitorização útil e atualizada.
   Justifica dependências ou serviços adicionais com benefícios medidos.
4. **Robustez e manutenção:** corrige causas, simplifica quando ajudar e mantém
   responsabilidades claras. Verifica aplicação seletiva, compatibilidade,
   restauro, idempotência e rollback. Atualiza fontes, manifestos e documentação
   afetados pelas correções.

## Fluxos que exigem atenção

**IA na barra.** Deve permitir perceber rapidamente providers instalados/em uso,
quotas e renovações, sessões ativas/guardadas/arquivadas, agentes por sessão e
provider e modelos locais. O histórico deve ser navegável em árvore por
provider, pesquisável e filtrável, incluindo registos antigos e arquivados.
Contagens de agentes devem explicitar os limites de deteção. Verifica abrir,
retomar, criar, consultar definições e consumo, interromper e arquivar/restaurar
quando suportados. Consulta metadados de sessões, preservando a privacidade
das conversas.

Nos modelos locais, distingue instalado em disco, residente na RAM/GPU,
associado a clientes e geração efetivamente conhecida. Compara memória dos
modelos, GPU, espaço em disco e nomes alternativos. Preparar na memória deve
ser compreensível como uma operação sobre um modelo já instalado. Conversar,
retenção, libertação e gestão do motor devem ter efeitos claros e feedback.
A libertação manual fecha apenas os painéis de conversa desse modelo que
possam ser identificados com segurança, preservando outros painéis e janelas.
A expiração automática da memória preserva as conversas. Valida a identidade
dos processos e a associação ao modelo antes de qualquer fecho.

**Restante desktop.** Avalia os fluxos da barra, discos e periféricos, áudio,
indicador de microfone, workspaces, vista geral, Alt+Tab e integrações com apps
na medida do impacto encontrado. Nos discos, mantém a consulta de espaço usado
e livre, identificação correta e acesso/ações sobre o dispositivo selecionado.
Nos periféricos, apresenta ações que o sistema realmente suporte. No áudio,
verifica identificação, mute e seleção de input/output, incluindo Bluetooth,
preservando a reprodução ao trocar de microfone. Respeita o comportamento
preferido atual do KeePassXC e os seus fatores de autenticação.

Nos workspaces, preserva a política de recolher vazios inativos e manter uma
única reserva vazia global. Respeita os workspaces ativos exigidos pelo
Hyprland em cada monitor e os especiais. A limpeza automática preserva janelas.

Pontos de entrada úteis:

- `domains/desktop/home/.config/DankMaterialShell/plugins/IAStatus/IAStatusWidget.qml`
- `domains/desktop/home/.local/bin/ia-barra` e `tests/test_ai_bar.py`
- `domains/desktop/home/.config/DankMaterialShell/plugins/UdiskieMenu/`
- `domains/desktop/home/.local/bin/audio-barra` e `tests/test_audio_bar.py`
- `domains/desktop/home/.config/hypr/conf/workspaces.lua` e `tests/test_workspaces.py`
- `domains/desktop/home/.config/quickshell/spatial/` e `domains/desktop/home/.local/bin/dms-session-local`
- `docs/AI-PANEL.md`, `docs/WORKSPACES.md`, `docs/AUDIO-PRIVACY.md`,
  `docs/BAR-DEVICES-KEEPASS.md` e `docs/VALIDATION.md`

## Execução e validação

Faz um levantamento inicial curto com prioridades e evidências e avança para
as correções. Resolve escolhas normais autonomamente. Mantém o utilizador
informado e pede informação apenas quando faltar algo indispensável. Se o
âmbito for extenso, organiza-o em etapas verificáveis e conclui as prioridades
acordadas, identificando claramente o trabalho que reste.

Mede cenários equivalentes antes/depois: mesmos dados, duração, processos e
condições de carga. Regista método, CPU, memória, latência e outras métricas
relevantes, com limitações e variabilidade. Define metas a partir do baseline.
Usa dados sintéticos para escala e falhas; exercita a UI real para validar
aparência e interação. Acrescenta testes de regressão que verifiquem resultados
importantes. Executa `python3 scripts/check.py`,
`python3 -m unittest discover -s tests` e os checks exigidos pelo repositório;
usa Ruff para Python alterado e medições específicas quando corrigires custo.

Se houver sessão gráfica disponível, verifica o componente realmente carregado,
os controlos e os logs QML. Neste DMS, um reload isolado do plugin pode conservar
QML antigo; confirma a versão/hash carregados e reinicia apenas o serviço
necessário depois de aplicar. Se faltar hardware, uma conta, uma API ou sessão
gráfica, declara a limitação e completa o trabalho independente desse acesso.

Esta estação está em uso. Usa aplicações, sessões, modelos e dados temporários
para ensaios e repõe o estado inicial. Preserva trabalho real, dispositivos,
montagens e serviços em utilização. Ações de interrupção, arquivo, fecho,
desmontagem ou paragem exigem alvos de teste identificados ou autorização
específica. Evita custos cloud e downloads grandes nos testes.

Qualquer alteração persistente do anfitrião ou da conta deve ficar representada
e registada em Git no sysworkspace, com commits focados, hooks e assinatura
YubiKey ativos. Aplica apenas os ficheiros necessários, com plano, backup e
rollback, preservando preferências alheias. Código, dependências e ambientes de
outros projetos continuam nesses projetos. Mantém cofres, tokens, chaves,
credenciais, perfis autenticados, transcrições e capturas privadas fora do Git;
preserva a seleção de fatores de autenticação. Publicação segue o âmbito
autorizado e merge exige pedido explícito do utilizador.

Entrega as correções implementadas e verificadas, os problemas encontrados por
prioridade, as medições antes/depois, os testes executados, os commits e as
limitações/pendências. Distingue observações, hipóteses e resultados medidos,
assim como configuração preparada e configuração efetivamente aplicada.
