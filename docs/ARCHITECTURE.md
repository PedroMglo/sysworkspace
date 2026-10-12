# Arquitetura

## Sessão

`greetd` + `dms-greeter` (Hyprland mínimo `/etc/greetd/dms-hypr.lua`) →
`uwsm start hyprland.desktop` → `~/.config/uwsm/env-hyprland` deteta a GPU
(AMD integrada por defeito; NVIDIA fica em runtime suspend) → Hyprland carrega
`hyprland.lua`. `restore-gdm` (em `/usr/local/sbin`) volta ao GDM se necessário.

Serviços gráficos são unidades systemd do utilizador presas a
`graphical-session.target`: `dms`, `dsearch`, `spatial-overview`, `udiskie`,
`openlogi-agent`, `protonvpn-app`. Drop-ins em `systemd/user/*.service.d`
dão timeouts curtos e reinício controlado; `systemd/user.conf.d/10-timeout.conf`
evita logouts lentos. `hyprpolkitagent` e `swaync` estão mascarados (o DMS
fornece agente polkit e notificações).

## Hyprland (`~/.config/hypr`)

| Ficheiro | Função |
| --- | --- |
| `hyprland.lua` | só `require`s; `conf/` primeiro, `dms/` no fim |
| `conf/monitors.lua` | portátil + AOC ultrawide, por descrição; perfil portable genérico |
| `conf/input.lua` | teclado PT/US, touchpad, touch/stylus |
| `conf/look.lua` | animações, blur, sombras, cantos |
| `conf/workspaces.lua` | workspaces dinâmicos e persistentes por ecrã (1–5 externo, 6–10 portátil, 11+) |
| `conf/rules.lua` | regras de janelas (flutuantes, Proton, diálogos, PiP) |
| `conf/binds.lua` | atalhos com descrição (cábula `Super+F1`) |
| `dms/*.lua` | gerado pela UI do DMS (cores, gaps, cursor, atalhos, regras) |

Apps são lançadas com `uwsm app --` para ficarem em scopes próprios.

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
- **Proton VPN**: `protonvpn-app-session` arranca a app no tray só após rede e
  portal; o kill switch avançado convive com Tailscale via
  `proton-tailscale-routing` (regras `ip rule` antes da tabela da Proton).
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
