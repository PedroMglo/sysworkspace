# Auditoria e validação · 22 setembro 2026

**Estado:** alterações aplicadas à sessão real. A bateria inicial de 120 verificações
passou, mas não detetou uma limitação de arrasto Master depois reproduzida nas
aplicações de trabalho; correção e novos resultados abaixo.
**Logout/login pendente por escolha do utilizador.**

## Auditoria anterior às alterações

- Hyprland RPM `0.56.2-3.fc44`, commit `efb50993780079460b0cbed1363e2166a2de1d9f`.
- AOC AG456UCZD em DP-5: 3440×1440, 240 Hz, escala 1; painel interno desativado
  pelo perfil DMS existente. Mantidos os perfis e recuperação do painel ao desligar dock.
- Configuração já modular e Lua: env/input → monitores DMS → appearance/animations
  → desktop-preferences → workspaces/displays → windowrules/DMS → keybinds/autostart.
  `tiling.lua` foi inserido depois das preferências, antes dos workspaces.
- `dms/outputs.lua` e `dms/windowrules.lua` estão ativos. `dms/layout.lua`,
  `dms/colors.lua`, `dms/cursor.lua`, `monitors.lua` e os antigos `.conf` não fazem
  parte da cadeia ativa; preservados. Os gaps efetivos vinham de desktop-preferences.
- Convenções de workspaces, persistência, scratchpad e minimização preservadas.
  O menu de layouts alterava `general.layout` globalmente; passou a usar a regra
  do workspace selecionado, por ID, independente dos nomes dinâmicos.
- Atalhos inventariados antes de acrescentar os novos. Todos passam pelo mesmo
  registo que rejeita duplicados; nenhum atalho de shell foi substituído.
- DMS e overview são serviços existentes. Nenhum serviço, plugin ou pacote novo.
  Nenhuma alteração ao GNOME, GDM, drivers, launchers ou configurações de aplicações.

## Ensaios na sessão real

| Área | Verificação |
| --- | --- |
| Layouts | Master, Scrolling, Dwindle e Monocle com 1, 2, 3, 4, 5 e 6 terminais descartáveis |
| Geometria Master | 3 janelas: 766/1880/766 px; 6: principal 1880×1386, laterais ≥766×456 |
| Teclado | Foco, movimento, proporção Master, promoção, orientação, splits, quatro larguras Scrolling, colunas, Monocle, floating e fullscreen |
| Rato | Mover tiled/floating, resize com Super+direito, borda sem Super (4 px fora), reorder Master/Dwindle |
| Grupos | Criar pelo menu/teclado, drop na groupbar, tabs por clique/teclado, reorder, extrair tab por arrasto/teclado, fundir grupos, fechar uma tab por Super+Q/botão do meio |
| Previsibilidade | Nova janela com grupo focado fica fora do grupo; principal Master conserva a sua coluna |
| Menus | Cliques reais escolhem layouts apenas no workspace alvo e largura de coluna; contexto do overview abre gestão da janela selecionada; fechar o alvo enquanto o menu está aberto não fecha outra janela |
| Aplicações | WezTerm, Brave, VS Code isolado/Electron, DBeaver isolado/XWayland; dialogs GTK, ficheiros GTK, modal Qt e modal XWayland |
| PiP | Vídeo local gerado no Brave: classe vazia, título `Picture in picture`; floating, pinned, 480×270, canto inferior direito |
| Workspaces | Grupo atravessa 1–10 e terminal especial sem perder membros ou geometria válida |
| Reload | Grupos preservados; bind executa uma vez; layouts habituais repostos; monitores/refresh mantidos; DMS e overview ativos |
| Sintaxe/logs | `--verify-config`: `config ok`; `hyprctl configerrors` vazio; sem erros novos encontrados nos logs consultados |

Os ensaios iniciais usam `/dev/uinput` só para emitir eventos em janelas descartáveis;
não leem dispositivos físicos. Os sleeps/loops estão apenas nos testes temporários,
não na configuração nem em processos de produção.

As falhas iniciais ficaram registadas: ensaio de resize sem limitar previamente
a janela à área útil (passou com a janela inteiramente visível);
confirmação de fecho do WezTerm; página PiP incorreta e classe PiP inicialmente
presumida; coordenadas de acessibilidade GTK fora do viewport. Os ensaios foram
corrigidos e repetidos por área. O menu foi aumentado para mostrar as novas ações.
Não se contam esses primeiros resultados como sucessos.

Resultados, geometrias, screenshots, scripts e diff:
`~/.local/state/hyprland-setup/tiling-validation/` (`final-results.json`).

## Correções após utilização real

- **Arrasto Master:** reproduzido com VS Code, WezTerm e Brave abertos: arrastar
  uma auxiliar de uma lateral para a outra podia devolvê-la ao mesmo sítio.
  `drop_at_cursor` ordena auxiliares; a transição temporária de três para duas
  janelas durante o arrasto torna este gesto pouco previsível. O resultado falhado
  permanece em `real-mouse-results.json`. Workspace **2 Infra passou para Dwindle**;
  1 Código e 4 Dados conservam Master Center. Sem novo motor de layouts.
- **12 verificações nas três aplicações reais passaram** (`real-dwindle-results.json`):
  drop junto ao lado escolhido, resize Super+direito e pela borda sem Super,
  foco/resize pelo teclado, floating/fullscreen e regresso ao tiling. Eventos de
  rato relativos durante o arrasto; nenhuma janela original fechada, nenhum
  overview inesperado; geometria dentro da área útil. A configuração permite
  ajustar os splits; não fixa as aplicações a coordenadas.
- **Menu do polegar:** observada a classe real `openlogi-action-ring` como tiled,
  provocando divisões nas aplicações. Regra específica torna-o floating, 360×360,
  sem animação/decoração nem foco inicial, junto ao cursor e limitado ao monitor.
  O utilizador confirmou a correção das divisões; corrigiu-se depois a posição
  anteriormente centrada. **O utilizador confirmou depois que tanto o arrasto
  como a abertura junto ao ponteiro funcionam.** Três janelas de ensaio com o mesmo app_id validaram
  cursor e dois extremos do monitor sem alterar tiles (`openlogi-rule-results.json`).
  A posição usa 360 px, tamanho nativo OpenLogi 0.8.3: Hyprland avalia `move` antes
  de `size`. Mapeamentos e configuração OpenLogi não foram alterados.
- **Enquadramento e menus:** Scrolling conserva uma faixa com colunas fora do
  viewport por definição; `Super+J`/menu passam a encaixar todas explicitamente.
  Ensaios adicionais com 1–6 janelas verificaram Master, Dwindle e Scrolling
  encaixado. Menus limitam a altura à área lógica útil do monitor/escala.
  O botão adicional de tiling do painel DMS foi removido a pedido do utilizador.
- **Rato e desempenho:** captura de bordas 10 px, cursor indicativo, snapping
  floating nativo 10 px. Não foi adicionado polling, serviço ou plugin. Não houve
  benchmark comparativo de frame times; não se afirma custo de renderização nulo.
- **Verificação final:** configuração válida, `configerrors` vazio, logs recentes
  sem erros relevantes, nenhum plugin carregado nem processo de testes restante.
  Monitor DP-5 mantém 3440×1440 a 240 Hz e reserva superior de 42 px. Os únicos
  mouse binds são Super+272 e Super+273; nenhum botão lateral foi capturado.
  Atalhos nomeados sem duplicados; registo Lua valida também as combinações físicas.
  Evidência em `final-mouse-audit.json`.

## Projetos avaliados

| Projeto | Decisão para esta instalação |
| --- | --- |
| [hyprbars oficial](https://github.com/hyprwm/hyprland-plugins/tree/main/hyprbars) | Barras permitem arrastar sem Super. Na revisão associada a 0.56.2, o tratamento de botão não distingue botão esquerdo antes de preparar o arrasto; risco de interferir com os botões laterais sobre a barra. Não instalado. |
| [hy3](https://github.com/outfoxxed/hy3) | Tiling manual i3/Sway, com mais conceitos de navegação. Manifesto consultado sem pin específico 0.56.2; compatibilidade não validada. Não necessário para corrigir os problemas observados. |
| [Hyprscroller](https://github.com/dawsers/hyprscroller) | Arquivado em abril de 2025. Scrolling nativo já cobre este uso. |
| [Hypertile](https://github.com/jdvmi00/hypertile) | Integração dirigida a Omarchy 4, com componentes e serviços próprios; não é uma substituição direta para Fedora/DMS. Não instalado. |

Inspeção de hyprbars: [código da revisão compatível](https://github.com/hyprwm/hyprland-plugins/blob/7644cecdb947060682891a0db2a0cdc5c0b9e704/hyprbars/barDeco.cpp).
O RPM compatível foi apenas descarregado para análise, sem instalação/carregamento.
As correções aplicadas usam os mecanismos nativos do Hyprland.

## Limites e teste restante

- Não foi feito logout/login: fecha as aplicações de trabalho atualmente abertas
  e exige a entrada do utilizador na sessão. Reload e validação sintática passaram,
  mas não substituem esse ensaio. Após entrar novamente em Hyprland, verificar
  `hyprctl configerrors`, monitores, DMS, layouts e atalhos descritos em `TILING.md`.
- Os testes de rato foram feitos no AOC ligado; não houve hotplug, mudança de escala
  nem teste físico no painel interno. O perfil e o código de recuperação não mudaram.
- Não se criaram regras para Zed, Ghostty, Dolphin ou Obsidian sem janelas/classes
  observadas. Apps tiled continuam a beneficiar do comportamento nativo.
- Nenhum layout próprio: os quatro nativos resolvem os casos medidos. Dwindle
  continua a poder criar tiles estreitos com muitos splits; Scrolling é a alternativa
  prevista para muitas janelas de texto.

## Rollback

Não existe repositório Git funcional para esta configuração. Foi usado o mecanismo
de backups que já existia, em:
`~/.local/state/hyprland-setup/backups/tiling-20260922-224101/`.

Os destinos preservados são `.config/hypr/`, `bin/hypr-ux`, a cheatsheet
`DankMaterialShell/cheatsheets/hyprland-local.json` e os dois ficheiros do overview
`quickshell/spatial/{shell,WorkspaceCard}.qml`. Para reverter, repor esses destinos
a partir do backup, validar e executar `hyprctl reload config-only`.
O módulo novo `tiling.lua` fica inativo quando se repõe o `hyprland.lua` anterior.

As correções posteriores usam o mesmo mecanismo de backups:
`tiling-screen-fit-20260922-232204/` e `tiling-mouse-20260922-233907/`.
