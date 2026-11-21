# 02 · Saúde, arranque e estabilidade

**A integridade operacional das cópias merece a primeira intervenção.** O monitor distinguiu uma captura PostgreSQL local em estado OK, com 0,61 h, de uma cópia independente em estado MISSING. O produtor de backup registou disco independente não montado. Falta confirmar a data da última segunda cópia e ensaiar o restauro; a observação não estabelece perda de dados. O disco de backup tem de ser identificado pelo operador, sem pressupor que é o disco de modelos.

## Incidentes observados

| ID e avaliação | Evidência, causa imediata e impacto | Tratamento e critério de fecho |
|---|---|---|
| BK-01 · CONFIRMADO, alto | postgres-ops-backup exit 1 e monitor exit 2. Segunda cópia independente em falta na observação, captura local recente. O recovery Knowledge/PDKP falhou separadamente com AssertionError e exit 1. O produtor sanitiza a exceção; objeto da asserção indeterminado. | Recuperar o destino pelo procedimento do produtor. Confirmar os dois recibos e restauro de amostra isolada. No Knowledge, investigar o primeiro erro do recovery antes de repetir backup. Risco de agravar estado se forçado. |
| PIF-01 · CONFIRMADO, alto | Cinco Quadlets do utilizador em activating/auto-restart, exit 125 e image not known. NRestarts API/worker 1658 cada, stream-worker 525, dois controllers 513 cada. Em 90 s, 83 novas falhas. Repetem a indisponibilidade já reportada a 17/11. Origem da ausência da imagem por determinar. | O proprietário deve reconciliar digest e storage com o recibo da release. Aceitação requer health, trabalho canário e estabilização de NRestarts. Evidência acrescentada a [PIF #16](https://github.com/PedroMglo/PIF/issues/16#issuecomment-7061987027). |
| PIF-02 · CONFIRMADO, alto | pif-identity-rotation falhou de novo às 11:25 UTC, exit 1 e ModuleNotFoundError para installation_root. O timer volta a tentar de cinco em cinco minutos. A expiração efetiva da identidade não foi consultada. | Validar import no pacote projetado e rotação sintética pelo proprietário. Sem executar rotação real. [PIF #17](https://github.com/PedroMglo/PIF/issues/17#issuecomment-7061989788) |
| PM-01 · CONFIRMADO para avisos, impacto POSSÍVEL | Seis retomas com retorno no kernel. No boot atual houve uma asserção FULL_GPU_SANITY_CHECK entre entrada e saída de s2idle. Outra retoma registou aviso de tampa e leitura MBOX do amplificador de áudio -121 cerca de 4 s depois de sair. O kernel também registou objetos ACPI GPP4 duplicados e limites ASUS indisponíveis. | Na próxima retoma normal verificar áudio, estado CUDA e clocks antes e depois. Correlação temporal observada; causa funcional e benefício de qualquer mudança de driver por demonstrar. |
| APP-01 · CONFIRMADO para SIGABRT, causa em aberto | Quatro entradas Coucou SIGABRT em 16–21/11. Três executáveis vieram de packages de QA das versões .49, .50 e .58 e um do caminho instalado .44. Há ainda um SIGABRT num binário coucou_lib de teste. No último crash, frames libc raise/abort, seguidos de offsets Coucou. | Identificar a execução e os símbolos do build exato. Distinguir testes de QA da sessão pessoal antes de atribuir uma regressão. [Investigação ELF](05-rea-investigation.md) |
| SEC-01 · CONFIRMADO, risco dependente de acesso físico | Secure Boot desativado, lockdown none; SELinux targeted Enforcing no host. Verificação RPM dos ficheiros de arranque incompleta devido a permissões de leitura. O kernel estava marcado 12288, com módulo fora da árvore e estado de assinatura por verificar por módulo. | A validação da cadeia UEFI, chaves e recuperação pertence a uma janela própria. Sem alteração de PAM, boot, fatores físicos ou permissões de profiling. [Registo anterior](https://github.com/PedroMglo/sysworkspace/issues/32) |
| SEC-TSA · CONFIRMADO, alto no contexto multi-workload | O kernel reporta Vulnerable: No microcode para TSA; CPU e BIOS identificados. Num aviso separado em ambos os boots, o kernel desativou a indicação CPUID de RDSEED32. A AMD documenta essa opção de mitigação para o segundo problema. | Confirmar revisão PI com ASUS para o SKU antes de avaliar firmware. [Análise de CPU](03-cpu-memory-analysis.md) · [AMD-SB-7055](https://www.amd.com/en/resources/product-security/bulletin/amd-sb-7055.html) |

## Boot, journal e significado dos contadores

Arranque de **24,077 s**. Firmware 5,654 s, loader 3,604 s, kernel 2,133 s, initrd 4,196 s, userspace 8,488 s até graphical.target. A cadeia crítica passa por containerd (+905 ms) e Docker (+2,654 s). O blame atribuiu 59,020 s a plocate-updatedb e 24,859 s a PackageKit, ambos fora desta cadeia. O custo cumulativo desses serviços não explica o tempo até ao desktop.

A consulta de serviços failed separada por scope encontrou **zero no sistema e quatro no utilizador**. As cinco unidades em auto-restart da PIF escapam a esse filtro. Cerca das 11:29, systemd já emitira mais de 4800 mensagens de prioridade 3 neste boot. Atribuição por USER_UNIT identificou as cinco unidades PIF como maiores contribuintes. O journal ocupava 507,7 MiB. A amplificação de eventos é verificável; a sua parcela nas caudas de latência de disco ou CPU ainda não foi isolada.

| Evidência no kernel | Boot corrente | Boot anterior |
|---|---:|---:|
| Versão | 7.3.4-200.fc44 | 7.3.4-200.fc44 |
| Entrada / saída de s2idle | 2 / 2 | 4 / 4 |
| Mensagens nvAssert / contendo PshareStatus | 29 / 13 | 78 / 33 |
| FULL_GPU_SANITY_CHECK | 1 | 10 |
| Erros ACPI BIOS / aviso inesperado da tampa | 3 / 1 | 3 / 1 |
| Xid / fallen off the bus / GPU reset | 0 / 0 / 0 | 0 / 0 / 0 |
| OOM-kill / kernel Oops / soft lockup | 0 / 0 / 0 | 0 / 0 / 0 |
| I/O error / Btrfs error ou critical / AER corrected ou uncorrected | 0 / 0 / 0 | 0 / 0 / 0 |

O terceiro boot retido tem mensagens de utilizador, mas a consulta de kernel não recuperou o identificador de versão. Foi excluído da contagem negativa. Para o boot atual, suspend_stats tinha duas conclusões e zero falhas. A repetição dos avisos em dois boots da mesma versão não permite atribuição a uma regressão de kernel. Um contador zero significa ausência da assinatura procurada no journal legível.

O setroubleshoot registou repetidamente nnp_transition em Python. A relação com uma aplicação específica precisa de correlação com o domínio e o instante. Uma pesquisa dirigida a mensagens PAM de falha de autenticação, dlopen e abertura de sessão devolveu zero no boot corrente. Acesso a pstore e verificação integral dos ficheiros EFI ficaram limitados por permissões.

```sh
systemctl --system --failed --plain
systemctl --user --failed --plain
systemctl --user show pif-api pif-worker pif-stream-worker pif-stream-controller pif-graph-controller \
  -p ActiveState -p SubState -p Result -p NRestarts -p ExecMainStatus
journalctl -q -b -p 3 _COMM=systemd -o json --output-fields=USER_UNIT,UNIT
journalctl -k -b -o short-monotonic -g 'PM: suspend (entry|exit)|FULL_GPU_SANITY_CHECK|MBOX STS|Unexpected lid state'
journalctl -k -b -1 -g 'NVRM: Xid|fallen off the bus|GPU reset|oom-kill:|Oops:|soft lockup|I/O error|BTRFS (error|critical)'
journalctl -q SYSLOG_IDENTIFIER=systemd-coredump -o json --output-fields=COREDUMP_COMM,COREDUMP_SIGNAL_NAME
systemd-analyze time
systemd-analyze critical-chain graphical.target
cat /sys/power/suspend_stats/{success,fail}
```
