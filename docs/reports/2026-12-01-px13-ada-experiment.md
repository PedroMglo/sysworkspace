# PX13: preparação experimental Ada e baseline Tensor

Continuação da [#50](https://github.com/PedroMglo/sysworkspace/issues/50), após
a integração da [PR #51](https://github.com/PedroMglo/sysworkspace/pull/51).
O proprietário retomou explicitamente a investigação experimental. A #47
permanece concluída: esta hipótese não altera os critérios do observador CPUFreq.

## Pergunta e mecanismo

Há margem para aumentar o débito Tensor FP16/BF16 com acumulação FP32 e TF32
da RTX 4060 Laptop `10de:28a0`, preservando exatidão, estabilidade e orçamento
de potência? Isto é investigação do anfitrião; o TESY é uma possível carga de
validação, não o objeto de uma alteração de runtime nesta etapa.

O getter público RM `NV2080_CTRL_CMD_GR_GET_SM_ISSUE_RATE_MODIFIER`
(`0x20801230`) devolveu `fmla32=1`: modificador de meia taxa desse percurso.
`fmla16=0`, `ffma=0`, `dp=0`, `imla0=0`, `imla1=0`, `imla2=1`, `imla3=0`,
`imla4=1`. Não significa que a GPU inteira, jogos ou inferência executem a
metade da capacidade. O getter apenas consulta; não escreve seletores BAR0.
A ABI ctypes foi conferida com os headers NVIDIA **620.73.04**, não inferida
da versão antiga usada pelo auxiliar.

A hipótese usa [gpu-unlock-ada d28c4854](https://github.com/JustAResearcher/gpu-unlock-ada/tree/d28c485418c3d9d034cd4bac19200bc33dd3453b).
O módulo auxiliar corre antes de NVIDIA, executa uma cadeia de Booter/GSP e
payload, altera permissões WPR/FEAT, escreve SS0/SS1 e executa FLR. O PCI ID
28a0 exige endereço exato e `ad107_experimental=1`. O
[relato upstream desse ID](https://github.com/JustAResearcher/gpu-unlock-ada/blob/d28c485418c3d9d034cd4bac19200bc33dd3453b/docs/ada-28a0-report.md)
é uma transação noutra máquina, sem par stock/desbloqueado medido. Não qualifica
este ASUS, kernel ou driver. O auxiliar foi compilado, **não carregado**;
não houve execução de firmware, reset, seleção de boot ou desbloqueio.

## Preparação offline concluída

- Revisão integral fixada: `d28c485418c3d9d034cd4bac19200bc33dd3453b`.
  Checkout estrangeiro limpo, separado das fontes Sysworkspace e protegido por
  lease. Fontes/SDK são T1; outputs T2 com revisão em 14 dias, sem eliminação
  automática. Não foram instaladas dependências globais.
- O pacote histórico CachyOS foi **rejeitado**: o endpoint serve HTML e falha o
  SHA esperado. Não se alteraram os pins upstream para aceitar esse conteúdo.
- A alternativa é o `.run` oficial NVIDIA 610.43.03, tratado exclusivamente como
  arquivo de dados. SHA-256
  `45e2d4c134a23c35e50f253a4aa63e7e5e8d17e3d185d4a07c8a58e9612ed392`,
  igual ao checksum publicado pelo fornecedor. Não se executou o instalador nem
  o decompressor embutido. O SDK fonte tem SHA
  `7e118923c7a23edc36114d63273a46e3e04e9af98695a42203e7ac2dfe9fc1dc`.
- Os nove blobs de firmware/payload e a licença resultantes coincidem com os
  pins individuais upstream, sem modificar o manifesto estrangeiro. GSP
  `gsp_ga10x.bin`: SHA
  `572373620a37418f24dc16b5031c39338778c3257e48e8408de9a57291b24f3a`;
  payload Ada: SHA
  `44c36b2d6b3424e53e18f3e55db85c833655de071ce66ce42749588a4a7dc8cb`.
- `make test-full` com assets e SDK reais: **33 testes, todos passaram, sem
  skips**. A execução de hardware é simulada nesses testes; não equivale a um
  teste físico do desbloqueio.
- Compilação para `7.3.6-200.fc44.x86_64`: passou; módulo ainda sem assinatura,
  SHA `c477e9d5dc19b383baffb5f5ff4a2a795fa360bcb26edf638a14acd9c1da0ec1`.
  BTF foi omitido por ausência de vmlinux; não houve instalação.

A primeira extração local falhou por diferença entre o cursor de BufferedReader
e a posição do descritor herdada pelo filho zstd: 160635 versus 262144. O
protótipo/recibo falhado foi conservado. A receita
[`ada-prepare-offline.py`](../../scripts/benchmarks/ada-prepare-offline.py)
reposiciona também o descritor com `os.lseek`; o teste de regressão usa um filho
real e deteta a falha anterior. O output válido vive em `assets-v2`, sem
sobrescrever o diretório da tentativa falhada.

## Baseline física, sem desbloqueio

Mesmo PX13, BIOS 316, kernel 7.3.6, driver/bibliotecas 620.73.04 e correção RTD3
qualificada BuildID `b0580187453e44f4e7e0d1725bd2adfc2967135e`. AC=1, bateria
96%, perfil performance, sem jogo nem outra janela de aplicação além do terminal
da tarefa. A suspensão foi inibida apenas durante os ensaios; os inibidores
transitórios próprios terminaram. Não se pararam serviços alheios.

CUDA 13.3, alvo SM89, host compiler g++-15. O cubin de instruções foi fixado por
SHA-256 `a9f401ba7ab806054a03c3fd28729b79fee3516b1224f2bfbdf78cce43c0f5e0`,
com identidade privada da GPU e opções guardadas para uma comparação futura.
Launch: 1056 blocos × 256 threads, oito cadeias por warp, 20000 iterações,
três repetições.

| Instruções | Melhor débito | Células conferidas | Erros |
| --- | ---: | ---: | ---: |
| FP16 → FP32 | 32,2433 TF/s | 270336 | 0 |
| TF32 → FP32 | 16,1223 TF/s | 270336 | 0 |
| INT4 unsigned → INT32 | 256,4554 TOP/s | 270336 | 0 |

São taxas de instruções com operandos em registos e entradas unitárias, não
GEMM nem desempenho de uma aplicação. A captura conjunta teve 18 amostras,
41,31–47,82 °C, 10,14–31,97 W, 1890–2625 MHz, limite ativo
70,99–74,81 W e PCIe Gen4 ×8. Inclui setup/finalização. O runner upstream não
emite fronteiras temporais por modo; não se atribuem essas potências a cada modo.

`validate_gemm` passou os seis casos FP16/BF16: 256×256×256, 64×96×128 e
127×65×95, três sementes, comparação CPU de todas as células, zero erros e
`max_abs=0`. São casos pequenos, não certificação geral de exatidão.
Binário SHA `fd394b86685e3a6a631be803eb2d5d69fb8e86b0071559ca8bf0a8f4b5adc1d8`.

O probe cuBLAS separado usa `cublasGemmEx`, entradas FP16/BF16, saída e
acumulação FP32, dez aquecimentos e cinco janelas de vinte GEMMs por caso:

| Dimensão cúbica | FP16 mediana TF/s | BF16 mediana TF/s |
| --- | ---: | ---: |
| 1024 | 18,9616 | 18,9873 |
| 4096 | 31,5317 | 31,1696 |
| 8192 | 28,9871 | 29,4613 |

Todas as células dos seis outputs coincidiram com a referência estruturada.
Binário SHA `70720bafc7465f4bd7bc0b8f47fe012f492a7754c8cfdc32207d3b6fedb73ba9`.
Cobertura conjunta: 86 amostras, 41,51–61,19 °C, 10,67–77,39 W, limite ativo
64,95–75 W; inclui setup e mudanças de modo. SW Power Cap apareceu, sem que
isso demonstre defeito. As cinco janelas FP16/4096 variaram de 6,036 a 4,338 ms:
esta primeira execução caracteriza a baseline, mas a comparação causal exigirá
repetição com estado térmico e política comparáveis. Não há ganho medido ainda,
nem medida de energia total do portátil ou de inferência TESY.

## Reprodução e retenção

Os inputs e a árvore upstream ficam em `.build/px13-gpu-unlock-d28c4854/` da
worktree da investigação. A receita recusa revisão estrangeira diferente,
checkout modificado, execução root e sobrescrita de assets existentes:

```sh
# assets apenas numa preparação nova; neste workspace os assets-v2 já existem.
python3 scripts/benchmarks/ada-prepare-offline.py assets
python3 scripts/benchmarks/ada-prepare-offline.py tests
python3 scripts/benchmarks/ada-prepare-offline.py module
python3 -m unittest discover -s tests -p test_ada_offline.py
```

As origens oficiais dos arquivos são
[binário como dados](https://download.nvidia.com/XFree86/Linux-x86_64/610.43.03/NVIDIA-Linux-x86_64-610.43.03.run)
e [SDK fonte](https://download.nvidia.com/XFree86/NVIDIA-kernel-module-source/NVIDIA-kernel-module-source-610.43.03.tar.xz).
Para os dois probes cuBLAS, compilar os ficheiros upstream
`diagnostics/bench/validate_gemm.cu` e
`docs/evidence/rtx4090-pr1-stock/gemm_bench.cu` com nvcc 13.3:
`-O3 -arch=sm_89 -std=c++17 -ccbin /usr/bin/g++-15 -lcublas
-Xlinker=-rpath -Xlinker=/usr/local/cuda-13.3/lib64`.
Executar cada binário com `python3 scripts/benchmarks/run-cuda-baseline.py
--power-limit -- /CAMINHO/DO/BINARIO`, com stdout e stderr separados. O
supervisor interrompe aos 83 °C ou 45 s; a baseline inclui custo do sampler.
Conferir os hashes antes de reutilizar. Os comandos completos, UUID, recibos,
licenças, raw e telemetria permanecem privados em
`local/px13-unlock-20261201/`; os firmwares não entram no Git.

## Proposta concreta para decisão do proprietário

1. Preparar e inspecionar imagem initramfs e entrada **separadas**, para o kernel
   exato, com módulo auxiliar assinado localmente e os blobs fixados acima.
   Verificar inclusão, dependências e ordem antes de selecionar o boot;
   esta imagem/entrada ainda não foi construída. Não usar `make install`, alterar
   todas as entradas, substituir os pacotes NVIDIA ou modificar o default.
2. Num arranque isolado, antes de NVIDIA, selecionar apenas
   `gpu_unlock.targets=0000:c4:00.0 gpu_unlock.ad107_experimental=1`. Nunca
   `targets=all`, unload do desktop ativo ou reset PCI na sessão em uso.
   É uma alteração de permissões de proteção e seletores internos, mesmo sem
   flash de BIOS/VBIOS/EC ou aumento de TGP.
3. Exigir payload marker, permissões/readbacks e pós-FLR corretos, handoff
   NVIDIA 620.73.04 e getter RM. Se falhar, conservar logs e parar; firmware com
   DMA ainda ativa exige desligar, sem force-unload ou tentativas em ciclo.
4. Repetir os mesmos binários/hashes, exatidão e capturas de limite ativo,
   potência, clocks e temperatura. Depois, smoke gráfico, RTD3 e suspensão/retoma;
   só então carga útil representativa, incluindo TESY se pertinente. Sem jogos
   instalados, não haverá alegação de FPS. Taxa de instrução, GEMM e aplicação
   ficam como resultados distintos.
5. Ensaiar regresso ao estado anterior: entrada stock já existente
   `sysworkspace-nvidia-initfs-stock-recovery-20261201` desativa a correção RTD3
   com `sysworkspace.nvidia_initfs_disable=1` e carrega o módulo oficial. Esse
   caminho **já foi ensaiado para RTD3**, mas não prova reposição dos seletores
   após unlock, que sobrevive a FLR e pode sobreviver a reboot. Será necessário
   desligar e confirmar getter original, exatidão e saúde; não se presume que
   retirar o carregador corta a alimentação da GPU num portátil com bateria.
   A [recuperação EC documentada pela ASUS](https://www.asus.com/pt/support/faq/1050239/)
   é uma contingência manual, não uma reposição dos seletores já demonstrada.
   Se o estado não regressar, parar e decidir com o proprietário; sem desmontar
   a máquina, esgotar bateria ou escrever novos registos por tentativa.

Esta etapa exige a decisão específica pedida pelo proprietário para remoção de
proteções. A permissão geral de usar a máquina e o TESY não é aqui convertida
nessa decisão. A preparação e a baseline acima estão concluídas; o desbloqueio
físico, a recuperação desse estado e qualquer ganho útil continuam por provar.
Atualizações kernel/NVIDIA não herdam qualificação: revalidar a combinação e
manter o boot normal na ausência de qualificação, sem congelar o restante Fedora.
