# Ensaio RTD3 de um único arranque · PX13

Autorizado pelo proprietário na conversa de 01-12-2026, após a PR #51. A seleção
é **apenas para o próximo boot**. Kernel 7.3.6, módulo NVIDIA open 620.73.04,
PCI 10de:28a0. Não modifica firmware, imagens, driver ou ficheiros modprobe.
O parâmetro documentado `nvidia.NVreg_DynamicPowerManagement=0x02` seleciona a
política fina em vez da seleção automática 3. Isso não garante suspensão real.

## Controlo medido antes do candidato

AC, bateria 96%, perfil performance. Despertar RTC programado para 20 s e
suspensão normal pelo logind. O kernel registou s2idle e retoma; a diferença
CLOCK_BOOTTIME − CLOCK_MONOTONIC foi **18,562 s**. O canário SGEMM bloqueante
passou a validação numérica antes e depois; médias das três janelas medidas
8,3775 e 8,3105 TFLOP/s. Uma única passagem por estado, sem alegar ganho/regressão
causal. Sem Xid nos eventos selecionados. Na janela de 180 s, 159 amostras e
**zero** amostras com vídeo NVIDIA suspenso em runtime; áudio suspenso e ponte
upstream ativa. Modo 3 e RTD3 disabled by default antes/depois. Raw privado em
`local/rtd3-20261201/`. Não se descarregaram módulos nem se fez reset PCI.

## Artefactos preparados e invariantes

- `capture.py`: leitura passiva sysfs, 600 s incluindo tempo suspenso, JSONL
  privado, prontidão após primeiro registo descarregado. Não executa NVML,
  consulta NVIDIA power, lê config PCI ou escreve políticas de energia.
- Unidade notify antes dos daemons de política e do observador CPUFreq; o probe
  do driver via udev pode preceder ambos. Não alegar captura anterior a esse probe.
- `candidate.py`: valida/retitula uma cópia BLS já alterada com grubby nativo.
  Recusa imagem/initramfs diferente, campo ambíguo e parâmetro ausente/duplicado.
- Entrada BLS própria `sysworkspace-rtd3-20261201.conf`, referenciando as mesmas
  imagens stock. Só o título e o parâmetro diferem. Não usar `--remove-kernel`
  para limpar: essa seleção também poderia remover entradas stock da mesma imagem.
- `saved_entry`, todos os ficheiros BLS preexistentes e `/etc/default/grub`
  preservados. Sem `--make-default`, `--update-kernel=ALL` ou reconstrução dracut.
- `/boot` ext4, 889 MiB livres na preparação. O GRUB pode consumir `next_entry`;
  o arranque seguinte volta ao default stock. Confirmar o consumo após login.

A entrada foi gerada primeiro num diretório privado `/run` com cópias do BLS e
GRUBENV e `grubby --env=<cópia> --bls-directory=<cópias> --update-kernel=0
--args=nvidia.NVreg_DynamicPowerManagement=0x02 --no-etc-grub-update`. Hashes dos
inputs reais foram conferidos antes/depois. O helper retitulou a cópia e
preservou todos os restantes campos. Paths/UUIDs do BLS ficam no recibo privado.

## Aplicação autorizada

Depois de validar/assinar as fontes e conferir os hashes das cópias instaladas:

1. Criar `/usr/local/libexec/sysworkspace-rtd3-experiment` root:root 0755;
   instalar só `capture.py` 0644. Instalar a unidade fornecida em
   `/etc/systemd/system/sysworkspace-rtd3-experiment.service`, 0644.
2. Criar `/var/lib/sysworkspace-rtd3-experiment`, root:root 0700. O marcador
   `armed`, 0600, é JSON com `prepared_boot_id`, `kernel`, `driver`,
   `expected_mode: 2` e o commit das fontes. O coletor recusa o boot de preparação,
   outro kernel ou ausência do argumento candidato. No boot elegível renomeia
   o marcador para `<boot-id>.claimed` e cria `<boot-id>.jsonl` sem sobrescrever.
3. Recarregar systemd, verificar Type/ordem/condições e habilitar a unidade.
   Não a iniciar no boot stock. Armar o observador CPUFreq existente apenas
   após confirmar unidade inativa, hashes revistos e ausência de outro `armed`.
   Os eventos privados CPUFreq complementam os samples passivos; as leituras
   NVIDIA do observador original podem despertar a placa e estão delimitadas
   no seu JSONL. Não confundir esses intervalos com repouso não perturbado.
4. Instalar só a nova entrada BLS com modo 0644 e hash conferido. Rever
   `grubby --info=ALL`, incluindo ID candidato, imagem e argumento único.
   Conferir novamente hashes das entradas stock e kernel por omissão.
5. Exigir ausência de `next_entry` alheio. Executar
   `grub2-reboot sysworkspace-rtd3-20261201`. Conferir que `next_entry` é esse ID
   e `saved_entry` continua stock. Só depois programar o reinício normal.

O reinício termina esta execução CLI. Após login, retomar a conversa e consultar
os recibos abaixo. O coletor não inicia cargas nem suspende/reinicia o PC por si.
Uma ausência de login não impede a captura, mas deixa por qualificar o desktop.

## Critérios congelados antes do candidato

1. Confirmar o argumento recebido, o modo **carregado** 2 e driver 620.73.04,
   e que `next_entry` foi consumido, sem alteração de `saved_entry`.
2. Confirmar vídeo suspenso por pelo menos 20 amostras consecutivas e incremento
   de pelo menos 20000 ms no contador runtime_suspended_time, correlacionado com
   áudio/ponte. O parâmetro 2 ou uma mensagem enabled isolados não passam o gate.
3. Após um intervalo passivo, uma leitura delimitada do estado NVIDIA e o mesmo
   canário CUDA bloqueante, por hash, com sentinela correta. Confirmar regresso
   ao runtime suspend depois da saída do processo. Identificar clientes que
   mantenham a placa ativa antes de concluir ausência de suporte.
4. Um ciclo s2idle/retoma com RTC e sem alarmes alheios; mesmo canário antes e
   depois, sem Xid novo, falha gráfica ou paragem. Confirmar desktop AMD/painel
   e a operação de offload pretendida. Nenhum reset/unload para mascarar falhas.
5. A/B entre boots é diagnóstico: se houver queda >5% no canário, repetir em
   condições comparáveis antes de adotar. Não anunciar ganho de FPS/TESY nem
   watts do portátil com base em RAPL ou consultas NVML que acordam a GPU.
6. Adotar permanentemente apenas depois de resultado funcional e recuperação
   stock verificada. Até lá a entrada candidata continua experimental e isolada.

## Consulta e recuperação

```sh
cat /sys/module/nvidia/parameters/NVreg_DynamicPowerManagement
systemctl status sysworkspace-rtd3-experiment.service --no-pager
sudo ls -l /var/lib/sysworkspace-rtd3-experiment
sudo grub2-editenv /boot/grub2/grubenv list
# Passivo: não consulta NVML.
cat /sys/bus/pci/devices/0000:c4:00.0/power/runtime_status
cat /sys/bus/pci/devices/0000:c4:00.0/power/runtime_suspended_time
```

Uma falha de boot requer escolher a entrada Fedora stock no menu GRUB. O modo
carregado só muda num novo arranque: não escrever no parâmetro nem forçar reload.
Se for preciso cancelar **antes** do reboot, remover `next_entry` apenas se ainda
for `sysworkspace-rtd3-20261201`, remover o `armed` próprio e desabilitar a unidade
própria. Após preservar os recibos, remover exclusivamente a entrada candidata
cujo hash corresponda ao recibo; nunca remover por nome do kernel.

A limpeza completa para a configuração stock consiste em parar/desabilitar a
unidade própria, remover só a sua unidade e `capture.py` após conferir hashes,
remover o BLS próprio e recarregar systemd. Preservar todos os JSONL/claimed e os
backups do observador CPUFreq. Não remover o observador anterior como efeito
lateral. Esta captura não é configuração global desejada ou auto-tuning.

[Driver NVIDIA 620.73.04 · RTD3](https://download.nvidia.com/XFree86/Linux-x86_64/620.73.04/README/dynamicpowermanagement.html)
