"""Selected recent failure events, never a claim about current connectivity/health.

Only journal metadata and three fixed Proton message patterns are read. No core,
VPN profile, credentials, full journal export or daemon activation is involved.
"""
from datetime import datetime, timezone
import json
import os
import subprocess


LIMIT = 32
MAX_BYTES = 256 * 1024
PROTON_PATTERNS = (
    ('vpn-agent-eof', 'Tokio(Kind(UnexpectedEof))'),
    ('vpn-agent-timeout', 'Connect timeout'),
    ('vpn-error', 'CONN:STATE_CHANGED | Error'),
)


def command(domain):
    if domain == 'desktop':
        return ['journalctl', '-b', 'SYSLOG_IDENTIFIER=systemd-coredump',
                'COREDUMP_EXE=/usr/bin/Hyprland', 'COREDUMP_UID=' + str(os.getuid()),
                '--since=-24h', '-n', str(LIMIT), '--no-pager', '-o', 'json',
                '--output-fields=COREDUMP_PID,COREDUMP_SIGNAL_NAME,__REALTIME_TIMESTAMP']
    if domain == 'networking':
        return ['journalctl', '--user', '-b', '-u', 'protonvpn-app.service',
                '--since=-24h', '-n', str(LIMIT), '--no-pager', '-o', 'json',
                r'--grep=Tokio\(Kind\(UnexpectedEof\)\)|Connect timeout|CONN:STATE_CHANGED \| Error',
                '--output-fields=MESSAGE,__REALTIME_TIMESTAMP']
    raise ValueError('Domínio sem consulta de eventos suportada')


def journal_text(argv):
    result = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                            timeout=5, env=dict(os.environ, LC_ALL='C', LANG='C'))
    # journalctl --grep returns 1 when no entries match. Do not confuse that
    # with permission warnings, invalid queries or failed journal access.
    empty_match = result.returncode == 1 and not result.stdout.strip()
    if result.stderr.strip() or (result.returncode != 0 and not empty_match):
        raise ValueError('Selected journal query unavailable; private diagnostics omitted')
    return result.stdout


def read(domain, reader=None):
    text = (reader or journal_text)(command(domain))
    if len(text.encode()) > MAX_BYTES:
        raise ValueError('Limite de metadados do journal excedido')
    lines = text.splitlines()
    if len(lines) > LIMIT:
        raise ValueError('Resposta do journal excede o limite selecionado')
    events = []
    for line in lines:
        row = json.loads(line)
        if not isinstance(row, dict):
            raise ValueError('Formato de evento não suportado')
        stamp = row.get('__REALTIME_TIMESTAMP')
        if not isinstance(stamp, str) or not stamp.isascii() or not stamp.isdigit() or len(stamp) > 18:
            raise ValueError('Data do evento indisponível')
        when = datetime.fromtimestamp(int(stamp) / 1_000_000, timezone.utc).isoformat(timespec='seconds')
        if domain == 'desktop':
            pid, signal = row.get('COREDUMP_PID'), row.get('COREDUMP_SIGNAL_NAME')
            if (not isinstance(pid, str) or not pid.isascii() or not pid.isdigit()
                    or not 0 < int(pid) < 2**31 or signal not in ('SIGABRT', 'SIGSEGV', 'SIGBUS', 'SIGILL', 'SIGFPE', 'SIGTRAP')):
                raise ValueError('Metadados do crash incompletos ou não suportados')
            events.append(dict(kind='compositor-crash', at=when, pid=int(pid), signal=signal))
        else:
            message = row.get('MESSAGE')
            if not isinstance(message, str):
                raise ValueError('Mensagem do journal não suportada')
            matches = [kind for kind, pattern in PROTON_PATTERNS if pattern in message]
            if len(matches) != 1:
                raise ValueError('Evento Proton fora dos padrões selecionados')
            # Retain a fixed code only; never retain messages, URLs or server/account identities.
            events.append(dict(kind=matches[0], at=when))
    return dict(events=events, truncated=len(lines) == LIMIT,
                scope='Eventos visíveis do boot atual nas últimas 24 horas; máximo 32 por consulta. '
                      'A retenção/permissões do journal podem omitir eventos. Não verifica o estado atual, '
                      'não diagnostica a causa e não prova ausência de falhas.')
