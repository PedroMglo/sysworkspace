# Arquitetura

## Sessão

`greetd` + `dms-greeter` (Hyprland mínimo `/etc/greetd/dms-hypr.lua`) →
`uwsm start hyprland.desktop` → `~/.config/uwsm/env-hyprland` deteta a GPU
(AMD integrada por defeito; NVIDIA fica em runtime suspend) → Hyprland carrega
`hyprland.lua`. `restore-gdm` (em `/usr/local/sbin`) volta ao GDM se necessário.

Serviços gráficos são unidades systemd do utilizador presas a
`graphical-session.target`: `dms`, `dsearch`, `spatial-overview`, `udiskie`,
`openlogi-agent`, `protonvpn-app`, `perfil-sessao` (oneshot com
`RemainAfterExit`: `perfil arrancar`). As unidades de apps opcionais
(`protonvpn-app`, `openlogi-agent`) têm `ConditionPathExists` no binário: sem a
app ficam saltadas em vez de falhadas. Drop-ins em `systemd/user/*.service.d`
dão timeouts curtos e reinício controlado; `systemd/user.conf.d/10-timeout.conf`
evita logouts lentos. `hyprpolkitagent` e `swaync` estão mascarados (o DMS
fornece agente polkit e notificações).

## Hyprland (`~/.config/hypr`)

| Ficheiro | Função |
| --- | --- |
| `hyprland.lua` | só `require`s; `conf/` primeiro, `dms/` no fim |
| `conf/ecras.lua` | só dados: painel interno, monitores conhecidos (por descrição), toque/caneta; portable genérico |
| `conf/monitors.lua` | dono dos ecrãs: papéis, modos, tampa, hotplug, refresh; API Lua `ecras` |
| `conf/input.lua` | teclado PT/US, touchpad |
| `conf/look.lua` | animações, blur, sombras, cantos |
| `conf/workspaces.lua` | workspaces dinâmicos e persistentes por papel (1–5 principal, 6–10 secundário, 11+) |
| `conf/rules.lua` | regras de janelas (flutuantes, Proton, diálogos, PiP) |
| `conf/binds.lua` | atalhos com descrição, por categorias `-- ── Nome ──` (cábula `Super+F1`) |
| `conf/perfis.lua` | aspeto do perfil ativo (Autonomia: sem blur/sombras, animações curtas) |
| `dms/*.lua` | gerado pela UI do DMS (cores, gaps, cursor, atalhos, regras) |

Apps são lançadas com `uwsm app --` para ficarem em scopes próprios.

### Ecrãs (`conf/monitors.lua` + `ecras`)

- O Lua é o único dono dos ecrãs: o `monitors.json` do DMS fica vazio e o
  `builtin_display_profiles` não é usado. O greeter tem configuração própria
  fixa (`/etc/greetd/dms-hypr.lua`).
- Papéis: `interno` (eDP) e o melhor `externo` (conhecidos primeiro). Os
  workspaces 1–5 vão para o externo, 6–10 para o interno; sem externo, tudo no
  interno. As regras mudam em `ecras.ao_mudar` (após cada aplicação).
- Modos (`ecras auto|externo|interno|espelho`, `Super+P`): os modos manuais
  pedem confirmação (notificação de 15 s, reverte sozinho). Tampa fechada com
  externo = só o externo; ligar/desligar um monitor volta a `auto`. O modo vive
  em `$XDG_RUNTIME_DIR/hypr/<instância>/ecras` (morre com a sessão); o refresh
  escolhido (`ecras refresh HZ [MONITOR]`) fica em `~/.local/state/hypr/ecras-refresh`.
- Só contam conectores das placas em `AQ_DRM_DEVICES`: um HDMI ligado à
  NVIDIA aparece como indisponível (aviso no `ecras` e no Centro de Controlo).
- Toque e caneta seguem o painel interno e são desligados quando este se apaga.

### Perfis (`perfil`, `conf/perfis.lua`)

| Perfil | Energia | Aspeto | Extra |
| --- | --- | --- | --- |
| Equilibrado | balanced | completo | — |
| Autonomia | power-saver | sem blur/sombras, animações curtas; vista/Alt+Tab sem captura ao vivo | — |
| Desempenho | performance | completo | — |
| Apresentação | balanced | completo | não incomodar + sem bloqueio automático |

- O perfil é o único dono do power-profiles-daemon: `acProfileName` e
  `batteryProfileName` do DMS estão vazios (sem troca automática AC/bateria).
- Estado em `~/.local/state/hypr/perfil`; o Hyprland relê-o em cada reload e a
  vista geral segue-o com um `FileView`. Mudar de aspeto faz `hyprctl reload`.
- `perfil-sessao.service` reaplica a energia no login e termina uma
  Apresentação que ficou da sessão anterior (o DMS guarda o DND e a inibição).
- `Super+Shift+P` alterna Equilibrado ↔ Autonomia. Centro de Controlo →
  **Perfis** (plugin `plugins/Perfis`): perfis, energia real, modos dos ecrãs,
  refresh do externo e o aviso do HDMI.

### Cábula (`atalhos`)

`Super+F1` corre `atalhos`, que lê os módulos do `hyprland.lua`, gera
`~/.config/DankMaterialShell/cheatsheets/hyprland-local.json` (categorias e
subgrupos dos comentários `-- ── Nome ──` / `-- · Nome`) e abre o modal do DMS.
`atalhos --verificar` lista atalhos sem descrição, repetidos ou fora de categoria.

## Quickshell `spatial`

`~/.config/quickshell/spatial/` corre como `spatial-overview.service`.
`Super+Tab` (ou gesto de 3 dedos para cima no touchpad) abre a vista 3D dos workspaces: clicar para ir,
arrastar janelas entre workspaces, roda do rato, criar workspace novo.
`Switcher.qml` implementa Alt+Tab com pré-visualizações.

Custo controlado (medido com `scripts/bench-spatial.py`):

- Cada ecrã só tem cartões dos seus workspaces; `ScriptModel` mantém cartões,
  previews e chips quando as listas mudam (mudar o foco ou mover uma janela não
  recria nada; a ordem de empilhamento vai para o `z`).
- Com a vista fechada só existem previews do workspace ativo de cada ecrã (o
  zoom de abertura começa já com imagem); ao abrir, os cartões no palco.
- Captura ao vivo só no cartão central e na janela selecionada do Alt+Tab; as
  outras ficam com uma imagem. O Alt+Tab só cria células no ecrã onde aparece
  e só as que cabem; com muitas janelas a fila desliza e a seleção fica à vista.
- Janelas sem área (ex.: muitas em mosaico) não são capturadas: o Hyprland
  pediria um buffer vazio e o Quickshell 0.3.2 repete a captura sem pausa.
- A animação de abertura arranca quando as previews avisam que têm imagem (sem
  polling; limite de 160 ms).
- `qs -c spatial ipc call overview stats` mostra cartões, previews, células,
  capturas e o tempo até a animação arrancar.

## Integrações

- **Barras de título / minimizar**: o Hyprland força decorações do servidor
  (SSD) mas não as desenha, por isso apps Qt (KeePassXC), WezTerm e GTK3 ficavam
  sem barra (sem minimizar nem arrastar). Dois plugins resolvem isto:
  - `hyprbars` (oficial, `hyprwm/hyprland-plugins` no commit fixado pelo
    `hyprpm.toml` para a versão instalada): barra com título e botões
    minimizar/maximizar/fechar, cores do DMS, duplo clique maximiza.
  - `hypr-desktop` (`~/.local/src/hypr-desktop/main.cpp`): pedidos de
    minimizar das apps → `special:minimized` (volta com urgência/ativação);
    minimizar uma janela que já está na vista dos minimizados esconde a vista
    (as janelas ficam lá). O mesmo vale para `Super+H` e o botão da barra
    (função global `hypr_minimize()` em `conf/binds.lua`); `Super+Shift+H`
    mostra/esconde a vista;
    marca com a tag `csd` as janelas que desenham a própria barra (GTK4,
    Chromium…) para o `hyprbars:no_bar` evitar barras duplas.
  - `hypr-plugins-build` compila ambos para `~/.local/lib/hyprland/`; corre
    como `ExecStartPre` da sessão (drop-in `20-hypr-plugins.conf`) e só
    recompila quando o Hyprland/devel/gcc ou a fonte mudam.
  - `conf/plugins.lua` declara `hl.plugin.load()` **sempre** que o `.so`
    existe: a lista é declarativa e reavaliada a cada reload; declarar
    condicionalmente ("se ainda não estiver carregado") cria um ciclo
    carregar/descarregar que rebenta o Hyprland (→ safe mode).
  - Desligar um plugin sem o apagar: nome (`hypr-desktop`, `hyprbars`) numa
    linha de `~/.config/hypr/plugins.off` e `hyprctl reload` (o `desktop-doctor`
    deixa de o exigir). O antigo módulo GTK3 `hypr-csd` foi removido: as
    barras vêm todas do hyprbars.
- **Proton VPN**: `protonvpn-app-session` arranca a app no tray só após rede e
  portal; o kill switch avançado convive com Tailscale via
  `proton-tailscale-routing` (regras `ip rule` antes da tabela da Proton).
  - Corrige em memória (sem tocar no pacote) cinco problemas da app; cada
    correção verifica primeiro que o alvo existe e tem a forma esperada:

    | Correção | Impacto se falhar |
    | --- | --- |
    | `rede-fisica`: a interface dummy do kill switch tem rota por defeito, o `ip route get` do upstream dá sempre "há rede" e a app não reconecta quando a rede real volta; só conta uma placa física | reconexão |
    | `espera-max-60s`: o atraso entre tentativas cresce sem limite (horas) | reconexão |
    | `minimizar-so-no-arranque`: reabrir pelo menu abria minimizado | cosmético |
    | `barra-com-fechar`: janela sem botão de fechar | cosmético |
    | `tray-volta-a-registar`: ícone some quando a shell reinicia | cosmético |

  - Versões testadas em `TESTED` (4.18.6 / api-core 5.8.7); a v4.18.7 upstream
    não corrige nenhum. Estado em `~/.local/state/protonvpn-app-session/status.json`;
    falha de reconexão → notificação crítica. `protonvpn-app-session --check`
    (sem abrir a app): rc 0 tudo aplicado, 1 reconexão degradada, 2 só cosmético.
- **Solaar** (`solaar-safe`, lançador): para o `openlogi-agent` (disputam o
  HID++), abre o Solaar e repõe o agente ao sair, mesmo com Ctrl+C/SIGTERM;
  não repõe durante o logout e avisa se o agente não voltar.
- **Rede**: `rede` mostra todas as camadas (NM, rotas/regras, nftables,
  firewalld, Proton, Tailscale, DNS, portas); `rede-vigiar.timer` alerta mudanças
  a cada 10 min; `netmap-dump` (root, via polkit) exporta o nftables completo;
  Cockpit só em `127.0.0.1:9090`.
  - Cada fonte é um resultado com código, stderr e duração; se a recolha falha a
    verificação fica ❔ (nunca ✅) e o motivo aparece em "Fontes indisponíveis".
  - A saída para a Internet (IPv4/IPv6, normal e com a marca da Tailscale) é
    **testada** com `ip route get` (sem enviar pacotes), não inferida das rotas.
  - `netmap-dump` grava `<fonte>` (stdout), `<fonte>.err` e `status.json`
    (rc, ms, timestamp); o `rede` rejeita fontes falhadas ou com mais de 15 min.
  - Fingerprint v3 (`~/.local/state/rede/fingerprint.txt`): nftables sem
    contadores/handles (uma regra por linha), elementos de conjuntos mantidos (exceto dinâmicos); as
    regras de `proton*`, `ipv6leakintrf*` e Docker ficam em secções próprias
    que, com a interface ausente, herdam o último valor. Secções sem dados
    nunca contam como alteração.
- **GPU**: `nvidia-run` e `performance-run` para offload/perfil temporário.
- **Saúde** (`desktop-doctor`, lançador "Saúde do Ambiente"): recolha a pedido
  (~150 ms, coletores em paralelo), sem serviço nem polling; a última saída
  fica em `~/.cache/desktop-doctor/last.json` (0600, schema 1, sem títulos de
  janelas) para um futuro widget.
  - Verifica: Hyprland a correr = instalado, binários da shell substituídos por
    uma atualização, `configerrors`, plugins compilados e carregados, unidades
    da sessão (ativadas mas não instaladas, programa em falta, falhadas,
    reinícios), unidades falhadas, ambiente do systemd para os portais e
    ScreenCast, GPU que desenha o ambiente, NVIDIA suspensa e quem a acorda,
    programas usados pelos atalhos/vista/lançadores, HOME e `/etc` face ao
    repositório (conteúdo e permissões), crashes da sessão e erros do journal.
  - A NVIDIA é lida só em `/sys` e `/proc/*/fd` (nvidia-smi/NVML acordam-na);
    o handle EGL do Hyprland em `/dev/nvidia*` não impede a suspensão.
  - `desktop-doctor baseline [s]` mede CPU/memória por componente, GPU ocupada,
    tempo da NVIDIA ativa e consumo da bateria; `comparar` avisa se o contexto
    (versões, perfil de energia, monitores, carregador) mudou.
