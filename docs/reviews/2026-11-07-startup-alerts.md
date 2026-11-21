# Avisos de arranque — 07-11-2026

## Relógio e Proton

O kernel inicializou o relógio a partir do RTC em 00:01 UTC; o chronyd corrigiu
um atraso de 74102,7 segundos neste arranque. O autostart Proton ocorreu cerca de
13 segundos antes da sincronização. Na consulta posterior, NTP e RTC estavam
corretos. Isto confirma a corrida de arranque, não a causa da perda de hora no RTC.

O wrapper revisto espera até 120 segundos por uplink físico e NTP. Usa relógio
monotónico e consultas com timeout; no limite continua a abrir a aplicação, pois
um kill switch pode impedir NTP antes da VPN. Arranque manual e `--check` não
esperam. Sem escritas no relógio, firewall, DNS ou configuração VPN.

Aplicado apenas `.local/bin/protonvpn-app-session` pelo gestor HOME. Backup:
`~/.local/state/hyprland-setup/backups/repo-20261107-205744-pqaezn06`.
Bytes ativos iguais à fonte; `--check` confirmou os cinco patches compatíveis.
Sem reinício da aplicação ou interrupção da ligação. O próximo arranque ainda
precisa de observação; não se promete reparar retenção do RTC por software.

## Backups PDKP e serviços PIF

PIF API/worker/tailnet estão ativos. Os avisos «recovered» são transições; não
representam falha atual. `pdkp-recovery` estava bloqueado por um journal antigo;
`pdkp-backup` teve falha de dependência, não uma captura bem-sucedida.

A operação antiga tem erro `unexpected_service_state`, callback `NOT_STARTED`,
sem checkpoint/PID/grupo/exit. A manutenção atual pertence a outra operação e
está `RESUMED`. O código nativo revisto recusa a manutenção antes de produzir
efeitos nesse erro, mas a recuperação só reconhece sessões do próprio owner.

A correção pertence ao projeto PIF, não ao gestor do anfitrião:
`scripts/recover_unadmitted_backup.py`, testes
`tests/test_unadmitted_backup_recovery.py` e procedimento
`docs/STARTUP_BACKUP_RECOVERY.md` no respetivo repositório. O operador preserva
fontes e hashes já fixados pelo consumidor. Exige os dois hashes de código
revistos, lock/holds originais, prova de recusa prévia, checksum revisto e serviços
ativos; snapshot privado exclusivo antes de encerrar apenas aquele journal.
Conserva a falha do backup, sem callback, checkpoint fictício ou mudança de owner.
Depois, o coordenador oficial do consumidor verifica e recupera os seus recursos.
Não capturar código, credenciais, bases ou journals do projeto neste repositório.
Commits dos projetos continuam suspensos; este registo cobre só a integração host.
SHA256 do operador revisto:
`0841e9fa26e0ec354b7649afd5c44786e989e58e9197896f5bc3cdfdf5d7c82b`.

Plano verificado e recuperação delimitada executada; depois,
`systemctl --user start pdkp-recovery.service` concluiu pelo coordenador original.
`recovery_complete=true`, `reconciler_restart_required=false`, `pif_resumed=true`.
O estado histórico do backup continua FAILED/RECOVERY_REQUIRED, não foi convertido
em sucesso. A unit de recuperação está active/exited com Result=success; o timer
está active/waiting, próximo disparo 08-11 às 03:18:01 WET. Nenhuma user unit
permanece em failed. Não foi executada nova captura; o próximo backup precisa
de confirmação pelo seu resultado real.

## Notificação Rede

«Configuração de rede alterada» informa diferenças observadas pelo watcher;
não é, por si só, falha de firewall. Redes de containers e interfaces VPN podem
alterar as secções indicadas. Manter as verificações de saúde e os alertas reais;
não desativar o watcher nem o kill switch para ocultar esta mensagem.

## Validação

10 testes Proton passaram com módulos falsos e relógio simulado; Ruff e
`scripts/check.py` passaram. Os 25 testes dirigidos PIF (incluindo 14 novos casos
de recuperação) passaram sem serviços/credenciais reais.

A primeira bateria sysworkspace executou 2066 testes, 28 ignorados, 3 falhas
anteriores: contratos das quatro novas units não constavam das adições revistas;
logger e o interpretador do projeto não tinham fornecedor declarado; o ensaio
de commit nativo herdava a falha de layout. Corrigidos com contratos/hashes
individuais, logger fornecido pelo util-linux-core do sistema e referência externa
exata ao interpretador, com proprietário e documentação. O verificador não resolve,
executa, instala nem certifica presença desse ambiente. Testes de layout e pacotes
passaram; não se alteraram hashes globais da baseline nem se desativaram hooks.

A segunda bateria passou: 2067 testes em 154,449 s, 28 dispensas dos ambientes
opcionais. Depois foi acrescentada uma guarda para que um segundo comando com o
mesmo basename não herde a autorização do caminho externo: os 24 testes de
pacotes passaram novamente. `check.py`, Ruff dos Python alterados e diff-check
passaram. O ensaio dirigido de versionamento nativo passou os seus 13 testes.

Foi também observado `dnf5-automatic` abortado por falta de confiança RPM na
chave configurada do ChatGPT (`NOKEY`). Nenhuma verificação de assinatura foi
desativada; importação de confiança exige autenticar a chave separadamente.

A [documentação oficial](https://learn.chatgpt.com/docs/linux/linux-app) liga o
instalador Arch do fornecedor; lido como texto, sem execução, fixa o fingerprint
`3BFA0E4AE8B8CC16A2D9BA684A3B4A566C4660E4`, igual à chave configurada e versionada.
Verificação isolada com keyring de ficheiros temporário confirmou `digests
signatures OK` para o RPM 26.1103.32239. Não alterou a base/keyring RPM nativa.

Intervenção delimitada, autorizada especificamente pelo utilizador: importar
apenas `/etc/pki/rpm-gpg/RPM-GPG-KEY-chatgpt-3BFA0E4AE8B8CC16A2D9BA684A3B4A566C4660E4.asc`
com `sudo rpmkeys --import`, e verificar novamente o RPM em cache. Não executar
DNF automatic, atualizar aplicações, alterar repositórios ou desligar gpgcheck.
Antes da importação, confirmar outra vez fingerprint, bytes iguais à fonte e
ausência da chave no keyring nativo. A remoção posterior da confiança desta chave
exata é uma decisão separada, pois impede futuras validações e não desfaz updates.
SHA256 da chave pública revista:
`6c8933f828af390b2457f9e2d234082d783d6e4bb1911615b4861c6c61f4ea5a`.

Executada com autenticação nativa e sucesso: a chave estava ausente no keyring
RPM antes da importação; fingerprint/bytes novamente conferidos. A verificação
posterior no keyring real devolveu `digests signatures OK` para o RPM em cache.
Nenhum DNF/update foi executado. `dnf5-automatic.service` conserva o resultado
histórico failed até uma nova execução; não se apagou essa falha com reset-failed
nem se declarou sucesso de uma transação que ainda não ocorreu.

As alterações do anfitrião e este procedimento estão na branch
`fix/startup-alerts-20261107`, com commits assinados e hooks nativos. Sem push
ou merge nesta intervenção. As fontes novas da recuperação permanecem no projeto
PIF, respeitando a suspensão de commits desse projeto.
