# Fedora Hyprland

Ambiente pessoal Hyprland + Dank Material Shell, construído a partir de uma
instalação Fedora e versionado em **23-09-2026**. Inclui configuração, scripts,
overview, serviços, dependências e procedimentos de recuperação.

Base registada: **Fedora 44 x86_64 · Hyprland 0.56.2 · DMS 1.6.2 · Quickshell
0.3.1 (c6a5160)**. Sintaxe Lua nativa; teclado PT/US. GNOME continua a ser uma
sessão separada; não se substitui o GDM nem se removem os seus pacotes.

## O que está incluído

| Componente | Local |
| --- | --- |
| Layouts, atalhos, grupos, regras, tema, monitores | `home/.config/hypr/` |
| Painel, launcher, notificações, dock, bloqueio, clipboard | `home/.config/DankMaterialShell/` |
| Overview com previews, pesquisa, arrasto e minimização | `home/.config/quickshell/spatial/` |
| Menus GTK, capturas, gravação, ecrãs e utilitários | `home/bin/` |
| Ciclo da sessão UWSM, portals e serviços | `home/.config/{systemd,uwsm,xdg-desktop-portal}/` |
| WezTerm, Kitty e periféricos OpenLogi | `home/.config/{wezterm,kitty,openlogi}/` |
| Pacotes, versões, origens e assets com SHA-256 | `manifests/`, `packages/`, `vendor/` |
| Correção Aquamarine e receita de compilação | `patches/`, `scripts/build-aquamarine.py` |
| Aparência GTK partilhada e integração Proton/Tailscale | [`system-reference/`](system-reference/README.md), apenas referência |

O perfil `original` reproduz o portátil e o AOC ultrawide, incluindo os
periféricos existentes. `portable` mantém a experiência, mas usa deteção
genérica de monitores e não aplica identificadores dos periféricos originais.

## Restaurar num Fedora 44

Executar como utilizador normal, numa sessão GNOME/TTY, **antes de entrar no
Hyprland**. O Python já faz parte do Fedora; instalar Git e GitHub CLI (`gh`)
se necessário e autenticar o acesso ao repositório privado.

```sh
gh repo clone PedroMglo/fedora-hyprland
cd fedora-hyprland
python3 scripts/check.py
python3 scripts/packages.py --locked --optional
python3 scripts/manage.py plan --profile original
```

Depois de rever os planos:

```sh
python3 scripts/packages.py --locked --optional --apply
python3 scripts/manage.py apply --profile original
systemctl --user daemon-reload
Hyprland --verify-config -c "$HOME/.config/hypr/hyprland.lua"
```

Para outro computador, usar `--profile portable` nos dois comandos `manage.py`.
No ecrã de login existente selecionar **Hyprland (uwsm-managed)**. Não é preciso
ativar um novo display manager. O instalador não faz logout nem inicia serviços.

A correção local Aquamarine tem uma etapa própria e exige correspondência exata
de versões/hashes: [restauração completa](docs/RESTORE.md). Sem essa etapa, o
launcher usa o Hyprland do sistema. Os passos acima não fazem downgrade
automático quando os repositórios deixam de disponibilizar uma versão.

## Utilização diária

- `Super` é a tecla Windows; tocar abre o overview.
- `Super` + arrastar esquerdo reorganiza; `Super` + direito redimensiona.
- As bordas redimensionam sem Super; `Super+M` escolhe o layout atual.
- Código/Dados: Master Center; Infra: Dwindle; Documentação/AI: Scrolling;
  Multimédia: Monocle. `Super+J` encaixa todas as colunas em Scrolling.
- `Super+F1` mostra a ajuda; o menu radial OpenLogi abre junto ao ponteiro.

[Guia de janelas e atalhos](home/.config/hypr/TILING.md) ·
[Arquitetura](docs/ARCHITECTURE.md) · [Hardware](docs/HARDWARE.md) ·
[Manutenção e atualização do Git](docs/MAINTENANCE.md) ·
[Validação e limites](docs/VALIDATION.md)

## Alcance da reprodução

Este repositório restaura o **ambiente gráfico**, sobre Fedora instalado. Não é
uma imagem do disco: não inclui projetos, documentos, sessões de browser,
credenciais, contas VPN, chaves, emparelhamentos Bluetooth, containers, drivers
GPU ou definições GNOME globais. A shell pessoal existente também é independente;
WezTerm inicia Zsh, que funciona com os seus defaults se não houver dotfiles.

O snapshot de versões regista a base conhecida; não é um espelho offline de todos
os RPMs/dependências do Fedora. Instalação limpa e login em hardware físico ainda
precisam de validação. Os testes do instalador são isolados e estão no CI.

Repositório privado. O perfil original contém identificadores de hardware;
rever antes de o tornar público. [Privacidade e terceiros](docs/PRIVACY-AND-SOURCES.md).
