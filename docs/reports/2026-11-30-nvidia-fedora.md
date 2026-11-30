# NVIDIA no Fedora: gaming primeiro, investigação Ada e TESY depois

Investigação em 30-11-2026. Esta entrega cruza código upstream com observações
anteriores da estação; não é um ensaio executado no portátil. O executor desta
sessão não tem acesso à RTX, ao Fedora instalado, à YubiKey ou ao boot real.

**Conclusão:** a RTX 4060 Laptop deste ASUS tem ID `10de:28a0`, já admitido como
experimental pelo gpu-unlock-ada. Não é necessário inventar um novo PCI ID nem
alargar a allowlist. Existe um relato físico para esse ID, mas falta validar a
combinação ASUS/VBIOS/driver/kernel e medir ganhos reais. O nvdriver tem lacunas
na implementação Ada/GSP que impedem tratá-lo como substituto pronto a usar.

## Fontes fixadas e alcance

| Fonte | Revisão analisada | Alcance |
| --- | --- | --- |
| [nvdriver](https://github.com/QuixiAI/nvdriver/tree/f002da37b2975830c6b7dabfac14ca219a631558) | `f002da37b2975830c6b7dabfac14ca219a631558` | Ada unlock, integração GSP, instalação, matriz de validação e issues |
| [gpu-unlock-ada](https://github.com/JustAResearcher/gpu-unlock-ada/tree/d28c485418c3d9d034cd4bac19200bc33dd3453b) | `d28c485418c3d9d034cd4bac19200bc33dd3453b` | Admissão AD107, transação, firmware, RPM/dracut, benchmarks, relatórios e testes offline |
| sysworkspace | `86cfbad8fdf096b62047eee9a49409246482bd8d` | Inventário e relatório GPU de 21-11, política global e helpers selecionados |

Esta é uma auditoria dirigida aos caminhos relevantes. Não foi revista linha a
linha a totalidade dos milhares de ficheiros do nvdriver. Firmware proprietário,
ABI de kernel, CUDA e desempenho físico não foram validados neste executor.

## O que sabemos da estação

Dados **observados em 21-11-2026**, a confirmar no próximo ensaio:

| Componente | Estado documentado | Implicação |
| --- | --- | --- |
| Máquina | ASUS ProArt PX13 HN7306WV, Ryzen AI 9 HX 370, 32 GiB LPDDR5 | Orçamento térmico/energético partilhado; não importar resultados de desktop |
| GPU | AD107M RTX 4060 Laptop, `10de:28a0`, 24 SM, CC 8.9, 8188 MiB | O ID exato já está na admissão experimental upstream |
| Driver / kernel | NVIDIA **open** 620.70.06, kernel 7.3.4-200.fc44.x86_64 | Open NVIDIA continua a ser o driver oficial; não confundir com nvdriver ou Nouveau |
| Firmware / boot | BIOS 316, GRUB, Secure Boot desativado naquele inventário | Estado datado; assinatura e boot atual exigem nova leitura |
| Desktop | Hyprland/Wayland, painel Radeon 890M, 2880×1800 a 60 Hz | Confirmar offload de cada jogo e percurso do monitor externo |
| CPU | Limite de 2 GHz observado em AC | Candidato importante para FPS/frametimes; causa e estado atual não confirmados |
| GPU power | Ceiling 65 W em repouso, nominal 55 W, intervalo reportado 5–95 W; campo legado N/A | N/A não significa potência ilimitada; orçamento varia com política/firmware |
| PCIe | Gen4 ×8 sob carga, H→D 13,43 e D→H 13,51 GB/s | Gen1 em repouso foi power saving; não é prova de barramento preso |
| BAR1 | **8 GiB já mapeados** | A alegação de desbloquear BAR1 não representa um ganho novo nesta baseline |
| Memória / FP32 | 231,3 GB/s de tráfego lógico; SGEMM pedantic 8,40 TFLOP/s | Baselines curtas, não benchmarks FP16/BF16 Tensor Core |

Referências internas: [inventário](2026-11-21-fedora/01-system-inventory.md),
[GPU/PCIe](2026-11-21-fedora/04-gpu-performance.md). nvidia-powerd ativo no
inventário não prova Dynamic Boost efetivo. A documentação do driver explica que
o daemon também pode ajustar `scaling_max_freq`; um teto de CPU baixo pode ser
consequência da política partilhada, além de outras possíveis fontes.

## Compatibilidade AD107: correção da avaliação anterior

`kernel/gpu_unlock/arch_610.h` define `GU_AD107_RTX_4060_LAPTOP=0x28a0`.
`main.c` associa esse ID a `ad107_experimental` e exige endereço PCI completo;
`targets=all` não seleciona este caminho. A admissão já existe nesta revisão.

O [relatório 28a0](https://github.com/JustAResearcher/gpu-unlock-ada/blob/d28c485418c3d9d034cd4bac19200bc33dd3453b/docs/ada-28a0-report.md)
documenta uma transação numa RTX 4060 Laptop Max-Q, kernel CachyOS 7.3.0 e driver
615.78.08. Os seletores e o getter RM indicaram full rate; validação GEMM passou.
Faltam uma baseline stock da mesma placa e reprodução a frio. O próprio runner
teve nesse ensaio uma adaptação para power.limit=N/A; o código atual já aceita
N/A explicitamente e tem teste para esse contrato. Não repetir o bypass antigo.

Há evidência adicional para o **mesmo ID 28a0** no
[issue 29](https://github.com/JustAResearcher/gpu-unlock-ada/issues/29): o operador
reporta FP16/FP32 de 29,114 para 57,996 TFLOP/s e TF32/FP32 de 16,308 para
32,488 TFLOP/s, com INT4 praticamente inalterado. São pares do mesmo GPU,
driver e cubin; clocks e potência não foram fixados e o desktop estava ativo.
O mantenedor confirmou no comentário que o ID foi admitido na main pela PR 31
e distinguiu estes números do relatório versionado, que só tem unlocked.
O [issue 52](https://github.com/JustAResearcher/gpu-unlock-ada/issues/52) contém
outro relato 28a0, incluindo logs e validação numérica, em Arch/NVIDIA 580.178.04.
Estes relatos reforçam a viabilidade móvel; não identificam o PX13 nem provam
gaming, estabilidade prolongada, suspensão ou runtime D3 no ASUS.

O [issue 106](https://github.com/JustAResearcher/gpu-unlock-ada/issues/106)
acrescenta comparação stock/unlocked para **28e0**, num Lenovo: cerca de 1,9× em
alguns GEMMs, 10 minutos de carga e 1,29× num treino SmolVLA. É evidência de
outro ID/portátil, não uma previsão para este ASUS de menor orçamento.

O relato desktop [2882](https://github.com/JustAResearcher/gpu-unlock-ada/blob/d28c485418c3d9d034cd4bac19200bc33dd3453b/docs/ada-2882-report.md)
é Fedora 44, mas não cobre por si só o hardware móvel. As três evidências
complementam-se; nenhuma qualifica a combinação local 28a0/620.70.06/7.3.4.

## Achados técnicos e ações

| ID | Achado e evidência | Ação concreta |
| --- | --- | --- |
| NV-01 | Três literais MMIO de Ada divergem entre os projetos; tabela abaixo | Bloquear adoção do unlock nvdriver até revisão com headers oficiais e análise binária; não substituir offsets por tentativa |
| NV-02 | `is_bad_read()` do nvdriver rejeita `0xffffffff`, inclusive ao ler o PLM; esse valor é um estado de permissões aberto no relato upstream | Rever semântica por registo; não considerar todos os all-ones equivalentes a falha de barramento |
| NV-03 | O helper nvdriver apenas testa PLM e escreve seletores; não contém a cadeia de firmware usada nos ensaios físicos gpu-unlock-ada | Não transferir a evidência de um projeto para o outro; PLM fechado não é resolvido só com o parâmetro de módulo |
| NV-04 | `boot_gsp_rm()` chama `execute_gsp_boot()` com arrays CPU antes de copiar cmdq para DMA; msgq também é uma alocação distinta | Resolver transporte TX/RX e coerência antes de bring-up Ada. [Issue #4](https://github.com/QuixiAI/nvdriver/issues/4) descreve o problema e reprodução offline; a ordem continua nesta revisão |
| NV-05 | A matriz nvdriver marca Ada como emulado/offline; os benchmarks V100 usam outra arquitetura e incluem clocks HBM diferentes | Nenhuma previsão numérica para Ada, Vulkan, DLSS ou este portátil |
| GU-01 | Código já admite 28a0; o relatório versionado só tem unlocked e o issue 29 acrescenta um par stock/unlocked sem clocks/potência fixados | Executar baseline local e canário exato; não ampliar allowlist nem anunciar suporte ASUS antes disso |
| GU-02 | O Quick Start Fedora usa `grubby --update-kernel=ALL`; instalação RPM pode reconstruir initramfs de vários kernels | Para o primeiro ensaio preparar entrada/imagem separadas e verificadas; preservar um arranque stock independente |
| GU-03 | Remover AC de um portátil com bateria não prova remoção de alimentação da dGPU | Documentar estado inicial e registos; não inferir cold power cycle, nem mexer fisicamente na bateria como atalho |
| HOST-01 | BAR1 completo e Gen4 ×8 já foram medidos | Evitar tuning ReBAR/PCIe sem regressão nova e reproduzível |
| HOST-02 | CPU limitada a 2 GHz e budget móvel dinâmico | Identificar controlador/precedência e medir sob jogo antes de alterar limites |

Comparação reproduzível de literais, **não prova de inexistência de aliases**:

| Registo | nvdriver `ada_tensor_unlock.rs` | gpu-unlock-ada `gfw_eval.h` |
| --- | --- | --- |
| SS0 | `0x00419a00` | `0x0082381c` |
| SS1 | `0x00419a04` | `0x00823820` |
| FEAT PLM | `0x00118040` | `0x00823804` |

O [relatório físico 4090](https://github.com/JustAResearcher/gpu-unlock-ada/blob/d28c485418c3d9d034cd4bac19200bc33dd3453b/rtx4090-register-report.md)
corrobora os endereços do segundo projeto e inclui o effective readout em
`0x00823818`. Os mocks nvdriver inicializam os próprios offsets do código e
podem passar sem provar que esses endereços correspondem ao hardware. Não foi
feito um patch de MMIO sem a análise exigida pelas instruções do projeto.

## Ordem de execução: gaming no Fedora

1. **Baseline do driver oficial.** Atualizar a observação da GPU/driver, CPU,
   AC/perfil e estado de suspensão; registar renderer Vulkan do jogo real,
   versão de Proton/DXVK/vkd3d-proton e extensão NVIDIA se o launcher for Flatpak.
   Reutilizar a seleção dinâmica do `nvidia-run` existente. Confirmar localmente
   como cada launcher transmite o ambiente; não forçar a GPU do compositor.
2. **Eliminar limitações demonstradas.** Investigar os 2 GHz, Dynamic Boost e
   precedência de perfis; uma alteração de cada vez, com plano/recuperação
   sysworkspace. Medir no painel interno e no monitor externo real, incluindo
   percurso via dock. Não ativar flags globais por receita.
3. **Teste de jogos.** Escolher um jogo Vulkan e um DX12/Proton com benchmark
   repetível. Fixar versão, cena, resolução, preset, DLSS e alimentação. Aquecer,
   executar pelo menos cinco passagens e guardar frametimes, FPS mediano, p95/p99
   de frametime, VRAM, clocks, potência e temperatura. Fazer pares ABBA quando
   praticável. Não misturar FPS gerados com FPS renderizados/latência.
4. **DLSS e compatibilidade.** Verificar disponibilidade no jogo e integração
   NVAPI do Proton; DLSS suportado não depende deste unlock. O ganho do tensor
   path em CUDA não prevê mais FPS ou DLSS mais rápido. Para GTA Online, rever
   anticheat antes de qualquer migração: a Rockstar informa que BattlEye não
   é suportado no Steam Deck; é uma limitação distinta do driver gráfico.
5. **Só depois, ensaio seletivo gpu-unlock-ada.** Build offline com fontes e
   assets fixados; `make test-full` obrigatório com inputs reais antes de
   hardware. Compilar para o kernel exato, verificar firmware na imagem e ordem
   anterior ao NVIDIA. Primeiro arranque manual numa entrada separada, alvo PCI
   exato observado e `ad107_experimental=1`. Nada de unload/reset no desktop ativo.

Não instalar nvdriver juntamente com o unlock como primeira experiência: seriam
duas mudanças do caminho de kernel e não seria possível atribuir ganhos/falhas.
Uma entrada stock não é suficiente para restaurar estado elétrico/firmware
retido; falhas de DMA exigem procedimento próprio, não force-unload.

## IA e TESY: segunda fase

Na mesma placa e com o mesmo kernel/driver/perfil/binários, comparar stock e
unlocked em FP16/BF16 com acumulação FP32, TF32 e controlos FP32/INT8/INT4.
Validar resultados numéricos antes de aceitar throughput. Comparar clocks,
potência e energia por trabalho; não aumentar TGP para produzir um ganho.

Para TESY, fixar hash do modelo, revisão llama.cpp/backend, MXFP4, contexto,
slots, batch/ubatch e camadas GPU do perfil nominal real. Medir prefill e decode
separadamente, p50/p95 da latência/token, tráfego H↔D, espera CPU, memória máxima
e qualidade/correção. Identificar no profiler os kernels realmente usados:
MXFP4 no modelo não implica usar as instruções FP16/BF16 afetadas. Quantização,
residência, largura de banda e sincronização podem dominar o decode.

Não aumenta VRAM física. Não há evidência de mais largura de banda PCIe neste
ASUS, nem de eliminação de CPU WAIT. P2P CUDA multi-GPU e RDMA não são prioridades
para a configuração observada de uma única NVIDIA móvel.

## Ferramenta entregue e reprodução

`scripts/benchmarks/nvidia-experiment-preflight.py` é standalone e não pertence
ao deployment automático. Lê identidade PCI, tamanho de BAR1 sem expor endereços
físicos, perfis/frequências CPU, alimentação e saúde básica do kernel. Por
omissão não chama NVML/CUDA, não abre `/dev/nvidia*` e não executa comandos.
Leitura sysfs/proc continua a ser observação datada, não prova de estabilidade.

```sh
mkdir -p local/nvidia-experiment
python3 scripts/benchmarks/nvidia-experiment-preflight.py \
  > local/nvidia-experiment/preflight.json

# Opcional: uma consulta NVIDIA com timeout e verificação de identidade PCI.
# Pode acordar a dGPU; não executar se o driver já estiver bloqueado.
python3 scripts/benchmarks/nvidia-experiment-preflight.py --probe-driver \
  > local/nvidia-experiment/preflight-driver.json

# Comparação estática de fontes locais; não carrega código desses checkouts.
python3 scripts/benchmarks/nvidia-experiment-preflight.py \
  --nvdriver /caminho/nvdriver --gpu-unlock /caminho/gpu-unlock-ada \
  > local/nvidia-experiment/source-audit.json
```

Uma consulta que faz timeout não é repetida. Timeout de userspace não consegue
recuperar uma tarefa em estado D no kernel. `hardware_validated` permanece false;
exit status zero significa que a recolha produziu JSON, não aprovação de instalação.
As capturas não incluem UUID, serial, hostname, cmdline, EDID, credenciais ou
logs completos. São dados locais e ficam fora do Git.

## Validação desta entrega

- 12 testes próprios em fixtures temporárias: seleção PCI exata, filtragem,
  BAR1, CPU/AC, saúde desconhecida/oops/thread D, identidade NVIDIA por domínio,
  N/A, timeout sem retry e auditoria de fontes.
- gpu-unlock-ada: `python3 -m unittest discover -s tests -v` executou 30 testes,
  com 9 skips explícitos por assets/source NVIDIA ou decoder opcional ausentes.
  **Não equivale a `make test-full` nem qualifica hardware.**
- A auditoria dos checkouts reais reproduziu as três divergências e registou
  hashes SHA-256 dos dois ficheiros. Nenhum módulo foi compilado/carregado.
- A cópia local de sysworkspace é seletiva: acesso privado por Git indisponível;
  ficheiros lidos pelo conector e alterações preparadas sobre a árvore Git
  completa. A suite integral e `scripts/check.py` ficam para CI, sem alegar
  execução local completa.
- O CI encontrou `virtualenv==21.14.11` vulnerável a
  [PYSEC-2026-4402](https://osv.dev/vulnerability/PYSEC-2026-4402) no ambiente de
  scanners preexistente. O mínimo passou para 21.14.13 e o lock foi regenerado
  com hashes, alterando só a versão desse pacote. Não modifica o Python global
  nem instala ferramentas no anfitrião Fedora.

## Referências oficiais adicionais

- [NVIDIA 620.70.06: Dynamic Boost](https://download.nvidia.com/XFree86/Linux-x86_64/620.70.06/README/dynamicboost.html)
- [NVIDIA: DLSS/Reflex em Linux e Proton](https://docs.nvidia.com/datacenter/tesla/driver-installation-guide/latest/gaming.html)
- [Rockstar: GTA Online BattlEye FAQ](https://support.rockstargames.com/articles/1nenwhZlVrJY6CTFeSS2Fx/grand-theft-auto-online-battleye-faq)

Próxima execução local: atualizar preflight e baseline de jogos com o driver
oficial, investigar o orçamento CPU/GPU e só depois decidir o canário 28a0.
Falhas de boot, novos Xid, resultados numéricos incorretos ou regressões de
suspensão impedem adoção diária, mesmo com mais TFLOP/s num microbenchmark.
