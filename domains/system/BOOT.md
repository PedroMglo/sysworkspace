# Arranque, fontes e recuperação

O boot pertence às ferramentas do Fedora e ao firmware. O sysworkspace localiza
as fontes e observa metadados selecionados; não declara uma configuração completa
de boot. Os identificadores de volumes, inscrições Secure Boot, chaves e opções
privadas permanecem locais. Não instalar ficheiros de boot copiados de outra máquina.

```sh
sysworkspace inspect boot --json
sysworkspace paths boot --json
sysworkspace boot --json --output local/boot-policy.json
sysworkspace boot --check --json
```

O último comando devolve 2 quando o âmbito suportado não pôde ser lido por completo.
Um resultado 0 significa leitura desse âmbito, sem validar que o computador arrancará.
O relatório é OBSERVED, datado e privado 0600, sem captura automática para manifestos.
`drift --component boot --json` mostra excluded: não existe estado desejado a reconciliar.

## Fontes e consumidores

| Localização | Finalidade / interpretação |
| --- | --- |
| /proc/cmdline | tokens recebidos no arranque atual; não são uma configuração futura |
| /etc/kernel/cmdline | entrada administrativa para consumidores kernel-install |
| /usr/lib/kernel/cmdline | entrada de fornecedor para esses consumidores |
| /etc/default/grub | atribuições literais selecionadas; nunca é sourced pela consulta |
| /boot/loader/entries | metadados BLS Type 1 anonimizados; não identifica a entrada usada |

Estas localizações são contratos das ferramentas, não origens de deployment do
repositório. `paths` separa external_locations de resources geridos, com source=null.
O catálogo mantém o mapeamento; o teste compara-o com as localizações do adaptador.
Firmware, GRUB, shim, kernel-install e grubby têm responsabilidades diferentes;
a existência de um destes ficheiros não confirma qual executou no arranque.

A [documentação kernel-install](https://www.freedesktop.org/software/systemd/man/latest/kernel-install.html)
descreve os inputs de linha de comandos e o fallback. O [guia Fedora GRUB 2](https://fedoraproject.org/wiki/GRUB_2)
explica grubby e mudanças de argumentos; a [decisão BLS do Fedora](https://fedoraproject.org/wiki/Changes/BootLoaderSpecByDefault)
explica porque editar um ficheiro GRUB não demonstra, por si só, atualização das
entradas. A consulta não calcula essa precedência nem resolve GRUBENV/variáveis.

## O que se observa

Só são publicados flags e valores de uma allowlist explícita: políticas de
segurança, opções GPU/IOMMU e suspensão selecionadas. Tokens repetidos conservam
todas as ocorrências; não se escolhe silenciosamente um valor efetivo. Valores
desconhecidos também são omitidos quando o nome da opção é conhecido. Títulos,
nomes BLS, imagens, root/resume, UUIDs, caminhos de volumes e opções privadas não
aparecem. Não se lê GRUBENV, imagens de kernel/initramfs/UKI ou o conteúdo dos volumes.
Para opções conhecidas com valores não suportados, só o nome é assinalado;
não se confunde a omissão do valor com ausência da configuração.

### Política NVIDIA observada nesta estação

Na revisão de 20-10-2026, runtime e /etc/kernel/cmdline continham
rd.driver.blacklist=nouveau,nova_core e modprobe.blacklist=nouveau,nova_core.
Os metadados dos scripts do pacote instalado xorg-x11-drv-nvidia 615.78.08-1.fc44
contêm a mesma política. A [receita oficial RPM Fusion](https://github.com/rpmfusion/xorg-x11-drv-nvidia/blob/master/xorg-x11-drv-nvidia.spec)
declara esses argumentos; nvidia-fallback.service, atribuído ao mesmo RPM pela
base de ficheiros, também referencia a primeira condição. A correspondência é
confirmada; a operação histórica que escreveu cada fonte não foi demonstrada.

O pacote conserva os seus scripts de integração; sysworkspace não passa a escrever
essas opções em concorrência. nova_core entrou apenas na allowlist de observação.
Não se removeu a blacklist, executou qualquer script do pacote, carregou módulos
ou alterou drivers. A presença de nvidia e ausência de nouveau/nova_core em
/sys/module nesta leitura não provam renderização, exclusão futura ou saúde da GPU.
As validações de hardware mantêm-se no [guia de hardware](../../docs/HARDWARE.md).

Ficheiros têm limite de 64 KiB e a listagem BLS de 128 entradas; não há pesquisa
recursiva. Symlinks, FIFO, expressões shell, falta de acesso e sintaxe não suportada
produzem unavailable. A ausência confirmada num caminho não significa ausência
de boot ou de argumentos. BLS pode estar inacessível à conta; não se abre sudo.
EFI presente não prova Secure Boot, ordem de firmware ou bootloader ativo.

## Alterar, validar e recuperar

Antes de uma alteração persistente, identificar os consumidores reais, kernel
pretendido, origem do argumento e dependências de driver/initramfs/volumes. Guardar
privadamente as entradas e fontes exatas que serão alteradas, modos/owners e a
seleção de boot; não versionar identificadores, inscrições ou passwords. Definir
uma mudança única, o plano nativo revisto, validação e procedimento de reposição.
Alterações críticas requerem autorização explícita; a consulta não as executa.

Uma edição temporária no menu de boot, por um administrador presente, permite
ensaiar um argumento só nesse arranque quando o bootloader o suporta. Após arrancar,
comparar os tokens em /proc/cmdline e validar a função concreta: presença do driver,
renderização, suspensão ou política de segurança. Um token presente não prova o efeito.
Um novo kernel exige revisão das entradas que as ferramentas gerarão; não usar
`grub2-mkconfig`, `grubby --update-kernel`, `kernel-install add` ou dracut como diagnóstico.

Se o argumento impedir o arranque, usar a entrada anterior ou remover a mudança
temporariamente no menu, depois repor os inputs/entradas a partir do backup privado
com a ferramenta responsável. Se não houver uma entrada utilizável, preparar media
Fedora de recuperação e o procedimento específico de desbloqueio/montagem da
instalação; não assumir nomes de discos/UUIDs a partir de outra máquina. Reinstalar
firmware/shim/GRUB ou reconstruir initramfs requer um plano separado. O rollback de
system.py não desfaz essas operações de ferramentas externas.

O cenário journald dos [ensaios de VM](../../automation/testing/VM.md) comprova
leitura destas fontes num guest e estabilidade após reboot. Não comprova uma
alteração persistente de boot. O cenário separado abaixo exercita esse percurso.

## Ensaio isolado de argumentos BLS

```sh
sysworkspace test --environment vm --scenario boot-arguments --json
# Só a VM descartável; rever o plano antes de --execute:
sysworkspace test --environment vm --scenario boot-arguments --execute
```

São quatro arranques e três reboots normais. A guarda verifica conta/root, caminho
do guest, SMBIOS, identidade root e Fedora antes de ferramentas ou ficheiros.
O teste requer grubby nativo, uma entrada BLS Type 1 literal e o kernel por omissão
igual ao que já corre no guest. Inputs ambíguos, expansão de variáveis, symlinks,
ficheiros especiais, permissões inseguras ou entradas duplicadas para essa imagem
são recusados. Não instala um bootloader ou escolhe outro kernel.
O caminho apresentado por grubby pode ser relativo ao boot ou conter um prefixo
/boot repetido nesta imagem cloud. A fixture normaliza apenas esses formatos
limitados e exige a imagem regular existente e uma única entrada correspondente;
não muda paths BLS ou segue symlinks para corrigir a instalação.

A ferramenta responsável continua a ser grubby, com --update-kernel dirigido a
um único índice nativo, sem ALL ou mudança de default. ID/índice e imagem atual
são verificados antes/depois; o caminho apresentado não é usado como seletor.
O [contrato grubby](https://github.com/rhboot/grubby/blob/main/grubby.8) admite
índices. A fixture congela o conjunto de entradas; não é um mecanismo de exclusão
mútua com instalações concorrentes de kernels numa máquina em utilização.
O único argumento acrescentado
é um marcador sysworkspace.test com a identidade descartável. --no-etc-grub-update
e verificações dos inputs limitam o âmbito; não se copiam entradas do anfitrião.
Preimages/metadados e checkpoint ficam privados no guest, antes da escrita. O
relatório publica apenas resultados, versão do kernel e tipo de firmware observado.

No primeiro arranque verifica idempotência e a distinção entre persistência e
runtime: escrever o argumento não altera /proc/cmdline. Após reboot confirma o
marcador recebido. Um segundo argumento sintético simula outra alteração; a
remoção nativa do primeiro deve preservá-lo. O segundo é depois limpo pelo seu
nome exato, sem repor um snapshot completo por cima de outras escolhas.

Segue-se uma interrupção de processo depois da escrita nativa, antes do checkpoint
de conclusão. O próximo boot pode consumir esse estado preparado. A recuperação
remove apenas o marcador próprio e é idempotente; o quarto arranque confirma a
sua ausência efetiva. Todas as fases verificam SELinux Enforcing; entradas não
selecionadas, argumentos anteriores, inputs administrativos e default mantêm-se.
O adaptador público boot continua a omitir os marcadores fora da sua allowlist.

O teste distingue o backup privado de configuração de uma reinstalação do sistema.
GRUBENV inclui estado dinâmico e não é restaurado indiscriminadamente. Não prova
arranque UEFI/Secure Boot, UKIs, geração de initramfs, novos kernels, drivers,
falhas que impeçam chegar a SSH, corte de energia ou recuperação por media.
Não prova a reposição de atributos históricos fora dos modos/ownership verificados
ou de todo o estado dinâmico do bootloader. O checkpoint pertence só ao ensaio;
não acrescenta recuperação de boot ao gestor system.py nem muda os seus journals.
A máquina real conserva fontes externas e autorização própria para alterações;
os restantes requisitos continuam no [contrato integral](../../docs/DELIVERY.md).

## Reconstrução de initramfs em isolamento

O cenário initramfs da CLI central testa reconstrução com dracut/lsinitrd no
guest descartável. Não copia imagens para Git: initramfs pode incorporar material
privado da conta/sistema e deve ser reconstruído pelas ferramentas Fedora no
destino. A [documentação dracut](https://dracut-ng.github.io/dracut/man/dracut.8.html)
permite escolher imagem/kernel explícitos; hostonly reflete o hardware do guest,
sem constituir uma receita portátil para a workstation.

O ensaio guarda privadamente o inode original e valida tipo, tamanho, atributos,
hash e BLS antes de gerar um candidato separado. A imagem selecionada é a única
initrd convencional da entrada por omissão para o kernel já em execução.
Não usa force, regeneração de todos os kernels, seleção de outro default ou
ficheiros do anfitrião. [Lsinitrd](https://dracut-ng.github.io/dracut/man/lsinitrd.1.html)
confirma o hook incluído; um hook
[pre-pivot](https://dracut-ng.github.io/dracut/man/dracut.modules.7.html)
sintético deixa um marcador runtime, comprovável apenas no próximo arranque.

O rollback compara identidade, bytes e atributos com a publicação própria,
preserva uma edição posterior e repõe o inode original com os seus atributos.
Reutiliza a identidade filesystem/inode do gestor HOME: números de dispositivo
Btrfs podem mudar entre boots e não são uma identidade persistente. O dev/inode
observado durante cada leitura continua a proteger a abertura contra substituições.
O ensaio interrompe uma segunda publicação antes de concluir o checkpoint;
o boot seguinte consome a imagem preparada e a recuperação volta ao original.
O quarto arranque confirma a reposição, BLS/defaults intactos e SELinux Enforcing.
Isto testa o procedimento delimitado no guest, não cria rollback de initramfs
em system.py ou uma recuperação universal de boot.

Numa instalação real, rever primeiro kernel, BLS, dracut.conf/drop-ins, módulos,
storage/criptografia, espaço livre, permissões/SELinux e imagem alternativa
utilizável. Preparar backup privado e media de recuperação; gerar um candidato
separado com a ferramenta responsável antes de propor substituição. Uma imagem
legível por lsinitrd não garante que arranque. Publicação, reboot ou recuperação
da estação exigem plano/autorização próprios, sem usar os caminhos do fixture.
Não capturar imagens, preimages, logs dracut ou rdsosreport no Git.

O resultado do cenário deve ser consultado no relatório privado: só um passed
com os quatro boots prova esse percurso. Não certifica outros kernels, GPU,
firmware, Secure Boot/UKIs, volumes reais ou recuperação quando SSH/boot falha.

## Ensaio UEFI e indicadores Secure Boot

O cenário [uefi-boot](../../automation/testing/VM.md#cenário-uefi-boot) acrescenta
um firmware OVMF de distribuição ao isolamento existente. Usa hashes de inputs
públicos e cópias privadas, sem ler ou importar NVRAM, certificados ou inscrições
da máquina real. O template vendor não é uma configuração desejada do anfitrião.

O [contrato QEMU de firmware](https://github.com/qemu/qemu/blob/master/docs/interop/firmware.json)
distingue suporte Secure Boot, certificados pré-inscritos e requisito SMM. A
configuração usa os três e protege pflash; declarar apenas secure-boot não seria
prova de modo ativo. O guest verifica SecureBoot=1 e SetupMode=0 e observa
[lockdown do kernel](https://raw.githubusercontent.com/torvalds/linux/master/security/lockdown/lockdown.c),
além de SELinux Enforcing, novamente após reboot.

O ensaio 5579c24d3cbe42478ab338bb07117d6c passou com a árvore preparada
15b4e20c512e638ed42831dd03ef3de240889f4a: dois boots, um reboot, SecureBoot=1,
SetupMode=0, lockdown integrity e SELinux Enforcing nos dois arranques, kernel
6.19.10-300.fc44.x86_64. A imagem base, os três inputs públicos efetivamente
consumidos e a cópia read-only de código ficaram iguais; as credenciais
temporárias foram removidas. O varstore privado fica como evidência local.

Estas são leituras de indicadores públicos selecionados, não exportação de bases
de chaves ou prova de todos os elos de assinatura. Não se inscrevem chaves ou
desliga Secure Boot para fazer o teste passar. A reconstrução de shim/GRUB,
recuperação offline e política de firmware física conservam procedimentos e
autorizações próprios; os inputs privados continuam fora do Git.

## Recuperação UEFI de ficheiros shim/GRUB

O [procedimento Fedora](https://fedoraproject.org/wiki/GRUB_2#Instructions_for_UEFI-based_systems)
usa a reinstalação de RPMs shim/GRUB em UEFI. Não usar grub2-install nesse
percurso. O grub.cfg da partição EFI é um stub; a configuração principal fica
em /boot/grub2/grub.cfg. Uma configuração sintaticamente válida não comprova
que o firmware ou o próximo arranque a vão consumir.

O [cenário bootloader-recovery](../../automation/testing/VM.md#cenário-bootloader-recovery)
ensaia essa recuperação numa imagem convencional Fedora 44, com versões e
artefactos públicos fixados, assinaturas verificadas e repositórios desligados.
Não cria requisitos para a máquina real. O input autoritativo dos binários é o
RPM vendor; os configs são outputs das ferramentas Fedora no destino, contendo
identificadores locais. Não capturar ESP, configs gerados ou preimages para Git.

O primeiro ensaio revelou que a regeneração automática de grub2-common alterava
os argumentos BLS. O procedimento controlado gera primeiro o config principal
com --no-grubenv-update e verifica BLS antes e depois da reinstalação. A verificação
de igualdade mantém-se; não se aceitam alterações de argumentos como efeito implícito
da recuperação. Este comportamento foi observado na versão fixada do guest.

A validação do procedimento exige o relatório passed dos quatro arranques, além
de testes isolados. Inclui ficheiros ausentes, scripts vendor, comparação com
payloads assinados, sintaxe, preservação de BLS/pacotes, rollback e recuperação
de uma operação sem recibo final. Os limites de interrupção/atributos estão no
guia do cenário. Isso não valida instalação de raiz, firmware físico, inscrição
de chaves, UKIs, ESP perdida, discos reais ou recuperação por media sem SSH.

O ensaio c84fc7cb94224c1cb9b1ea57293812e9 passou com a árvore preparada
bb232713caa2fb194b2f3278da607000020a1886: quatro boots/três reboots,
SecureBoot ativo, SetupMode desligado, lockdown integrity e SELinux Enforcing
em todas as fases. Preimages foram recuperadas com bytes/owner/modo/xattrs
coincidentes. Em FAT, o contexto efetivo igual é preservado sem tentar regravar
um xattr não suportado; uma diferença continua a falhar. Firmware/base ficaram
iguais e as credenciais efémeras foram removidas. Não houve mudança no boot real.

Na estação, identificar primeiro firmware, discos/mounts, RPMs, BLS, defaults,
inputs administrativos e particularidades do layout. Rever artefactos/fontes
disponíveis, espaço e backups privados; ter media utilizável e acesso de
recuperação. Uma intervenção exige plano específico e autorização para escrita
e reboot. Não executar o fixture de guest no anfitrião nem restaurar os seus
UUIDs, configs, NVRAM ou preimages na estação.
