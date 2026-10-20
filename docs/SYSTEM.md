# Ficheiros de sistema

`scripts/system.py` gere `/etc` e `/usr/local` a partir das origens `source` em `domains/*/files/` (fallback legado só para manifestos antigos)
segundo `manifests/system.json`. Tudo o que precisa de root corre num único
`sudo` (toque na YubiKey) através de `scripts/system_root.py` (só stdlib), numa
transação com journal. `@USER@` é substituído pelo utilizador.

| Grupo | Conteúdo | Ações |
| --- | --- | --- |
| `session` | greetd + dms-greeter, PAM do greetd, `restore-gdm` | desativa gdm, ativa greetd |
| `power` | `nvidia-s0ix.conf`, módulo SELinux `local-powerprofiles` | desativa tuned (usa power-profiles-daemon) |
| `network` | routing Proton+Tailscale, zonas firewalld (Wi-Fi sem portas abertas: só DHCPv6, mDNS e SSH/Syncthing a partir da LAN), LLMNR off, Cockpit localhost, netmap-dump + polkit, exclusões dnf (Proton fora do Terra, driver NVIDIA fora do repo CUDA) | ativa routing e cockpit.socket; reload firewalld se `/etc/firewalld/` mudar; reinicia resolved se `resolved.conf.d` mudar |
| `ollama` | Ollama só em `127.0.0.1` | reinicia se o override mudar; ignorado se não existir |
| `yubikey` | perfil authselect `vfoc-yubikey`, `pam.d/sudo-{yubikey,password}`, `sudoers.d/90-yubikey-auth` | **manual** (`--group yubikey`) |
| `nvidia-cdi` | condição de presença de GPU antes da sondagem CDI | **opcional** (`--group nvidia-cdi`); recarrega unidades e reinicia apenas o refresh CDI e o seu observador |

```sh
python3 scripts/system.py plan [--group G]          # sem sudo
python3 scripts/system.py apply [--group G] [--dry-run]
python3 scripts/system.py history                   # sem sudo
python3 scripts/system.py recover                   # transação interrompida
python3 scripts/system.py rollback [DIR] [--force]  # desfaz a última (ou DIR)
python3 scripts/system.py capture [--write]
```

### plan

Cada ficheiro: `CREATE`, `UPDATE`, `MODE` (modo ou dono diferente; `stat`
funciona mesmo sem ler o conteúdo), `OK` ou `ROOT?` (conteúdo só legível pelo
root; o `apply` compara-o). Cada ação: `RUN`, `ok` (já está: unidade já
ativada/desativada, módulo SELinux com o mesmo sha256) ou `MAYBE` (depende de
ficheiros `ROOT?`). Reloads e restarts só correm se mudar um ficheiro que
vigiam (`watch` no manifesto). Se nada mudar, o `apply` nem pede o sudo.

### apply: transação

1. **Preflight** (nada é alterado se falhar): caminhos só em `/etc` e
   `/usr/local`, sha256 do conteúdo, donos, `visudo -c` nos sudoers, comandos
   (`systemctl`, `restorecon`, `semodule`), unidades a ativar existentes, `.te`
   compilado do lado do utilizador (`checkmodule`).
2. **Journal** em `/var/backups/fedora-hyprland/<data>-<id>/journal.json`
   (0644, sem conteúdos): estado anterior de cada ficheiro (tipo, modo, dono,
   symlink, sha256) e de cada ação; cópias dos substituídos em `files/` (0600).
   É gravado de forma atómica antes de cada passo.
3. **Ficheiros**: temporário na mesma pasta, dono e modo, `fsync`, `rename`
   atómico, `restorecon`.
4. **Ações**: `daemon-reload`, SELinux (o módulo anterior é extraído com
   `semodule -E` antes de instalar o novo; registo em
   `/var/lib/fedora-hyprland/selinux/`), disable, enable, firewall, restarts.
   O estado anterior de cada ação é gravado antes do comando.
5. Se algo falha (ou Ctrl+C/SIGTERM/SIGHUP), a transação é **desfeita**: ações
   com estado em ordem inversa (unidades voltam a enabled/disabled/masked e a
   correr, módulo SELinux reposto ou removido), ficheiros repostos com modo e
   dono, pastas criadas removidas, reloads repetidos com os ficheiros antigos.
   Durante o rollback os sinais são ignorados.

`/var/lib/fedora-hyprland/last.json` resume a última transação; o
`desktop-doctor` avisa se ficou a meio. Um lock impede duas instalações em
simultâneo.

### recover e rollback

- `recover`: depois de um corte de energia ou `kill -9` o journal fica num
  estado intermédio e o `apply` recusa-se a continuar; `recover` desfaz o que
  essa transação chegou a fazer.
- `rollback`: desfaz uma transação concluída. Ficheiros alterados **depois**
  dela (sha256/modo diferentes do que escreveu) ficam como estão e aparecem
  como `mantido`; `--force` repõe-nos também (pode correr-se sobre uma
  transação já desfeita para repor só esses).
- Cópias antigas sem `journal.json` (antes de 10-2026) aparecem como `legado`
  no `history` e restauram-se à mão a partir de `files/`.

## NVIDIA CDI e GPU ausente

Em máquinas onde a NVIDIA pode desaparecer do PCI (por exemplo modo Eco),
o toolkit instalado pode tentar repetidamente `nvidia-smi` no arranque e deixar
`nvidia-cdi-refresh.service` e `.path` falhados. O grupo `nvidia-cdi` acrescenta
uma `ExecCondition` que lê apenas vendor/classe em `/sys/bus/pci/devices`.
Sem GPU NVIDIA de classe gráfica, a unidade é saltada sem falha; em WSL aceita
`/dev/dxg`. Erros de leitura são falhas explícitas, não ausência de hardware.

```sh
python3 scripts/system.py plan --group nvidia-cdi
python3 scripts/system.py apply --group nvidia-cdi
systemctl status nvidia-cdi-refresh.service nvidia-cdi-refresh.path
```

O gestor usa `try-restart` para preservar unidades paradas. Para recuperar
unidades que já estavam falhadas, depois de aplicar a condição executar
`sudo systemctl restart nvidia-cdi-refresh.service nvidia-cdi-refresh.path`.
Sem GPU, o resultado esperado é serviço `inactive` com `Result=exec-condition`
e observador `.path` em `active/waiting`, sem unidades falhadas.

O grupo exige que o serviço do toolkit exista e não instala drivers, não muda
o modo de GPU nem interfere com containers em execução. Preserva as condições
e comandos do pacote. Com GPU presente mas driver avariado, a falha continua
visível. Depois de reativar a GPU, os eventos de módulos/toolkit continuam a
pedir atualização; quando necessário, executar `sudo systemctl restart
nvidia-cdi-refresh.service`. O rollback usa a transação normal de sistema.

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
