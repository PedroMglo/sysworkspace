# Instalação e recuperação

## Pré-condições

Fedora **44 x86_64** instalado (Workstation/GNOME serve de base), rede, utilizador
com sudo, Git e `gh` autenticado. Drivers NVIDIA (RPM Fusion/akmod) instalam-se à
parte. O instalador do HOME só escreve os destinos de `manifests/files.json` e
substitui `@HOME@`; não exige o nome `pmglo`.

## 1. Pacotes

```sh
python3 scripts/packages.py --optional             # plano
python3 scripts/packages.py --optional --apply     # repos, chaves e DNF
```

Instala repositórios (COPR Hyprland/DMS/danklinux/WezTerm, Terra, RPM Fusion Free;
opcionais Brave, Proton, Tailscale, VS Code) com `gpgcheck=1`, e os pacotes de
`manifests/packages.json`. `--locked` exige as versões capturadas (falha se já
não existirem: COPRs nightly mudam depressa). Nada é removido; o DNF mostra a
transação. A Proton vem do repositório oficial (Terra excluído para `proton-*`).
OpenLogi 0.8.3 é descarregado do release oficial e verificado por SHA-256.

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
copia os wallpapers para `~/Pictures/Wallpapers` sem sobrescrever e cria
`~/Documents/Rede`.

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
7. Verificar com `rede`, `hyprctl configerrors` e `systemctl --user --failed`.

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
