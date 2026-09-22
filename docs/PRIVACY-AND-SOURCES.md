# Privacidade e proveniência

O conjunto exportado é uma lista explícita de ficheiros. Não contém `.ssh`,
`.gnupg`, keyrings, tokens GitHub, cookies/perfis de browsers, redes Wi-Fi,
credenciais Proton, dados VS Code, notebooks, clipboard, notas DMS ou logs.
Do estado DMS só se preservam wallpaper, modo visual e perfis de saída.
O instalador conserva os restantes campos de estado já existentes no destino.
O wallpaper é um asset do pacote `gnome-backgrounds`, não uma imagem pessoal.

O perfil original inclui números de série/identificadores dos ecrãs e periféricos,
necessários para restaurar os respetivos bindings. O repositório é privado.
Antes de publicação pública, sanitizar também o histórico Git, não só a árvore.

## Fontes externas preservadas

| Componente | Origem / licença |
| --- | --- |
| [nwg-displays 0.4.4](https://github.com/nwg-piotr/nwg-displays/tree/v0.4.4) | Fonte Python preservada, MIT; LICENSE acompanha o código |
| [wf-recorder 0.6.0](https://github.com/ammen99/wf-recorder) | RPM Fedora 44 preservado, MIT; licença em `vendor/licenses/` |
| [hyprland-guiutils 0.2.2](https://github.com/hyprwm/hyprland-guiutils) | RPM Fedora 44 preservado, BSD-3-Clause; licença acompanha |
| [Aquamarine 0.15.1](https://github.com/hyprwm/aquamarine/tree/v0.15.1) | Tarball original + patch local, BSD-3-Clause |
| [hyprwayland-scanner 0.4.6](https://github.com/hyprwm/hyprwayland-scanner/tree/v0.4.6) | Fonte extraída do SRPM original, BSD-3-Clause |
| [OpenLogi 0.8.3](https://github.com/AprilNEA/OpenLogi/releases/tag/v0.8.3) | Download externo com SHA-256 do release, sem redistribuir o RPM |

As licenças originais dos terceiros mantêm-se. Este snapshot privado não concede
uma nova licença geral sobre esses projetos ou sobre o código pessoal.
Os binários GPU/Hyprland e a cache de bibliotecas compiladas não estão no Git.

Repositórios RPM: Fedora, COPR `lionheartp/Hyprland`, `avengemedia/dms` (inclui
`danklinux`), `wezfurlong/wezterm-nightly`, Terra (Yazi/fontes) e RPM Fusion Free
(codecs de gravação). Opcionais: Brave, Proton e VS Code.
As configurações mantêm `gpgcheck=1`; não se desativa a verificação de assinaturas.

O repositório Tailscale também está incluído como opcional. O inventário em
`system-reference/` contém apenas scripts/unidades de routing e uma referência
de exclusão de pacotes, sem dados de rede privados. O manifesto de aparência
partilhada contém oito valores GSettings, sem copiar a base dconf do utilizador.

Referências de instalação:
[DMS](https://danklinux.com/docs/dankmaterialshell/installation),
[UWSM](https://github.com/Vladimir-csp/uwsm),
[VS Code Fedora](https://code.visualstudio.com/docs/setup/linux#_rhel-fedora-and-centos-based-distributions).
