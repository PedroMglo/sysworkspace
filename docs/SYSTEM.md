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
| `ollama` | afinação global de retenção, atenção/cache e paralelismo; OLLAMA_HOST pertence à integração externa AI Local | reinicia se o override mudar; ignorado se não existir |
| `ollama-service` | fragmento base revisto, PATH público fixo; capture=false | **opcional**; validação systemd em sandbox, daemon-reload se mudar; sem enable/start/restart, conta ou instalação do runtime; [contrato](adr/0020-ollama-base-service.md) |
| `yubikey` | perfil authselect `vfoc-yubikey`, `pam.d/sudo-{yubikey,password}`, `sudoers.d/90-yubikey-auth` | **manual** (`--group yubikey`) |
| `nvidia-cdi` | condição de presença de GPU antes da sondagem CDI | **opcional** (`--group nvidia-cdi`); recarrega unidades e reinicia apenas o refresh CDI e o seu observador |
| `peripheral-rules` | OpenLogi/uinput, leitura powercap e porta USB4 da máquina original | **opcional**; valida regras e instala ficheiros, sem udev control/trigger |
| `docker-daemon` | fonte completa Docker/NVIDIA em domains/containers/files/etc/docker/daemon.json | **opcional**, capture=false; parser em sandbox antes da transação; sem enable/reload/restart; [contrato](../domains/containers/DOCKER-CONFIG.md) |

O grupo [zram](../domains/hardware/ZRAM.md) é opcional e tem activation=deferred:
seleção isolada, input público root:root 0644 e nenhuma ação de ativação.
O preflight repete o contrato e a validação estática fechada. Não executar o
generator no anfitrião para validar o input. [ADR e migração](adr/0027-deferred-zram-input.md).

O grupo ollama não configura nem verifica o endereço de escuta. A
[fronteira AI Local](../domains/containers/AI-LOCAL.md) distingue o override global,
90-ai-local.conf e os outros drop-ins por rever; um listener observado em loopback
não prova que a afinação deste grupo imponha essa exposição.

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
root; o `apply` compara-o), ou `SYMLINK` (tipo diferente, sem ler o destino).
Cada ação: `RUN`, `ok` (já está: unidade já
ativada/desativada, módulo SELinux com o mesmo sha256) ou `MAYBE` (depende de
ficheiros `ROOT?`). Reloads e restarts só correm se mudar um ficheiro que
vigiam (`watch` no manifesto). Se nada mudar, o `apply` nem pede o sudo.

Para os destinos diretos /etc/udev/rules.d/*.rules, o plano verifica cada fonte
desejada com o parser nativo udevadm verify, incluindo nomes e estilo. Usa a mesma
função do preflight privilegiado, com timeout de 20 s por ficheiro, e devolve código
1 se alguma verificação falhar/estiver indisponível. Os inputs são cópias temporárias
privadas, com o basename original. Não faz reload nem trigger; a resolução de nomes
pode consultar NSS. Esta validação não prova matches, ACLs ou efeitos no hardware.

Para /etc/docker/daemon.json, plan e preflight partilham dockerd --validate em
Bubblewrap, com cópia privada read-only, limite de 128 KiB e timeout de 30 s.
Ferramenta/namespace ausente ou rejeição bloqueiam o plano e a transação, sem
fallback para execução no anfitrião. Não verificam flags reais, ativação, GPU ou
workloads. [Decisão e limites](adr/0018-docker-daemon-source.md).

Zonas XML diretas em /etc/firewalld/zones usam firewall-offline-cmd --check-config
em Bubblewrap, no plano e no preflight, em lote com os mesmos candidatos.
Valida contra definições vendor, sem configuração privada ou daemon da estação.
Rejeição/indisponibilidade bloqueia antes dos destinos/backups; não existe fallback.
Requer firewalld e bubblewrap, declarados em desktop-base e gestao. Não prova
ruleset carregado, conectividade ou kill switch; não bloqueia rollback/recover
de journals antigos. [Contrato, isolamento e limites](../domains/networking/FIREWALL.md).

### apply: transação

Ficheiros com validation=systemd-unit usam systemd-analyze verify em Bubblewrap,
no plan e no preflight, antes da escrita. Só unidades service completas diretamente
em /etc/systemd/system são suportadas neste contrato opt-in. Input limitado a
128 KiB, timeout 30 s, sem man; /usr read-only e candidato privado, sem /etc,
HOME, rede ou sockets da estação. /run e /tmp são privados e /usr/share fica oculto.
Rejeição/indisponibilidade bloqueia; não há fallback. A prova é da unidade candidata,
sem drop-ins/contas/GPU/runtime. Payloads antigos sem o campo continuam compatíveis;
aplicar os manifestos novos exige o gestor atualizado. [ADR e limites](adr/0020-ollama-base-service.md).

1. **Preflight** (nada é alterado se falhar): caminhos só em `/etc` e
   `/usr/local`, sha256 do conteúdo, donos, `visudo -c` nos sudoers, comandos
   (`systemctl`, `restorecon`, `semodule`), unidades a ativar existentes, `.te`
   compilado do lado do utilizador (`checkmodule`).
   Regras udev são verificadas novamente pelo parser nativo antes de qualquer
   destino ou backup ser alterado; comando ausente, rejeição ou timeout bloqueiam
   a transação inteira. Requer udevadm verify, disponível desde systemd 254.
   Pais symlink são recusados antes de ler/copiar destinos, com a resolução
   restrita do [alias local Fedora](adr/0012-fedora-local-sbin-alias.md).
   O plano mostra o alvo físico e o journal novo fixa resolved_path. Links no próprio
   destino conservam snapshot/rollback como links; os seus conteúdos não são lidos.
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
   Para uma unidade enabled-runtime, disable e restauro usam --runtime, preservando
   a ativação temporária. Se o disable deixar outra ativação enabled ou enabled-runtime,
   a transação recusa a conclusão e desfaz o que alterou; rever os dois âmbitos
   antes de repetir. Os campos before existentes e os caminhos de journals/locks
   mantêm-se; não é necessária migração de históricos.
   Para systemd-sysctl, os escalares próprios dos inputs anteriores e novos são guardados antes dos ficheiros;
   valores efetivos após o restart têm de coincidir com os inputs suportados.
5. Se algo falha (ou Ctrl+C/SIGTERM/SIGHUP), a transação é **desfeita**: ações
   com estado em ordem inversa (unidades voltam a enabled/disabled/masked e a
   correr, módulo SELinux reposto ou removido), ficheiros repostos com modo e
   dono, pastas criadas removidas, reloads repetidos com os ficheiros antigos.
   Durante o rollback os sinais são ignorados.
   Os escalares sysctl guardados são recuperados diretamente, sem o reload global,
   com proteção contra alterações posteriores; journals antigos sem esse histórico
   pedem revisão manual.
   [Decisão, compatibilidade e limites](adr/0005-sysctl-runtime-recovery.md).

`/var/lib/fedora-hyprland/last.json` resume a última transação; o
`desktop-doctor` avisa se ficou a meio. Um lock impede duas instalações em
simultâneo.

apply --dry-run apenas materializa metadados do payload, sem conteúdos nem
preflight; preflight_performed=false torna esse limite explícito. Não garante
ausência de efeitos futuros da aplicação. O [contrato udev](../domains/hardware/README.md#regras-udev)
separa verificação estática, efeitos de eventos e recuperação de ficheiros.

O capture não segue links no próprio alvo; apresenta SYMLINK/PRESERVADO.
Entradas com capture=false são excluídas antes de qualquer leitura do alvo,
incluindo o lote privilegiado; a política aceita apenas booleanos. Omissão mantém
a captura legada dos restantes alvos. Docker usa esta exclusão porque o ficheiro
pode conter credenciais futuras; alterações exigem revisão da fonte, sem captura.
Também recusa ancestrais simbólicos e tipos especiais, incluindo FIFO, antes de
abrir o alvo. A leitura privilegiada aceita só os caminhos
declarados, usa Python isolado e verifica por si mesma ancestrais/tipo antes de
abrir ficheiros regulares com O_NOFOLLOW. Uma falha no lote não publica conteúdos
parciais nem começa a escrever fontes Git.

Estas guardas mantêm os destinos declarados, a versão dos journals e todos os
caminhos de locks/backups. Um destino com ancestral simbólico passa a exigir
revisão da topologia; --force não permite atravessá-lo. Os links no próprio alvo
continuam recuperáveis pelos snapshots legados, sem ler os seus conteúdos.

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
- `system-auth` e `password-auth` com `with-pam-u2f`: chave **ou** palavra-passe.
  `with-pam-u2f-2fa` é proibido nesta política (P0 #29).
- `/etc/security/pam_u2f.conf` fixa origin/appid da inscrição desta estação; não
  depende de hostname transitório no arranque.

As inscrições ficam privadas. O [procedimento de autenticação](../domains/security/AUTHENTICATION.md)
separa criação do perfil, seis inputs, outputs gerados, backup authselect e
recuperação do gestor. Inclui preview nativo, criação sem symlink-pam, acesso root
de recuperação e limites do ensaio isolado. Não reexecutar criação num perfil
existente nem sobrescrever inscrições. Instalar sudoers pode mudar sudo antes
da seleção authselect; qualquer aplicação na estação exige autorização explícita.

## Voltar ao GDM

`sudo restore-gdm` desativa greetd e reativa gdm.
