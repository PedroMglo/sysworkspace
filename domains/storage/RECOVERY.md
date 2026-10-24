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

## Preservação administrativa do input — 24-10-2026

A decisão generated_inputs/fstab em manifests/capture-policy.json mantém o input
sob administração local. manual-native identifica essa responsabilidade através
das ferramentas nativas; o RPM associado ao generator não ganha a propriedade de
fstab. Valores de dispositivos, volumes, credenciais e binds permanecem locais,
sem source Git do ficheiro ou novas montagens desejadas.

```sh
sysworkspace inspect generator-input:/etc/fstab --json
sysworkspace dependencies generator-input:/etc/fstab --reverse --json
sysworkspace inspect optional-ssd --json
sysworkspace paths optional-ssd --json
```

O input expõe input_preservation_policy; as sete saídas observadas têm a mesma
decisão por generated_input_preservation_review. Isso exige SourcePath exato,
metadados system completos e um único systemd-fstab-generator documentado com
associação RPM. Um target declarativo /etc/fstab impede delegação manual nessa
projeção. Conteúdo/presença atuais, aliases físicos, execução do generator,
montagens, disponibilidade e permissões/dados continuam não verificados.
Não se lê o ficheiro para fechar esta triagem administrativa.

Numa instalação nova, conservar o layout adequado criado pelas ferramentas de
instalação e rever explicitamente os requisitos adicionais. A reprodução de uma
integração específica usa parâmetros privados e as receitas correspondentes,
como [optional-ssd](OPTIONAL-SSD.md). Os nomes/UUIDs/mounts da observação não são
requisitos para outra máquina. Projetos conservam os seus dados e ambientes.

Para alterar o input real, preparar backup privado com atributos, candidato e
validação descritos acima, consumidores e recuperação fora da montagem afetada.
A sintaxe/ensaio sintético não provam o boot ou os discos reais. Recuperar a
configuração e reconciliar montagens são operações separadas; não há apply,
reload, mount, umount ou fsck nesta revisão. Reverter a decisão Git reabre a fila,
sem alterar o storage. O kernel/zram e o socket SSH sem SourcePath reportado não
são classificados como fstab por terem saídas de mount/swap/socket.

Fontes: [systemd-fstab-generator](https://www.freedesktop.org/software/systemd/man/latest/systemd-fstab-generator.html)
e [fstab(5)](https://man7.org/linux/man-pages/man5/fstab.5.html).
