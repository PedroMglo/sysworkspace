# Ensaio de recuperação em Fedora Live

Este ensaio prova que consegues arrancar pela pen e, a partir de um Fedora
limpo, recuperar ficheiros verificados do SSD. A pen contém a ISO Fedora Live.
O SSD contém o bundle assinado do SysWorkspace, o Restic e a cópia cifrada de
boot/EFI. O resultado é evidência para [#99](https://github.com/PedroMglo/sysworkspace/issues/99).
A aplicação de ficheiros ao Fedora instalado, a qualificação da geração e a
medição do retorno integral são operações separadas.

## Preparar enquanto o Fedora instalado está em uso

1. Identifica a pen e a ISO Fedora **Workstation Live** existente nela.
   Verifica a versão, arquitetura e SHA-256 contra o checksum assinado do
   Fedora. O percurso foi testado com Fedora 44 x86_64. Se a ISO da pen for
   outra versão, verifica a compatibilidade das ferramentas e do RPM do
   kit primeiro. Numa pen Ventoy já preparada, acrescentar uma ISO é uma
   cópia de ficheiro. Conserva as restantes imagens. Uma pen dedicada
   criada com o Fedora Media Writer também serve e exige autorizar a
   sobrescrita dessa pen específica.
2. Confirma que consegues abrir a entrada KeePass do Restic sem depender
   apenas do disco interno. Deixa o guia acessível no SSD ou num segundo
   dispositivo. O Fedora Live usa as ferramentas do kit, pelo que o Codex
   e o chat não são pré-requisitos.
3. Guarda o trabalho. Imediatamente antes do reboot, confirma que existe
   uma janela aprovada e verifica os marcadores de arranque offline:

   ```sh
   ls -ld -- /system-update /etc/system-update
   ```

   Se surgir um marcador, se a leitura falhar por permissões ou se o estado
   DNF tiver mudado desde a observação anterior, interrompe para rever a
   sequência de arranque. A ausência dos dois caminhos é reportada pelo
   `ls` e deve ser distinguida de um erro de acesso.
4. Com a autorização explícita do operador, usa o menu de arranque
   temporário do equipamento. Na ASUS, o procedimento para o portátil
   começa pela tecla Esc a partir de desligado. Escolhe a pen e a opção
   Live. Mantém Secure Boot e as opções UEFI existentes. Se for pedida
   inscrição de uma chave ou estiver selecionado o instalador, pára e
   revê o meio.

[Fedora Workstation](https://www.fedoraproject.org/workstation/download/) ·
[Ventoy](https://www.ventoy.net/en/doc_start.html) ·
[Menu de arranque ASUS](https://www.asus.com/support/faq/1013017/)

## Abrir e verificar o kit no Live

1. Abre o terminal da sessão Live. No Fedora 44 Live ensaiado, a alternativa
   de texto foi `Ctrl+Alt+F3` com a conta efémera `liveuser`. Confirma a
   sessão Live antes de executar qualquer comando com `sudo`:

   ```sh
   cat /etc/os-release
   grep -Fw rd.live.image /proc/cmdline
   findmnt -no SOURCE,FSTYPE /
   ```

2. Liga o SSD e identifica a partição dos backups pelo dispositivo, rótulo,
   capacidade e ponto de montagem. Se o ambiente gráfico já a montou,
   confirma o caminho. A inspeção do SSD pelo terminal também é suficiente.
   Nesta parte do ensaio, deixa o disco interno por montar.

   ```sh
   lsblk -o NAME,TRAN,SIZE,FSTYPE,LABEL,MOUNTPOINTS
   findmnt -rn -o TARGET,SOURCE,FSTYPE,OPTIONS
   ```

   Se for preciso montar o SSD a partir da TTY, identifica a partição dos
   backups na listagem e usa `udisksctl mount -b` só para essa partição.
   O comando devolve o ponto de montagem. Se não houver certeza sobre o
   dispositivo ou a montagem pedir uma autorização inesperada, pára e
   confirma a identificação com o operador.

3. Em `SysWorkspace-Recovery`, abre o `START-HERE.md` do kit de fontes.
   No diretório indicado, verifica `SHA256SUMS`, clona o bundle para um
   diretório temporário e confirma o commit assinado tal como no guia.
   Confere a referência do assinante com uma referência que já tinhas
   aceite antes do ensaio. Se a assinatura ou a soma falhar, pára.
   Com os valores retirados desse guia, o percurso no terminal é:

   ```sh
   read -r -p 'Pasta do kit de fontes: ' source_kit
   read -r -p 'Branch indicada no guia do kit: ' source_branch
   scratch=$(mktemp -d)
   (cd -- "$source_kit" && sha256sum --strict -c SHA256SUMS) &&
       git clone --single-branch --branch "$source_branch" \
           "$source_kit/sysworkspace.bundle" "$scratch/sysworkspace" &&
       git -C "$scratch/sysworkspace" \
           -c "gpg.ssh.allowedSignersFile=$source_kit/signers" verify-commit HEAD &&
       git -C "$scratch/sysworkspace" rev-parse HEAD
   ```

   Compara o commit impresso com o commit que consta do guia.
4. Dentro do checkout recuperado, verifica a CLI:

   ```sh
   ./sysworkspace boot --help
   ```

   Se o Live Fedora 44 indicar que falta `tomlkit`, usa o RPM incluído no
   kit. No exemplo, define `runtime_rpm` com o caminho exato indicado no
   `START-HERE.md`. A importação da chave pública Fedora e a instalação
   ocorrem na sessão Live efémera. Avança para `rpm -U` apenas se os
   digests e a assinatura Fedora forem confirmados:

   ```sh
   read -r -p 'Caminho completo do RPM tomlkit verificado: ' runtime_rpm
   sudo rpmkeys --import /etc/pki/rpm-gpg/RPM-GPG-KEY-fedora-44-x86_64 &&
       rpmkeys --checksig --verbose "${runtime_rpm:?Seleciona o RPM verificado do kit}"
   ```

   Após confirmar a assinatura Fedora e os digests, instala só esse RPM
   no Live e repete a prova da CLI:

   ```sh
   sudo rpm -U "$runtime_rpm" &&
       "$scratch/sysworkspace/sysworkspace" boot --help
   ```

## Restaurar e verificar uma amostra de boot/EFI

1. Na pasta do kit de boot/EFI, lê o seu `START-HERE.md`. Aqui ficam os
   comandos exatos, a referência do snapshot e a soma esperada do arquivo.
   Confirma o executável com `sha256sum --strict -c SHA256SUMS` e testa-o
   com `./restic version`.
2. Escolhe uma pasta temporária vazia fora do disco a recuperar. Usa
   `df -h` no destino e confirma que cabe o arquivo. Para a cópia atual
   de boot/EFI, o guia do SSD indica pelo menos 2 GiB livres.
3. Executa os passos de listagem e restauro do guia. Introduz a senha
   apenas no pedido local do Restic. O Restic pode escrever um lock
   temporário no repositório, pelo que o SSD dos backups tem de permitir
   essa escrita. As partições de arranque do disco interno continuam
   fora do destino de restauro.

   ```sh
   read -r -p 'Pasta com o guia e o binário Restic: ' boot_kit
   read -r -p 'Pasta do repositório Restic indicada no guia: ' restic_repo
   (cd -- "$boot_kit" && sha256sum --strict -c SHA256SUMS) &&
       "$boot_kit/restic" --no-cache -r "$restic_repo" snapshots
   ```

   Identifica o snapshot pelo guia e pelo recibo. Depois de confirmar o
   espaço no destino, cria uma pasta vazia e executa o restauro:

   ```sh
   read -r -p 'Destino temporário com espaço livre: ' restore_parent
   df -h -- "$restore_parent"
   read -r -p 'ID do snapshot confirmado: ' snapshot
   restore_dir=$(mktemp -d -- "$restore_parent/boot-efi.XXXXXXXX")
   "$boot_kit/restic" --no-cache -r "$restic_repo" \
       restore "$snapshot" --target "$restore_dir"
   ```
4. Compara o SHA-256 do arquivo restaurado com o recibo e verifica a sua
   listagem com `tar -tf`, conforme o guia. Uma falha de integridade ou
   falta de espaço invalida o resultado parcial. Escolhe outro destino
   temporário se precisares de repetir.

   ```sh
   read -r -p 'SHA-256 esperado do recibo: ' archive_sha
   (cd -- "$restore_dir" &&
       printf '%s  %s\n' "$archive_sha" px13-boot-and-efi.tar |
           sha256sum --strict -c - &&
       tar -tf px13-boot-and-efi.tar)
   ```
5. Regista se arrancaste pela pen, se verificaste o commit, se recuperaste
   o arquivo íntegro e quanto tempo demorou cada etapa. Regista as
   verificações omitidas como pendentes. Guarda o recibo sem credenciais.

O diagnóstico de `/boot` e da ESP físicos é opcional neste primeiro ensaio.
Se for necessário, segue o [procedimento de arranque](STABILITY.md#recuperação-de-boot-sem-sessão-gráfica-ventoylive-linux).
Identifica cada partição antes de montar. Para ext4 usa `ro,noload`, para
impedir que a montagem reproduza o journal. Para FAT usa `ro`. Perante erro
de montagem ou sinais de falha física, preserva a unidade e pára a inspeção.
[Opções de montagem ext4](https://docs.kernel.org/admin-guide/ext4.html)

## Passar o ensaio a outro agente

Podes copiar este pedido no início da nova sessão:

> Estou a executar o ensaio físico de recuperação do SysWorkspace no PX13.
> Segue `docs/LIVE-RECOVERY.md` e o #99 de `PedroMglo/sysworkspace`. Diz-me
> primeiro como confirmar a sessão Fedora Live e identificar o SSD sem
> confundir com o disco interno. Ajuda a verificar o kit assinado e o Restic,
> a restaurar a cópia de boot/EFI para um destino temporário e a conferir a
> soma. Mantém as partições internas fora do restauro. Qualquer reboot,
> escrita no arranque, formatação, instalação no disco interno ou alteração
> UEFI requer autorização explícita. A senha fica no KeePass e será
> introduzida localmente. Regista o resultado e os limites sem publicar
> segredos, caminhos privados ou inventário bruto.

Partilha também em que passo estás, que dispositivo identificaste como SSD,
quanto espaço tem o destino temporário e qualquer erro que tenha aparecido.
Os passos do kit já foram exercitados numa VM Fedora 44 Live com Secure Boot,
sem rede e sem disco físico. O ensaio verificou o bundle assinado, repôs
ficheiros HOME selecionados num destino temporário e restaurou um canário
cifrado de teste com o Restic do SSD. O resultado físico só deve ser registado
depois de concluíres o ensaio real.
