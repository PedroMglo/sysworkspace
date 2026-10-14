# Fedora Hyprland

Ambiente pessoal **Hyprland + DankMaterialShell** sobre Fedora, versionado para
reconstruir o sistema desde um Hyprland cru até ao estado atual e controlar
futuras alterações com Git.

Base registada (11-10-2026): **Fedora 44 x86_64 · Hyprland 0.56.2 (config Lua) ·
DMS 1.6.3 · Quickshell 0.3.2 · greetd + dms-greeter · ASUS ProArt PX13
(AMD + NVIDIA)**. A versão anterior (Aquamarine corrigido, `~/bin/hypr-*`) está
na tag `v1-ambiente-antigo`.

## O que está incluído

| Camada | Conteúdo | Local |
| --- | --- | --- |
| Hyprland | ecrãs por papel (`ecras`), input, aparência, workspaces dinâmicos, regras, atalhos (cábula gerada por `atalhos`) | `home/.config/hypr/conf/` |
| Perfis | Equilibrado, Autonomia, Desempenho, Apresentação (`perfil`, `Super+Shift+P`, Centro de Controlo) | `home/.local/bin/perfil`, `conf/perfis.lua` |
| DMS | painel, launcher, notificações, centro de controlo, bloqueio, temas | `home/.config/DankMaterialShell/`, `hypr/dms/` |
| Overview 3D e Alt+Tab | Quickshell `spatial` (rato, teclado, pesquisa de janelas, preferências ⚙) | `home/.config/quickshell/spatial/`, `spatial.json` |
| Sessão | UWSM, auto-deteção de GPU, portals, serviços e drop-ins do utilizador | `home/.config/{uwsm,systemd,xdg-desktop-portal}/` |
| Apps | WezTerm, Kitty, Proton VPN (wrapper), OpenLogi, Solaar, qt6ct, GTK | `home/.config/`, `home/.local/` |
| Gravação | `screenrec` (H.264/AV1 por VA-API na iGPU), `Super+Shift+R`, plugin Gravação na barra | `home/.local/bin/screenrec`, `plugins/Gravacao` |
| Ficheiros | Dolphin (cores do DMS, ações no botão direito, pesquisa com ripgrep, terminal F4), diálogo de ficheiros KDE para todas as apps, Yazi no terminal com as mesmas ações (`ficheiros`), `Super+E` | `home/.local/bin/ficheiros`, `.local/share/kio/servicemenus/`, `.config/yazi/` |
| Projetos | `projeto`: sessão WezTerm, editor, docs, estado e ações por projeto; `Super+O`, `Ctrl+Space g` | `home/.local/bin/projeto`, `plugins/Projetos` |
| Rede | painel `rede`, alertas `rede-vigiar`, Cockpit local | `home/.local/bin/rede`, `system/` |
| Saúde | `desktop-doctor`: sessão, plugins, componentes, portais, GPU/NVIDIA, atalhos, drift, crashes; medições antes/depois | `home/.local/bin/desktop-doctor` |
| Sistema (`/etc`) | greetd, NVIDIA s0ix, SELinux, routing Proton+Tailscale, firewalld, resolved, Ollama, YubiKey | `system/root/`, `manifests/system.json` |
| Pacotes | repositórios, chaves, grupos, comando → pacote, versões capturadas, apps Flatpak | `packages/`, `manifests/packages.json`, `manifests/flatpak.json` |
| Barras de título | plugins hyprbars + hypr-desktop (minimizar, arrastar, sem barras duplas) | `home/.config/hypr/conf/plugins.lua`, `home/.local/src/hypr-desktop/` |
| Extras | wallpapers | `assets/` |

## Reconstruir num Fedora 44 acabado de instalar

Correr como utilizador normal (GNOME ou TTY). Cada passo tem `plan`/pré-visualização.

```sh
gh repo clone PedroMglo/fedora-hyprland && cd fedora-hyprland
python3 scripts/check.py

python3 scripts/packages.py grupos                  # desktop-base, rede, perifericos, apps, dev
python3 scripts/packages.py plan  --todos           # rever (ou --grupo rede --grupo dev)
python3 scripts/packages.py apply --todos           # repos + pacotes
python3 scripts/packages.py flatpak plan            # opcional: apps Flatpak

python3 scripts/manage.py plan  --profile original  # ou --profile portable
python3 scripts/manage.py apply --profile original  # HOME, com backup
scripts/post-install.sh                             # plugins Hyprland, wallpapers

python3 scripts/system.py plan                      # /etc (sem sudo)
python3 scripts/system.py apply                     # um sudo, transação com rollback
```

Depois: reiniciar, entrar pelo greeter DMS e fazer os [passos manuais](docs/RESTORE.md#passos-manuais)
(YubiKey, login Proton, `tailscale up`). Detalhes em [RESTORE](docs/RESTORE.md).

## Manter atualizado

```sh
python3 scripts/manage.py capture --write   # HOME → repositório
python3 scripts/system.py capture --write   # /etc → repositório (sudo)
git diff                                    # rever
git commit -am "…" && git push
```

Ver [MAINTENANCE](docs/MAINTENANCE.md).

## Documentação

[Arquitetura](docs/ARCHITECTURE.md) · [Sistema](docs/SYSTEM.md) ·
[Restauro](docs/RESTORE.md) · [Manutenção](docs/MAINTENANCE.md) ·
[Validação](docs/VALIDATION.md) · [Hardware](docs/HARDWARE.md) ·
[Privacidade](docs/PRIVACY-AND-SOURCES.md) · Atalhos: `Super+F1` na sessão.

## Fora do âmbito

Não é uma imagem de disco: não inclui projetos, documentos, browsers,
credenciais (Proton, Tailscale, Wi-Fi), chaves SSH/GPG, `/etc/u2f_mappings`,
containers, drivers NVIDIA nem os projetos `ai-local`, beszel e syncthing.
Repositório privado: o perfil `original` contém identificadores de hardware.
