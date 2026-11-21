# Privacidade e proveniência

O [Security Center](../domains/security/CENTER.md) distingue consultas locais de
publicação: metadados de identidades, relações/destinos e fingerprints observados
permanecem privados: observações em local/security e registo revisto em
local/security-center do checkout principal, partilhado pelas worktrees.
Não lê material privado de chaves ou cofres.
Os helpers selecionados são dados para análise estática, sem import/execução ou
exportação do source/literais. Publicar metadados exige aprovação do valor exato
e scanner; não há publicação automática de inventários, mesmo num Git privado.

O conjunto exportado é uma lista explícita de ficheiros. Não contém `.ssh`,
`.gnupg`, keyrings, tokens GitHub, cookies/perfis de browsers, redes Wi-Fi,
credenciais Proton, dados VS Code, notebooks, clipboard, notas DMS ou logs.
Do estado DMS só se preservam wallpaper, modo visual e perfis de saída.
O instalador conserva os restantes campos de estado já existentes no destino.
KeePassXC usa um fragmento INI de preferências: não exporta identidades privadas
KeeShare, cofres, backups dos cofres, ficheiros de chave ou cache da YubiKey.
Os inventários da estação guardam apenas metadados e hashes dos ficheiros já
geridos, em `local/snapshots/` (ignorados pelo Git, permissões `0600`). A descoberta
de configurações regista nomes, nunca copia o seu conteúdo automaticamente.
Os wallpapers em `assets/` são versões convertidas dos fundos GNOME/Fedora.
`system/` não contém `/etc/u2f_mappings`, chaves WireGuard, estado Tailscale
nem perfis NetworkManager; as zonas firewalld e regras de routing não têm segredos.

O perfil original inclui números de série/identificadores dos ecrãs e periféricos,
necessários para restaurar os respetivos bindings. O repositório é privado.
Antes de publicação pública, sanitizar também o histórico Git, não só a árvore.

## Fontes externas preservadas

| Componente | Origem / licença |
| --- | --- |
| [wf-recorder 0.6.0](https://github.com/ammen99/wf-recorder) | RPM Fedora 44 preservado, MIT; licença em `vendor/licenses/` |
| [hyprland-guiutils 0.2.2](https://github.com/hyprwm/hyprland-guiutils) | RPM Fedora 44 preservado, BSD-3-Clause; licença acompanha |
| [OpenLogi 0.8.3](https://github.com/AprilNEA/OpenLogi/releases/tag/v0.8.3) | Download externo com SHA-256 do release, sem redistribuir o RPM |

As licenças originais dos terceiros mantêm-se. Este snapshot privado não concede
uma nova licença geral sobre esses projetos ou sobre o código pessoal.
Os binários GPU/Hyprland não estão no Git; os plugins `hypr-desktop` (código próprio) e
`hyprbars` ([hyprwm/hyprland-plugins](https://github.com/hyprwm/hyprland-plugins), BSD-3-Clause,
obtido no commit fixado pelo upstream) são compilados localmente.

Repositórios RPM: Fedora, COPR `lionheartp/Hyprland`, `avengemedia/dms`,
`avengemedia/danklinux` (greeter), `wezfurlong/wezterm-nightly`, Terra (Yazi/fontes) e RPM Fusion Free
(codecs de gravação). Opcionais: Brave, Proton e VS Code.
As configurações mantêm `gpgcheck=1`; não se desativa a verificação de assinaturas.

O repositório Tailscale também está incluído como opcional. O manifesto de
aparência partilhada contém oito valores GSettings, sem copiar a base dconf.

Referências de instalação:
[DMS](https://danklinux.com/docs/dankmaterialshell/installation),
[UWSM](https://github.com/Vladimir-csp/uwsm),
[VS Code Fedora](https://code.visualstudio.com/docs/setup/linux#_rhel-fedora-and-centos-based-distributions).
