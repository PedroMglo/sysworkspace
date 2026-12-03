# PX13: desbloqueio Tensor medido e interação com runtime PM

Continuação da [#50](https://github.com/PedroMglo/sysworkspace/issues/50), após
a integração da [PR #51](https://github.com/PedroMglo/sysworkspace/pull/51).
O proprietário retomou explicitamente a investigação experimental. A #47
permanece concluída: esta hipótese não altera os critérios do observador CPUFreq.

**Resultado medido:** o desbloqueio funciona neste ASUS enquanto a GPU
não passa por D3cold: FP16/FP32 aproximadamente 32 → 64 TF/s e cuBLAS
FP16/BF16 com acumulação FP32 +43,6% a +63,3% nesta comparação. Um ciclo real
até D3cold perde os seletores e o ganho. A referência temporária foi libertada,
os módulos de diagnóstico removidos e a política auto conservada. O arranque
normal continua por omissão; **não está qualificado um desbloqueio diário**.
O teste seguinte confirmou retenção dos seletores em D3hot e recuperação física
da baseline normal sem auxiliares. A variante D3hot desde o arranque foi depois
ensaiada: mantém o ganho após repouso, mas a retoma do sistema está bloqueada
também no controlo sem desbloqueio. As três entradas Ada foram retiradas do menu,
conservando imagens/provas. Em 03-12, os controlos adicionais S0ix=0 e procfs
legacy também não qualificaram a retoma D3hot; os seus canários foram retirados.
O controlo legacy preservou a VRAM, mas perdeu o SSD USB e falhou a plataforma.
A recuperação diária e seis casos CUDA passaram; o TESY foi libertado. O
coletor passou a detetar perda de dispositivos/erros kernel. Essa versão teve
regressões simuladas e observação nativa, sem nova suspensão física.
As secções seguintes conservam a sequência das hipóteses e as suas revisões.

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
este ASUS, kernel ou driver. Na fase offline, o auxiliar estava compilado e
ainda não tinha sido carregado; os ensaios físicos posteriores constam abaixo.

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
   na proposta inicial esta imagem/entrada ainda não fora construída. Não usar `make install`, alterar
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

Esta etapa foi submetida à decisão específica pedida pelo proprietário para
remoção de proteções; a resposta posterior está registada abaixo. A preparação
e a baseline acima estão concluídas; o desbloqueio
físico, a recuperação desse estado e qualquer ganho útil continuam por provar.
Atualizações kernel/NVIDIA não herdam qualificação: revalidar a combinação e
manter o boot normal na ausência de qualificação, sem congelar o restante Fedora.

## Decisão recebida e implementação do arranque isolado

O proprietário respondeu explicitamente **«Autorizo também o ensaio
experimental»** após a proposta. Essa decisão autoriza este canário exato;
não é uma autorização de flash ou aumento dos limites elétricos.

[`ada-boot/prepare.py`](../../scripts/benchmarks/ada-boot/prepare.py) prepara uma
árvore de módulos e índices privados, assina o auxiliar com a identidade akmods
local, constrói uma imagem separada com dracut e confere o seu conteúdo extraído.
Exige o kernel e o BuildID NVIDIA da baseline, AC, bateria ≥50%, assets fixados,
ausência de atualização offline e de seleção BootNext/next_entry alheia.
O entry ID próprio é `sysworkspace-ada-20261202`; preparar não o seleciona.
Índices gerados são ficheiros privados, nunca links de escrita para os stock.
O default, os pacotes, a imagem normal e a qualificação RTD3 são preservados.

O hook pre-udev só tenta a transação com opt-in exato, SKU/PCI ID conferidos e
placa ainda sem driver. Não usa `rd.driver.pre` nem force_drivers; a imagem
inclui o auxiliar com add-drivers e omite NVIDIA. Assim, o hook termina antes
de udev e do loader RTD3 no rootfs. Uma placa vinculada ou override alheio é
preservado sem tentativa de firmware.

O módulo upstream devolve 0 também quando a GPU individual falha; por isso o
retorno de modprobe não basta. Além disso, um primeiro teste da proteção por
`install nvidia /usr/bin/false` demonstrou que softdeps têm precedência, como
documentado no modprobe.d nativo. Essa abordagem foi rejeitada antes de aplicar.
A proteção final usa
[`driver_override` do kernel](https://github.com/torvalds/linux/blob/v7.3/Documentation/ABI/testing/sysfs-bus-pci):
antes da transação, apenas o PCI alvo fica reservado a um nome sem driver.
O hook só limpa o seu override após a mensagem explícita de sucesso para esse
BDF. Se faltar, a placa permanece sem vínculo nesse boot; o módulo NVIDIA pode
carregar, mas não pode tomar essa placa por matching normal. Não há unbind,
rebind nem reset da sessão ativa. O bloqueio não é uma reposição de firmware.

Sete testes do hook/BLS exercitam shell real com sysfs simulado, incluindo
retorno zero sem sucesso, alvo diferente, opt-in ausente, override alheio,
placa vinculada e preservação dos campos BLS. Isto valida a guarda em simulação;
não substitui a ordem e o handoff físicos no canário.

```sh
pkexec /usr/bin/python3 -I -B /CAMINHO/DO/REPO/scripts/benchmarks/ada-boot/prepare.py prepare
pkexec /usr/bin/python3 -I -B /CAMINHO/DO/REPO/scripts/benchmarks/ada-boot/prepare.py status
# Só após conferir a preparação: seleciona next_entry próprio, sem desligar.
pkexec /usr/bin/python3 -I -B /CAMINHO/DO/REPO/scripts/benchmarks/ada-boot/prepare.py arm
# Cancelamento antes do boot, apenas se next_entry continuar a ser o próprio:
pkexec /usr/bin/python3 -I -B /CAMINHO/DO/REPO/scripts/benchmarks/ada-boot/prepare.py disarm
```

Estado/assinatura/logs/imagem e inspeção ficam privados em
`/var/lib/sysworkspace-ada-experiment`, sem eliminação automática. Depois do
arranque, preservar `/run/initramfs/sysworkspace-ada-*`, kernel journal,
cmdline e identidades efetivas antes de qualquer ensaio. Falha da transação:
não remover o override para tentar NVIDIA à força; conservar logs e desligar.
Os resultados físicos posteriores constam das secções seguintes.

A preparação nativa seguinte passou a inspeção: imagem separada de
**269173832 bytes**, auxiliar assinado pela mesma identidade do módulo NVIDIA
oficial, nove blobs conferidos no local de firmware normal, gate pre-udev
conferido por hash e nenhum módulo NVIDIA na imagem. A primeira tentativa foi
retida por rename: `--fwdir` colocara os blobs sob o caminho absoluto privado
em vez de `/usr/lib/firmware`; a receita passou a incluir explicitamente a árvore
no destino normal. Não se alteraram os blobs nem os pins para contornar o erro.

Foi selecionado apenas `next_entry=sysworkspace-ada-20261202`, mantendo
`saved_entry` e todas as entradas/imagens normais. Antes do desligar, GPU ainda
sem auxiliar carregado, override `(null)`, taint 12288 igual à baseline,
sem transações DNF/RPM ou jobs systemd em curso e apenas o terminal da tarefa
visível. A próxima etapa é o arranque a frio; ainda não é evidência de unlock.

## Primeiro arranque físico: sucesso inicial e perda do estado efetivo

No arranque a frio seguinte, a transação terminou a +3,219297 s com
`gpu_unlock: unlocked`. Marker `0x67b00001`, permissões requeridas e SS0/SS1
confirmados; pós-FLR `READOUT1=0`, campos todos zero, SS0 `0x88888888`, SS1 `8`,
GSP halted e WPR2 HI=0. NVIDIA qualificado b058 carregou e assumiu a placa;
o override foi limpo. Taint continuou 12288. A assinatura akmods está presente,
mas a chave não é considerada confiável pelo kernel: a mensagem de verificação
apareceu como no contexto permissivo anterior, sem mudar Secure Boot/enrolment.

Antes da primeira consulta manual, a GPU já estava em D3cold, com 195805 ms no
contador de suspensão. O getter RM devolveu todos os campos zero, inclusive
depois de CUDA. Porém, o mesmo cubin deu FP16/FP32 **32,2462 versus 32,2433 TF/s**,
TF32 **16,1232 versus 16,1223 TF/s**, INT4 **255,0076 versus 256,4554 TOP/s**.
Zero erros nas células verificadas e nos seis casos numéricos FP16/BF16.
Não é um ganho de instruções. Dois braços adicionais com o mesmo protocolo
mantiveram FP16/FP32 em 32,2437/32,2470 TF/s. O probe independente wmma mediu
FP16/FP16 64,6, FP16/FP32 32,2 e BF16/FP32 32,2 TF/s, com **24 SMs lidos**.

Uma primeira diferença de aproximadamente 38% no GEMM 1024 não se sustentou:
novas repetições voltaram a cerca de 19 TF/s, como o controlo. O arranque dos
clocks e o intervalo entre probes interferem nos casos curtos; não se adotou
essa diferença como ganho. GEMMs 4096/8192 não mostraram melhoria sustentada.
O protocolo repetível está em `ada-boot/compare-probes.py`, com hashes fixos,
temperatura inicial ≤46 °C, suspensão inibida e interrupção do trabalho próprio
se aparecer uma nova janela. Ainda falta o controlo contemporâneo final.

A razão para desconfiar do getter está no
[código NVIDIA 620.73.04](https://github.com/NVIDIA/open-gpu-kernel-modules/blob/620.73.04/src/nvidia/src/kernel/gpu/gr/kernel_graphics.c#L3006):
o comando copia `pStaticInfo->pSmIssueRateModifier`; não volta a ler seletores
MMIO nessa chamada. A inspeção direta via mmap de sysfs falhou com EINVAL e
restaurou `power/control=auto`. Uma sonda própria com sete `ioread32`, sem
escritas BAR/PCI, firmware, bind ou reset, conseguiu ler o estado atual:

| Registo | Após canário, já depois de runtime PM |
| --- | --- |
| FEAT_PLM | `0xffffff8f` |
| READOUT1 | `0x00410080` |
| SS0 | `0x60414007` |
| SS1 | `0x00000005` |
| SM_ISSUE_RATE_MODIFIER | `0x00000005`, sem interpretação adicional |

Os dois registos FECS devolveram `0xbadf5040`: **cobertura parcial**, não valores
válidos nem prova de estado FECS. A sonda foi descarregada sem force; a política
auto foi reposta. Os seletores globais já não estão no estado desbloqueado,
apesar do getter continuar a anunciar full. A perda aconteceu entre o estado
pós-FLR e esta amostra; falta separar inicialização NVIDIA de runtime PM.

REA inspecionou o cubin fixado, Evidence
`ev_1ec6ab10615c62f74afb8649e47b180a192a92910bed3eb3807ba49c1ac222b1`:
três kernels, 42 registos físicos cada, sem shared memory declarada. O decoder
não reconheceu o target encoding CUDA ABI 0x41/flags 0x06005904 e não decodifica
SASS. O nvdisasm 13.3 separado confirmou HMMA FP32/TF32 com oito destinos de
acumulação distintos; as instruções não desapareceram por otimização. São
evidências estáticas, combinadas com os tempos e outputs reais acima.

O observador CPUFreq captou 180,233 s: 130 escritas de máximo e 130 atualizações
QoS atribuídas a nvidia-powerd, 65 aplicações efetivas pelo kernel worker,
zero overruns/unparsed/dropped/truncated, limpeza confirmada. Exemplo: pedido
5107000 kHz a 863,429906 s, efetivo ainda 5157000, aplicado 5107000 a
863,430088 s. É teto pedido/efetivo, não frequência CPU executada. Sem teto de
2 GHz nessa janela. Vulkan apresentou 240 frames na RTX 4060, retorno zero;
não é teste de jogos/FPS. Sem Xid. As 12 mensagens SBIOS/PshareStatus também
existiam no arranque normal anterior e não foram atribuídas ao canário.

## Segundo teste discriminante: impedir a primeira suspensão

A variante `prepare.py --variant held` usa a mesma transação e mantém uma
referência runtime-PM antes de NVIDIA vincular a placa. O módulo próprio
`sw_ada_hold` só incrementa essa referência numa placa ainda sem driver, D0 e
PCI ID exato; não executa firmware nem escreve MMIO/config PCI. Descarregá-lo
normalmente liberta a referência. Não muda os parâmetros NVIDIA nem a política
auto. A variante conserva o driver b058 e o mesmo orçamento de potência.

Entrada/imagem próprias `sysworkspace-ada-held-20261202`, opt-in adicional
`sysworkspace.ada_hold=1`. O hook só permite handoff se a aquisição da referência
também terminar bem. Nove testes shell/BLS passaram, incluindo falha dessa
aquisição com a placa mantida sem vínculo. A preparação verifica assinatura,
conteúdo e hashes como a primeira variante. O default continua normal.

Depois desse arranque: conferir runtime_suspended_time e seletores antes de
CUDA, medir com os mesmos binários, libertar só a referência própria, aguardar
uma suspensão D3cold real e repetir. Isso permite testar a perda através dessa
transição no mesmo kernel/driver/boot. A referência é temporária, não uma
otimização diária adotada; ganho, custo energético e recuperação continuam por
validar. A #50 permanece aberta.

## Segundo arranque: seletores retidos, trabalho TESY preservado

A referência foi adquirida a +3,286332 s, antes de NVIDIA, usage_count=2;
o handoff terminou com b058 e modo 3. A GPU ficou D0/active, controlo auto,
d3cold_allowed=1 e contador de suspensão zero. O proprietário avisou que podem
aparecer processos de inferência TESY que devem ser mantidos. Não se iniciou
carga concorrente, não se libertou a referência e não se programou reinício.

A leitura delimitada no kernel, **sem escrever sequer power/control**, confirmou
FEAT_PLM `0xffffffff`, READOUT1 `0`, SS0 `0x88888888` e SS1 `8`. O estado dos
seletores manteve-se, ao contrário do primeiro arranque com runtime PM livre.
Os dois registos FECS continuam inacessíveis e a cobertura fica parcial.
O sampler próprio foi descarregado. Isso ainda não demonstra mais throughput:
as medições comparáveis e o ensaio de libertação da referência aguardam uma
janela sem inferência/novos arranques de trabalho.

Foi acrescentada uma guarda aos probes e à libertação da referência. Consulta
contextos CUDA e metadados de processos (PID, starttime, parentesco, comm,
cwd/executável), **sem ler argv, prompts ou modelos**. Deteta também workers
TESY/Ollama em carregamento CPU antes de criarem um contexto CUDA, incluindo
UIDs de serviço. Ferramentas MCP conhecidas e o listener Ollama ocioso são
excluídos; qualquer contexto CUDA externo continua a bloquear. Esta deteção é
delimitada aos nomes/caminhos visíveis, não uma reserva exclusiva contra todos
os launchers possíveis. Por isso o teste de transição pede uma janela livre.

Ao aparecer trabalho externo, só o supervisor próprio recebe SIGINT, cuja
limpeza termina o seu filho CUDA. Nenhum PID alheio é sinalizado. A identidade
do supervisor usa PID+starttime para não autorizar processos com PID reutilizado.
Na inspeção, trabalho ativo impede rmmod do holder. Sete testes da guarda e
quatro da inspeção passaram, incluindo ownership, PID reuse, carregamento sem
CUDA, leitura sem mudar a política e preservação da referência com carga externa.

## Comparação concluída: ganho e perda através de runtime PM

Com autorização do proprietário, foram enviados **dois avisos** à sessão TESY:
reserva temporária e devolução da GPU. Não se terminou nenhum processo alheio
nem se reiniciou a máquina. A janela completa demorou cerca de 4 min 10 s.
Depois do segundo aviso não houve mais comunicação com essa sessão.

Os dois braços usaram o mesmo boot, kernel 7.3.6, core NVIDIA b058, binários
fixados, perfil performance, AC e guardas. Temperatura inicial 42,34/43,49 °C.
Em cada braço: Tensor, validação numérica, GEMM e probe mma independente, na
mesma ordem. **Um braço independente por estado**, com cinco janelas de vinte
iterações por caso GEMM, dez warmups e matrizes 1024/4096/8192. Não é uma campanha
de estabilidade prolongada nem uma comparação fim a fim de aplicação.

| Probe | Referência mantida, antes de suspend | Depois de D3cold/retoma |
| --- | ---: | ---: |
| Tensor FP16/FP32, melhor de 3, TF/s | 64,2426 | 32,2470 |
| Tensor TF32, melhor de 3, TF/s | 32,1251 | 16,1251 |
| Tensor u4/s32, melhor de 3, TOP/s | 256,5040 | 256,4858 |
| mma FP16/FP32, três repetições, TF/s | 64,1/64,1/64,1 | 32,1/32,1/32,1 |
| mma BF16/FP32, três repetições, TF/s | 64,1/64,1/64,1 | 32,1/32,1/32,1 |
| mma FP8/e4m3, três repetições, TF/s | 127,8/127,8/127,8 | 64,1/64,1/64,1 |

O primeiro probe FP16 ainda teve subida de clocks (46,26/59,58/64,24 TF/s);
por isso a tabela explicita **melhor**, não mediana. O segundo probe independente
confirma as três taxas estáveis. FP16/FP16 ficou em 64,1 nos dois estados;
INT8, dp4a e FFMA também não duplicaram. O ganho pertence a percursos concretos,
não a toda a GPU. O probe mma não verifica exatidão; essa cobertura vem dos
probes Tensor e cuBLAS separados.

| GEMM, acumulação FP32 | n | Depois de D3cold, TF/s | Mantida, TF/s | Ganho de débito |
| --- | ---: | ---: | ---: | ---: |
| FP16 | 1024 | 19,005 | 30,773 | +61,9% |
| BF16 | 1024 | 19,013 | 30,773 | +61,8% |
| FP16 | 4096 | 29,971 | 48,657 | +62,3% |
| BF16 | 4096 | 29,561 | 48,281 | +63,3% |
| FP16 | 8192 | 28,377 | 41,772 | +47,2% |
| BF16 | 8192 | 28,666 | 41,171 | +43,6% |

São medianas das cinco janelas, não picos. O tempo do kernel diminuiu 30,4–38,8%
para o mesmo trabalho. As janelas grandes ainda variaram com clocks/orçamento;
o limite ativo não foi fixado nem aumentado. **Zero discrepâncias** em todas
as células verificadas dos três probes Tensor, nos seis casos numéricos cuBLAS
com inputs não uniformes e nas matrizes estruturadas dos seis GEMMs, em ambos
os estados. Isto não prova exatidão para todos os inputs e algoritmos.

Durante GEMM, amostras contemporâneas com utilização GPU ≥90%:

| Campo | Mantida (51 amostras), mín./mediana/máx. | Depois de D3cold (78), mín./mediana/máx. |
| --- | --- | --- |
| Consumo GPU, W | 50,85 / 63,94 / 68,40 | 36,55 / 64,34 / 73,96 |
| Limite ativo, W | 62,46 / 66,90 / 69,51 | 62,14 / 64,44 / 72,40 |
| Clock gráfico, MHz | 1815 / 1920 / 2460 | 1890 / 2385 / 2550 |
| Temperatura GPU, °C | 50,75 / 57,23 / 60,36 | 49,00 / 59,03 / 62,54 |

Gen4 ×8 em carga. Razão 0x4 nos GEMMs mantidos; 0x4/0x24 depois da retoma.
SW Power Cap continua a acompanhar o orçamento: não é diagnóstico de defeito.
As amostras não estão separadas por dimensão de matriz, incluem transições de
trabalho e não justificam energia por GEMM ou eficiência do portátil inteiro.
O ganho de instruções foi observado ao mesmo clock estável; a diferença GEMM
inclui a resposta dinâmica do orçamento. Não é ganho de inferência TESY.

### Transição e recuperação efetivamente observadas

Antes de libertar a referência própria, os seletores globais estavam full.
Após `rmmod sw_ada_hold`, amostragem passiva sem consultas NVML acompanhou
D0 → suspending → D3hot → **D3cold/suspended**, em aproximadamente 10,8 s.
Não se interferiu no módulo NVIDIA. A leitura delimitada após a retoma deu:

| Registo | Antes | Após o ciclo |
| --- | --- | --- |
| FEAT_PLM | `0xffffffff` | `0xffffff8f` |
| READOUT1 | `0` | `0x00410080` |
| SS0 | `0x88888888` | `0x60514007` |
| SS1 | `8` | `5` |

FECS continua inacessível, cobertura parcial. SM_ISSUE_RATE_MODIFIER ficou em
5 nos dois estados e não foi usado como discriminante. O getter RM pode
continuar a devolver full por cache; módulo carregado também não comprova o
estado. O ciclo runtime-PM perde o ganho, mas **não foi capturada a escrita
MMIO exata** que repõe os seletores. Não se atribui essa escrita a um processo,
ao GSP ou ao corte elétrico sem observação adicional. O D3hot transitório desta
sequência não isola a retenção num ciclo que permaneça em D3hot.

O sampler e o holder próprios ficaram descarregados, `power/control=auto` e
`d3cold_allowed=1`; D3cold voltou a ocorrer depois dos probes. Nenhum recurso de
tracing alheio foi removido. As políticas e a entrada normal foram preservadas;
next_entry foi consumido. A perda do estado e a correção CUDA após retoma foram
demonstradas neste boot. Nesse ponto ainda não tinha havido novo boot normal
depois do canário, nem s2idle com seletores full; os ensaios stock/s2idle da PR #51
qualificam a correção RTD3, não se transferem ao desbloqueio.

### Estado operacional, reprodução e trabalho restante

`prepare.py status` separa preparação, inputs alterados/ausentes, módulos
carregados e estado runtime, sem consultar NVML ou acordar a GPU. Não anuncia
unlock ativo a partir de um manifesto ou getter; o estado atual fica
`not_measured` até haver medição delimitada. A amostra do kernel passou a usar
cursor do journal por invocação: uma amostra antiga não preenche lacunas da nova.
Essa alteração tem cobertura simulada; a captura física acima precedeu-a.

```sh
# Arranque held previamente preparado; arm só verifica/seleciona a entrada própria.
pkexec /usr/bin/python3 -I -B /CAMINHO/DO/REPO/scripts/benchmarks/ada-boot/prepare.py arm --variant held
# Depois do arranque a frio, apenas numa janela livre de inferência:
python3 scripts/benchmarks/ada-boot/compare-probes.py held-reserved --arms 1
pkexec /usr/bin/python3 -I -B /CAMINHO/DO/REPO/scripts/benchmarks/ada-boot/inspect-live.py --kernel-reader --release-hold
python3 scripts/benchmarks/ada-boot/compare-probes.py released-reserved --arms 1
# Discriminante D3hot preparado, ainda sem ensaio físico; exige OUTRO boot held:
pkexec /usr/bin/python3 -I -B /CAMINHO/DO/REPO/scripts/benchmarks/ada-boot/inspect-live.py --kernel-reader --release-hold --runtime-target D3hot
```

Usar labels novos em repetições; o coletor recusa sobrescrever raw. A remoção
do holder tem guardas de ownership/build-ID/carga, espera delimitada e só remove
a referência desta experiência. O caminho acima não é um comando de recuperação
genérico com inferência ativa. Falha de transação/estado incerto: preservar logs,
escolher a entrada normal e efetuar desligar/ligar na próxima janela autorizada;
não aplicar payload ao driver ativo nem recorrer a force-unload/reset PCI.

Raw privados em `local/px13-unlock-20261201/boot-<boot-id>/`:
`held-reserved/`, `held-release.jsonl`, `released-reserved/` e
`matched-held-release-conclusion.json`. Recibos registam hashes, comandos,
retornos e temperaturas. UUID, journals completos e comunicação privada não
entram no Git.

**Não adotado como default diário:** manter D0 conserva o desbloqueio mas tem
custo de repouso ainda não quantificado. Falta a estabilidade de uso/retoma
com o estado full e o regresso ao boot normal após este canário. Uma hipótese
restante é limitar temporariamente a D3hot, medir retenção e custo, conservando
rollback; requer novo arranque a frio, porque os seletores atuais já foram
perdidos. Não pode ser testada sem interromper a utilização/inferência atual.
Não foi feita atualização de BIOS, alteração de limites elétricos ou adoção de
nvdriver. A #50 conserva estas pendências; #47 continua concluída.

A opção D3hot limita-se à leitura de retenção: muda temporariamente
`d3cold_allowed=0`, liberta a referência própria, aguarda D3hot, lê os mesmos
sete registos após retoma e repõe 1 em finally, inclusive se a guarda bloquear
a libertação. Não conserva essa política para uso diário. Tem testes de
reposição e de janela de leitura; a sua execução física ainda está pendente.
Os 25 testes específicos Ada, Ruff, `sh -n` e a validação de estrutura passaram.
A suite integral anterior à adição dos dois testes D3hot passou 2211 testes,
38 skips; os gates finais ainda serão repetidos no commit/publicação.

## D3hot observado, repetição noutro boot e recuperação normal

Uma nova janela foi autorizada e coordenada com o TESY; leituras/inferência
terminadas e resultados selados antes de desligar. A janela inicialmente
estimada em oito minutos demorou cerca de quinze, incluindo os arranques e a
espera de arrefecimento. Foram enviados apenas os avisos de reserva e de
libertação dessa janela. Não se iniciou mais carga após a libertação.

O terceiro canário voltou a ter referência adquirida antes de NVIDIA e zero
runtime suspend inicial. **Dois braços completos passaram**: FP16/FP32
64,2350/63,8503 TF/s, TF32 32,1236/32,1222 e u4/s32 256,5071/256,4675.
O probe mma voltou a confirmar FP16/FP32 e BF16/FP32 em aproximadamente 64,1.
Todos os casos numéricos/GEMMs passaram sem divergências verificadas. É uma
reprodução independente do ganho noutro arranque, não uma extensão da janela
original do mesmo boot. Um ponto ocioso em D0/P8, utilização 0%, 2 MiB e 210 MHz
deu **2,18 W**; é uma leitura NVML pontual, não energia do portátil nem comparação
D3hot/D3cold.

O discriminante D3hot executou o caminho preparado acima. O cursor do journal
delimitou com sucesso as duas leituras do kernel. Com `d3cold_allowed=0` apenas
durante o teste, houve **D3hot/suspended real**, contador 77 ms na amostra que
confirmou o estado, seguido de resume. Os seletores globais mantiveram-se:
FEAT_PLM `ffffffff`, READOUT1 `0`, SS0 `88888888`, SS1 `8`; FECS continua parcial.
Isto **refuta que qualquer runtime suspend necessariamente apague o unlock**.
A retenção foi observada num único ciclo curto D3hot; não prova repouso longo,
s2idle ou throughput após vários ciclos. A política 1 foi restaurada em finally;
o D3cold seguinte fez perder de novo o estado, como esperado pela comparação
anterior. Não se fez reaplicação a quente.

Depois, um **arranque normal físico**, sem flags Ada nem qualquer dos três
auxiliares, confirmou b058 e repouso D3cold com política auto/1. Um braço completo
de recuperação passou: FP16/FP32 **32,2441 TF/s**, TF32 16,1231 e u4/s32 256,4618,
sem divergências; GEMMs e probe mma também passaram. Este é o retorno à baseline
diária com a correção RTD3, **não um novo ensaio do core oficial e1b9**; a entrada
oficial e o seu ensaio anterior continuam preservados. Os dois braços full
reproduziram os ganhos GEMM, com variação entre janelas; não se substitui a
comparação causal do mesmo boot por uma razão entre picos de boots diferentes.

### Candidato seguinte preparado, sem adoção diária

A variante `prepare.py --variant d3hot` cria entrada/imagem próprias
`sysworkspace-ada-d3hot-20261202`, **269174574 bytes**, conteúdo/assinaturas/pins
verificados. Ainda não foi armada. O hook exato escreve apenas o controlo nativo
`d3cold_allowed=0` da função alvo, antes do handoff, depois da mesma transação
autorizada; não carrega holder, não muda o orçamento e não executa payload em
resume. Combinação de flags incompatíveis ou política inicial inesperada aborta
antes da transação. O default e as imagens anteriores são conservados.

O objetivo do próximo ensaio é verificar repouso D3hot repetido, seletores e
throughput após resume, gráficos e um ciclo s2idle com fixture de 6 GiB, depois
regresso ao arranque normal. `suspend-vram.py` reutiliza o binário de preservação
fixado da PR #51. O helper root confere kernel/driver/PCI/flags, descendência e
UID do controlador, e ausência de carga alheia; mantém o alarme RTC de terceiros
e exige respeito pelos inibidores. Só o filho próprio recebe SIGUSR1 via pidfd.
O sucesso requer delta BOOTTIME−MONOTONIC real e verificação do fixture, não só
retorno zero do comando. Isto está testado em simulação, **ainda sem s2idle físico
na variante D3hot**.

```sh
# Preparação concluída; os comandos seguintes ficam para janela reservada:
pkexec /usr/bin/python3 -I -B /CAMINHO/DO/REPO/scripts/benchmarks/ada-boot/prepare.py arm --variant d3hot
# Arranque a frio, conferir suspensão D3hot antes da primeira consulta NVML.
pkexec /usr/bin/python3 -I -B /CAMINHO/DO/REPO/scripts/benchmarks/ada-boot/inspect-live.py --kernel-reader
python3 scripts/benchmarks/ada-boot/compare-probes.py d3hot-compute --arms 2
python3 scripts/benchmarks/ada-boot/suspend-vram.py d3hot-s2idle
# Repetir seletores/probes depois da retoma e recuperar o arranque normal.
```

Raw adicional local: `held-d3hot-control/` e `d3hot-release.jsonl` do terceiro
canário, `normal-recovery/` e `normal-recovery-passive.json` do boot seguinte.
33 testes específicos Ada, Ruff e `sh -n` passaram. O erro inicial de criação
do diretório do novo boot no coletor foi corrigido antes de lançar qualquer
carga; labels existentes continuam a ser recusados, sem sobrescrita.

## Variante D3hot desde o arranque: ganho retido e retoma por corrigir

No canário seguinte, antes de qualquer consulta NVML, a GPU estava realmente
D3hot/suspended, contador 74340 ms, controlo auto, veto D3cold 0 e **sem holder**.
A leitura corrente manteve os seletores full. O primeiro braço completo passou:
FP16/FP32 **64,2342 TF/s**, TF32 32,1213 e u4/s32 256,4608, sem divergências.
Os seis GEMMs mediram, respetivamente, 30,728/30,795/48,261/48,521/41,440/41,648
TF/s para FP16/BF16 em 1024/4096/8192.

A observação passiva seguinte teve **60 amostras e 121,583 s inteiramente
D3hot/suspended**, com incremento de contador igual ao intervalo; zero consultas
NVML. Não foi uma sequência de despertar provocado pelo sampler. Os seletores
continuaram full após resume. Novo braço completo passou: FP16/FP32 62,5814,
TF32 32,1190, u4/s32 256,4402; GEMMs entre 30,683 e 48,735 TF/s conforme o caso,
zero divergências verificadas. A variação de clocks continua relevante; não se
substitui o par causal inicial do mesmo boot por uma seleção de picos.

### Separação da falha de retoma do desbloqueio

As primeiras chamadas de suspensão foram recusadas antes de entrar em s2idle:
check de utilizadores do systemctl root, autenticação interativa indisponível
na identidade reduzida e sessão PAM do próprio pkexec reconhecida como alheia.
Os fixtures foram libertados e verificados nesses preflights; **não contam como
ensaios físicos de suspensão**.

O helper passou a usar a
[API logind SuspendWithFlags](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.login1.html)
com **ROOT_CHECK_INHIBITORS=1**, sem SKIP_INHIBITORS, autenticação interativa
desativada depois de armar RTC e verificação de sessões. Permite apenas o UID
do controlador e a sessão root exata que o próprio pkexec criou, identificada
por GetSessionByPID; sessões root alheias são preservadas. O alarme só é usado
se estiver vazio e a limpeza só retira o valor próprio.

Houve depois entrada efetiva em s2idle, mas novo boot após intervenção do
proprietário. A descrição foi esclarecida: teclado aceso, ecrã preto e encerramento
forçado inicialmente em menos de 30 s. Por isso essas tentativas são
**inconclusivas quanto à retoma**, e não reinícios espontâneos demonstrados.
Eu deveria ter combinado o tempo de espera e recuperação antes da primeira
tentativa; o protocolo passou a pedir até 90 s após o teclado acender, com
verificação CLI antes de forçar o encerramento.

Na baseline normal b058, **sem auxiliar Ada e com D3cold permitido (1)**, o
controlo seguinte passou no mesmo boot: **23,255 s reais de suspensão**,
1610612736 palavras de 32 bits (6 GiB), **zero divergências**. O tamanho deixa
cerca de 2 GiB para driver/contexto/sessão; não limita a capacidade da GPU.

Nesse mesmo boot foi alterado temporariamente **apenas d3cold_allowed para 0**,
sem desbloqueio. A chamada entrou em s2idle; o proprietário deixou executar e
relatou ecrã preto com cursor `_` intermitente durante **cerca de dez minutos**,
seguido de encerramento forçado. O journal termina em `PM: suspend entry`, sem
retoma/recibo final do fixture. Isto impede adotar essa política para uso diário
nesta combinação, **sem atribuir a causa interna ao unlock**. As mensagens de
nvidia-suspend skipped e SYSTEMD_SLEEP_FREEZE_USER_SESSIONS=0 também constavam
do ensaio anterior bem-sucedido. Pstore e arquivo systemd-pstore estavam vazios;
não há stack de crash que identifique o ponto bloqueado.

A máquina regressou à baseline normal b058, GPU auto/1 e repouso D3cold, sem
flags Ada nem qualquer dos três auxiliares. Não foram interrompidos processos
TESY: o proprietário suspendeu as atividades dessa sessão. Os dois avisos de
reserva/libertação autorizados foram enviados; o último preservou explicitamente
a pausa manual. Não há autorização para voltar a contactar essa sessão.

### Recuperação e hipótese de correção em preparação

`prepare.py retire` verificou os hashes e retirou **as três entradas BLS próprias**
do menu por rename para `.conf.retired-sysworkspace`. Imagens, firmware, módulos,
fontes e raw foram conservados. Default, entrada oficial de recuperação e loader
RTD3 qualificado mantidos. A ação arm recusa recibos retirados. Os comandos arm
anteriores neste relatório são históricos, não uma recomendação de reativação.

O proprietário pediu que se investigasse a correção da retoma, em vez de tratar
o ganho como inviável. O estado efetivo é PreserveVideoMemoryAllocations=2,
UseKernelSuspendNotifiers=1 e EnableS0ixPowerManagement=1; este último vem de
`/etc/modprobe.d/nvidia-s0ix.conf`. O controlo normal continua válido com essas
opções e D3cold permitido. Não foram modificadas globalmente.

O [manual NVIDIA 620.73.04](https://download.nvidia.com/XFree86/Linux-x86_64/620.73.04/README/powermanagement.html)
documenta S0ix como opcional e o percurso de cópia/restauro de VRAM alternativo.
O código nv-reg.h define S0ix=0 independentemente da preservação automática e
dos notifiers. No open module, TemporaryFilePath vazio usa **shmem anónimo**;
não se presume um ficheiro normal em /tmp. O próximo candidato mantém
preservação=2/notifiers=1 e testa **apenas S0ix=0** num arranque separado, com
o mesmo core b058, antes de voltar a combinar com o desbloqueio. A seleção de
S0ix e transições de hardware estão em RM/GSP opaco nesta extração; documentação
e análise estática não demonstram uma correção física.

O outro percurso é computação com GPU acordada e suspensão inibida durante o
trabalho, restaurando depois a política normal. O ganho nesse estado foi medido;
a usabilidade e o ciclo completo ainda precisam de qualificação. A investigação
continua, a #50 permanece aberta e **não há ganho de inferência TESY alegado**.

## Resultado dos controlos S0ix=0 e procfs legacy (3 de dezembro)

Os dois candidatos seguintes mantiveram o core b058, kernel e driver exatos,
sem Ada, firmware novo ou alteração das opções diárias. A via S0ix=0 preservou
Preserve=2/Notifiers=1; a via legacy selecionou o par documentado
Preserve=1/Notifiers=0, manteve S0ix=1 e usou as unidades/script NVIDIA nativos.
Preserve=1 **preserva todas as alocações**, não reduz a cobertura VRAM.

| Percurso sem Ada | D3cold permitido=1 | Veto D3cold=0 temporário |
| --- | --- | --- |
| Notifiers, S0ix=1 | 23,255 s reais, 6 GiB verificados sem erros | Ecrã preto por cerca de 10 min; encerramento forçado |
| Notifiers, S0ix=0 | 20,228 s reais, 6 GiB verificados sem erros | Ecrã preto por pelo menos 90 s; encerramento forçado |
| Procfs legacy, S0ix=1 | 14,790 s reais, 6 GiB sem erros e conclusão nativa de resume; **falha USB/armazenamento**, descrita abaixo | Nova entrada s2idle; sem retoma nem recibo final; encerramento forçado |

Os controlos D3hot foram posteriores ao controlo normal em cada boot. A ordem
não foi contrabalançada: os resultados rejeitam a adoção das combinações, mas
não isolam um defeito interno nem excluem uma falha dependente do segundo ciclo.
Não se presume que o auxiliar Ada seja responsável por falhas sem Ada.
S0ix=0 e legacy foram retirados por rename das suas BLS e desabilitação apenas
das unidades próprias. Os ficheiros e recibos foram conservados. As três
entradas Ada anteriores continuam retiradas; nenhum candidato foi promovido.

`scripts/benchmarks/nvidia-s0ix/` reproduz preparação, inspeção, armamento de
um só boot e retirada por perfil. Não reconstrói initramfs nem altera os serviços
NVIDIA. Pina o módulo, preview modprobe, kernel, opções efetivas, unidades e
drop-ins, script e links nativos. Os manifestos privados e as guardas de cada
perfil são independentes. A identidade legacy revista foi
`ab28e06dc9082d1b96623b95f7a72af15165646d29898b37259b0e994fdd72e5`.
O estado `loaded_unqualified_legacy` comprova carregamento, não estabilidade.

O helper de suspensão esperou pela conclusão **fresca** de
`nvidia-resume.service` emitida pelo PID 1 antes de pedir verificação CUDA ou
restaurar a política temporária. A mensagem nativa foi conferida primeiro num
oneshot inofensivo; esse ensaio valida apenas o observador. O alarme legacy foi
45 s, com recuperação combinada após 90 s de ecrã preto. Nenhum inibidor alheio
foi ignorado nem houve reset/unload/rebind da GPU.

### A fotografia expôs uma falha de armazenamento adicional

O primeiro ciclo legacy passou **a verificação GPU**, mas o journal mostrou,
na mesma retoma, reset xHCI em `0000:c7:00.3`, desconexão do SanDisk Extreme
55AE (`0781:55ae`) na porta `6-1`, dispositivo offline e encerramento EXT4,
seguido de erros de I/O/journal. O SSD voltou a enumerar noutro nome de bloco
antes do segundo ensaio. Portanto o resultado não é um sucesso global da
plataforma. O recibo original do fixture foi conservado sem reescrita;
esta qualificação corrige a interpretação inicial limitada à VRAM.

A fotografia privada mostra `EXT4-fs (sda2): shut down requested (2)`.
O [código EXT4](https://github.com/torvalds/linux/blob/master/fs/ext4/ioctl.c)
emite essa mensagem ao executar o encerramento do filesystem; o valor 2 é
NOLOGFLUSH na [interface pública](https://github.com/torvalds/linux/blob/master/include/uapi/linux/ext4.h).
Não é uma instrução ao utilizador nem prova de defeito físico do SSD/GPU.
O proprietário confirmou que o cabo ficou ligado durante o ensaio e só o
retirou depois de ver a mensagem. Isso não explica a desconexão inicial,
documentada antes da fotografia e do segundo teste. Não se demonstrou ainda
se a causa está em USB/UAS, firmware, plataforma ou no candidato legacy.

A revisão retrospetiva dos journals dos controlos normal e S0ix=0 confirmou o
mesmo modelo de SSD montado, sem aquelas mensagens nos ciclos que retomaram.
Não atribui o bloqueio D3hot à desconexão do ciclo legacy, nem garante que os
tails perdidos nos encerramentos forçados não contivessem outros erros.
Não foram executadas reparações, fsck, remount ou escritas de teste no SSD.

O coletor foi corrigido para exigir também identidade dos dispositivos de
bloco físicos e ausência de erros selecionados no journal kernel **a partir de
cursor próprio**, além da retoma e VRAM. Desconexão, dispositivo desaparecido,
encerramento EXT4 ou erro de I/O tornam o ensaio falhado; uma falha registada
impede outra suspensão pelo controlador no mesmo boot. Journal indisponível
ou acima de 1 MiB deixa cobertura insuficiente e não aprova o teste. É cobertura
parcial, não uma verificação de integridade do filesystem. O coletor foi
executado apenas em modo de observação na recuperação; não houve nova suspensão.

### Recuperação e próximos discriminantes

O arranque diário seguinte recuperou Preserve=2/Notifiers=1/S0ix=1/DPM=3,
GPU auto/1, sem flags experimentais. Os seis casos numéricos CUDA passaram com
zero falhas. A sessão TESY recebeu exatamente os dois novos avisos autorizados,
reserva e libertação; ficou livre para retomar trabalho físico. As permissões
anteriores de comunicação não são renovadas por esta nota. Não há mais carga
GPU nem suspensão nesta janela.

A preservação do ganho durante trabalho ativo está demonstrada; a adoção
diária com D3hot e suspensão não está. Antes de novo ensaio físico: recuperar
e verificar o caminho USB sem modificar dados, guardar trabalho de todos os
consumidores, usar o coletor corrigido e testar repetição do controlo normal
antes de atribuir a D3hot uma falha do segundo ciclo. Um diagnóstico de callbacks
PM deve ser delimitado e preservar tracing alheio; não substituir estas lacunas
por mais uma alteração cega de opções. A #50 permanece aberta por estes
critérios; a #47 continua concluída.

Provas locais adicionais em `local/px13-unlock-20261201/`: recibos e raw dos
boots de cada perfil; `suspend-kernel-retrospective-20261203.json`, journals
kernel privados, `platform-health-readonly-proof-20261203.json` e recibos
`*-retire-20261203.txt`. A fotografia mantém-se no diretório privado original.
Os 41 testes Ada e 24 testes dos perfis de boot passaram, bem como Ruff.
O conjunto completo executou 2253 testes em 126,383 s, com 38 skips; a verificação
estrutural aprovou 887 ficheiros. Os hooks de publicação continuam obrigatórios.
As guardas de perda de armazenamento foram verificadas com regressões simuladas;
não se alega uma nova validação física dessa versão do coletor.

### Complemento REA sobre o RM distribuído

A chamada REA real incidiu sobre `nv-kernel.o_binary` da mesma árvore 620.73.04,
ELF x86-64 ET_REL de 19573912 bytes, SHA-256
`c8b97a974b05d6566d8c4f8aad48e9364ea34fdd6f242c23ad05c69fe1a70cbb`.
Evidence pai `ev_ff47acedcda1cabe4a22fc76f85dbdff32eb912a2ece0b628993b64f0d92bf52`;
resumo `ev_054d6be015b1a0cd467ed7692e9dbcd0d5a1b922b6c250e21238bb7afc59a318`.
A inspeção de exports não encontrou DYNSYM; isso não implica ausência de símbolos
estáticos. O layout opcional devolveu provider_unavailable porque
REA_PWNTOOLS_PYTHON não estava configurado. Não se instalou uma engine para
contornar essa limitação; bundle e respostas completos ficaram locais.

O complemento binutils delimitado identificou `rm_power_management` em
0x107750, `rm_transition_dynamic_power` em 0x1079f0 e
`rm_check_s0ix_regkey_and_platform_support` em 0x1067d0. Uma relocation liga a
leitura de EnableS0ixPowerManagement à comparação com 1 em 0x106816 e ao
resultado guardado no sistema; os percursos system/runtime alcançam
RmGcxPowerManagement, com rmapiEnter/LeaveRtd3PmPath no runtime.
São offsets ET_REL, não endereços carregados. Isto confirma o mecanismo de
seleção estática e a fronteira opaca, **não o ramo executado no bloqueio**,
nem uma escrita MMIO causal concreta. Raw e notas estão em
`local/px13-unlock-20261201/rea-rm-object-ug6sm6i9/`, sem sessão nativa ativa.

A continuação seguinte está em
[diagnóstico por estágios PM](2026-12-03-px13-suspend-stages.md): captura estática
privada, teste parcial devices e protocolo para isolar a repetição de ciclos.
É preparação/validação do instrumento; não ativa o desbloqueio no boot diário.
