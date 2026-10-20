# Versionar alterações

Para acompanhar alterações em toda a estação, começar por
`python3 scripts/workstation.py status` e criar um `snapshot` antes/depois.
`workstation.py discover` identifica apps e configurações ainda sem declaração.
O fluxo completo está em [WORKSTATION](WORKSTATION.md).

As aplicações escrevem nas localizações normais; o repositório guarda uma cópia
revista (sem symlinks para o Git, sem commits automáticos).

```sh
cd ~/sysworkspace
python3 scripts/manage.py capture --write     # HOME
python3 scripts/system.py capture --write     # /etc, /usr/local (sudo)
git diff                                      # rever sempre
python3 scripts/check.py && python3 -m unittest discover -s tests
gitleaks dir . --redact --no-banner
git add -A && git commit -m "Descrever a alteração" && git push
```

Os commits são assinados com a chave SSH da YubiKey (toque + frase-passe).

## Ficheiros novos

- HOME: criar a fonte em `domains/DOMÍNIO/home/` e acrescentar a
  `manifests/files.json` (`domain`, `target`, `source`, `mode`, `capture`; `json_keys`
  para ficheiros de estado JSON, `ini_keys` para rc do KDE/INI que a app reescreve: o repositório
  guarda só as chaves geridas, o resto do ficheiro fica). Nunca copiar `~/.config` recursivamente.
- Sistema: acrescentar a `manifests/system.json` (`domain`, `source`, `path`, `mode`, `group`),
  criar o ficheiro em `domains/DOMÍNIO/files/` e correr `system.py capture --write`.
  Ficheiros que pertencem a pacotes sem alterações não entram.
- Variantes em `domains/DOMÍNIO/profiles/portable/home/` têm mapeamento explícito
  `profiles` na entrada HOME e não são regeneradas por `capture`: rever à mão.
  `./sysworkspace paths --profile portable` mostra o mapeamento efetivo.

## Pacotes

Depois de um `dnf upgrade`:

```sh
python3 scripts/packages.py compat --guardar   # stack Hyprland/DMS/Quickshell: capturado vs instalado
                                               # + configerrors, versão em execução, doctor, atalhos, Proton
python3 scripts/packages.py capture            # se estiver tudo OK: grava versões e origens
git diff manifests/                            # rever e fazer commit
```

O relatório do `compat` fica em `~/.local/state/hyprland-setup/compat/` (um por
dia), para comparar com o último upgrade que correu bem.

Pacote novo: acrescentá-lo ao grupo certo em `manifests/packages.json` (`grupos`).
Comando novo num atalho, lançador, wrapper ou unidade: acrescentar
`"comando": "pacote"` a `comandos`; `packages.py verificar` (também no CI) falha
se um comando não tiver pacote declarado, e `verificar --sistema` confirma o dono
com `rpm -qf`. Apps Flatpak instaladas ou removidas: `packages.py flatpak capture`.

Plugins: depois de atualizar o Hyprland são recompilados automaticamente no
próximo login (`hypr-plugins-build`, `ExecStartPre`). Forçar à mão com
`~/.local/bin/hypr-plugins-build --force` e `hyprctl plugin list`. O hyprbars só
compila quando o `hyprpm.toml` do upstream já tem pin para o commit novo do
Hyprland; até lá a sessão funciona sem barras (o `.so` antigo é apagado, não há crash).

Proton VPN: depois de atualizar `proton-vpn-gtk-app`/`proton-vpn-api-core`
correr `protonvpn-app-session --check`. Se der 0, acrescentar a versão a
`TESTED` no script; se der 1 ou 2, ver que correção falhou (o upstream pode ter
corrigido o problema: remover a correção) antes de reiniciar a app.

Sistema: `system.py history` mostra as transações; se o `desktop-doctor`
avisar de uma interrompida, `system.py recover`.

Depois de atualizar Hyprland/DMS/Quickshell validar: `desktop-doctor` (indica
se é preciso reiniciar a sessão e se os plugins carregaram),
overview (`Super+Tab`), Alt+Tab, barras de título/minimizar, workspaces dinâmicos, greeter, bloqueio, VPN e `rede`.
Ecrãs: `ecras` (estado), `Super+P`, tampa e `ecras refresh`. Perfis: `perfil`,
`Super+Shift+P` e Centro de Controlo → Perfis. Atalhos: `atalhos --verificar`
depois de mexer em `conf/*.lua` (a cábula é gerada, não versionada).

Monitor novo fixo: acrescentar a `conhecidos` em `conf/ecras.lua` (descrição de
`hyprctl monitors`, modo, posição, escala). A cábula muda sozinha com o
`binds.lua`; um atalho novo precisa de `description` e de ficar sob um
cabeçalho `-- ── Categoria ──`.
Depois de atualizar o Quickshell ou o Hyprland, `scripts/bench-spatial.py --abrir 30`
confirma que a vista não voltou a recriar previews nem a repetir capturas
(ver `docs/VALIDATION.md`).

## Voltar a uma versão anterior

`git log`, `git switch --detach <commit>`, `manage.py plan` / `system.py plan`,
e só depois `apply`. Tags: `v1-ambiente-antigo` (antes da reconstrução),
`v2-reconstrucao` (estado de 11-10-2026).
