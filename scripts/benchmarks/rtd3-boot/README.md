# Ensaio RTD3 de um único arranque · PX13

**Seguimento:** o ensaio modo 2 abaixo foi negativo. A investigação posterior
identificou a regressão nullfs do driver e qualificou uma correção no mesmo
620.73.04. Ver [mecanismo, resultados, adoção e recuperação init-fs](INITFS-CANARY.md).
Este documento conserva o protocolo do primeiro ensaio, não a configuração diária.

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

## Resultado físico do candidato

Modo carregado 2, mesmo kernel/driver e AC. Os 577 samples nos 600,948 s desde
o arranque mostram vídeo active, contador suspenso 0; o gate RTD3 falhou. O
resumo da versão inicial contabilizava 576 porque omitira o primeiro sample;
a correção posterior inclui essa amostra na contagem e na cobertura de modos.
O raw não foi reescrito. A diferença BOOTTIME−MONOTONIC mediu 15,138 s suspenso.
CUDA bloqueante passou antes/depois (8,1342/8,3333 TFLOP/s por trabalho/duração),
sem Xid nos eventos selecionados; uma passagem por estado, sem ganho causal.

**Não adotado.** BLS/unidade/capture.py próprios foram removidos com hashes
conferidos; enablement removido, raw e claimed conservados. Nenhuma sonda própria
ficou na inspeção root. O modo ainda carregado só regressa ao stock num novo
boot, sem reload/reset. A entrada stock não recebe argumento novo.

## Captura de abertura no próximo stock

Três leituras instrumentadas no callback procfs aberto confirmaram config handle
ausente, _PR3 reconhecido, pedido 2/estado 0. Uma leitura config atual passou as
validações seq_file/kernfs do código do driver. Falta distinguir erro filp_open
de condição estrutural diferente na inicialização; não assumir bug de ABI.
As duas tentativas de sonda RM recusadas ficaram como cobertura parcial, com
limpeza, sem usar offsets para contornar a recusa. `probe-config.py` reproduz
a leitura atual com Build IDs fixos e cópias root-owned em `/run`.

O próximo discriminante usa **o boot stock já existente**, sem nova entrada,
driver, initramfs ou opção de energia:

1. Conferir kernel Build ID `5e01708db7500dec84d4fd9ba3d1be168095c012`,
   módulo `e1b9fe1d1c3e29de977718d5f5d9b5a23262758c`, stock selecionado e
   ausência de next_entry alheio. Não interromper operações de outras sessões.
2. Instalar cópias root:root, 0644, de `trace-init.py`, `probe-config.py` e
   `../boot-power-observer/trace_capture.py` em
   `/usr/local/libexec/sysworkspace-rtd3-init/` (0755). Conferir hashes contra
   a revisão assinada. Não importar código de um diretório mutável pelo user.
3. Instalar `sysworkspace-rtd3-init.service`, root:root 0644, em `/etc/systemd/system/`.
   Validar a unidade/ordenação, daemon-reload e enable, **sem start neste boot**.
   É Type=notify, antes de modules-load/udev-trigger e depois de tracefs/remount-fs,
   com 10 s de timeout de prontidão e 135 s de runtime máximo. A falha não pode
   reter o boot indefinidamente. Não garante preceder probes já feitos no initrd.
4. No estado root-owned 0700 anterior, criar **sem sobrescrever** `init-armed`
   0600, JSON com prepared_boot_id, kernel e source_commit. Só outro boot e
   cmdline sem NVreg_DynamicPowerManagement passam o guarda. O marker é
   renomeado para `<boot-id>.init-claimed`. Não rearmar o observador CPUFreq por
   rotina: já foi qualificado e a consulta NVIDIA não ajuda este discriminante.
5. Reinício normal no stock. A unidade não reinicia/suspende a máquina, não
   escreve políticas nem consulta GPU. Captura filp_open com filtro do único
   config PCI, por 120 s/32 eventos, 16 KiB por CPU. Preserva instâncias/eventos
   alheios. O argumento/retorno são capturados pelo kretprobe; os ponteiros são
   comparados e redigidos antes do JSONL.
6. Após login, conferir `/run/sysworkspace-rtd3-init/<boot-id>.jsonl`, modo 3,
   cmdline stock e módulo. Copiar o recibo privado para o estado durável antes de
   outro reboot. `module_already_loaded=true` à prontidão significa cobertura
   tardia. Zero eventos não prova sucesso. Conferir overruns, unparsed, cap,
   linha parcial, perfil de misses e Build ID efetivo, sem qualificar perdas
   desconhecidas como zero. A admissão atual não prova execução no próximo boot.

`--verify` só admite/faz filtro/remove a sonda em cópias root-owned `/run`, sem
habilitar nem provocar filp_open. As estruturas/errno/redação têm fixtures
isoladas; a operação nativa de filp_open na inicialização ainda exige o boot.

Recuperação/cancelamento: se não arrancou, remover só `init-armed` próprio após
conferir o conteúdo e desabilitar esta unidade. Não editar GRUB/defaults. Após
captura, preservar JSONL e init-claimed, desabilitar a unidade e remover apenas
os três ficheiros/lib e unidade próprios por hashes; daemon-reload. Não remover
trace_capture.py da instalação CPUFreq anterior. Nunca truncar dynamic_events,
error_log ou o buffer global. O coletor remove só o seu evento/instância; se
reportar falha de limpeza, inspecionar exatamente os nomes do recibo antes de agir.
