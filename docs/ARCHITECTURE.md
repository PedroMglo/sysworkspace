# Arquitetura

O [Security Center](../domains/security/CENTER.md) acrescenta evidência privada e
planeamento à CLI/TUI, preservando as autoridades nativas de hardware, cofre,
SSH/assinatura e serviços. Inventários locais não são intenção desejada nem
publicação automática. [ADR 0038](adr/0038-security-center-private-metadata.md).

## Gestão por domínios

A decisão de organização, contratos e migração está no
[ADR 0001](adr/0001-domain-management.md). `domains/` reúne todas as fontes declaradas por responsabilidade; ver
[ADR 0002](adr/0002-complete-source-domains.md). `source` em `system.json` resolve a origem no Git independentemente do
destino Linux. `scripts/workstation_core/` separa catálogo, auditoria, drift,
consultas e resolução de fontes; os motores de deployment mantêm os seus contratos.
[Índice](INDEX.md), [operações](OPERATIONS.md) e [cobertura](COVERAGE.md).

Uma observação de nome que corresponde exatamente a um ficheiro HOME completo
já declarado usa a identidade home: existente. query_aliases preserva a consulta
observed-config: antiga e published_configuration_observation conserva o metadado
datado, sem afirmar conteúdo/tipo live. A regra exige managed-subset, fonte de
ficheiro integralmente gerido, ausência de seleção INI/JSON/TOML/link e de descendentes declarados. Os restantes
nomes continuam observações separadas. Assim há uma autoridade por alvo, sem
promover diretórios privados nem duplicar fontes ou reescrever snapshots antigos.

As referências explícitas service:system/user do catálogo também são nomes de
consulta. Se faltar a captura de unidades/providers, criam apenas um símbolo
query_reference com observed=unknown, sem instalação, ativação ou propriedade
inferida. As referências existentes conservam os seus gestores e observações.
Componentes não precisam de uma captura completa para resolver os seus serviços;
metadados inválidos e membros duplicados falham. A leitura live mantém o limite
existente de 64 unidades e não percorre endpoints de workloads recursivamente.
[Aplicação aos runtimes do anfitrião](../domains/containers/HOST.md).

## Gestão da estação Fedora

`scripts/workstation.py` coordena os gestores `manage.py` (HOME), `packages.py`
(DNF/Flatpak) e `system.py` (ficheiros/ações privilegiados). Mantém os respetivos
planos e transações e exige camadas explícitas para aplicar. O inventário global
e os snapshots locais observam pacotes, unidades e cobertura dos ficheiros sem
transformar o estado observado em configuração desejada automaticamente.
`manifests/applications.json` relaciona apps com os manifestos existentes.
Ver [WORKSTATION](WORKSTATION.md).

`package_metadata.py` separa os parsers públicos DNF/RPM do deployment: captura,
gestor e catálogo partilham a sanitização dos rótulos e motivos, conservando os
aliases Python anteriores em packages.py. O catálogo projeta o TSV observado
existente em published_rpm, com hash, todas as versões e data desconhecida quando
não armazenada, sem chamar DNF ou criar requisitos. [Contrato e limites](../domains/packages/OBSERVED.md#metadados-publicados-na-consulta).

`repository_bootstrap.py` adapta as cópias já selecionadas por packages ao motor
system_root, partilhando lock/journal/recuperação. Fontes e seleção continuam no
domínio packages; não há segundo escritor Ansible. A política create-or-verify
preserva os ficheiros existentes e dá identidade às criações, com journal version=3.
[Decisão e migração](adr/0021-repository-bootstrap-transactions.md).

`repository_policy.py` consulta opções DNF pela libdnf5 isolada, sem metadata,
plugins, dumps de configuração ou transações. Deriva os verificadores do override
Git em packages e conserva o destino/grupo legados; padrões adicionais permanecem
observação. [Responsabilidades e migração física](adr/0022-dnf-configured-policy.md).

generated_units mantém o inventário de unidades generated separado da consulta
explícita de aliases voláteis. generated --alias usa metadados de link e RPM do
target vendor; não carrega instâncias nem muda o schema da baseline. O componente
[ssh-local](../domains/security/SSH-LOCAL.md) relaciona o gerador e inputs externos,
conservando outputs runtime fora do deployment.

Componentes externos podem declarar reconstruction_sources: referências Git para
preparar candidatos, com deployment=false em paths e fora das contagens/seleções
HOME/system. Os [templates do SSD](../domains/storage/OPTIONAL-SSD.md) são o primeiro
caso: Ansible resolve parâmetros privados em local/, enquanto fstab e destinos
nativos conservam gestão manual. Nenhum novo writer concorre com system_root.

`account_state.py` concentra a leitura local limitada de passwd/group e intervalos
subid do UID selecionado; audit.accounts delega nessa função. O catálogo accounts
é externo e não possui uma lista desejada de contas/grupos. NSS, processos atuais,
dados e recuperação de identidades conservam âmbitos distintos.
[Pré-condições e fontes](../domains/system/ACCOUNTS.md).

O motor HOME de journals, exclusão de escritores e recuperação fica em
scripts/workstation_core/home_transactions.py. manage.py mantém os planos,
formatos e IO; a CLI central delega history/recover/rollback sem repetir o protocolo.
Os caminhos legados permanecem fixos. [Contrato durável e migração](adr/0009-durable-home-recovery.md).
home_metadata.py acrescenta snapshot privado de ownership, contexto SELinux,
ACL e user.* e prepara o inode antes da publicação. A política vem de libselinux;
valores observados não são novas fontes desejadas. [Contrato schema=3](adr/0010-home-inode-metadata.md).

`toml_fragment` concentra seleção, merge e captura TOML com TOML Kit, sem IO ou
invocar aplicações. As fontes ficam em domains/*/fragments/; manage liga o merge
à preimagem dos mesmos bytes lidos, também nos formatos INI/JSON/DMS. O protocolo
HOME não muda. [Responsabilidade, dependência e migração](adr/0016-partial-toml-preferences.md).

Outputs de aplicações podem ter uma fonte de criação inicial em domains/*/seeds/,
com install_policy=create-only no mesmo manifesto HOME. O manager gere apenas a
criação; conteúdo/modo posteriores são responsabilidade da aplicação. O catálogo
marca DYNAMIC e não converte o seed numa cópia permanentemente desejada.
[Decisão, segurança e compatibilidade](adr/0006-application-output-seeds.md).

Ficheiros com responsabilidades distintas podem ter fontes parciais em
domains/*/fragments/. O formato DMS-RULE distingue inputs persistentes de IDs
automáticos confirmados, sem executar Lua ou manter uma cópia do output desejado.
O mesmo gestor HOME conserva deployment e backups por ficheiro completo.
[Contrato e migração](adr/0007-dms-rule-fragments.md).

O fragmento de layout DMS tem dois inputs xray e o módulo revisto de fallback
inicial. Captura/comparação preservam geometria e namespaces gerados. Uma alteração
dos inputs exige regeneração pela aplicação, sem restart automático do gestor.
[Contrato e ensaio Qt isolado](adr/0008-dms-layout-inputs.md).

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
| `conf/workspaces.lua` | workspaces dinâmicos com uma reserva vazia; IDs por papel (1–5 principal, 6–10 secundário, 11+) |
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
- Modos (`ecras auto|externo|interno|espelho`): pela CLI, os modos manuais
  pedem confirmação (notificação de 15 s, reverte sozinho). `Super+P` percorre
  ambos → só portátil → só externo → ambos, com efeito imediato e notificação
  do modo escolhido; salta o portátil se a tampa estiver fechada. Ao desativar
  um ecrã, os seus workspaces e janelas passam para o ecrã ativo, deixando
  também de existir uma área desse ecrã para o rato. Tampa fechada com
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
`~/.config/dms/cheatsheets/hyprland-local.json` (categorias e
subgrupos dos comentários `-- ── Nome ──` / `-- · Nome`) e abre o modal do DMS.
`atalhos --verificar` lista atalhos sem descrição, repetidos ou fora de categoria.

## Quickshell `spatial`

`~/.config/quickshell/spatial/` corre como `spatial-overview.service`.
`Super+Tab` (ou gesto de 3 dedos para cima no touchpad) abre a vista 3D dos workspaces: clicar para ir,
arrastar janelas entre workspaces, roda do rato, criar workspace novo.
`Switcher.qml` implementa Alt+Tab com pré-visualizações.

Teclado na vista (a linha de ajuda no fundo muda com o contexto):

| Tecla | Ação |
|---|---|
| ←/→, PgUp/PgDn, Home/End | workspace; com uma janela escolhida, ←/→ escolhem a janela ao lado (Ctrl+←/→ muda sempre de workspace) |
| ↑/↓, Tab/Shift+Tab | escolhem janelas do cartão central (setas: a mais próxima nesse sentido; Tab: ordem de leitura) |
| Enter | entra na janela escolhida (ou no workspace) |
| Shift+←/→ | leva a janela escolhida para o workspace ao lado (depois do último cria um) e segue-a |
| Del, Ctrl+W | fecha a janela escolhida; a seleção passa para a vizinha |
| Shift+F10, tecla Menu | menu da janela: ↑↓ e Enter, 1–9 movem para esse workspace |
| Escrever | procura janelas abertas em todos os workspaces, ecrãs e minimizadas (título, classe, nome da app, sem acentos); o último resultado procura nas aplicações (lançador do DMS) |
| Esc | fecha o menu → limpa a pesquisa → fecha a vista |

O realce do teclado e o do rato não se misturam: escolher pelo teclado esconde
o hover, e só um movimento real do rato (> 3 px) o devolve; cartões a deslizar por
baixo do cursor parado não contam.

A seleção explícita de um workspace mantém-se até fechar a vista, mesmo se
chegarem entretanto notificações de foco antigas. Ao confirmar, o carrossel
centra imediatamente o cartão escolhido e o zoom sai desse cartão. A vista só
desaparece depois de o compositor confirmar o workspace/janela de destino;
uma recuperação limitada a 250 ms evita prender a interface se o destino
desaparecer ou outro painel impedir o foco. A passagem para o lançador ou para
Alt+Tab não volta a impor a seleção anterior. Esta coordenação corrige o salto
visual pela origem observado em 20/10/2026, sem retirar as animações.

`tests/test_spatial.py` cobre notificações de foco atrasadas, confirmação rápida,
pesquisa de janelas, movimento reduzido, destino desaparecido e passagem para
outra interface. Um ensaio Qt isolado confirma que o cartão fica centrado mesmo
quando a animação lateral ainda estava a decorrer.

Preferências (botão ⚙ no canto superior direito da vista) em
`~/.config/quickshell/spatial.json`, fora da pasta da config para não recarregar o
Quickshell; valores inválidos voltam ao valor por omissão e as alterações à mão
aplicam-se logo:

| Chave | Valores | Efeito |
|---|---|---|
| `cantoAtivo` | `true`/`false` | canto superior esquerdo abre a vista |
| `cantoAtraso` | 0–1000 ms | tempo que o rato tem de ficar no canto (evita aberturas por engano) |
| `movimentoReduzido` | `"auto"`/`true`/`false` | sem zoom nem deslize (fade de 120 ms) na vista, Alt+Tab e menus; `auto` segue o DMS (Reduzir movimento ou animações desligadas) |
| `procura` | `"janelas"`/`"aplicacoes"` | o que escrever na vista faz |
| `ajuda` | `true`/`false` | linha de ajuda no fundo |

IPC (`qs -c spatial ipc call overview …`): `preferencias`, `pref <chave> <json>`,
`procurar <texto>` e `tecla <nome>` (ex.: `Down`, `Shift+Right`, `Shift+F10`; só com a
vista aberta) devolvem o estado, para testar sem teclado virtual.

Recarregar: o Quickshell recarrega sozinho quando um QML muda, mas um ficheiro QML
**novo** (tipo novo) e mudanças só no `shell.qml` logo a seguir ao arranque pedem
`systemctl --user restart spatial-overview`.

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
    (as janelas ficam lá). A lógica comum está em `conf/minimized.lua`:
    `Super+H` minimiza fora da área e recupera dentro dela; `Super+Shift+H`
    entra/sai, Esc sai e um clique fora das janelas sai sem ativar a janela
    de baixo. O botão da barra mantém a ação de minimizar/esconder a área;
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
  No autostart, aguarda até 120 segundos por uplink físico e confirmação NTP.
  A espera usa relógio monotónico, não é afetada por acertos da hora e não escreve
  configuração de rede/tempo. Ao atingir o limite, abre a app para permitir o
  bootstrap VPN caso o kill switch esteja a impedir o NTP; regista a ausência de
  confirmação em `startup` no estado local. A abertura manual e `--check` não
  aguardam. Isto evita a corrida observada no arranque, mas não prova retenção do
  RTC entre desligamentos ou corrige hardware que perde a hora.
  O launcher consulta primeiro o owner D-Bus da aplicação GTK, sem importar o
  controller Proton. Se já existe, o autostart termina sem ativar a janela;
  abertura explícita encaminha Activate ao nome único observado, sem auto-start.
  Repete a consulta depois da espera, cobrindo uma abertura manual nesse intervalo.
  A unidade limita tentativas a três por 120 segundos e não reinicia após SIGSEGV
  ou SIGABRT; esses erros continuam visíveis no journal/FUMonitor para diagnóstico.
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
- **Gravação de ecrã** (`screenrec`, plugin `Gravacao` na barra e no Centro de
  Controlo): `Super+Shift+R` grava (clicar num ecrã grava-o inteiro, arrastar
  grava uma área, Esc cancela), `Super+Shift+Alt+R` grava com o som do sistema;
  a mesma tecla para. Ficheiros em `$(xdg-user-dir VIDEOS)/Gravações`; no fim, notificação
  com "Abrir" e "Mostrar na pasta".
  - O `wf-recorder` corre em `screenrec.service` (`systemd-run --user`): o
    systemd impede duas gravações, para com SIGINT (o MP4 fica fechado) e corre
    `screenrec _terminou` também quando a gravação falha ou a sessão termina.
    O estado só conta enquanto a `InvocationID` da unidade for a mesma.
  - Codificador: H.264 por VA-API na GPU integrada → AV1 por VA-API →
    libx264, sempre 4:2:0 (o 4:4:4 por omissão do wf-recorder não abre em
    browsers nem telemóveis). A NVIDIA nunca é usada. O H.264 por hardware
    precisa do `mesa-va-drivers-freeworld` (RPM Fusion; grupo `desktop-base`).
    `screenrec codec` diz qual e porquê.
  - A gravação usa 30 fps constantes à resolução de origem, H.264 VAAPI com
    CQP/QP 18 ou libx264 com CRF 18 e 4:2:0. Estes ajustes locais foram adotados
    nas fontes em 17/10/2026 para preservar a qualidade de texto/interfaces.
    Não garantem menor consumo num ecrã parado: o modo constante pode produzir
    mais frames do que a gravação variável guiada por alterações. Nos jogos,
    30 fps de gravação também não reproduzem a fluidez de um ecrã de 240 Hz.
  - Referência anterior aos ajustes de 30 fps/qualidade: medido no eDP-1 a
    60 fps, 15 s (APU em repouso: 6,7–6,9 W). Não descreve o perfil atual:

    | Codificador | CPU | APU | Tamanho |
    | --- | --- | --- | --- |
    | libx264 | ~363 % | 13,6 W | 12,1 MB/min |
    | av1_vaapi | 2 % | 10,1 W | 13,0 MB/min |
    | h264_vaapi | 2 % | 10,8 W | 12,0 MB/min |

- **Projetos** (`projeto`, `~/.config/projetos.toml`; exemplo em
  `projetos.example.toml`, `projeto init` cria-o com as pastas de `~/_projects`):
  cada projeto tem pasta, editor, docs/serviços, unidades systemd e ações.
  - Entradas: `Super+O` (lançador do DMS com `pj `; sem texto um item por
    projeto, com texto também sessão, editor, docs, estado e ações), `Ctrl+Space g`
    no WezTerm ou `projeto` num terminal (fzf com pré-visualização do estado).
  - **Sessão** = uma janela WezTerm própria (`wezterm start --always-new-process
    --workspace NOME`). Se já existe, é focada: o `projeto` pergunta a cada
    `gui-sock-PID` em `$XDG_RUNTIME_DIR/wezterm` que workspaces tem e foca o
    PID no Hyprland. O `--always-new-process` mantém-se (uma falha não fecha
    todas as janelas; ~140 MB por processo). Os workspaces do WezTerm são
    separadores agrupados dentro do terminal (`Ctrl+Space o`), não os
    workspaces do Hyprland (`Super+1..9`).
  - **Ações** em segundo plano correm em `projeto-NOME-ACAO.service`
    (`systemd-run --user`, uma de cada vez), com `$SHELL -lc` e o `.envrc`
    autorizado (`direnv exec`); log e resultado (rc, duração) em
    `~/.local/state/projetos/NOME/`. No fim, notificação com o resumo e
    "Ver log". `terminal = true` corre a ação numa janela; no fzf correm
    sempre à vista. `projeto estado NOME --logs` junta git, sessão, unidades,
    últimas ações e o journal das unidades.
  - `projeto verificar` valida pastas, editores, docs e unidades; a config é
    validada à leitura (chaves, nomes, URLs, unidades) e os erros aparecem no
    lançador.
- **Ficheiros** (Dolphin + Yazi; o Nautilus foi removido): `Super+E` abre o
  Dolphin, que é também o gestor de pastas por omissão (`mimeapps.list` e
  `hyprland-mimeapps.list`, que o `xdg-mime` lê primeiro no Hyprland).
  - Configuração KDE em fragmentos `ini_keys` (`kdeglobals`, `dolphinrc`,
    `konsolerc`, `kservicemenurc`, `baloofilerc`): só as chaves geridas; janelas,
    separadores e o resto do estado ficam com o Dolphin. Cores: o DMS gera o
    esquema `DankMatugen` (kdeglobals) e o do painel de terminal F4
    (`matugen/templates/konsole.colorscheme` → perfil `Dank` do Konsole).
  - Vista Detalhes por omissão, locais Projetos e Xiaomi Cloud (`sftp://storage-cloud`):
    `ficheiros preparar` (idempotente, não muda o que se escolheu no Dolphin).
    Baloo desligado; Ctrl+F procura conteúdo com ripgrep
    (`kio_filenamesearch/kio-filenamesearch-grep`: respeita `.gitignore`, ignora `.git/`).
  - Botão direito → submenus Imagem, PDF, Vídeo, Áudio, JSON, Pasta e Ficheiro
    (`kio/servicemenus/ficheiros-*.desktop`, executáveis). Todos chamam
    `ficheiros acao ID ficheiros…`: converter/redimensionar/limpar metadados, papel de parede,
    juntar/separar/comprimir PDF, vídeo para MP4/GIF/MP3, áudio, JSON,
    checksum, terminal, VS Code, Yazi, projeto, Xiaomi Cloud. Nunca substituem o
    original (nome livre ao lado; exceção: JSON → "Validar e formatar", só se for válido);
    progresso e erros por notificação, perguntas por kdialog.
  - Diálogo de ficheiros KDE em todas as apps (portal `FileChooser=kde`; as Qt
    já pedem o portal via qt6ct). O terminal das apps KDE (Shift+F4,
    Terminal=true) é `abrir-terminal` → WezTerm.
    O backend KDE tem uma exceção systemd de tema `gtk3` com estilo Breeze:
    usar nele qt6ct com `standard_dialogs=xdgdesktopportal` fazia-o consultar
    o frontend que aguardava o próprio backend, causando timeout de 25 s e
    ausência de FileChooser. A exceção não altera o tema das restantes apps nem
    substitui o seletor KDE. `desktop-doctor` consulta as versões de ScreenCast
    e FileChooser separadamente; um serviço ativo não prova que ambas existam.
    Abrir/Guardar tem máximo inicial de 1100×760 e limites relativos de 80%×75%
    do monitor; os painéis de utilitários também cabem em ecrãs menores.
  - Yazi (`yy` no terminal): `F` mostra as mesmas ações num fzf
    (`ficheiros escolher`, filtradas pelo tipo MIME como no Dolphin), `E` mostra
    no Dolphin, `C` abre no VS Code, `g p`/`g r` projetos/este repositório.
    Sem tema próprio: usa as cores ANSI do WezTerm (paleta do DMS).
  - `ficheiros verificar` confirma predefinições, portal, cores, menus e
    ferramentas; o `desktop-doctor` e o `packages.py verificar` contam as
    ferramentas das ações (exceto o script pessoal `cloud-upload`).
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


## Mapeamento autoritativo

HOME: files.json define domain/source/target e profiles por entrada. Sistema:
system.json define domain/source/path/mode/owner, grupos e ações. Pacotes:
packages.json define sources dos repos/chaves. O resolvedor comum recusa traversal,
symlinks e estado local como origem. Testes e coletores usam os mesmos alvos e
resolvem a fonte, em vez de manter um HOME de cópias no checkout.

`assets/` e `vendor/` permanecem artefactos partilhados/revistos, não uma segunda
configuração de cada domínio. Os manifestos continuam centrais para evitar que
cada domínio declare de novo os mesmos pacotes/destinos. Guias autoritativos ficam
junto das fontes; docs/domains contém apontadores de compatibilidade.

Instalações geradas pelas aplicações e estado externo não são forçados para fontes
estáticas. As variantes no Git não seguem symlinks privados. Backup/rollback guardam
os destinos e não dependem de onde a origem passou a viver no repositório.

A [conciliação das intervenções anteriores](adr/0003-reviewed-reconciliation.md)
preserva as fontes revistas e os fixes novos de main. Receitas manuais próximas
do domínio explicam a proveniência sem assumir código/builds de outros projetos.
`manual_packages` separa instalação manual dos recursos aplicados por DNF; o
catálogo deriva a propriedade e os planos verificam os pré-requisitos antes de
instalar. O [ensaio Fedora](../automation/testing/README.md) reconstrói as
configurações suportadas sem montar diretórios privados do anfitrião.

`unit_relations.unit_for_target` é o contrato partilhado para reconhecer unidades
e drop-ins pelos destinos Linux. Catálogo, parser de fontes e seleção das consultas
efetivas usam esse resolvedor. `effective_units` acrescenta observações datadas por
propriedade e por unidade, sem alterar as relações declaradas nem promover nodos
observados. Esta camada é de leitura; systemd, HOME e o gestor privilegiado conservam
as respetivas responsabilidades. Não há um novo ficheiro de dependências desejadas.

`automation/testing/` separa o controlador do ambiente e as verificações guest
da lógica de deployment. A CLI `test` delega nestes adaptadores, sem duplicar o
restauro ou as transações. O contentor não instala payloads; a VM aplica só o grupo
explicitamente selecionado pelo ensaio e prova recuperação após reboot. O
[ADR 0004](adr/0004-recovery-after-reboot.md) acrescenta boot_id opcional ao journal
v2, preservando caminhos, locks e recuperação legada com aviso quando o runtime
não pode ser determinado. Não há reconciliação periódica ou failpoint de produção.
O cenário performance partilha esse controlador/guarda e tem guest próprio para
os dois inputs numéricos existentes. O journal v2 guarda escalares sysctl antes
dos ficheiros, valida o resultado e recupera só o âmbito registado, protegendo
conflitos de ficheiros/runtime. O [ADR 0005](adr/0005-sysctl-runtime-recovery.md)
preserva a distinção entre histórico recuperável e defaults/política externos.

O [ADR 0012](adr/0012-fedora-local-sbin-alias.md) acrescenta a resolução restrita
do alias local Fedora ao mesmo helper stdlib. Frontend, leitor root isolado e
transações partilham a política. Targets lógicos e caminhos de backup mantêm-se;
resolved_path nos novos records protege uma mudança posterior da resolução.
Não há um segundo mapa de deployment nem migração automática dos diretórios do SO.

`service_contracts` deriva responsabilidades por unidade dos mesmos recursos e
relações: fragmentos/drop-ins/máscaras, links de ativação, ações do gestor de sistema,
origem RPM publicada e runtime systemd. As descrições vêm das fontes revistas e
não constituem valores efetivos mesclados. Não há outro manifesto de serviços ou
outra cópia das declarações HOME. O catálogo expõe os âmbitos separadamente; drift
verifica os links pelo gestor HOME e mantém o runtime fora do drift permanente.

deployment_origin deriva a autoridade do fragmento/máscara estáticos, separada do
instalador histórico. unit_provenance acrescenta associação RPM opt-in aos paths
vendor carregados: uma cache limitada e probes do módulo ownership, sem conteúdos,
novos requisitos ou writers. A projeção lexical e os outros âmbitos permanecem
desconhecidos quando não verificados. [Contrato](../domains/services/PROVENANCE.md).

`ownership` consulta systemd/RPM; `ownership_observations` valida a observação
fechada e projeta-a offline. Esta responsabilidade sai do corpo do catálogo. A
extensão opcional ambiguous_units do schema 1 conserva units exclusivamente para
origens únicas: leitores antigos ignoram os candidatos sem escolher um deles.
As relações rpm-path-associated-with confirmam uma associação na base RPM, não
instalação desejada, propriedade única, domínio ou configuração efetiva. Fontes,
destinos, transações e recuperação não mudam com esta divisão interna.

`executable_catalog` projeta nomes e fornecedores declarados, sem observar a conta.
`application_state` valida as políticas local_config_namespaces de applications.json
e atribui responsabilidade administrativa apenas ao estado restante. Não é outro
manifesto de ficheiros: seleções e gestores HOME continuam derivados de files.json.
Para um ficheiro direto parcialmente gerido, deriva o âmbito unselected-fields
das seleções INI/JSON/TOML HOME; a aplicação não pode declarar esse âmbito para um
ficheiro integral. Namespaces sem observação não criam recursos instalados.
As relações de política não expandem membros de deployment e não são observações
do escritor atual. [Contrato e primeiras decisões](adr/0013-application-local-state.md).
`application_services` valida service_policies no mesmo manifesto de aplicações,
deriva o booleano de ativação da fonte TOML revista e recusa escritores concorrentes
de unidade/ativação. Drop-ins HOME e runtime mantêm as responsabilidades distintas.
Não consulta a conta nem altera deployment por relações de consulta.
[Handoff OpenLogi e recuperação histórica](adr/0017-application-service-ownership.md).

O [ADR 0018](adr/0018-docker-daemon-source.md) atribui daemon.json ao gestor
system num grupo opt-in, com fonte física no domínio containers. nvidia-ctk
compõe apenas candidatos; não é um segundo escritor do alvo. plan/preflight usam
o parser Docker em namespace fixo, sem daemon/API ou fallback. capture=false
exclui o alvo antes da leitura; os restantes alvos conservam captura legada.
O ficheiro completo é desejado, mas adoção, ativação e configuração carregada
continuam decisões/evidências separadas. Não se alteram locks ou journals.

O [ADR 0019](adr/0019-private-autostart-seed.md) reutiliza create-only para o
autostart KeePassXC com seleção privada local. A fonte física passa para seeds
no domínio security; o destino existente fica no seu proprietário externo.
Um seed não é intenção de ativação do input atual, pelo que o parser autostart
o exclui dessa inferência. Os journals continuam a registar destinos literais.
`binary_provenance` é o adaptador de leitura explícita: metadados de entradas em
raízes globais fixas, associação RPM e receipts uv/package.json npm selecionados.
Não lê programas nem executa version probes; links fora dos contratos suportados
permanecem sem inspeção.
A sanitização da origem uv é partilhada com tool_state. `python_user_provenance`
indexa apenas os RECORD globais selecionados, com limites e ambiguidades explícitos;
não carrega pacotes, scripts ou caminhos de projetos registados nesses ficheiros.
`binary_observations` é o contrato fechado de captura sanitizada: só `binary --write`
altera manifests/observed/executables.json. Datas e campos selecionados projetam
relações provided-by e fornecedores OBSERVED quando não existem declarações.
Nenhum destes módulos instala ferramentas, altera estado desejado ou transfere
propriedade através de uma associação de fornecedor. Offline e live resolvem o
mesmo ID de fornecedor; resultados privados mantêm mais detalhe de diagnóstico.

`service_contracts.request_configurations` projeta só fontes/links geridos do
chamador direto das rotas já confirmadas. paths publica esse contexto em
request_sources, separado de resources, e os links próprios em declared_links.
Reutiliza os mapeamentos de manifesto/perfil; não cria novas relações, amplia
catalog.members ou transforma pedidos em ativação desejada. A consulta não segue
links nativos nem pedidos recursivos dos chamadores. Faltas de autoridade, runtime,
autorização e restantes inputs conservam os âmbitos anteriores.

`uv_python_provenance` acrescenta apenas importação opcional de um JSON uv-list
indicado explicitamente. Não executa o gestor ou intérpretes. Valida a identidade
e o prefixo Linux convencional e cruza o link da conta com a versão reportada;
o único alias de diretório admitido é o minor uv apontando à versão completa
exata, sem stat através desse link. O catálogo separa python-runtime observado,
uv tool e distribuição Python user. Autenticidade/data do relatório e integridade
continuam não verificadas. O leitor antigo deve ser atualizado antes de receber
kind=uv-python/target_scope=uv-python-report; rollback de código e dessas
observações é conjunto, sem alterar journals/locks ou runtimes.
[Contrato e recuperação](../domains/development/PYTHON-RUNTIMES.md).

`manual_apps` valida dois contratos independentes: preparação de prefixo Coucou e
rpm-artifact-review. O segundo delega em review_rpm_artifact.py, que verifica bytes
fixados e cabeçalho pelo RPM nativo, sem transação. As receitas ficam nos domínios
development/containers; o catálogo deriva candidatos ligados aos pacotes observados.
manual-artifact-candidate não expande deployment ou atribui origem histórica, e
não fecha automaticamente uma revisão. Não há outro gestor de pacotes ou cópia dos
requisitos DNF. [Âmbito, temporários e recuperação](../domains/packages/MANUAL-RPM.md).

`verification` liga explicitamente os adaptadores de rede e sysctl ao catálogo e
drift. Não carrega plugins nem contém lógica de aplicação. `sysctl_checks` deriva
escalares inteiros das fontes geridas e exige uma atribuição por chave, com
origem/linha explícitas. Rejeita duplicações, valores/grupos contraditórios. Lê apenas /proc/sys da
chave selecionada; o âmbito effective-kernel-parameter separa runtime da comparação
persistente de ficheiros. Sintaxe não suportada falha explicitamente e nunca
gera ausência fictícia ou uma escrita de correção.

`boot_policy` observa fontes de boot por caminhos Linux fixos, com allowlist de
valores, ocorrências repetidas e BLS anonimizado. Não executa ferramentas, importa
estado desejado ou interpreta variáveis. A projeção de auditoria conserva o campo
legado selected_arguments e acrescenta argument_occurrences para expor duplicados.
O catálogo permite configuration_locations e procedure para componentes EXTERNAL
com owner external; não são origens de deployment nem copiam conteúdos. `paths`
separa esses destinos dos recursos com fonte gerida. A consulta offline não lê o host.
Metadados parciais propagam complete_in_supported_scope até coverage, separadamente
da disponibilidade do comando. O [contrato de boot](../domains/system/BOOT.md)
identifica limitações e a recuperação que ainda exige ferramentas externas.

`generated_units` acrescenta um contrato fechado de observação, separado da origem
RPM de unidades persistentes. Seleciona unidades enumeradas generated e confirma
estado/caminho runtime sem abrir fragmentos. SourcePath projeta generated-from
para uma entrada pública permitida, recurso HOME declarado ou referência opaca.
Documentation projeta documents-generator; consultas RPM fixas atribuem caminhos
de inputs/generators, sem transferir a propriedade desses pacotes à saída.
O JSON observado é autoritativo para essa observação datada; os manifestos de
deployment continuam autoritativos para as entradas geridas. O catálogo deriva
as relações com evidência e effective=false. DYNAMIC exclui a saída do drift de
ficheiros persistentes, mas não fecha a revisão da política da entrada. Freshness,
disponibilidade e cobertura são dimensões independentes, sem daemon-reload.

`generated_input_policy` valida as decisões administrativas generated_inputs de
capture-policy.json, únicas por tipo, e os metadados comuns de generators. A
preservação fstab mantém administração/parâmetros locais e não declara mounts.
Captura e catálogo usam o mesmo validador antes de qualquer inventário nativo;
o lookup preservation_policy XDG anterior conserva a sua API. O bloco continua
opcional; os tipos adicionais exigem o leitor atualizado, sem mudar observações,
journals ou locks. Rollback de versão deve repor código e política correspondentes.

`autostart_policy` lê fontes HOME estáticas completas no Git e projeta chaves
literais selecionadas por configparser, com interpolação desativada. service_contracts
relaciona a política com o input reportado e a observação do generator, sem outro
manifesto ou escritor. generated_input_policy_review delimita a revisão administrativa;
conteúdo efetivo, condições e execução histórica continuam desconhecidos. O catálogo
recusa fechar esse âmbito com fonte parcial/dinâmica/link/variantes, parsing ambíguo,
metadata incompleto/stale ou generator XDG sem associação RPM única. paths admite
o input reportado como referência de consulta sem alterar catalog.members e os
gestores. [Procedimento](../domains/services/README.md#política-dos-inputs-autostart-declarados).

A preservação de input é uma dimensão distinta da política literal: a delegação
vendor conserva RPM/DNF; o bootstrap privado deriva create-only/capture=false e
application_writer do manifesto HOME. Depois da primeira criação, os valores
locais não são lidos ou substituídos por essa revisão. O input e a unidade expõem
o mesmo contrato derivado, sem duplicar fontes ou alterar ativação/membership.
Reprojetar descarta decisões derivadas que perderam a política/evidência ou cuja
origem tenha passado a ter um writer declarado. [Storage](../domains/storage/RECOVERY.md#preservação-administrativa-do-input--24-10-2026)
e [KeePassXC](../domains/security/KEEPASSXC.md) documentam alteração e recuperação.

`unit_configuration` é a projeção pura das propriedades de caminhos já consultadas
por effective_units. Constrói um índice de destinos a partir das declarações e
emite referências a IDs/gestores/fontes base, conservando desconhecidos e categorias
sem caminhos privados. Não importa o catálogo, lê ficheiros ou acrescenta comandos.
inspect --live e dependencies --live partilham seleção, consulta e snapshot;
o primeiro tem uma vista textual orientada à configuração. A comparação lexical
não é transferida para a lógica de aplicação nem substitui hashes, rollback ou
validação de conteúdos. Perfis permanecem resolvidos por paths e pelos gestores.

`service_authorities` projeta três autoridades externas por relação: fragmento,
política de ativação e implementação. Identidades de repositório e referências
imutáveis pertencem aos metadados; ficheiros/valores desejados continuam nos seus
manifestos ou projetos. O adaptador não acede a clones externos e recusa escritores
locais concorrentes. [Contrato](../domains/services/PROVENANCE.md#autoridade-de-projetos-externos).
