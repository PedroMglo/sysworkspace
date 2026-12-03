# PX13: separar callbacks de dispositivos, repetição e s2idle

Continuação da [#50](https://github.com/PedroMglo/sysworkspace/issues/50), depois
da [PR #52](https://github.com/PedroMglo/sysworkspace/pull/52). O ganho Tensor
está medido e o código integrado; não está ativo no boot diário nem qualificado
para uso diário com suspensão. Esta ronda procura esclarecer o bloqueio antes
de voltar a combinar um candidato com o auxiliar Ada.

## Estado e pergunta

Mantêm-se kernel `7.3.6-200.fc44.x86_64`, Build ID
`5e01708db7500dec84d4fd9ba3d1be168095c012`, NVIDIA 620.73.04/b058 e a baseline
Preserve=2, Notifiers=1, S0ix=1, DPM=3, auto e D3cold permitido=1. Os controlos
anteriores foram sempre normal primeiro, D3hot depois. O segundo ciclo não foi
isolado como variável; o percurso legacy também perdeu o SSD USB no primeiro
ciclo, apesar da verificação VRAM passar.

Na preparação desta ronda, o SanDisk estava novamente montado EXT4 rw. O
journal registou recuperação concluída, e os contadores EXT4 expostos eram zero.
São observações, **não uma verificação de integridade**; não houve fsck, reparação,
escrita de teste ou mudança do mount. As consultas dos utilizadores do SSD
registaram PID, executável, nome e cwd, sem prompts, modelos ou ambiente.
O resultado físico desta ronda e a recuperação constam abaixo.

## Discriminante de menor custo

O kernel dispõe de `pm_test=devices`. No
[tag upstream v7.3.6](https://github.com/gregkh/linux/blob/v7.3.6/kernel/power/suspend.c#L489),
TEST_DEVICES é verificado depois de `dpm_suspend_start()` e antes de
`suspend_enter()`: executa prepare/suspend, depois resume/complete, mas salta
late/noirq e o laço s2idle. Alguns callbacks iniciais/finais de plataforma ainda
executam. Portanto, **não qualifica retoma S0ix nem garante preservar USB**.
Os headers/config/System.map Fedora exatos foram conferidos; a fonte C completa
Fedora não está instalada, pelo que a análise de controlo é upstream e não uma
reconciliação de todos os patches do RPM.

A mensagem `PM: suspend debug: Waiting for 5 second(s).` é genérica entre níveis.
A prova exige também seleção `[devices]` conferida, delay=5, boot/attempt
correntes, fases dpm_prepare/dpm_suspend/dpm_resume/dpm_complete completas,
console retomada, callbacks observados emparelhados sem erros, mensagem de saída,
contadores de falha sem incremento e conclusão fresca do serviço nativo.
O [código do PM core](https://github.com/gregkh/linux/blob/v7.3.6/drivers/base/power/main.c#L467)
regista erros de resume separadamente; retorno zero da chamada não basta.
`suspend_enter[1] end` aparece antes dos dispositivos e não prova retoma.

## Instrumento e guardas implementados

`scripts/benchmarks/ada-boot/pm-trace.py` cria apenas uma instância própria de
tracefs, com nome único e identidade conferida. Ativa três eventos estáticos:
device_pm_callback_start, device_pm_callback_end e suspend_resume. Pede 1024 KiB
por CPU, 24 CPUs, relógio boot e overwrite=0; raw limitado a 1 MiB. O kernel
revisto devolve exatamente 1027 no atributo; esse contrato é conferido antes de
qualquer teste PM. Regista hashes
dos formatos, estatísticas de todos os CPUs e perdas. Não cria eventos dinâmicos,
não altera o observador CPUFreq nem os controlos de tracing globais. A remoção
conserva recursos alheios e recusa um substituto com identidade diferente.

O contexto reporta falhas de configuração, leitura, perdas e limpeza; cobertura
só fica completa após remover a instância própria. A ação `admit` captura apenas
100 ms e limpa, sem suspensão, GPU ou escrita de política PM. O controlador
confere o SHA-256 revisto
`0b43cd26ddbbefd247c584ec4301fab9ad446cd1420605c48e2ded9099eb0975`
antes de carregar este código com privilégios.

`suspend-vram.py --pm-test-devices` seleciona um teste **parcial** explícito e
ativa a captura. As guardas exigem baseline diária sem Ada, AC/bateria suficiente,
ausência de workloads alheios, sessão autorizada e USB sem filesystems montados.
As partições NTFS via FUSE também são reconhecidas pelo dispositivo de origem;
o número virtual major/minor de FUSE não permite contornar essa guarda.
Na revisão da PR #53, a mesma lacuna foi corrigida para Btrfs: o mountinfo pode
ter major/minor anónimo e a origem pode nomear apenas um membro interno de um
filesystem com outro membro USB. A guarda lê os dispositivos de suporte em
[`/sys/fs/btrfs/UUID/devices`](https://btrfs.readthedocs.io/en/latest/ch-sysfs.html#uuid-devices),
sem abrir dados do disco. Se encontrar um membro USB num Btrfs montado,
bloqueia conservadoramente os targets Btrfs visíveis, pois sysfs é global e os
mounts podem estar noutro namespace. Metadados ausentes/incompletos também
reprovam a consulta. Não se afirma cobertura genérica de dispositivos compostos
por device-mapper ou de alterações concorrentes posteriores à observação.
Um SSD ocupado não é desmontado à força nem se encerram aplicações para obter
condições. O helper conserva RTC e inibidores alheios, usa logind com
ROOT_CHECK_INHIBITORS e só repõe os controlos próprios. Se outro agente alterar
pm_test, preserva a mudança e reprova o resultado. Falhas físicas registadas
impedem outro ciclo pelo controlador no mesmo boot, exigindo revisão/recuperação.

O fixture continua a verificar 6 GiB; não limita a capacidade da RTX a 6 GiB.
Um sucesso devices tem `devices_test_confirmed=true` e
`actual_suspend_confirmed=false`, além da verificação VRAM. A existência de
callbacks legitimamente omitidos não é considerada erro nem prova de culpa.
Fases ausentes/repetidas, pares incompletos ou perda de rasto impedem qualificação.

O [freezer](https://docs.kernel.org/power/freezing-of-tasks.html) congela leitores
userspace durante a suspensão. O [buffer ftrace](https://docs.kernel.org/trace/ftrace.html)
continua no kernel, mas uma instância privada comum é volátil: encerramento
forçado pode perder o rasto e mensagens ainda não persistidas. Não se atribui a
falha ao último evento de um rasto incompleto. Não se alteram pm_trace/RTC debug,
pm_async, flags S0ix/notifiers ou drivers nesta ronda.

## Reprodução e ordem da janela física

Estes comandos só avançam depois de reservar nova janela sem inferências TESY,
salvar trabalho e conferir que o SSD pode ser desmontado com segurança. A janela
anterior foi libertada e os dois avisos autorizados consumidos; esta preparação
não autoriza novo contacto com a sessão TESY. Os canários anteriores ficam
retirados. Nenhum comando abaixo arma Ada ou seleciona outro driver.

```sh
# Admissão do instrumento: só instância estática privada durante 100 ms.
pkexec /usr/bin/python3 -I -B /CAMINHO/DO/REPO/scripts/benchmarks/ada-boot/pm-trace.py admit

# Num arranque diário, primeiro o discriminante parcial de callbacks:
python3 -B scripts/benchmarks/ada-boot/suspend-vram.py devices-normal-01 --normal-s2idle-control --pm-test-devices
python3 -B scripts/benchmarks/ada-boot/suspend-vram.py devices-veto-01 --normal-d3hot-control --pm-test-devices

# Só se ambos regressarem, VRAM e saúde passarem, controlos repostos:
# Novo boot diário antes do par normal, e USB novamente desmontado em segurança.
python3 -B scripts/benchmarks/ada-boot/suspend-vram.py repeated-normal-01 --normal-s2idle-control --trace-callbacks
python3 -B scripts/benchmarks/ada-boot/suspend-vram.py repeated-normal-02 --normal-s2idle-control --trace-callbacks

# Contrabalançar a ordem depois de novo boot diário, dentro da janela:
python3 -B scripts/benchmarks/ada-boot/suspend-vram.py veto-first-01 --normal-d3hot-control --trace-callbacks
```

Cada comando tem label novo e recibo privado, usa o mesmo binário/6 GiB e deixa
de prosseguir ao primeiro resultado falhado ou cobertura insuficiente. Não se
misturam resultados devices com s2idle real. Registar AC, bateria, perfil,
parâmetros NVIDIA, PCI/política e identidade do boot antes/depois de cada braço.
Se uma fase nova não chegar a executar, fica NOT_RUN; não saltar diretamente
para mais uma opção do driver. A comparação de D3hot no primeiro ciclo precisa
de um boot fresco, não apenas outro label no mesmo boot.

O modo temporário devices é reposto para none; o veto D3cold temporário é reposto
para 1 depois da retoma confirmada. Se a operação nativa de suspensão continuar
sem conclusão confirmada, as duas escritas são adiadas para o boot de recuperação.
Não se tenta obter o lock PM nem mudar a política PCI durante uma operação
potencialmente bloqueada. A proteção anterior da retoma legacy também permanece.
Recuperação de bloqueio: aguardar o intervalo
combinado, verificar CLI quando possível e, se persistir, encerramento forçado e
boot diário. O reset recupera os controlos PM temporários; não apaga raw. Não
fazer force-unload, reset PCI, rebind ou reaplicar firmware a quente.

## Resultado físico e correção da capacidade

O proprietário reservou 20 minutos, com até três reinícios incluindo recuperação,
sem Ada e com dois avisos autorizados ao TESY. A confirmação de disponibilidade
chegou às 22:16:35 UTC; o prazo era 22:36:35 UTC. Foram usados um reinício e os
dois avisos. As duas partições USB foram desmontadas inicialmente, sem forçar,
depois de conferir identidade e ausência de utilizadores com privilégios root.

A primeira admissão nativa recusou readback diferente do tamanho pedido;
a instância foi removida e os controlos globais preservados. Uma segunda chamada,
sem relaxar a recusa, mediu **pedido 64 → readback 67**. O
[contrato ftrace](https://docs.kernel.org/trace/ftrace.html) documenta o
arredondamento interno; o readback não mede toda a alocação física/metadata.
A guarda foi corrigida para exigir o valor nativo medido neste Build ID,
registando pedido e efetivo separadamente. A admissão de 100 ms passou, mas não
produziu eventos PM: configuração e limpeza não certificam a capacidade durante
callbacks.

| Etapa | Observação | Qualificação |
| --- | --- | --- |
| `devices-normal-01`, boot `09edcf7f…` | Serviço nativo concluído; um marcador de entrada/espera/saída; sem tempo de sono real; nove contadores de falha zero e inalterados; dispositivos USB conservados; sem erros de kernel selecionados | **Não qualificado:** 2659 eventos descartados no trace |
| Limpeza desse ensaio | `pm_test=none`, D3cold permitido=1, instância própria removida; fixture próprio terminado normalmente | Controlo recuperado; verificação VRAM posterior não solicitada porque a cobertura falhou |
| Admissão da captura maior, revisão `0b43cd26…` | Pedido 1024 → readback 1027; três eventos, 24 estatísticas CPU, zero perdas, limpeza e sete controlos globais/lista de instâncias preservados | **Passou apenas a admissão**, sem callbacks durante os 100 ms |
| Repetição com captura maior, boot fresco `d7ec3323…` | Seis processos MCP com cwd no SSD; preparação recusou desmontar antes de qualquer escrita PM | **NOT_RUN**, processos e mounts preservados |
| Recuperação/libertação | Baseline diária 2/1/1/3, none, auto/1; mounts e opções originais recuperados no arranque; seis casos CUDA numéricos sem erros | TESY libertado às 22:33:01 UTC |

O primeiro trace conservou 346311 bytes, 1546 inícios, 1544 fins de callbacks e
13 eventos suspend_resume; não houve truncação do raw nem overrun, mas houve
**2659 dropped events** concentrados em dois CPUs. Fases e pares em falta são
compatíveis com essa perda; não identificam um driver culpado. O controlador
devolveu falha e bloqueou outra tentativa no mesmo boot. A captura candidata
passa a 1024 KiB/CPU; a ausência de perdas sob callbacks ainda precisa de
medição. O limite do raw
continua explícito e uma futura truncação também reprova o resultado.

O teste D3hot parcial, os dois ciclos normais e o D3hot primeiro num boot fresco
ficaram **NOT_RUN**. Este resultado não qualifica retoma S0ix, D3hot, conservação
do desbloqueio Tensor ou ganho de inferência. O código Ada continua retirado do
arranque diário, conforme a PR #52.

## SSD ocupado pelos MCP: continuação preparada

No boot de recuperação, `fuser -m` root identificou seis referências cwd no
repositório externo do TESY. A inspeção de metadados confirmou processos Node,
node_repl e chrome-devtools, descendentes do app-server Codex 0.173.0. Não eram
inferências; isso não permite encerrá-los nem presumir que pertencem exclusivamente
a esta sessão. Não foram enviados sinais, feito lazy-unmount ou alterado o cwd de
outro processo. Os dois mounts permaneceram acessíveis.

A configuração local dos MCP stdio não define cwd. A
[documentação oficial MCP](https://developers.openai.com/codex/mcp/) e a
[referência de configuração](https://developers.openai.com/codex/config-reference/)
suportam `mcp_servers.<id>.cwd` para o diretório inicial de um servidor stdio.
Isso descreve novos processos configurados; não demonstra migração dos já
existentes nem controlo dos processos embutidos/injetados do cliente. Não se
alterou a configuração global nem reiniciaram servidores durante o trabalho TESY.

Para a próxima janela, concluir normalmente as sessões que retêm o SSD e iniciar
o controlador pelo checkout interno. Se o cliente continuar a reter referências,
executar o protocolo numa sessão de terminal interna, depois de fechar o cliente
de forma normal. Conferir novamente todos os utilizadores como root e desmontar
apenas com `umount` normal; qualquer referência ou falha conserva o bloqueio.
Reservar uma nova janela e novos avisos TESY antes de avançar. A janela desta
ronda terminou; os restantes reinícios autorizados não são uma reserva permanente.

## Verificação do código e conservação

As fixtures recusam dependências em paths do anfitrião. Ruff e whitespace passaram;
`scripts/check.py` aprovou 890 ficheiros. A suite completa final passou 2283 testes
em 131,383 s, com 38 skips. Os 11 testes de estágios, incluindo as regressões
Btrfs acrescentadas na revisão, passaram. Uma consulta
nativa, somente de metadados, reconheceu os dois mounts USB reais e não rejeitou
por engano o Btrfs interno isolado. Não houve novo ensaio PM nesta revisão.
O observador CPUFreq da #47 não foi alterado: esta
captura usa somente eventos estáticos numa instância própria.

Raw/recibos ficam em `local/px13-unlock-20261201/`, internos,
privados, T2 com revisão em 14 dias e sem eliminação automática. Fontes do driver,
firmware e artefactos de recuperação protegidos mantêm-se conservados.

A [ronda seguinte de callbacks e USB](2026-12-03-px13-usb-s2idle.md) qualificou
ambos os parciais, comparou primeiros ciclos reais com/sem SanDisk e distinguiu
tempo no laço s2idle de congelamento do relógio. O limite de texto do coletor
passou a 4 MiB nessa continuação; os resultados acima conservam a revisão e os
limites efetivamente usados nesta ronda anterior.
