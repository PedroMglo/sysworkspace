> **Correção do proprietário, 30-11-2026:** a observação histórica dos 2 GHz ocorreu em poupança de energia e com bateria quase esgotada. Os registos desta auditoria descrevem AC/performance; a discrepância temporal permanece sem reconciliação causal. Não usar os 2 GHz como prova de bloqueio artificial, nem atribuí-los às campanhas TESY. Ver [seguimento medido de 01-12](../2026-12-01-px13.md).

# CPU, memória e responsividade

Em 21 de novembro, entre 11h27 e 11h34 WET, as 24 políticas CPUFreq impunham **2,000 GHz** com alimentação AC, perfil de desempenho e boost ativo. O teste de cálculo manteve esse teto nos dois tipos de núcleo. A temperatura máxima foi 56,25 °C na bateria completa. A máquina tinha cerca de 19 GiB de memória disponível. Os ensaios decorreram em primeiro plano de utilizador, sem alterações ao anfitrião.

## Baselines reproduzíveis

Fedora 44, kernel e perf 7.3.4-200.fc44.x86_64, Python 3.14.10, OpenSSL 3.5.9, GCC 16.2.1, glibc 2.43-9.fc44. Carga média inicial da bateria 3,63 / 4,50 / 4,56, com 24 CPUs lógicas e 20 604 644 KiB disponíveis. A sessão gráfica e os serviços normais continuaram em execução. A worktree contém o ensaio e o código C. Executar na sua raiz, em AC e sem outros benchmarks.

```sh
python3 scripts/benchmarks/cpu-memory.py --cpu 0 --multi 0,1,2,3
```

Uma passagem de aquecimento por prova, seguida de três medidas independentes, tarefas em nice +5. O limite é quatro workers, 128 MiB de buffers de teste e dez segundos por processo medido. A compilação temporária tem vinte segundos de timeout. Nesta máquina, Tctl é amostrado com cadência nominal de 50 ms e 85 °C termina o grupo de teste. O timer observador corre sem afinidade forçada à prioridade normal. Nenhum workload depende de modelos ou ficheiros de dados.

| Prova e unidade | Repetições | Mediana | O que a medida inclui |
| --- | --- | ---: | --- |
| SHA-256, 1 worker, MB/s | 972,538 · 971,096 · 971,260 | 971,260 | Bloco de 16 KiB, EVP OpenSSL, CPU 0, tempo de parede |
| SHA-256, 4 workers, MB/s | 3860,791 · 3889,545 · 3800,498 | 3860,791 | Processos independentes nos quatro núcleos Zen 5, 3,97× o resultado single |
| memcpy, GB/s de payload | 17,817 · 17,474 · 18,061 | 17,817 | 32 cópias de 64 MiB, dois buffers, um núcleo. A implementação glibc e as caches influenciam o resultado |
| Leituras dependentes, ns/acesso | 156,929 · 162,703 · 157,865 | 157,865 | Um ciclo pseudoaleatório percorre todas as linhas de 64 B de uma região de 64 MiB. Quatro voltas cronometradas, após uma volta de aquecimento. Inclui TLB, caches e tradução |
| Timer, atraso p95 em µs | 71,7 · 91,3 · 89,7 | 89,7 | Excesso sobre sleep de 5 ms, processo companheiro em repouso |
| Timer durante SHA com quatro workers, p95 em µs | 85,4 · 84,6 · 85,9 | 85,4 | Mesmo observador e limiar. A variabilidade em repouso abrange o resultado em carga |

Na prova com quatro workers, CPU 0 atingiu 2015,837 MHz por amostragem de `cpuinfo_avg_freq`. O máximo Tctl nos três single foi 54,625 °C e nos três multi foi 56,25 °C. O teste de cópia mede bytes úteis entregues ao destino. O barramento vê uma combinação de leituras e escritas dependente das caches e da implementação. O atraso de despertar inclui Python, relógio e scheduler. Para medir frames perdidos ou latência de input é necessário observar a aplicação gráfica. Os testes curtos caracterizam o estado observado em AC, sem estabelecer um limite térmico de longa duração.

## Topologia, políticas e limites observados

- Ryzen AI 9 HX 370, Strix Point, família 26 modelo 36 stepping 0. Um socket, doze núcleos, SMT ativo, 24 threads, um nó NUMA. CPUs 0–3 e 12–15 partilham 16 MiB de L3 e correspondem aos quatro Zen 5. CPUs 4–11 e 16–23 partilham 8 MiB e correspondem aos oito Zen 5c. Cada par de SMT tem diferença de 12 no número da CPU. L1d total 576 KiB, L1i 384 KiB e L2 12 MiB em doze instâncias. [Ficha AMD](https://www.amd.com/en/products/processors/laptop/ryzen/ai-300-series/amd-ryzen-ai-9-hx-370.html)
- Firmware CPPC anuncia nominal 2 GHz. CPUFreq indica mínimo de 605,264 MHz e máximos de hardware de 5157,895 e 3289,474 MHz. A AMD especifica boost até 5,1 e 3,3 GHz, Tjmax de 100 °C e TDP configurável de 15–54 W. O valor efetivo de SPL/SPPT/FPPT permanece indeterminado. A interface moderna ASUS devolveu `ENODEV`; a interface legada devolveu três valores 5 sem metadados suficientes para inferir limites ativos. RAPL expõe energia acumulada e omite o atributo de limite de potência. [Especificações AMD](https://www.amd.com/en/products/processors/laptop/ryzen/ai-300-series/amd-ryzen-ai-9-hx-370.html)
- `amd-pstate-epp` ativo, boost global e por política igual a 1. Política observada 605,264–2000 MHz em todos os cores, governor e EPP `performance`, plataforma ACPI `performance`. `powerprofilesctl` reportava `Degraded: no`. O prefcore aparece desativado. A grelha de rankings indica 196 e 125 nos cores amostrados. AC0 online e bateria a carregar. C-states expostos POLL, C1, C2 e C3. Os 24 dispositivos de refrigeração ACPI `Processor` assinalavam estado 0 de 3.
- O processo estava em SCHED_OTHER, afinidade permitida 0–23, memória no nó 0. No caminho de cgroups v2 da sessão, folha e ancestrais observados tinham `cpu.max=max 100000`, `memory.high=max` e `memory.max=max` onde expostos. `nr_throttled=0`, `throttled_usec=0` e eventos OOM da folha a zero. Estes dados referem-se ao processo de teste. Outros serviços e containers têm cgroups próprios.

## CPU-01 · Frequência limitada durante cálculo

**CONFIRMADO** para a política e o efeito sob carga. Gravidade operacional média. Impacto medido nos regimes CPU-bound acima. O ganho potencial de elevar o teto permanece desconhecido.

**Teste discriminante.** Repeti o mesmo SHA-256 em CPU 0 (Zen 5) e CPU 4 (Zen 5c), cada uma com um aquecimento e três passagens de 1 s, com eventos de utilizador de perf e amostragem de `cpuinfo_avg_freq`/Tctl a 100 ms. Abaixo está a unidade de repetição.

```sh
taskset -c 0 nice -n 5 perf stat -x '|' \
  -e cycles:u,instructions:u,cache-misses:u,task-clock,context-switches,cpu-migrations \
  openssl speed -elapsed -seconds 1 -bytes 16384 -evp sha256 -mr
# Repetir para CPU 4.
```

| CPU | SHA-256 mediana [mín., máx.], MB/s | Ciclos de utilizador / segundo de task-clock | cache-misses:u por execução | Pico CPUFreq amostrado |
| --- | --- | --- | --- | --- |
| 0 | 969,949 [969,638, 971,309] | 1,996–1,997 GHz aprox. | 39 625–49 987 | 2016,672 MHz |
| 4 | 968,442 [968,425, 969,163] | 1,988–1,990 GHz aprox. | 31 788–37 204 | 2003,973 MHz |

A carga é computacional, sequencial e suficientemente longa para medir cerca de dois mil milhões de ciclos por passagem. O rácio entre contadores, a leitura média do hardware e o teto de todas as políticas convergem. As leituras instantâneas podem ultrapassar 2 GHz por alguns MHz. Os núcleos tinham capacidade nominal de boost distinta, com praticamente o mesmo throughput sob esta política. Os contadores de misses incluem inicialização do processo. A CPU 0 reportou cerca de 1,33 instruções por ciclo de utilizador neste workload. A banda estreita de temperatura e a ausência de quota CPU são incompatíveis com essas duas explicações como causa única do patamar.

**Causa e intervenção.** O limite imediato está confirmado em CPUFreq. O processo ou mecanismo que o pediu permanece **POSSÍVEL**. O daemon da NVIDIA está ativo, o seu manual documenta que ajusta a mesma chave de CPUFreq e `/proc/driver/nvidia/gpus/*/power` reporta Dynamic Boost suportado. O journal de `nvidia-powerd` registou duas mensagens sobre pedido de desativar o controlador **DC** pelo SBIOS; estas mensagens têm âmbito diferente do teste em AC. `asusd` liga o EPP ao perfil e falhou ao ler atributos opcionais de firmware. As personalizações AC do perfil Performance de `asusd` estavam desativadas. `tuned`, `cpupower.service` e TLP estavam inativos e o ficheiro de configuração de cpupower contém apenas comentários. Esta investigação não identifica quem escreveu o limite. [Documentação NVIDIA](https://download.nvidia.com/XFree86/Linux-x86_64/620.70.06/README/dynamicboost.html)

**REA.** Analisei o ELF x86-64 PIE stripped `/usr/bin/nvidia-powerd`, 3 240 008 bytes, `xorg-x11-drv-nvidia-power-620.70.06-1.fc44`. SHA-256 `f9110152eb0b8bd80e4a736e552c463545690c0fe5b3b051ebefd609f940ab20`, idêntico ao digest registado pelo RPM. Chamada MCP `inspect_elf_dependencies(path="/usr/bin/nvidia-powerd",max_imports=512)`, provider `rea-elf-dependencies` v1, Evidence `ev_6bd33f6a6377b2add3c771ecd2d3265ed4965add9cf59e754630c8831ec2f1a9`. O parser observou importações `open`, `fopen`, `write`, `fwrite` e `ioctl`. GNU strings 2.46.1 localizou o literal formatado `/sys/devices/system/cpu/cpu%d/cpufreq/scaling_max_freq` no offset de ficheiro 0x26d618 e `nominal_freq` em 0x26d590. A correspondência com o README e o caminho ativo fundamenta o teste de atribuição. Imports e strings não ligam uma escrita concreta a este processo.

**Próximo passo e risco.** Registar, numa transição natural AC/bateria ou carga/repouso, o teto, clocks, alimentação, temperatura e estado da GPU. Se o limite mudar, atribuir a escrita com tracing limitado ao caminho e PID, com autorização separada para instrumentação privilegiada. Comparar a bateria de testes nos dois estados mantendo o resto fixo. Alterar serviços, governor, curva de ventoinhas ou limites de energia pode reduzir autonomia e afetar CPU e GPU; não foi ensaiado. Estado posterior à recolha, 24 políticas ainda a 2 GHz. Rollback da medição dispensa alterações de configuração.

## SEC-TSA · Estado reportado pelo kernel

**CONFIRMADO.** `/sys/devices/system/cpu/vulnerabilities/tsa` reporta `Vulnerable: No microcode`. O kernel ativo e o journal de boot indicam microcode 0x0b20401b. O RPM `amd-ucode-firmware-20261019-1.fc44` contém o ficheiro de família 1Ah. A revisão corretiva efetiva continua pendente de confirmação para este processador. Microcode antigo genérico aparece como `Not affected`; TSA tem um indicador separado. Outras mitigações expostas incluem IBRS/IBPB/STIBP para Spectre v2, barreiras para v1, SSBD por prctl e IBPB em VMEXIT para SRSO/VMSCAPE.

**Impacto e confiança.** A lacuna na mitigação tem evidência direta e merece prioridade de segurança quando se executa código de várias origens na estação. O boletim AMD-SB-7073, específico de Zen 5, associa TSA-SQ/L1 a possível fuga de informação e identifica para Ryzen AI 300 as linhas StrixKrackanPI-FP8 1.1.0.0h e 1.1.0.2g, combinadas com mitigação de SO. A medição local não deteta exploração ou fuga de dados. [Boletim AMD](https://www.amd.com/en/resources/product-security/bulletin/AMD-SB-7073.html)

**Correção proposta, pendente.** Pedir à ASUS confirmação da revisão PI para HN7306WV antes de considerar uma atualização. BIOS instalada HN7306WV.316, DMI de 18-03-2025. A versão 318 de 04-08-2026 publicada pela ASUS antecede as datas de disponibilização PI de agosto indicadas pela AMD. As notas públicas consultadas não demonstram que essa BIOS mitigue TSA. Atualizar firmware é classe D e depende de autorização e procedimento do fabricante. A confirmação posterior exige registar BIOS, revisão de microcode, kernel e voltar a ler o indicador TSA após arranque. Resultado antes e depois desta auditoria permanece o mesmo. [Suporte ASUS para o SKU](https://www.asus.com/laptops/for-creators/proart/proart-px13-hn7306/helpdesk_bios/?model2Name=HN7306WV)

## Memória, reclaim e carga concorrente

SMBIOS via udev anuncia quatro dispositivos Samsung de 8 GiB LPDDR5, largura de 32 bits cada, bancos A/B/C/D e 7500 MT/s configurados. Somam 32 GiB e largura nominal agregada de 128 bits. A telemetria disponível descreve o valor configurado no firmware. Linux vê 31 929 700 KiB de RAM. A zram usa zstd, prioridade 100, 15,2 GiB lógicos. No instante de `zramctl` havia 223,4 MiB lógicos comprimidos em 54,7 MiB, com 57,4 MiB totais de RAM gastos no dispositivo. Swappiness 20, page-cluster 3, overcommit 0. THP e defrag em madvise, sem hugepages reservadas. Zona Normal com 12 blocos livres de ordem 9 e zero de ordem 10 na amostra; havia blocos de ordem 10 em DMA32.

Ao fim de aproximadamente 18 h do boot, `oom_kill=0`, 58 413 páginas examinadas em reclaim direto, 11 466 264 pelo kswapd, 4 447 compactações síncronas, 497 falhas e 168 alocações THP de fault sem fallback. São acumulados de todo o boot. Na janela de 5 s posterior houve **zero** páginas examinadas por kswapd/reclaim direto, zero stalls de compactação e zero swap-out. Houve 3 páginas de swap-in e 11 major faults. PSI de memória inicial some/full avg10 0,00%, avg60 0,03%. A combinação de pouca memória totalmente livre com cerca de 19 GiB disponíveis e reclaim momentâneo baixo afasta saturação presente. O fenómeno durante cargas maiores fica em aberto.

`ps -eo comm,pcpu,rss --sort=-rss` colocou um WebKitWebProcess em 1,49 GiB RSS, seguido de codex a 615 MiB e processos do browser em cerca de 500 MiB cada. RSS sobrepõe memória partilhada e a ordem varia conforme as janelas abertas. Em três intervalos de `vmstat 1` houve 1–5 runnable, 0 processos bloqueados e 89–93% idle. PSI CPU some avg10 0,33%. Numa janela distinta de 5 s, o CPU mais ocupado ficou a 22,0%. O host registou 188 003 context switches e 66 048 softirqs, incluindo SCHED 25 707 e RCU 25 361. Os tempos CPU de hard IRQ e softirq corresponderam a 0,41% e 0,31% dos jiffies agregados. Entre IRQs numeradas, 5798 das 11 276 caíram em CPU 7, com atividade em 18 CPUs. IRQ balanceamento ativo, máscara por omissão abrangendo 24 CPUs. Estes dados permitem acompanhar a evolução; não demonstram contenção de locks ou saturação por interrupções. Lock profiling de todo o sistema e análise comparativa de kernels ficam por fazer se um workload reproduzir paragens.

## Repetir a observação

```sh
lscpu -e=cpu,node,core,cache,mhz,minmhz,maxmhz
cpupower frequency-info -p
cat /sys/devices/system/cpu/cpufreq/policy*/scaling_max_freq | sort | uniq -c
cat /sys/devices/system/cpu/cpu0/cpufreq/{scaling_governor,energy_performance_preference,cpuinfo_avg_freq}
cat /sys/devices/system/cpu/vulnerabilities/tsa
rg -m1 microcode /proc/cpuinfo
udevadm info -q property -p /sys/devices/virtual/dmi/id | rg '^MEMORY_DEVICE_[0-9]+_(SIZE|TYPE|BANK_LOCATOR|DATA_WIDTH|CONFIGURED_SPEED_MTS)='
zramctl
free -h
vmstat 1 4
cat /proc/pressure/{cpu,memory}
rg '^(pgscan_|pgsteal_|pswp|pgmajfault|oom_kill|compact_stall|compact_fail)' /proc/vmstat
cat /proc/buddyinfo
systemctl is-active irqbalance
cat /proc/irq/default_smp_affinity
# Recolher /proc/stat, /proc/interrupts e /proc/softirqs antes e 5 s depois.
# Comparar as diferenças, usando o número de CPUs observado em /proc/interrupts.
sha256sum /usr/bin/nvidia-powerd
strings -a -t x /usr/bin/nvidia-powerd | rg 'scaling_max_freq|nominal_freq|cpuinfo_max_freq'
```
