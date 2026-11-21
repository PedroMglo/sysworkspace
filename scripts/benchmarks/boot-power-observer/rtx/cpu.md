# CPU e RTX no mesmo arranque normal

O suplemento EFI mede a decisão de energia da RTX a partir de postcore. A primeira leitura de CPUFreq é do observador systemd, depois de montar os sistemas de ficheiros locais. Os dois instrumentos usam tempo monotónico desde o mesmo boot. O suplemento continua com sete sondas da NVIDIA.

Neste boot, PID 1 reportou a unidade carregada, enabled, inativa, Type=notify, NotifyAccess=main e condição `ConditionPathExists=/var/lib/sysworkspace-boot-power-observer/armed` falsa aos +9,229315 s. O symlink de sysinit aponta para a unidade esperada. O diretório de estado tem modo 0700. Uma ausência verificada na avaliação da condição descreve esse instante. A verificação do nome protegido na sessão atual aguarda a autenticação local de sudo. O preflight de ativação abaixo volta a verificar a ausência do marcador imediatamente antes de o criar.

| Ficheiro | SHA-256 instalado, igual a f435b16 | SHA-256 candidato, igual a c700e7b |
| --- | --- | --- |
| observer.py | `dfb24b512882456f82d48eb41e9440c05cc1e44d9212b0a4fdd6da1629cf148e` | `e5cff141be9371be7918324ae39a9ea3f679ac95d49005fd34878446e9271bf2` |
| trace_capture.py | `bb4b57239d5872d750aebc47f5fc4fb2ba70c1e89b9117fd2779b67306bf4eef` | `5dc2797d7a11d764da0db8af0d4dc07fb99e1f1fa0e76521933976b260d080c7` |
| Unidade | `1b90d2b4bd608e3a1798062fad38472abf973582c3354aef1e4e2833b2ade007` | Igual |

No ensaio anterior, a unidade original efetuou o primeiro snapshot aos +9,193 s e PID 1 aceitou `READY=1` aos +9,675078 s, antes de nvidia-powerd, asusd, power-profiles-daemon e dos dois caminhos para Hyprland. A versão instalada falhou as sondas de escrita e QoS devido ao seek anterior à escrita em tracefs. As sondas estáticas funcionaram. A candidata fez uma escrita única por comando, admitiu 11/11 sondas e associou os objetos QoS nas políticas 0 e 4 no ensaio de sessão desta estação. A admissão nesta ocasião exige o novo recibo. [Ensaio de arranque](../../../../docs/reports/2026-11-21-fedora/arranque-observado.md) · [Instrumentação e limites](../README.md)

**Hipótese que justifica a medição.** O teto com boost desligado em poupança foi reproduzido. A ocorrência histórica de 2 GHz em AC/performance, com boost local ligado e máximo de hardware superior, continua por atribuir. Para a experiência conjunta, a candidata regista o primeiro teto de cada uma das 24 políticas, boost/EPP nos dois grupos e pedidos sysfs/QoS que ocorram depois da sua admissão, além da transição efetiva. Se encontrar 2 GHz na primeira leitura e não observar o pedido, documentar «já presente à primeira leitura», o intervalo monotónico da amostra e a cobertura das sondas. O percurso anterior a local-fs, incluindo uma possível definição inicial da política, continua fora dessa janela de CPU. Uma observação só de sessão é indicada quando se puder acompanhar uma transição natural a partir de máximos normais enquanto o boost local permanece ligado. Começar depois de encontrar o teto já imposto não recupera a escrita. [Resultados por perfil](../../../../docs/reports/2026-11-21-fedora/verificacao-pos-reinicio.md)

## Ativação opcional, sujeita à autorização da experiência conjunta

Conservar os ficheiros já instalados e apontar apenas esta unidade para uma cópia root-owned da candidata. O fragmento `90-px13-cpu-once.conf` substitui os caminhos de ExecStart/ExecStopPost e mantém a barreira de prontidão. O gestor conserva os mesmos After, Before e ConditionPathExists. A preparação exige o diretório de drop-ins específico livre, unidade habilitada e inativa e marcador ausente. A receita não dá start à unidade. Usar a mesma oportunidade de arranque normal do suplemento depois de ambos os preflights passarem.

A partir do diretório `rtx`, com autorização para instalar a captura da CPU, executar este bloco. A promoção do drop-in só ocorre depois de verificar os dois módulos e o fragmento copiados. O marcador de ativação tem um segundo nome de posse para permitir o cancelamento exato.

```sh
sudo /bin/sh -ceu '
    umask 077
    unit=sysworkspace-boot-power-observer.service
    lib=/usr/local/libexec/sysworkspace-boot-power-observer
    state=/var/lib/sysworkspace-boot-power-observer
    drop=/etc/systemd/system/$unit.d
    cand=$lib/px13-once
    own=$state/px13-cpu-once-marker
    check() { printf "%s  %s\n" "$1" "$2" | sha256sum --check --status; }
    systemctl is-enabled --quiet "$unit"
    test "$(systemctl show --property=ActiveState --value "$unit")" = inactive
    check 1b90d2b4bd608e3a1798062fad38472abf973582c3354aef1e4e2833b2ade007 "/etc/systemd/system/$unit"
    check dfb24b512882456f82d48eb41e9440c05cc1e44d9212b0a4fdd6da1629cf148e "$lib/observer.py"
    check bb4b57239d5872d750aebc47f5fc4fb2ba70c1e89b9117fd2779b67306bf4eef "$lib/trace_capture.py"
    for path in "$cand" "$drop" "$own" "$state/armed"; do
        test ! -e "$path" && test ! -L "$path" || exit 2
    done
    mkdir -m 0755 -- "$cand"
    install -m 0644 -- "$1/../observer.py" "$1/../trace_capture.py" "$1/90-px13-cpu-once.conf" "$cand/"
    check e5cff141be9371be7918324ae39a9ea3f679ac95d49005fd34878446e9271bf2 "$cand/observer.py"
    check 5dc2797d7a11d764da0db8af0d4dc07fb99e1f1fa0e76521933976b260d080c7 "$cand/trace_capture.py"
    check dfd7b5e30d4e657c0dd7f9ab004af9f6814b1e5e75109e006ca8d1d9221cc5ff "$cand/90-px13-cpu-once.conf"
    mkdir -m 0755 -- "$drop"
    install -m 0644 -- "$cand/90-px13-cpu-once.conf" "$drop/"
    restorecon -R "$cand" "$drop"
    systemctl daemon-reload
    for directive in ExecStart ExecStopPost; do
        systemctl show "$unit" -p "$directive" --value | grep -Fq -- "$cand/observer.py "
    done
    set -C
    : > "$own"
    ln -T -- "$own" "$state/armed"
' sh "$PWD"
```

No arranque, a unidade consome `armed`. Depois do login, ler a captura CPU pela receita do observador principal e o recibo RTX pela receita deste diretório. Confirmar `capture_ready`, a aceitação por PID 1 antes dos daemons/compositor, sondas realmente admitidas e perdas de ambos os instrumentos. Entregar o par de recibos para o mesmo boot. Não executar uma segunda captura antes de preservar os dois resultados.

## Cancelamento e rollback

Para cancelar antes do boot ou restaurar depois da captura, verificar que a unidade está inativa. Se ainda estiver a gravar, deixar concluir a sua janela de até 480 s e conservar o JSONL. A remoção abaixo preserva a unidade previamente habilitada, os dois módulos originais e a evidência no diretório do boot. O teste de identidade protege um marcador criado entretanto por outra intervenção. A remoção de diretórios usa rmdir para preservar qualquer conteúdo adicional.

```sh
sudo /bin/sh -ceu '
    unit=sysworkspace-boot-power-observer.service
    cand=/usr/local/libexec/sysworkspace-boot-power-observer/px13-once
    state=/var/lib/sysworkspace-boot-power-observer
    own=$state/px13-cpu-once-marker
    drop=/etc/systemd/system/$unit.d
    test "$(systemctl show -p ActiveState --value "$unit")" = inactive
    if test -e "$own" && test "$own" -ef "$state/armed"; then rm -- "$state/armed"; fi
    for file in "$drop/90-px13-cpu-once.conf" "$cand/90-px13-cpu-once.conf"; do
        if test -e "$file"; then
            printf "%s  %s\n" dfd7b5e30d4e657c0dd7f9ab004af9f6814b1e5e75109e006ca8d1d9221cc5ff "$file" | sha256sum --check --status
            rm -- "$file"
        fi
    done
    systemctl daemon-reload
    for spec in e5cff141be9371be7918324ae39a9ea3f679ac95d49005fd34878446e9271bf2:observer.py 5dc2797d7a11d764da0db8af0d4dc07fb99e1f1fa0e76521933976b260d080c7:trace_capture.py; do
        file="$cand/${spec#*:}"
        if test -e "$file"; then
            printf "%s  %s\n" "${spec%%:*}" "$file" | sha256sum --check --status
            rm -- "$file"
        fi
    done
    if test -e "$own"; then rm -- "$own"; fi
    if test -d "$cand"; then rmdir -- "$cand"; fi
    if test -d "$drop"; then rmdir -- "$drop"; fi
    systemctl is-enabled --quiet "$unit"
'
```

Se uma cópia falhar antes de escrever o marcador, executar a mesma verificação de rollback para os artefactos de conteúdo conhecido que chegaram a ser criados. Se um hash divergir, identificar esse ficheiro antes de o retirar.

O systemd-analyze 259.10 aceitou a unidade com o novo drop-in numa raiz temporária e geradores desligados. As duas transações foram exercitadas com cópias temporárias dos módulos reais e substitutos locais para systemctl e restorecon. Passaram a recusa de dupla ativação, o cancelamento antes do boot e o rollback depois do consumo do marcador, inclusive quando outra intervenção criou um novo marcador. A aceitação pelo gestor real e o recebimento de eventos neste futuro boot exigem a ativação autorizada.
