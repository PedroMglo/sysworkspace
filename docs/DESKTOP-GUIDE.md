# sysworkspace

Configuração pessoal do **Fedora**, incluindo aplicações, pacotes, serviços,
preferências e o desktop **Hyprland + DankMaterialShell**. Os manifestos descrevem
o estado a restaurar; o inventário mostra o que existe na máquina e o que ainda
precisa de ser adotado. As alterações continuam a ser revistas com Git.

## Gerir a estação

```sh
python3 scripts/workstation.py status                 # diferenças vs manifestos
python3 scripts/workstation.py inventory              # cobertura do sistema
python3 scripts/workstation.py discover               # pacotes/configs/scripts fora da gestão
python3 scripts/workstation.py apps                   # catálogo e passos por aplicação
python3 scripts/workstation.py snapshot               # estado local antes de uma alteração
python3 scripts/workstation.py plan --todos           # pré-visualizar a reconstrução
```

Os snapshots ficam em `local/snapshots/`, fora do Git. `diff ANTES.json DEPOIS.json`
mostra pacotes adicionados/removidos/atualizados, estados de unidades systemd e
ficheiros geridos. Ver [gestão da estação](WORKSTATION.md) para adotar apps,
capturar configurações e executar cada camada do restauro.

Base registada (11-10-2026): **Fedora 44 x86_64 · Hyprland 0.56.2 (config Lua) ·
DMS 1.6.3 · Quickshell 0.3.2 · greetd + dms-greeter · ASUS ProArt PX13
(AMD + NVIDIA)**. A versão anterior (Aquamarine corrigido, `~/bin/hypr-*`) está
na tag `v1-ambiente-antigo`.

## O que está incluído

| Camada | Conteúdo | Local |
| --- | --- | --- |
| Hyprland | ecrãs por papel (`ecras`), input, aparência, workspaces dinâmicos, regras, atalhos (cábula gerada por `atalhos`) | `domains/desktop/home/.config/hypr/conf/` |
| Perfis | Equilibrado, Autonomia, Desempenho, Apresentação (`perfil`, `Super+Shift+P`, Centro de Controlo) | `domains/hardware/home/.local/bin/perfil`, `conf/perfis.lua` |
| DMS | painel, launcher, notificações, centro de controlo, bloqueio, temas | `domains/desktop/home/.config/DankMaterialShell/`, `domains/desktop/home/.config/hypr/dms/` |
| IA na barra | árvore de sessões e subagentes, quotas por provider, definições e estados de modelos locais | `plugins/IAStatus`, `ia-barra`; [funcionamento e limites](AI-PANEL.md) |
| Legibilidade | cábula com descrições completas e notificações no indicador, preservando o relógio | plugins locais `AtalhosLegiveis` e `RelogioVisivel` |
| Overview 3D e Alt+Tab | Quickshell `spatial` (rato, teclado, pesquisa de janelas, preferências ⚙) | `domains/desktop/home/.config/quickshell/spatial/`, `spatial.json` |
| Sessão | UWSM, auto-deteção de GPU, portals, serviços e drop-ins do utilizador | fontes HOME em `domains/desktop/`, `domains/services/`, `domains/hardware/` |
| Apps | WezTerm, Kitty, Proton VPN (wrapper), OpenLogi, Solaar, qt6ct, GTK | fontes por domínio; consultar `./sysworkspace paths` |
| Gravação | `screenrec` (H.264/AV1 por VA-API na iGPU), `Super+Shift+R`, plugin Gravação na barra | `domains/desktop/home/.local/bin/screenrec`, `plugins/Gravacao` |
| Ficheiros | Dolphin (cores do DMS, ações no botão direito, pesquisa com ripgrep, terminal F4), diálogo de ficheiros KDE para todas as apps, Yazi no terminal com as mesmas ações (`ficheiros`), `Super+E` | `domains/storage/home/.local/bin/ficheiros`, `.local/share/kio/servicemenus/`, `.config/yazi/` |
| Projetos | `projeto`: sessão WezTerm, editor, docs, estado e ações por projeto; `Super+O`, `Ctrl+Space g` | `domains/development/home/.local/bin/projeto`, `plugins/Projetos` |
| Rede | painel `rede`, alertas `rede-vigiar`, Cockpit local | `domains/networking/` |
| Saúde | `desktop-doctor`: sessão, plugins, componentes, portais, GPU/NVIDIA, atalhos, drift, crashes; medições antes/depois | `domains/system/home/.local/bin/desktop-doctor` |
| Sistema (`/etc`) | greetd, NVIDIA s0ix, SELinux, routing Proton+Tailscale, firewalld, resolved, Ollama, YubiKey | `domains/*/files/`, `domains/hardware/selinux/`, `manifests/system.json` |
| Pacotes | repositórios, chaves, grupos, comando → pacote, versões capturadas, apps Flatpak | `domains/packages/`, `manifests/packages.json`, `manifests/flatpak.json` |
| Estação | inventário RPM/Flatpak/systemd, cobertura, snapshots, comparação e comandos por camada | `scripts/workstation.py`, `manifests/applications.json` |
| Aplicações adicionais | segurança/YubiKey, shell, desenvolvimento, virtualização, backups e diagnóstico | grupos opcionais em `manifests/packages.json` |
| Barras de título | plugins hyprbars + hypr-desktop (minimizar, arrastar, sem barras duplas) | `domains/desktop/home/.config/hypr/conf/plugins.lua`, `domains/desktop/home/.local/src/hypr-desktop/` |
| Extras | wallpapers | `assets/` |

## Reconstruir num Fedora 44 acabado de instalar

Correr como utilizador normal (GNOME ou TTY). Cada passo tem `plan`/pré-visualização.

```sh
gh repo clone PedroMglo/sysworkspace && cd sysworkspace
python3 scripts/check.py

python3 scripts/packages.py grupos                  # desktop-base e grupos opcionais
python3 scripts/packages.py plan  --todos           # rever (ou --grupo rede --grupo dev)
python3 scripts/packages.py apply --todos           # repos + pacotes
python3 scripts/packages.py flatpak plan            # opcional: apps Flatpak

python3 scripts/manage.py plan  --profile original  # ou --profile portable
python3 scripts/manage.py apply --profile original  # HOME, com backup
scripts/post-install.sh                             # plugins Hyprland, wallpapers

python3 scripts/system.py plan                      # /etc (sem sudo)
python3 scripts/system.py apply                     # um sudo, transação com rollback
```

Depois: reiniciar, entrar pelo greeter DMS e fazer os [passos manuais](RESTORE.md#passos-manuais)
(YubiKey, login Proton, `tailscale up`). Detalhes em [RESTORE](RESTORE.md).

## Manter atualizado

```sh
python3 scripts/manage.py capture --write   # HOME → repositório
python3 scripts/system.py capture --write   # /etc → repositório (sudo)
git diff                                    # rever
git commit -am "…" && git push
```

Ver [MAINTENANCE](MAINTENANCE.md).

## Hooks e CI

Ativar os hooks de commit e push seguindo [Segurança](SECURITY.md).
Validam segredos, políticas, código, workflows, restauro e performance.
As Actions repetem as verificações em PR/push e auditam dependências semanalmente;
as versões dos validadores e actions estão fixadas com hashes.

## Documentação

[Arquitetura](ARCHITECTURE.md) · [Sistema](SYSTEM.md) ·
[Gestão da estação](WORKSTATION.md) ·
[Definições e barra DMS](DMS-SETTINGS.md) ·
[Restauro](RESTORE.md) · [Manutenção](MAINTENANCE.md) ·
[Validação](VALIDATION.md) · [Segurança](SECURITY.md) · [Hardware](HARDWARE.md) ·
[Privacidade](PRIVACY-AND-SOURCES.md) ·
[Atalhos](ATALHOS.md): a mesma cábula de `Super+F1`, exportada por `atalhos --markdown`.

**Super+Tab** abre/fecha a vista de workspaces. Super isolado fica livre.
Os [workspaces vazios](WORKSPACES.md) fecham automaticamente, mantendo uma
reserva para uso rápido; o «+» e **Super+T** reutilizam essa reserva.
As descrições da cábula indicam a ação;
o texto e as teclas adaptam-se à largura da janela.

A área de [janelas minimizadas](MINIMIZADAS.md) é controlada por atalhos:
**Super+H** minimiza uma janela normal e recupera uma janela da área;
**Super+Shift+H** entra/sai e **Esc** sai. O rato permite sair ao clicar fora
das janelas e recuperar janelas pela barra inferior que aparece junto à borda.

No bloco central, a chegada de notificações mantém o relógio visível e atualiza
o indicador de pendentes. O indicador abre as notificações; o relógio continua
a abrir o painel com calendário e informação. O painel multimédia requer uma
fonte de reprodução ativa.

Os dois ajustes visuais são plugins locais ativados em `plugin_settings.json`,
sem uma cópia modificada da shell do DMS. Para voltar à apresentação original:
`dms ipc call plugins disable atalhosLegiveis` (fechar e reabrir a cábula) e
`dms ipc call plugins disable relogioVisivel`. Atualizações que alterem a
estrutura dos componentes do DMS podem exigir a adaptação destes plugins.

## Fora do âmbito

Não é uma imagem de disco: não inclui projetos, documentos, perfis de browsers,
cofres KeePass, identidades KeeShare, credenciais (Proton, Tailscale, Wi-Fi),
chaves SSH/GPG, `/etc/u2f_mappings`, dados de containers/VMs, caches de drivers
nem os projetos e estados de `ai-local`, beszel e Syncthing. Grupos ASUS/NVIDIA
exigem seleção explícita e revisão de hardware/assinatura. O inventário de
serviços observa o estado; a sua ativação só é restaurada onde há manifesto.
Repositório privado: o perfil `original` contém identificadores de hardware.
