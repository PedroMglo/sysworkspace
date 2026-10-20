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

Os [ensaios de VM](../../automation/testing/VM.md) comprovam leitura destas fontes
num guest descartável e estabilidade após reboot. Não comprovam reconstrução de
bootloader, recuperação por media, UKIs, Secure Boot ou o hardware da estação.
Essas provas permanecem no [contrato integral](../../docs/DELIVERY.md).
