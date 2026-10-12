# Ficheiros de sistema

`scripts/system.py` gere `/etc` e `/usr/local` a partir de `system/root/`
segundo `manifests/system.json`. Tudo o que precisa de root corre num único
`sudo` (toque na YubiKey); ficheiros substituídos ficam em
`/var/backups/fedora-hyprland/<data>`. `@USER@` é substituído pelo utilizador.

| Grupo | Conteúdo | Ações |
| --- | --- | --- |
| `session` | greetd + dms-greeter, PAM do greetd, `restore-gdm` | desativa gdm, ativa greetd |
| `power` | `nvidia-s0ix.conf`, módulo SELinux `local-powerprofiles` | desativa tuned (usa power-profiles-daemon) |
| `network` | routing Proton+Tailscale, zonas firewalld (Wi-Fi sem portas abertas: só DHCPv6, mDNS e SSH/Syncthing a partir da LAN), LLMNR off, Cockpit localhost, netmap-dump + polkit, repo Proton | ativa routing e cockpit.socket, reload firewalld |
| `ollama` | Ollama só em `127.0.0.1` | reinicia; ignorado se não existir |
| `yubikey` | perfil authselect `vfoc-yubikey`, `pam.d/sudo-{yubikey,password}`, `sudoers.d/90-yubikey-auth` | **manual** (`--group yubikey`) |

```sh
python3 scripts/system.py plan [--group G]
python3 scripts/system.py apply [--group G] [--dry-run]
python3 scripts/system.py capture [--write]
```

`plan` marca `ROOT?` nos ficheiros que só o root lê; `apply` compara com `cmp`
e só substitui o que difere.

## YubiKey (manual)

- `sudo` → `sudo-yubikey`: só toque na chave (`/etc/u2f_mappings`), sem cache
  (`timestamp_timeout=0`); `sudo -A` usa `sudo-password`.
- Login/greeter/Cockpit → `password-auth`: chave **ou** palavra-passe.
- `system-auth` (perfil `with-pam-u2f-2fa`): palavra-passe **e** chave
  (`~/.config/Yubico/u2f_keys`).

As chaves registadas não estão no Git. Num sistema novo:

```sh
sudo dnf install pam-u2f pamu2fcfg
mkdir -p ~/.config/Yubico && pamu2fcfg > ~/.config/Yubico/u2f_keys   # tocar
sudo cp ~/.config/Yubico/u2f_keys /etc/u2f_mappings && sudo chmod 600 /etc/u2f_mappings
sudo authselect create-profile vfoc-yubikey -b local --symlink-meta --symlink-pam
python3 scripts/system.py apply --group yubikey     # password-auth próprio; visudo valida o sudoers
sudo authselect select custom/vfoc-yubikey with-silent-lastlog with-mdns4 \
     with-fingerprint with-pam-u2f-2fa without-pam-u2f-nouserok
```

Manter um terminal root aberto (`sudo -i`) enquanto se testa `sudo true` noutro.

## Voltar ao GDM

`sudo restore-gdm` desativa greetd e reativa gdm.
