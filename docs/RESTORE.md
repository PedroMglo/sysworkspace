# Instalação e recuperação

## Pré-condições

Fedora **44 x86_64** instalado (Workstation/GNOME serve de base), rede, utilizador
com sudo, Git e `gh` autenticado. Drivers NVIDIA (RPM Fusion/akmod) instalam-se à
parte. Se o repo CUDA da NVIDIA estiver ativo, o grupo `network` exclui dele os
pacotes do driver (lista do [RPM Fusion](https://rpmfusion.org/Howto/CUDA)) para não
colidirem com o `xorg-x11-drv-nvidia`; se o driver já veio do repo CUDA, reinstalar
`nvidia-settings nvidia-persistenced nvidia-modprobe` e remover `nvidia-driver-common`
e `nvidia-libXNVCtrl` numa só transação (`dnf do --action=reinstall … --action=remove …`)
e confirmar `systemctl is-enabled nvidia-powerd`. O instalador do HOME só escreve os destinos de `manifests/files.json` e
substitui `@HOME@`; não exige o nome `pmglo`.

## 1. Pacotes

```sh
python3 scripts/packages.py grupos                 # o que cada grupo traz
python3 scripts/packages.py plan --todos           # plano (ou só alguns: --grupo rede --grupo dev)
python3 scripts/packages.py apply --todos          # repos, chaves e DNF
python3 scripts/packages.py verificar --sistema    # cada comando dos atalhos tem o pacote certo
```

`manifests/packages.json` divide os pacotes em grupos; `desktop-base` entra sempre:

| Grupo | Conteúdo | Repositórios próprios |
|---|---|---|
| `desktop-base` | Hyprland, DMS/Quickshell, WezTerm, portais, áudio, captura e gravação, VA-API, Dolphin/Yazi e as ferramentas das ações (ImageMagick, poppler, ghostscript, exiftool) | COPR Hyprland/DMS/danklinux/WezTerm, Terra, RPM Fusion Free |
| `rede` | Proton VPN, Tailscale | Proton (Terra excluído para `proton-*`), Tailscale |
| `perifericos` | Solaar, OpenLogi | — (OpenLogi 0.8.3 do release oficial, verificado por SHA-256) |
| `apps` | Brave, Okular, Ark, Loupe | Brave |
| `dev` | VS Code, git, gh, fzf, zoxide, direnv, ripgrep, fd, jq | VS Code |

Todos os repositórios usam `gpgcheck=1`. `--locked` exige as versões capturadas
(falha se já não existirem: COPRs nightly mudam depressa). Nada é removido; o DNF
mostra a transação. `--optional` continua a funcionar (= `--todos`).

Apps Flatpak (opt-in; só IDs e remotes, nunca dados de `~/.var/app`):

```sh
python3 scripts/packages.py flatpak plan           # remote Flathub + flatpak install
python3 scripts/packages.py flatpak apply
```

## 2. HOME

```sh
python3 scripts/manage.py plan  --profile original
python3 scripts/manage.py apply --profile original
scripts/post-install.sh
```

- `original`: portátil + AOC AG456UCZD + periféricos com identificadores.
- `portable`: monitores `preferred/auto`, sem identificadores de hardware.

Antes da primeira escrita os originais vão para
`~/.local/state/hyprland-setup/backups/repo-*/` (`transaction.json` regista tudo).
Do `session.json` do DMS só se gerem wallpaper, modo claro/escuro e luz noturna.
São criados os links systemd (sem `--now`). `post-install.sh` compila os plugins Hyprland (hypr-desktop + hyprbars, precisa de rede),
copia os wallpapers para `~/Pictures/Wallpapers` sem sobrescrever, cria
`~/Documents/Rede` e corre `ficheiros preparar` (vista Detalhes do Dolphin e
locais Projetos/Xiaomi Cloud; os locais só entram depois de o Dolphin abrir uma vez).

## 3. Sistema

```sh
python3 scripts/system.py plan
python3 scripts/system.py apply
```

Grupos `session`, `power`, `network`, `ollama` (ver [SYSTEM](SYSTEM.md)).
Troca o GDM pelo greetd: o próximo arranque abre o greeter DMS.

## Passos manuais

1. **YubiKey para sudo**: [SYSTEM → YubiKey](SYSTEM.md#yubikey-manual).
2. **Reiniciar** e entrar pelo greeter (sessão Hyprland/UWSM).
3. **Proton VPN**: abrir a app, iniciar sessão, ativar o kill switch avançado.
4. **Tailscale**: `sudo tailscale up`; confirmar `rede` → secção Tailscale.
5. **Cockpit**: `http://localhost:9090` (utilizador Linux, chave ou palavra-passe).
6. **Periféricos**: emparelhar Bluetooth; OpenLogi/Solaar leem a configuração restaurada.
7. Verificar com `rede`, `hyprctl configerrors`, `systemctl --user --failed` e `ficheiros verificar`.

## Rollback

```sh
python3 scripts/manage.py rollback --backup ~/.local/state/hyprland-setup/backups/repo-EXEMPLO
sudo restore-gdm                                   # volta ao GDM
```

```sh
python3 scripts/system.py history                  # transações de /etc
python3 scripts/system.py rollback                 # desfaz a última (ficheiros e ações)
python3 scripts/system.py recover                  # se uma instalação ficou a meio
```

Edições posteriores bloqueiam o rollback do HOME e ficam intactas no de `/etc`;
`--force` só depois de as guardar. Ver [SYSTEM → recover e rollback](SYSTEM.md#recover-e-rollback).

## Ensaiar sem tocar na sessão

```sh
python3 scripts/manage.py apply --target-home /tmp/demo --profile portable
python3 scripts/system.py apply --dry-run          # transação (ficheiros, modos, ações) sem conteúdos
python3 -m unittest discover -s tests -v
```
