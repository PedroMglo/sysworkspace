# Montagens persistentes: alteração e recuperação

/etc/fstab continua MANUAL na estação. O systemd gera unidades a partir dessa
entrada; as unidades e montagens de runtime são DYNAMIC. Nenhuma entrada nativa,
UUID, volume de projeto ou credencial foi adotada nesta implementação. Consultar
`inspect generator-input:/etc/fstab`, `generated --json` e `audit --json`.

Antes de gerir uma montagem concreta, decidir quem escreve a sua entrada e que
gestor conserva o restante ficheiro. Não combinar uma cópia integral do gestor
system com outra ferramenta que edite linhas do mesmo fstab. Rever consumidores,
mountpoint, identificadores privados, disponibilidade no arranque, permissões,
SELinux, dependências e uma via de recuperação fora da montagem em causa.

O gestor system suporta ficheiros explícitos e backups privados. Se um manifesto
revisto vier a declarar /etc/fstab, plan e o preflight privilegiado verificam os
bytes candidatos com [findmnt --verify --tab-file](https://github.com/util-linux/util-linux/blob/master/misc-utils/findmnt.8.adoc).
Não foi acrescentada essa declaração à máquina. O candidato temporário fica em
diretório 0700, ficheiro 0600, limitado a 1 MiB e 20 segundos; é removido mesmo
quando o verificador falha. Ausência, rejeição ou timeout bloqueiam todos os alvos
antes de criar backups ou alterar alvos. Os diagnósticos brutos não são publicados, pois podem
conter identificadores ou opções privadas.

Esta verificação consulta sintaxe e usabilidade atualmente visíveis; não monta,
desmonta ou recarrega o systemd. Pode falhar sem acesso ao dispositivo. Não prova
disponibilidade futura, efeitos de opções, arranque, dados, conectividade ou a
correção de todos os consumidores. O dry-run de payload continua sem preflight.
Um daemon-reload explícito atualiza as unidades geradas, mas não reconcilia por
si montagens ativas. [Contrato systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.mount.html).

## Ensaio descartável

```sh
sysworkspace test --environment vm --scenario storage-mounts --json
# Depois de rever o plano, executar apenas a VM:
sysworkspace test --environment vm --scenario storage-mounts --execute
```

Usa a imagem Fedora verificada, overlay novo, guarda de identidade no guest e
três arranques. Não exporta fstab ou discos do anfitrião, nem usa partilhas, libvirt,
Compose ou dados de projetos. O único filesystem criado é um ficheiro Btrfs de
256 MiB dentro do disco virtual do guest; mkfs recebe esse ficheiro novo.

O ensaio preserva o fstab original do guest e acrescenta uma entrada loop com
nofail/nodev/nosuid/noexec. O gestor real valida/aplica o candidato, guarda o
preimage e confirma idempotência. O systemd monta apenas o fixture, que recebe
um ficheiro literal. Após reboot verifica montagem e dados, faz rollback e
confirma que a reversão da configuração não destruiu o filesystem.

Uma segunda transação demonstra a proteção de uma edição posterior. O gestor
conserva o ficheiro como kept: **exit 0 não garante que todos os alvos tenham sido
repostos**; rever o journal e os avisos. A limpeza manual desse conflito ocorre
apenas após comparação exata dos bytes sintéticos, a partir do backup revisto,
sem force. Não é um procedimento para substituir edições desconhecidas.

O processo é depois interrompido após escrever o fstab, antes do reload. O reboot
pode consumir esse ficheiro mesmo sem a ação registada. O terceiro arranque
confirma esse efeito, bloqueio de novas transações, recover, restauração do fstab,
reaplicação do reload pendente e retenção dos dados. A montagem e a imagem próprias
são removidas no fim. A simulação usa reboots normais; não é um corte de energia.

## Recuperação da configuração e dos dados

O backup de fstab recupera a configuração, não os dados dos volumes. Perante uma
transação interrompida, rever o journal e os consumidores antes de recover:
um novo arranque pode já ter montado os recursos. Parar/desmontar exige autorização
e confirmação do alvo, nunca um mount/umount global. Edições posteriores são
preservadas; um alvo kept requer decisão própria. [Journals e comandos](../../docs/RECOVERY.md).

Para a máquina real continuam por definir/provar as entradas suportadas, discos
indisponíveis, UID/ACL, volumes cifrados, volumes de rede, topologia, dados e
recuperação com media. O ensaio Btrfs loop não cobre esses casos, root/boot,
dispositivos físicos, corrupção ou todos os filesystems/atributos históricos.
Não se deve formatar, desmontar ou alterar storage nativo para reproduzir a prova.
