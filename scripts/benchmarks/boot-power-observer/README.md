# Experiência de um arranque · CPUFreq e RTX 4060 Laptop

## Seguimento de 01-12-2026

A correção de escrita/limpeza de tracefs de `4dfdfd7` e o verificador de
`c700e7b` estão integrados nesta árvore. A assinatura do commit histórico foi
conferida. Não confundir o estado histórico de preparação descrito abaixo com
a validação posterior. [Resultados atuais, cobertura e limites](../../../docs/reports/2026-12-01-px13.md).

Foram revistos BTF/símbolos/tracepoints e admitidas as 11 sondas no kernel
7.3.6, Build ID `5e01708db7500dec84d4fd9ba3d1be168095c012`. O Build ID 7.3.4
continua admitido. A correção não remove a guarda para kernels desconhecidos.
`verify.py` confere os offsets do kernel em execução e testa a regressão de
abertura, escrita curta, cleanup e saturação do coletor de sessão.

`observe-session.py --seconds 240` reutiliza o instrumento, retém CPU 0/4,
termina em até 1800 s e limita a 20000 registos não terminais. Saturação termina
a janela com `truncated=true`/`dropped`, preservando `trace_end` e `end`.
`pid` no trace é o TID; conferir o TGID em `/proc/<tid>/status` para atribuir o
processo. Nenhum modo escreve limites CPUFreq ou perfis.

Executar o modo de sessão com a mesma cópia root-owned e hashes fixados usados
em `verify-live-cpu.py`: diretório novo privado diretamente em `/run`, copiar
apenas `trace_capture.py` e `observe-session.py`, confirmar os SHA-256 revistos
**depois de copiar** e executar `/usr/bin/python3 -I -B`. Redirecionar stdout
para um ficheiro privado do utilizador, com `umask 077`. Usar trap para remover
apenas essas duas cópias e o diretório criado. O `finally` remove a instância e
os probes próprios; conferir `cleaned=true`. Falha de cleanup requer inspeção,+nunca truncar `dynamic_events` ou remover grupos alheios.

O wrapper inicial saturou durante uma janela de carga e terminou com exceção;
esse raw permanece diagnóstico. A versão corrigida completou 240,180 s, com
11 sondas/filtros, zero overruns/linhas por interpretar, sem truncação e com
limpeza confirmada. Escritas reais de nvidia-powerd foram atribuídas nesta
sessão; a origem dos 2 GHz históricos continua indeterminada e tem a correção
de contexto do proprietário no relatório.

A atualização seletiva da instalação existente não cria novo `armed`, não
reinicia os daemons nem altera a unidade. Guardar os dois módulos anteriores
com hashes e proprietário root, instalar as fontes do commit assinado e
conferir os hashes finais. Repor ambas as cópias desse backup recupera a versão
anterior; a unidade deve estar inativa e o marcador ausente em ambos os casos.

A unidade está preparada na worktree. A instalação e o marcador de ativação dependem de autorização do proprietário. A captura usa o próximo arranque normal, dura até 480 s e termina cerca de 60 s depois da primeira deteção do Hyprland **da sessão pessoal**. O resultado fica num JSONL privado por boot.

## Ordem que foi verificada

No arranque de referência, `local-fs.target` ficou ativo a +9,386198 s. A primeira mensagem *Started* de PID 1 para `nvidia-powerd` surgiu a +9,678634 s, 292,436 ms depois. O daemon voltou a arrancar durante a sessão. O instante exato do seu primeiro *exec* já tinha sido substituído em `systemctl show`. A cronologia contém o início de `asusd`, do gestor com *linger*, de `greetd` e de `power-profiles-daemon`. Há **dois** compositores a considerar. As primeiras mensagens atribuídas aos executáveis Hyprland surgiram a +12,065989 s para o greeter e a +65,169344 s para a sessão pessoal. Cada mensagem demonstra que o respetivo executável já corria nesse instante. [Cronologia da estação](../../../local/otimizacao-20261121/boot/ordem.md)

O parser do systemd 259.10 recebeu os fragmentos, drop-ins e aliases efetivos numa raiz temporária. A ativação simulada colocou o observador na transação de `sysinit.target`, depois de `local-fs.target` e de `sys-kernel-tracing.mount`. Cada uma das cinco inversões individuais de `Before=` produziu um ciclo. Na ordem proposta passaram tanto a transação gráfica como a que inclui as ativações por hardware e login. As cinco relações colocam o observador antes de **nvidia-powerd, asusd, power-profiles-daemon, greetd e user@1000**. As duas últimas cobrem o caminho para o greeter e o caminho UWSM para a sessão, mesmo com *linger*. Os serviços podem arrancar entre si em paralelo. [Reprodução do grafo](order.md) · [Transações](../../../local/otimizacao-20261121/boot/ordem-parser.json) · [Unidades e sessão](../../../local/otimizacao-20261121/boot/ordem-sessao.json)

A unidade usa `Type=notify` e `NotifyAccess=main`. O observador escreve e descarrega da memória de utilizador a linha **`capture_ready`** no JSONL; só depois envia `READY=1`. O registo contém tempo monotónico em nanossegundos, relógio de boot, coberturas estática e dinâmica admitidas, filtros QoS ligados, primeiros tetos e estado da tentativa RTD3. `ready_notification_sent` documenta o envio. O `ActiveEnterTimestampMonotonic` que PID 1 atribuir ao observador confirma a aceitação. Comparar essa marca com o início de ativação, o início do processo principal e as primeiras mensagens das unidades nomeadas. Um marcador ausente, um timeout, uma unidade ignorada pela condição ou um job já iniciado deixam a precedência por demonstrar. O arranque pode prosseguir em caso de falha.

Num ensaio real com duas unidades descartáveis do gestor **de utilizador**, a segunda ficou em espera durante um atraso deliberado superior aos 293 ms. O gestor aceitou a notificação antes de iniciar o dependente. Este teste exercita a notificação pelo processo principal. A prova com PID 1 e os daemons reais virá do próximo boot. [Tempos do ensaio](../../../local/otimizacao-20261121/boot/barreira-notify-validada.json)

## Eventos e fronteiras

| Objeto | O que fica registado | Como interpretar |
| --- | --- | --- |
| CPU, políticas 0–23 da estação | Primeira leitura válida de `scaling_max_freq` de cada política, em kHz, com início e fim da amostra. Registo posterior a cada segundo. Em 0 e 4 acrescenta boost, EPP e máximo do hardware. As sondas aceites registam a entrada em serviço da política, pedidos sysfs de máximo e boost com retorno, limites resolvidos e resultado da aplicação pelo kernel. | Escrita aceite, agregado de pedidos e máximo efetivo têm significados distintos. Os ciclos do processador exigiriam uma medição própria. Um primeiro valor de 2 GHz sem um evento que identifique a origem produz **«2 GHz já presentes na primeira leitura, autoria em aberto»**. Uma escrita posterior do mesmo valor continua posterior. |
| QoS, políticas 0 e 4 | Sondas sobre `freq_qos_add_request`, `freq_qos_update_request` e `freq_qos_remove_request` após identificação dos objetos. A leitura instrumentada distingue o pedido de máximo, o pedido de boost, o agregado e `policy.max`. | Para adição/atualização, o retorno 1 indica mudança no agregado, 0 indica agregado igual, um valor negativo indica erro. Para remoção fica a entrada. O executor pode diferir do requisitante. Processos conhecidos têm classe/nome e PID no trace selecionado, restantes pedidos têm classe e PID quando disponíveis. |
| RTX, áudio e ponte PCI | Estado PCI, `power/control`, estado e tempos de runtime PM por segundo em `c4:00.0`, `c4:00.1` e `00:03.1`. Se admitido, `rpm:rpm_status` dá a transição entre amostras. O resumo procura a última amostra passiva anterior à criação do PID observado e a primeira após a deteção, para cada Hyprland. | Confirmar que os BDF correspondem aos mesmos dispositivos. Abertura de um nó partilhado, atividade e consumo elétrico são observações diferentes. |
| Política RTD3 NVIDIA | Até três consultas delimitadas a `/proc/driver/nvidia/gpus/0000:c4:00.0/power`: antes de libertar os jobs ou na primeira oportunidade anterior à deteção, com o greeter detetado antes da sessão, e cerca de 30 s depois de detetar a sessão pessoal se continuar presente. Cada consulta guarda estado PCI antes e depois e indica falha ou sucesso. | A leitura do driver pode despertar a GPU. Manter estes intervalos identificados ao interpretar o registo passivo. Sem prova de execução anterior à criação do compositor, a cobertura pré-gráfica fica por confirmar. |
| Clientes gráficos e daemons | O coletor verifica os FDs de `nvidia-powerd` e `nvidia-persistenced` e os FDs de Hyprland/Xwayland selecionados. Para os locks gráficos baixa primeiro para o UID do greeter ou da sessão. A cadência pretendida é de 1 s antes e 3 s depois da deteção pessoal. Conserva o nascimento do PID em ticks de BOOTTIME, o primeiro evento do executável no journal e os tempos monotónicos do gestor. | A deteção por amostragem pode perder processos curtos. O PID pode preceder o exec. Se o login ocorrer depois da janela de oito minutos, a comparação gráfica pessoal fica incompleta. |

`initial_cpu_pci` antecede a preparação de tracefs. `tracing_ready` enumera os tracepoints estáticos ligados. `qos_filters_ready` ou `qos_filters_partial` delimita a observação dos pedidos QoS específicos. `capture_ready` distingue `complete`, `partial` e `samples_only` e enumera as sondas realmente admitidas nesse instante. Mais tarde os filtros QoS podem ficar disponíveis se as políticas ainda não existiam. O amd-pstate deste kernel é integrado e tenta registar-se num `device_initcall`, antes da unidade systemd. Uma origem no kernel inicial, firmware ou initramfs pode ser anterior à primeira leitura.

A instrumentação dinâmica usa os offsets BTF de x86-64, Build ID `755522f487bc2fe0f77c9a645cd812af8533ed78`. Se o ID mudar, conservam-se as amostras e os tracepoints estáticos admitidos. Ler as ocorrências de `trace_unavailable`, `static_unavailable`, `dynamic_unavailable`, `probe_unavailable`, `qos_filters_partial`, `trace_interrupted` e os contadores de perda. A instância privada e o grupo de kprobes usam o nome reservado `sw_boot_power`. Uma colisão impede a inscrição do tracing da experiência. O JSONL guarda apenas os campos selecionados, sem o trace bruto, endereços do kernel, argumentos de processo ou conteúdo de janelas.

## Validação de preparação

Na raiz da worktree, com o kernel de referência e a sessão desbloqueada para o gestor de utilizador, as seguintes verificações correm com a conta normal.

```sh
python3 -I -B scripts/benchmarks/boot-power-observer/verify.py
python3 -I -B scripts/benchmarks/boot-power-observer/order-audit.py
python3 -I -B scripts/benchmarks/boot-power-observer/order-user.py
python3 -I -B scripts/benchmarks/boot-power-observer/verify-notify.py
ruff check --no-cache scripts/benchmarks/boot-power-observer/
```

O primeiro teste verifica BTF, nove símbolos, as declarações de dois tracepoints, as três modalidades de prontidão, a comparação temporal e a escrita integral de um comando de tracefs. No arranque observado com a revisão `f435b16`, os dois tracepoints estáticos funcionaram e seis tentativas de kprobe falharam na abertura em anexação. A regressão foi reproduzida e a correção passou a validação local. [Recibo do arranque original](../../../local/otimizacao-20261121/boot/verificacao-prontidao.json)

O ensaio autorizado na sessão com `verify-live-cpu.py` validou **11 de 11** definições de kprobes e a associação QoS nas políticas 0 e 4. Quatro leituras produziram eventos interpretáveis. O máximo efetivo nas duas políticas coincidiu com sysfs. O ensaio durou 317 ms, registou zero perdas e confirmou que a instância e o grupo temporários foram removidos. A autoria de uma futura mudança do teto exige observar a transição natural. [Procedimento, hashes e comandos](../../../local/otimizacao-20261121/seguimento/trace/LEITURA.md) · [Resultado da sessão](../../../local/otimizacao-20261121/seguimento/trace/validacao-live.json)

## Armar após autorização expressa

O procedimento instala os dois módulos Python e a unidade, recarrega o gestor, habilita a unidade para o próximo arranque normal e só então cria o marcador. O tempo máximo de espera pela prontidão é 12 s, mais eventual terminação e limpeza. Há custo de sondas e consultas durante a janela. A instância usa 64 KiB de buffer por CPU e o JSONL tem teto aproximado de 8 MiB.

O bloco exige caminhos novos e evita sobreposição com outra instalação. Executar depois de guardar o commit da intervenção conforme a política da estação. Os privilégios servem para instalar fontes imutáveis pelo utilizador, configurar a unidade e armar a captura única.

```sh
(
  set -eu
  cd /home/pmglo/sysworkspace-audit-20261121
  src=scripts/benchmarks/boot-power-observer
  lib=/usr/local/libexec/sysworkspace-boot-power-observer
  state=/var/lib/sysworkspace-boot-power-observer
  unit=/etc/systemd/system/sysworkspace-boot-power-observer.service
  for target in "$lib" "$state" "$unit"; do
    test ! -e "$target" && test ! -L "$target" || exit 1
  done
  git verify-commit HEAD
  git diff --quiet HEAD -- "$src"
  python3 -I -B "$src/verify.py"
  sudo install -d -o root -g root -m 0755 "$lib"
  sudo install -o root -g root -m 0644 "$src/observer.py" "$src/trace_capture.py" "$lib/"
  sudo install -o root -g root -m 0644 "$src/sysworkspace-boot-power-observer.service" "$unit"
  sudo install -d -o root -g root -m 0700 "$state"
  sudo restorecon -RF "$lib" "$state" "$unit"
  sudo systemctl daemon-reload
  service=sysworkspace-boot-power-observer.service
  test "$(systemctl show "$service" -p FragmentPath --value)" = "$unit"
  test "$(systemctl show "$service" -p Type --value)" = notify
  test "$(systemctl show "$service" -p NotifyAccess --value)" = main
  test "$(systemctl show display-manager.service -p Id --value)" = greetd.service
  before=$(systemctl show "$service" -p Before --value)
  after=$(systemctl show "$service" -p After --value)
  for dep in nvidia-powerd.service asusd.service power-profiles-daemon.service greetd.service user@1000.service; do
    case " $before " in *" $dep "*) ;; *) exit 1 ;; esac
  done
  for dep in local-fs.target sys-kernel-tracing.mount; do
    case " $after " in *" $dep "*) ;; *) exit 1 ;; esac
  done
  sudo systemctl enable "$service"
  systemctl is-enabled --quiet "$service"
  sudo install -o root -g root -m 0600 /dev/null "$state/armed"
)
```

No arranque elegível a unidade renomeia `armed` para `<boot-id>/claimed`. Sem novo marcador, arranques futuros saltam a experiência. O teste requer um login Hyprland normal dentro dos primeiros oito minutos para comparar períodos gráficos. Consultar o andamento pelo journal da unidade. Para ler a prova protegida, os dois comandos seguintes só leem o estado:

```sh
systemctl status sysworkspace-boot-power-observer.service --no-pager
sudo ls -l /var/lib/sysworkspace-boot-power-observer
```

No boot observado, o comando seguinte lê a captura protegida e executa o analisador como utilizador normal. Para um boot anterior, substituir o identificador pelo diretório correspondente no estado privado.

```sh
cd /home/pmglo/sysworkspace-audit-20261121
boot_id=$(cat /proc/sys/kernel/random/boot_id)
sudo cat "/var/lib/sysworkspace-boot-power-observer/$boot_id/observations.jsonl" |
  python3 -I -B scripts/benchmarks/boot-power-observer/timeline.py
```

O resumo apresenta o primeiro teto por política, as contagens e os primeiros 40 eventos da CPU, as duas fronteiras gráficas e as leituras RTD3. Consultar o JSONL completo para correlacionar requisitante, valor, retorno, agregado e aplicação. Conferir `capture_ready`, aceitação por PID 1, `trace_end`, `end`, perdas, erros de clientes e `size_cap`. A ausência de uma escrita num intervalo com cobertura insuficiente fica inconclusiva.

## Cancelar ou remover

Estas operações requerem autorização para desarmar, terminar a unidade se estiver em execução e remover os ficheiros **desta experiência**. Preservam a evidência privada já criada. A paragem normal e o ExecStopPost libertam apenas a instância e os probes reservados por este arranque. Após falha abrupta, a instrução de cleanup usa o marcador de posse do mesmo boot.

```sh
(
  set -eu
  state=/var/lib/sysworkspace-boot-power-observer
  lib=/usr/local/libexec/sysworkspace-boot-power-observer
  sudo rm -f -- "$state/armed"
  sudo systemctl disable --now sysworkspace-boot-power-observer.service
  sudo /usr/bin/python3 -I -B "$lib/observer.py" cleanup
  sudo rm -- /etc/systemd/system/sysworkspace-boot-power-observer.service
  sudo rm -- "$lib/observer.py" "$lib/trace_capture.py"
  sudo rmdir -- "$lib"
  sudo systemctl daemon-reload
)
```

Se a instalação foi interrompida, verificar que caminhos e unidade existem e remover apenas os criados nesse procedimento. Para um cancelamento anterior ao primeiro boot, o diretório de estado vazio pode ser removido com `sudo rmdir /var/lib/sysworkspace-boot-power-observer`. A eliminação de evidência posterior fica ao critério do proprietário.

[GNU/Linux kprobe events](https://docs.kernel.org/trace/kprobetrace.html) · [Tracing durante o boot](https://docs.kernel.org/trace/boottime-trace.html)

[Implementação CPUFreq revista da versão Fedora](https://gitlab.com/cki-project/kernel-ark/-/blob/274432e30e6fa7a256b04c931732ee82197b445f/drivers/cpufreq/cpufreq.c) · [Semântica de QoS v7.3.4](https://github.com/gregkh/linux/blob/v7.3.4/kernel/power/qos.c)
