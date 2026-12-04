# 04 · GPU e barramento PCIe

**A RTX 4060 Laptop executou CUDA nativo com 8,40 TFLOP/s em SGEMM FP32 e 231,3 GB/s de tráfego lógico num kernel de escala.** A ligação subiu de Gen1 ×8 para Gen4 ×8 quando começou a transferir. A cópia pinned atingiu 13,43 GB/s host→device e 13,51 GB/s device→host. As amostras cobrem segundos. Desempenho prolongado, inferência e comportamento em bateria exigem outros ensaios.

## Inventário e condições

| Item | Observação em 21-11-2026 |
| --- | --- |
| CPU e GPU da sessão | Laptop em AC (`AC0/online=1`). AMD Strix com driver amdgpu no painel e dGPU NVIDIA AD107M Ada, PCI 10de:28a0, driver nvidia. |
| Driver ativo | Módulo aberto NVIDIA 620.70.06, nvidia_drm, nvidia_modeset e nvidia_uvm. RPM xorg-x11-drv-nvidia-cuda 620.70.06-1.fc44. |
| Execução CUDA | API suportada pelo driver 13.5; runtime e Toolkit 13.3, nvcc 13.3.73; cuBLAS 13.6.0.2; GPU compute capability 8.9, 24 SM. |
| Memória | 8 188 MiB reportados por NVML; L2 32 MiB, bus 128 bits, memória 8 001 MHz máximo. Limite nominal calculado 256,032 GB/s a esse clock com duas transferências/ciclo. |
| PCIe/ReBAR | Máximo reportado Gen4 ×8. BAR1 8 192 MiB, região PCI de 8 GiB e `resource1_resize` presente. 0 replays e 0 rollovers desde reset, contadores AER do dispositivo todos zero na consulta. |
| Repouso NVML | Antes da bateria: P8, 210/405 MHz (gráficos/memória), Gen1 ×8, 52,01 °C, 1,85 W, 0%, 2 MiB. Mais tarde: P8, 49 °C, 1,93 W, Gen1, 2 MiB, sem processo compute listado. A sondagem NVML pode acordar a placa. |
| Limites | `nvidia-smi -q -d POWER,CLOCK,PERFORMANCE,TEMPERATURE` mostrou ceiling atual 65 W, predefinido 55 W, intervalo indicado 5–95 W, temperatura alvo 87 °C. A coluna legada `power.limit` devolveu N/A. Clock máximo anunciado 3 105 MHz, dependente de carga, potência e política. |
| Instrumentação | Nsight Systems 2026.1.3.425, Nsight Compute 2026.2.1.0. A sandbox isolada escondia inicialmente a placa; o mesmo nvidia-smi no host e CUDA com validação numérica confirmaram funcionamento. |

## Bateria em série

Um lote completo de aquecimento por teste e cinco lotes medidos, sem profiler. Mediana e extremos entre lotes. Bytes decimais para GB/s. O relógio CUDA mede o intervalo entre eventos e inclui o tempo em que o dispositivo aguarda trabalho. Para os lançamentos vazios usa-se o relógio monotónico no host até à conclusão do lote. O código verifica erros CUDA e o último elemento dos resultados de escala e produto matricial.

| Operação | Mediana | Mínimo–máximo | Trabalho em cada repetição |
| --- | ---: | ---: | --- |
| H→D pinned | 13,431 GB/s | 13,422–13,437 | 16 cópias assíncronas × 64 MiB, mesmo stream |
| D→H pinned | 13,513 GB/s | 13,505–13,520 | 16 cópias assíncronas × 64 MiB |
| `dst[i] = 1.5f * src[i]` | 231,30 GB/s | 203,50–232,26 | 128 lançamentos, 64 MiB lidos + 64 MiB escritos por lançamento |
| SGEMM FP32 cuBLAS pedantic | 8,402 TFLOP/s | 8,317–8,425 | 32 produtos de matrizes 2 048², 2n³ operações por produto |
| Vazio em lote | 2,956 µs/op | 2,553–3,034 | 1 024 lançamentos e espera no fim do lote |
| Vazio e sincronização por lançamento | 5,486 µs/op | 5,167–5,711 | 512 lançamentos com cudaDeviceSynchronize individual |

O kernel de escala atinge 90,3% dos 256,032 GB/s nominais usando bytes **lógicos**. Os seus dois buffers são maiores do que a L2. O valor suporta a hipótese de limitação por tráfego, sem distinguir cada transação DRAM ou hit de cache. O perfil SGEMM usa um kernel de multiplicação FP32 e mede outra classe de trabalho. A taxa de PCIe pinned corresponde a cerca de 85% dos 15,75 GB/s por direção do Gen4 ×8 após codificação e antes do overhead de protocolo.

Em 22 amostras NVML, P8 → P3 → P0, 210–2 625 MHz gráficos e 405–8 001 MHz memória. Máximos observados 60,90 W, 64,26 °C, 100% utilização GPU e 306 MiB usados. A VRAM regressou a 2 MiB. A carga é demasiado pequena para inferir fragmentação ou migração sob pressão. O traço registou seis alocações e seis libertações de device, 209 847 296 bytes em cada sentido, mais uma alocação/libertação pinned de 64 MiB. Não houve alocação managed explícita no teste.

**GPU-01 · Link lento observado em repouso, funcionamento sob carga CONFIRMADO.** Gen4 ×8 e o débito medido afastam a hipótese de ligação presa em Gen1 neste arranque. Não se justifica fixar a geração ou alterar o firmware. Falha após suspensão continua fora deste teste.

**GPU-02 · Interpretação dos limites, causa física em aberto.** NVML indicou SW Power Cap (bit 0x04) e SW Thermal Slowdown (0x20) em simultâneo no P3 a 52,55–54,85 °C; no SGEMM houve amostras a 2 280–2 490 MHz com 0x04. Não se observou o bit HW Thermal Slowdown (0x40). O máximo da amostra ficou 22,74 °C abaixo da temperatura alvo. Antes do ensaio, os acumulados SW power e SW thermal tinham exatamente o mesmo valor, 2 335 306 247 µs; numa consulta posterior, ambos exibiam 2 496 436 107 µs. A equivalência dos contadores e o perfil térmico observado limitam a inferência causal. Um aviso histórico de gestão de potência/suspensão deve ser investigado no arranque correspondente. Este teste não reproduziu uma paragem ou reset. Risco de intervenção elevado; manter as políticas até existir correlação com alimentação, suspensão e uma regressão repetível.

## Perfil por kernel

O Nsight Systems traçou exclusivamente o processo lançado e as chamadas CUDA. A captura correu em separado. Inclui os aquecimentos. Contagens e tempos são do registo CUPTI, com overhead de instrumentação.

| Kernel | N | Duração mediana GPU | Registos por thread reportados no traço | Grelha e bloco |
| --- | ---: | ---: | ---: | --- |
| scale_values | 768 | 572,643 µs | 16 | 65 536 blocos de 256 |
| ampere_sgemm_64x64_nn | 192 | 2 064,601 µs | 126 | 32 × 32 blocos de 64, 8 448 B shared estática |
| empty_kernel | 9 216 | 0,736 µs | 16 | 1 bloco de 1 |

O custo mediano da própria API `cudaLaunchKernel` foi 3,968 µs na recolha instrumentada (10 176 chamadas). A execução GPU do kernel vazio, o débito de lançamento em lote e a latência host com sincronização têm fronteiras de medida distintas. Os intervalos `cudaEventSynchronize` incluem trabalho GPU que o teste pede explicitamente para aguardar. A escala e a SGEMM representam cerca de 53,6% e 45,6% do tempo somado dos kernels. Não se mediu vantagem de sobreposição de cópia e compute, que o algoritmo sintético executa em fases.

**GPU-03 · Contadores privilegiados indisponíveis, CONFIRMADO.** O NCU ligou-se ao processo e devolveu `ERR_NVGPUCTRPERM` no pedido de ocupação dos warps, throughput SM e throughput DRAM. O driver expõe `RmProfilingAdminOnly: 1`. Ocupação efetiva, eficiência de transações, stall reasons, divergência e contadores de cache ficam sem medição. O Nsight Systems e o REA mostram dimensões e recursos dos kernels. A ocupação real exigiria acesso autorizado aos contadores. [Explicação da NVIDIA](https://developer.nvidia.com/ERR_NVGPUCTRPERM)

## Série de SGEMM contínua em AC

Executável separado (SHA-256 `e08f62abdedd8e1db9d568582d80cca371f9d4d002db191cb4a73e975a41d9b5`), mesma dimensão 2 048² e matemática FP32 pedantic. Após 1,008 s de aquecimento, a aplicação repetiu lotes de oito produtos com uma sincronização por lote. O débito inclui esse custo no relógio do host. O ensaio durou 19 s de trabalho, terminou com sentinela correta e AC presente. O supervisor usou teto de 28 s e corte a 83 °C.

| Janela | Duração | Produtos | TFLOP/s | Clock gráfico mediano | Temperatura mín.–máx. | Potência média estimada | Energia GPU estimada |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 6,015 s | 2 888 | 8,249 | 2 250 MHz | 61,73–68,82 °C | 71,73 W | 431,46 J |
| 2 | 6,009 s | 2 856 | 8,165 | 2 220 MHz | 68,79–72,66 °C | 71,54 W | 429,86 J |
| 3 | 6,008 s | 2 840 | 8,121 | 2 220 MHz | 72,61–74,41 °C | 71,07 W | 426,97 J |

As três janelas mantiveram utilização GPU mediana de 100%, 162 MiB de VRAM ocupados e bit SW Power Cap nas 143 amostras. O bit HW Thermal Slowdown esteve ausente. O débito da terceira janela foi 1,55% inferior ao da primeira enquanto o portátil aquecia. São janelas adjacentes de uma única sequência. Não permitem afirmar equilíbrio térmico ou atribuir causalidade à temperatura. A potência média durante os produtos excedeu os 65 W indicados por `nvidia-smi -q -d POWER` em repouso; a leitura posterior voltou a mostrar limite de 65 W, consumo de 2,00 W e 51,58 °C. Faltou amostrar o limite ativo em simultâneo para separar política dinâmica de semântica dos campos NVML.

Energia estimada por integração trapezoidal das leituras NVML `power.draw` no tempo monotónico comum, com interpolação linear às duas fronteiras de cada janela: **1 288,29 J** nos 18,032 s medidos, excluindo aquecimento. O sensor inclui filtragem própria; esta é uma estimativa de consumo da placa. O consumo do laptop na tomada e a autonomia em bateria requerem outra instrumentação.

## A/B de memória do host

No mesmo processo, um buffer pageable e outro pinned de 64 MiB foram alocados e preenchidos antes de cronometrar. A API bloqueante `cudaMemcpy`, o tamanho, o buffer GPU e a sincronização final foram iguais. Cada condição teve um lote de aquecimento e seis lotes medidos de oito cópias, alternando a ordem em cada par. Um byte sentinela distinto confirmou cada resultado fora do intervalo cronometrado. O relógio no host inclui trabalho do driver e staging. Cada região é reutilizada.

| Direção | Pageable, mediana [mín.–máx.] GB/s | Pinned, mediana [mín.–máx.] GB/s | Aumento do débito |
| --- | ---: | ---: | ---: |
| H→D | 12,540 [12,362–12,777] | 13,405 [13,385–13,424] | 6,90% |
| D→H | 12,595 [12,472–12,856] | 13,494 [13,468–13,509] | 7,13% |

**GPU-04 · Benefício CONFIRMADO apenas para buffers reutilizados desta dimensão neste ensaio.** A criação do buffer pinned levou 20,60 ms e o malloc 9,25 µs, numa observação por tipo antes do primeiro toque. A semântica de alocação física difere, logo estes dois tempos isolados não estabelecem um ponto de equilíbrio. A fase de transferência atingiu no máximo 51,66 °C, Gen4 ×8 e 19,25 W nas amostras. Risco de adoção cresce com o volume bloqueado em RAM. Proposta de classe A, apenas dentro de um workload que repita cópias suficientemente grandes: testar reutilização de um pequeno pool. Comparar tempo fim-a-fim incluindo setup e libertação. Rollback no ensaio: libertar com cudaFreeHost e selecionar o buffer pageable. Não se modificou nenhuma aplicação. [CUDA Best Practices Guide](https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/index.html#pinned-memory)

## Reproduzir

A partir da raiz do repositório, em AC, numa janela livre de outras cargas. O supervisor limita a duração a 45 s, aborta a partir de 83 °C e recusa começar com utilização acima de 30% ou temperatura de 77 °C. Usa a GPU lógica 0 de nvidia-smi. A compilação emprega g++-15 instalado e sm_89 específico desta máquina. Os resultados e traços ficam num diretório privado temporário. Preservar relatórios sanitizados antes de eliminar o diretório.

```sh
umask 077
gpu_dir=$(mktemp -d)
cuda_bin=/usr/local/cuda/bin
"$cuda_bin/nvcc" -O3 -arch=sm_89 -ccbin /usr/bin/g++-15 scripts/benchmarks/cuda-baseline.cu -lcublas -o "$gpu_dir/baseline"
"$cuda_bin/nvcc" -O3 -arch=sm_89 -ccbin /usr/bin/g++-15 scripts/benchmarks/cuda-host-memory.cu -o "$gpu_dir/host-memory"
"$cuda_bin/nvcc" -O3 -arch=sm_89 -ccbin /usr/bin/g++-15 scripts/benchmarks/cuda-sustained.cu -lcublas -o "$gpu_dir/sustained"
export CUDA_CACHE_PATH="$gpu_dir/cache"
python3 scripts/benchmarks/run-cuda-baseline.py "$gpu_dir/baseline" > "$gpu_dir/baseline.csv" 2> "$gpu_dir/sensors.csv"
python3 scripts/benchmarks/run-cuda-baseline.py "$gpu_dir/host-memory" > "$gpu_dir/host-memory.csv" 2> "$gpu_dir/host-sensors.csv"
python3 scripts/benchmarks/run-cuda-baseline.py --deadline 28 "$gpu_dir/sustained" > "$gpu_dir/sustained.csv" 2> "$gpu_dir/sustained-sensors.csv"
python3 scripts/benchmarks/run-cuda-baseline.py -- "$cuda_bin/nsys" profile --sample=none --cpuctxsw=none --trace=cuda --cuda-memory-usage=true --output="$gpu_dir/trace" "$gpu_dir/baseline"
"$cuda_bin/nsys" stats --report cuda_gpu_kern_sum,cuda_api_sum,cuda_gpu_mem_time_sum --format csv "$gpu_dir/trace.nsys-rep"
python3 scripts/benchmarks/run-cuda-baseline.py -- "$cuda_bin/ncu" --kernel-name regex:scale_values --launch-count 1 --metrics sm__warps_active.avg.pct_of_peak_sustained_active,dram__throughput.avg.pct_of_peak_sustained_elapsed,sm__throughput.avg.pct_of_peak_sustained_elapsed "$gpu_dir/baseline"
```

Para obter cada taxa, usar o número de bytes ou operações por lançamento dividido pelo tempo por operação. Calcular uma taxa por lote antes de tomar a mediana. Para a latência do lançamento vazio usar a coluna de tempo wall por operação. O binário A/B medido tinha SHA-256 `67ac172b7f241a1b7c24eb8178d8a6119e063519106ecc2441e5692e8a296402`. Identificação do executável principal e análise das arquiteturas em [05 · REA](05-rea-investigation.md).

Os CSV originais dos tempos por repetição e da telemetria ficaram no checkout canónico, sob `local/audit-20261121/gpu/`, em ficheiros privados excluídos do Git. `run.csv` e `sensors.csv` pertencem à baseline; `memory.csv` e `memory-sensors.csv` pertencem ao A/B. `sustained.csv` e `sustained-sensors.csv` registam o débito e as amostras alinhadas da série contínua.
