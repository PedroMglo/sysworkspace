# RTX 4060 Laptop · observar a decisão de runtime PM durante um arranque

No PX13, o observador da sessão anterior ficou pronto depois da primeira decisão da NVIDIA. Esta experiência regista o marcador `initcall_level=postcore`, o carregamento do módulo e os resultados das verificações que o driver executa. A instância de ftrace tem um buffer de 32 KiB por CPU. O kernel cria as sondas no fim de core_initcall e tenta ligá-las novamente quando o módulo entra em MODULE_STATE_COMING, antes da inicialização. O marcador postcore é a primeira prova observável de que a instância estava a registar. A cobertura efetiva de cada sonda exige conferir a admissão, os eventos e os contadores de perda. [Kernel Fedora, registo diferido](https://gitlab.com/cki-project/kernel-ark/-/blob/274432e30e6fa7a256b04c931732ee82197b445f/kernel/trace/trace_kprobe.c#L667-732) · [Ordem do carregamento](https://gitlab.com/cki-project/kernel-ark/-/blob/274432e30e6fa7a256b04c931732ee82197b445f/kernel/module/main.c#L3553-3594) · [Boot-time tracing](https://docs.kernel.org/trace/boottime-trace.html)

Para a experiência conjunta CPU e RTX no mesmo arranque, a unidade CPU instalada e a sua candidata têm coberturas diferentes. A nota de CPU regista os hashes, o marcador da unidade, a precedência, a ativação única, a regressão a verificar e o rollback. [CPU no mesmo boot](cpu.md)

## O que o ensaio distingue

Cada retorno `ok` tem tipo NvBool e usa o byte de retorno, sem ler memória de uma estrutura. A entrada e o retorno do wrapper do probe delimitam a janela para o mesmo thread. A classificação da bateria pode acontecer antes de a GPU ser enumerada. Neste ASUS, com chassis 31, essa verificação decide o caminho ACPI para a classificação de notebook. [Inicialização](https://github.com/NVIDIA/open-gpu-kernel-modules/blob/620.70.06/src/nvidia/arch/nvalloc/unix/src/os.c#L3392-L3399) · [Código ACPI](https://github.com/NVIDIA/open-gpu-kernel-modules/blob/620.70.06/kernel-open/nvidia/nv-acpi.c#L1292-L1395)

| Evento | Interpretação nesta build |
| --- | --- |
| `px13_pci_probe`, `px13_pm_init`, `px13_pm_end` | Início do probe PCI e fronteiras da inicialização de PM, necessárias para atribuir chamadas ao dispositivo único testado. |
| `px13_battery` | Resultado do percurso ACPI do driver. O resultado falso com chassis 31 impede a classificação de notebook pela condição observada. |
| `px13_pr3` | Resultado real da avaliação _PR3. No ramo físico do wrapper, esse mesmo valor é entregue ao RM. |
| `px13_available` | Resultado da verificação do suporte do driver a runtime PM para esta GPU. Um zero impede a seleção inicial de FINE. |
| `px13_allow` | Uma chamada entre `pm_init` e `pm_end` confirma a passagem pelo ramo que permite runtime suspend no modo FINE com seleção automática. A ausência deste evento, sozinha, não identifica um ramo. |

Na build testada, `rm_init_dynamic_power_management` consta da tabela de símbolos mas o kernel recusa a sonda com EINVAL por se tratar de uma função sem ponto de ftrace. A lista final contém os wrappers admitidos. O valor _PR3 é transportado diretamente no código do wrapper. Se os pré-requisitos passarem e se observar `allow`, um estado posterior `Disabled by default` dirige a investigação para a validação diferida do RM. Entre as possibilidades estão a consulta de virtualização e a validação de capacidades. Estes sete pontos não distinguem todos os testes internos desse ramo. [Wrapper PCI](https://github.com/NVIDIA/open-gpu-kernel-modules/blob/620.70.06/kernel-open/nvidia/nv-pci.c#L937-L960) · [Seleção FINE](https://github.com/NVIDIA/open-gpu-kernel-modules/blob/620.70.06/src/nvidia/arch/nvalloc/unix/src/dynamic-power.c#L858-L976) · [Validação diferida](https://github.com/NVIDIA/open-gpu-kernel-modules/blob/620.70.06/src/nvidia/arch/nvalloc/unix/src/dynamic-power.c#L2069-L2157)

## Preparação sem privilégios

Compatibilidade ensaiada em x86-64, Fedora 44, kernel `7.3.4-200.fc44.x86_64`, driver `620.70.06`, Build ID `806934c7f3b3ed1f6b1442add8db04da5874cf75`. Para versões diferentes é necessário repetir a validação de símbolos e de ordem. A estação usava GRUB 2.12, lockdown `none` e um bootconfig vazio. Um arranque selecionado com bootconfig próprio requer rever a combinação dos parâmetros antes de continuar.

O preflight confirma a versão carregada, Build ID, SHA-256 do módulo instalado, Secure Boot, lockdown, linha de arranque, opções do kernel, partições e inexistência do caminho de destino. A leitura como utilizador chegou a 14 verificações positivas. A estação protege quatro leituras com EACCES. Para este fim, o preflight verifica se o GRUB invoca `blscfg`, se a entrada BLS contém exatamente o kernel e initrd esperados e se os últimos 64 bytes da imagem original já incluem um trailer bootconfig. Sobre `grub2/user.cfg`, só consulta tamanho e existência. Na primeira consulta privilegiada, `blscfg`, a ausência de trailer no initramfs e a ausência de conteúdo do ficheiro de autenticação ficaram confirmadas. A BLS tem dois argumentos de initrd; a primeira versão do preflight esperava apenas um. A candidata verifica a ordem, o estado de `$tuned_initrd` no grub.cfg e grubenv e o SHA-256 do arquivo base. À hora do relatório, a consulta candidata com `sudo -n` devolveu «a password is required» e o pedido nativo aguardava confirmação. A presença da variável nesta entrada específica e o número de imagens efetivas continuam por confirmar. Preservar o recibo com permissões privadas.

```sh
python3 -I -B -S preflight.py
```

Se houver autorização para a consulta privilegiada, executar a partir deste diretório. O interpretador só executa o conteúdo previamente revisto se o hash coincidir. O código de saída 2 indica que uma condição permanece por verificar ou que a configuração difere da ensaiada. Confirmar `passed: true` antes de colocar qualquer ficheiro em /boot. Se o GRUB exigir autenticação local, o proprietário trata-a no menu.

```sh
sudo -n /usr/bin/python3 -I -B -S -c 'import hashlib,sys; s=sys.stdin.buffer.read(32769); sys.exit(90) if hashlib.sha256(s).hexdigest()!="169ea8be359ac9993f1e7f50827065fd23b03a5b61980e3328d3d468dc81c6c9" else exec(compile(s,"px13-rtx-preflight","exec"),{"__name__":"__main__"})' < preflight.py
```

A partir deste diretório, guardar uma leitura antes da experiência e repetir o comando depois da captura e da remoção. Usar a mesma alimentação e o mesmo perfil de plataforma. A leitura aproveita o observador de CPU/PCI já existente. Conserva os máximos das 24 políticas, EPP e boost de ambos os grupos, política PCI das três funções observadas e valor do módulo. Conferir estes campos entre os dois recibos. O estado runtime e o tempo em cada estado variam durante a utilização.

```sh
python3 -I -B - <<'PYTHON'
from pathlib import Path
import json
import sys
sys.path.insert(0, "..")
from observer import poll_sysfs
s = poll_sysfs()
p = Path("/proc/driver/nvidia/params").read_text().splitlines()
s["rtx_module_policy"] = [line for line in p if line.startswith("DynamicPowerManagement:")]
s["nvidia_module_version"] = Path("/sys/module/nvidia/version").read_text().strip()
print(json.dumps(s, indent=2))
PYTHON
```

A partir deste diretório, gerar um pequeno segundo initrd no diretório privado criado pelo comando. O initrd habitual continua disponível integralmente.

```sh
umask 077
rtx_tmp=$(mktemp -d)
rtx_img="$rtx_tmp/px13-rtd3-xbc.img"
cpio -o -H newc --quiet </dev/null > "$rtx_img"
bootconfig -a rtx.bconf "$rtx_img"
bootconfig -l "$rtx_img"
sha256sum "$rtx_img"
```

A imagem produzida e verificada mede 1 720 bytes. O seu SHA-256 é `1c55636b51883fa4ec9e44423b5a517567319a3740910e4c5e5c49671f54bd48`.

## Ativação sujeita a autorização

A escrita privilegiada coloca um único ficheiro novo na partição de arranque. Fazer esta operação apenas na janela aprovada. O diretório temporário usado durante a cópia está dentro de /boot. A promoção por hard link falha se o destino já existir. A cópia instalada só é promovida depois da verificação do hash.

```sh
sudo /bin/sh -ceu '
    umask 077
    tmp=$(mktemp /boot/.px13-rtd3.XXXXXXXX)
    trap '\''rm -f -- "$tmp"'\'' EXIT
    install -m 0600 -- "$1" "$tmp"
    printf "%s  %s\n" 1c55636b51883fa4ec9e44423b5a517567319a3740910e4c5e5c49671f54bd48 "$tmp" | sha256sum --check --status
    ln -T -- "$tmp" /boot/px13-rtd3-xbc.img
' sh "$rtx_img"
```

No próximo arranque normal, no menu do GRUB, selecionar a entrada desta versão do kernel. Para verificar o valor real de `$tuned_initrd` naquele instante, **c** abre a consola e o comando abaixo só indica se a variável está vazia. **Esc** volta ao menu. Se indicar PARAR ou se a entrada divergir do preflight, usar a habitual sem a editar.

```grub
if [ -z "$tuned_initrd" ]; then echo OK; else echo PARAR; fi
```

**e** abre a edição da entrada. Acrescentar **bootconfig** ao fim da linha linux. Na linha initrd, conservar cada argumento na sua posição e acrescentar o suplemento no fim. Usar o mesmo prefixo de dispositivo/diretório do initramfs original se a entrada apresentar um prefixo. No caso de a expansão da variável vazia já ter sido efetuada pelo GRUB, basta conservar o argumento da imagem que a interface mostrar. A forma em que a variável permanece por expandir é a seguinte.

```grub
initrd /initramfs-7.3.4-200.fc44.x86_64.img $tuned_initrd /px13-rtd3-xbc.img
```

O GRUB carrega as imagens por ordem. O kernel lê os arquivos initramfs concatenados com alinhamento e procura o trailer do bootconfig no fim do conjunto. O suplemento contém um arquivo cpio vazio seguido desse trailer. **Ctrl+X** arranca a entrada editada para essa ocasião. Antes de arrancar, **Esc** cancela a edição. [Ordem dos initrds no Fedora GRUB](https://fedoraproject.org/wiki/Changes/BootLoaderSpecByDefault) · [Formato initramfs](https://docs.kernel.org/driver-api/early-userspace/buffer-format.html)

A experiência deixa o valor do parâmetro NVIDIA de RTD3 a cargo da configuração habitual. [Bootconfig num initrd](https://docs.kernel.org/admin-guide/bootconfig.html)

## Leitura do resultado e remoção

Depois do login normal, na mesma worktree, correr a partir deste diretório. O shell privilegiado só lê a instância, os contadores e o journal filtrado do kernel. O redutor corre como utilizador e guarda instantes, TIDs, tipos de eventos, booleans e contadores. A medição usa sysfs passivo para o estado PCI e dispensa polling NVML.

```bash
set -o pipefail
umask 077
rtx_out=$(mktemp -d)
sudo /bin/sh -ceu '
    tr=/sys/kernel/tracing
    d=$tr/instances/px13_rtd3
    cat "$d/trace"
    awk "/^[[:space:]]*px13_/" "$tr/kprobe_profile"
    cat "$d"/per_cpu/cpu*/stats
    rc=0
    journalctl -b -k -q -o cat --grep="Failed to re-register probe px13_" || rc=$?
    test "$rc" -le 1
' | python3 -I -B read.py > "$rtx_out/receipt.json"
cat "$rtx_out/receipt.json"
cat /sys/bus/pci/devices/0000:c4:00.0/power/runtime_status
```

O código de saída 2 indica cobertura incompleta. Conferir as causas em `coverage_problems`. O campo `allow_during_pm_init` só recebe um valor booleano depois de verificar a cobertura, a ordem e a identidade do thread. Um retorno falso recolhido é evidência da chamada individual. Antes de interpretar a fase completa, confirmar uma única GPU NVIDIA relevante e a mesma política de driver. Se houver múltiplas GPUs, recarga de módulo, perdas ou faltarem eventos, esta versão do leitor deixa a atribuição em aberto. Uma alteração de estado entre leitura do trace e dos contadores também pode provocar cobertura incompleta; conservar o primeiro recibo e repetir para outro diretório.

Para terminar a captura antes do próximo reinício, remover só a instância e estas sete definições. O trace é temporário e também desaparece num arranque normal seguinte sem a opção e o suplemento. A remoção da instância e das sete definições foi exercitada na VM.

```sh
sudo /bin/sh -ceu '
    tr=/sys/kernel/tracing
    d=$tr/instances/px13_rtd3
    test -d "$d"
    echo 0 > "$d/tracing_on"
    echo 0 > "$d/events/enable"
    rmdir "$d"
    for n in pci_probe pm_init battery pr3 available allow pm_end; do
        printf "%s\n" "-:kprobes/px13_$n" >> "$tr/dynamic_events"
    done
'
```

Para retirar a imagem de /boot, executar a verificação e a remoção no mesmo comando. A configuração base do GRUB e o initramfs normal servem de recuperação.

```sh
sudo /bin/sh -ceu '
    image=/boot/px13-rtd3-xbc.img
    printf "%s  %s\n" 1c55636b51883fa4ec9e44423b5a517567319a3740910e4c5e5c49671f54bd48 "$image" | sha256sum --check --status
    rm -- "$image"
'
```

## Validação

`python3 -I -B verify.py` exercita o leitor sem privilégios. Inclui admissões no mesmo thread durante a inicialização, chamadas posteriores, chamadas noutro thread, ausência de eventos, perda no buffer e recusa de uma sonda.

Uma VM KVM sem disco, rede ou GPU passou os ensaios com um vCPU, 384 MiB e prazo de 35 s. Com o kernel e módulo NVIDIA da estação, o marcador postcore aos +0,131467 s antecedeu o carregamento aos +0,683687 s e o driver devolveu `battery=0` no convidado sem bateria. A inicialização do driver terminou com ENODEV em concordância com o hardware virtual. A sonda negativa, dirigida à função RM sem ftrace, foi rejeitada com EINVAL. As sete sondas da configuração final foram admitidas. Um módulo sintético distinto, com sondas de igual sintaxe, emitiu os três booleans verdadeiros, o evento allow e as fronteiras do probe durante o seu init. Os contadores de perda e de kretprobes perdidas eram zero. O redutor distinguiu a captura completa do controlo positivo e cinco casos negativos de cobertura. A validação física das condições ACPI, da admissão sob o boot da estação e do estado subsequente de RTD3 requer a execução autorizada no portátil.

Num segundo ensaio em OVMF/KVM com um vCPU, 512 MiB e limite de 35 s, o próprio GRUB EFI 2.12-66.fc44 iniciou o kernel desta estação a partir de uma imagem FAT sintética somente leitura. A linha de initrd continha a imagem habitual simulada, a variável vazia `$tuned_initrd` e o suplemento real de 1 720 bytes, nesta ordem. A imagem base tinha o mesmo resto 3 numa divisão por quatro que a imagem física. O init do convidado leu o marcador do arquivo base e a configuração ftrace do suplemento. O ensaio usou ficheiros temporários e um firmware de VM próprio.
