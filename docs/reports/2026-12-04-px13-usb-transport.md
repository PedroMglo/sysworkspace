# PX13: controlo UAS → BOT → UAS em arranques frescos

Continuação da [#50](https://github.com/PedroMglo/sysworkspace/issues/50) e do
[ensaio anterior de s2idle/USB](2026-12-03-px13-usb-s2idle.md). Os três braços
passaram. A desconexão anterior **não se reproduziu em UAS**, antes nem depois
de BOT. Não se demonstrou vantagem de estabilidade por mudar o transporte;
**BOT não foi adotado**. O sistema regressou a UAS e à configuração diária.
Isto não qualifica D3hot nem o desbloqueio Tensor para uso diário.

## Condições e implementação

Cada braço começou num arranque diário fresco e executou um único s2idle real,
sem Ada, com o mesmo fixture de 6 GiB. Kernel `7.3.6-200.fc44.x86_64`, Build ID
`5e01708db7500dec84d4fd9ba3d1be168095c012`; NVIDIA 620.73.04, núcleo b058,
Preserve=2, Notifiers=1, S0ix=1, DPM=3, auto e D3cold permitido=1. AC=1,
bateria 90/90/91% e platform_profile=performance nos preflights. Não se mediram
consumo, temperaturas ou inferência; o perfil não foi amostrado continuamente.

O SanDisk `0781:55ae` e a YubiKey permaneceram na mesma porta/cabo. O SSD manteve
10000, persist=1, control=on e USB_QUIRK_NO_LPM=0x400 nos três preflights.
Root verificou os utilizadores e desmontou normalmente as duas partições antes
de cada ciclo. Os guards não encontraram cargas concorrentes. Nenhuma aplicação
ou serviço alheio foi terminado. As referências cwd inicialmente presentes no
SSD foram encerradas pelo primeiro reboot normal, com os mounts ainda presentes
durante esse shutdown; só depois se desmontou para o primeiro ensaio PM.

O novo helper [usb-transport-boot.py](../../scripts/benchmarks/usb-transport-boot.py)
preparou uma entrada BLS própria, reutilizando o kernel/initramfs diários. Não
construiu imagem, instalou pacote, alterou driver NVIDIA ou configuração global
de modprobe. A única opção acrescentada, apenas no arranque B, foi
`usb-storage.quirks=0781:55ae:u`. O driver observado passou de uas para
usb-storage e voltou a uas em A2. usbcore.quirks permaneceu vazio, conservando
o NO_LPM embutido. A hipótese e as fontes primárias estão no relatório anterior.

O helper conserva o default normal, seleções de arranque alheias e os ficheiros
existentes. Fixa hashes das fontes e dos inputs de boot antes de armar a seleção
uma vez. A retirada verifica o conteúdo próprio e renomeia a entrada, guardando
recibos. Não reinicia nem suspende por si próprio. Identidade usada nesta ronda:
`3912904fc4e90db808f76018c9fa3720976eeb67c9ddfcb982d1eb656a86326d`.

O proprietário autorizou cerca de 35 minutos e até quatro reinícios incluindo
recuperação, depois desativou o TESY e proibiu contactos com essa sessão.
**Não se enviou qualquer aviso TESY nesta ronda.** A referência da janela foi
23:55:30 UTC de 3 de dezembro. Um pedido pendente de autenticação para I/O foi
cancelado; anunciou-se margem adicional para concluir apenas recuperação/A2,
mantendo o âmbito e o limite de boots. A recuperação terminou cerca das 00:34:52,
aproximadamente quatro minutos além da estimativa inicial. A revisão do prazo
local foi uma estimativa operacional, não uma extensão expressa pelo proprietário.
Foram usados três reinícios; não houve encerramento forçado.

## Resultados

| Braço | Transporte | Resultado | BOOTTIME−MONOTONIC | Pares de callbacks | Raw |
| --- | --- | --- | --- | --- | --- |
| A, `r3-a-01` | UAS | Passou | 23,317513 s | 3147 | 707839 bytes |
| B, `r3-b-01` | BOT | Passou | 23,092452 s | 3141 | 706650 bytes |
| A2, `r3-a2-01` | UAS | Passou | 21,996537 s | 3145 | 707607 bytes |

Nos três braços: serviço nativo concluído, callbacks completos/sem erros,
contadores PM inalterados, saúde de dispositivos aprovada, nenhuma desconexão
selecionada pelo instrumento e 6 GiB verificados sem divergências. Os três
traces têm cobertura completa, zero perdas e instâncias próprias removidas.
O coletor é o `22601d07…` já admitido na PR #54; kernel/instrumento não mudaram,
pelo que não se repetiu a admissão de rotina. A cobertura de saúde observa
identidade de blocos e erros selecionados, não certifica integridade de filesystem.

Os readouts FCH S0ix anteriores eram zero nos três boots. Os posteriores foram
23,058441 / 22,831024 / 21,749145 s, convertendo o campo Residency Time de
microssegundos conforme o fonte upstream já citado. São leituras de residência
de hardware distintas da diferença entre relógios e do laço machine_suspend.
pm_wakeup_irq terminou em 9, ACPI partilhado, nos três braços aprovados.
GPE10 aumentou 18/26/24 entre as amostras, cujos intervalos também incluem
atividade fora do ciclo. **Isto não atribui a origem do wakeup nem prova defeito
do IRQ/GPE.** Os valores não foram repostos nem foram desativadas fontes de wakeup.

Uma observação BOT e duas UAS saudáveis não estimam uma taxa de falha, não
excluem intermitência e não identificam a causa da desconexão anterior. A ordem
A–B–A também não separa todo o estado retido pelo periférico/firmware. O ensaio
anterior sem SSD foi precedido de um ciclo físico de alimentação desse periférico;
isso permanece um fator possível, sem atribuição causal demonstrada.

## Custo de I/O: não medido

Preparou-se uma leitura direta de 256 MiB para /dev/null, com aquecimento e três
amostras, sem escrita no SSD. O pedido continuou pendente no mecanismo local de
autenticação; nenhum dd iniciou. Cancelou-se apenas esse pkexec próprio, com
identidade/parentesco e pidfd verificados, antes de regressar a UAS. Resultado
**NOT_RUN**. Não se executou o braço I/O UAS sem o par BOT e não há números de
débito, custo de BOT ou ganho de inferência a publicar.

## Reprodução e recuperação

Exigem reserva física, baseline exata revista e SSD desmontado sem forçar.
O helper é deliberadamente específico deste diagnóstico e recusa reutilizar o
estado já preparado/retirado. Não apagar os recibos para repetir; outra campanha
precisa de identidade própria e revisão dos inputs. No estado inicial limpo:

```sh
python3 scripts/benchmarks/usb-transport-boot.py identity
pkexec /usr/bin/python3 -I -B scripts/benchmarks/usb-transport-boot.py prepare --reviewed-sources-sha256 HASH_REVISTO
# A: boot normal fresco, confirmar uas/parâmetro vazio, desmontar e medir.
python3 -B scripts/benchmarks/ada-boot/suspend-vram.py LABEL_A --normal-s2idle-control --trace-callbacks
pkexec /usr/bin/python3 -I -B scripts/benchmarks/usb-transport-boot.py arm
# B: reboot nativo autorizado, conservando inibidores; confirmar usb-storage,
# argumento único, 10000/persist=1/control=on/NO_LPM; desmontar e medir com LABEL_B.
# A2: reboot normal fresco, confirmar uas/parâmetro vazio; desmontar e medir.
pkexec /usr/bin/python3 -I -B scripts/benchmarks/usb-transport-boot.py disarm
pkexec /usr/bin/python3 -I -B scripts/benchmarks/usb-transport-boot.py retire
```

O default GRUB foi preservado, a seleção própria consumida/desarmada e a entrada
BOT renomeada `.conf.retired-sysworkspace`. Os recibos root permanecem em
`/var/lib/sysworkspace-usb-transport-test/`; não se apagaram ficheiros.
As duas partições foram repostas com UUID, tipo e opções originais. A restauração
inicial parou quando encontrou ausente o diretório temporário GAMING, depois de
restaurar ext4 e retirar BOT; UDisks recriou o mount normal e a verificação final
confirmou ambos exatamente. Não houve fsck, reparação ou benchmark de escrita.

Baseline final none/auto/1, UAS sem argumento USB, sem Ada. Seis casos numéricos
FP16/BF16 CUDA passaram, todos com failures=0. O inibidor próprio terminou.
Os raw, recibos, leituras PMC/GPE, identidade detalhada e comandos locais ficam em
`local/px13-unlock-20261201/`, internos/privados, T2 com revisão em 14 dias e
sem eliminação automática. Não foram alterados código, runtime ou dados TESY.

## Decisão e pendências

Conserva-se UAS. Não há melhoria de desempenho ou estabilidade atribuída a BOT.
O mecanismo de seleção/recuperação está implementado e medido, sem adoção da
configuração candidata. A #47 mantém a conclusão independente do instrumento
CPUFreq; não se repetiu a sua validação nem se alterou o observador.

A #50 continua aberta: a causa intermitente USB e o controlo D3hot como primeira
suspensão de um boot fresco ainda não estão resolvidos. Esse controlo é sem Ada;
mesmo que passe, não certifica sozinho retenção de permissões Tensor ou estabilidade
do desbloqueio. No final da comparação UAS/BOT/UAS, acrescentar um boot de
teste e outro de recuperação excederia os quatro reinícios dessa reserva.

## Janela seguinte para D3hot primeiro

O proprietário autorizou uma nova janela de cerca de 20 minutos, com até dois
reinícios incluindo recuperação e sem contactos com o TESY. A reserva local
ficou delimitada entre 00h39m37s e 00h59m37s UTC de 4 de dezembro de 2026.
O primeiro reboot normal foi pedido às 00h42m54s, depois da publicação do commit
R3. O preflight só foi executado às 01h01m57s e recusou a admissão por prazo
expirado, antes de configurar tracing, reservar VRAM ou alterar D3cold.
O controlo D3hot primeiro ficou **NOT_RUN**.

O boot devolvido foi conferido separadamente para concluir a recuperação.
Kernel, núcleo NVIDIA e parâmetros mantinham a baseline diária revista,
pm_test=none, auto, D3cold permitido=1, UAS e parâmetros de quirks vazios.
O journal acessível desse boot não continha entradas de suspensão. AC=1,
bateria 91% e perfil performance foram observados na conferência.
As duas partições já estavam montadas com UUID, tipo e opções originais.
Os seis casos numéricos CUDA FP16/BF16 passaram com failures=0 e max_abs=0.
O inibidor temporário terminou com a verificação.

Foi utilizado um dos dois reinícios autorizados. A recuperação ficou confirmada
no boot normal devolvido, sem necessidade do segundo reinício. A reserva foi
encerrada, com zero mensagens TESY. A captura e os recibos desta conferência
permanecem no mesmo diretório privado. Esta ronda acrescenta a confirmação de
recuperação e deixa pendente o ensaio D3hot primeiro, que requer nova janela de
disponibilidade e confirmação da condição de primeira suspensão.

Os dez testes específicos cobrem seleção de boot, inputs ambíguos, configuração
alheia, retirada por hash e preservação do default. Suite completa: 2293 testes
em 128,381 s, 38 skips; estrutura, Ruff e diff sem erros. Hooks, assinatura e CI
são registados na PR associada a este relatório.

## Resultado final do controlo D3hot como primeira suspensão

Em 4 de dezembro o proprietário voltou a disponibilizar a máquina. O journal
do arranque diário iniciado às 00h43 UTC ainda não continha qualquer entrada
em suspensão. Foi possível usar esse mesmo arranque. O preflight confirmou AC,
bateria a 91%, perfil performance, GPU livre, o núcleo NVIDIA b058 e o auxiliar
Ada ausente. As duas partições SanDisk em UAS foram desmontadas sem forçar
depois da verificação de utilizadores. O controlador registou em disco a reserva
de 6 442 450 944 bytes de VRAM antes de pedir a suspensão.

**A primeira retoma falhou e o proprietário teve de forçar o desligamento.**
O controlador usou a opção `--normal-d3hot-control --trace-callbacks` no
`suspend-vram.py` deste relatório. Neste percurso, o pedido de suspensão segue
a preparação da instância privada e a escrita de `0` em `d3cold_allowed`.
O kernel registou a entrada em s2idle às 01h36m02,842508s UTC e a conclusão
de sync dos sistemas de ficheiros às 01h36m02,874529s. O journal desse boot
termina aí. O serviço de arquivo pstore encontrou o diretório vazio no arranque
seguinte. Faltam o readback do estado PCI durante o ciclo, a conclusão nativa,
o trace de callbacks e a verificação de VRAM após retoma. A cobertura, a perda
de eventos e a limpeza da instância nesse boot ficaram por verificar. O tempo
até ao boot seguinte também inclui a intervenção manual.

A falha ocorreu sem Ada e na primeira suspensão. Portanto, tanto o auxiliar
como um ciclo de suspensão anterior são dispensáveis para observar este sintoma
nesta configuração. Os registos disponíveis deixam por localizar a fase do
bloqueio. A última linha de sync também ocorre em suspensões normais. A causa
interna e a relação com a desconexão USB observada noutro boot ficam em aberto.

No arranque seguinte, com o mesmo kernel e NVIDIA 620.73.04, a política diária
voltou a `auto`, `d3cold_allowed=1` e `pm_test=none`. Ada estava ausente.
O SanDisk voltou a UAS e ambos os volumes recuperaram os UUID, tipos e opções
originais. A verificação numérica CUDA nesse novo boot passou os seis casos
FP16/BF16 com `failures=0` e `max_abs=0`. Os dados privados do ensaio,
incluindo o último journal e o recibo de recuperação, ficaram no diretório local
indicado acima. Houve um encerramento forçado comunicado pelo proprietário,
zero reinícios pedidos pelo agente nesta janela e zero contactos com o TESY.

**Decisão de utilização diária.** Rejeita-se manter o veto a D3cold para
conservar o desbloqueio Tensor neste par kernel/driver. O ganho experimental
em GEMM continua documentado. Faltam um percurso de retoma fiável e uma medição
fim a fim de inferência. A correção RTD3 adotada e a recuperação oficial têm
validação própria. Outro ensaio físico desta falha só acrescentaria evidência
se pudesse distinguir a fase que o journal e a captura volátil perderam.
Ver [investigação do anfitrião](2026-12-01-px13.md) e
[medições Tensor](2026-12-01-px13-ada-experiment.md).
