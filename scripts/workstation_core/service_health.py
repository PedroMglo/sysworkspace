"""Read-only service health: current failures, restart loops and explicit backup evidence."""
import json
import os
from pathlib import Path
import re
import subprocess

PROPERTIES = 'Id,LoadState,ActiveState,SubState,Result,NRestarts'


def service(row):
    reasons, state = [], None
    inactive = row.get('ActiveState') == 'inactive'
    if row.get('LoadState') == 'not-found' and inactive:
        # Referenced by another unit but not installed; nothing is running or failing.
        state = 'not-installed'
    elif row.get('LoadState') not in ('loaded', 'masked'):
        reasons.append('unavailable')
    if row.get('SubState') == 'auto-restart':
        reasons.append('auto-restart')
    if row.get('Result') == 'exec-condition' and inactive:
        # ExecCondition chose not to start the unit (a deliberate gate), not a failure.
        state = 'skipped-by-condition'
    elif row.get('ActiveState') == 'failed' or row.get('Result') not in ('success', ''):
        reasons.append('failed-or-dependency')
    owner = next((owner for prefix, owner in (('pif-', 'PIF'), ('pdkp-', 'Knowledge'),
                 ('postgres-ops-', 'PostgreSQL')) if row['Id'].startswith(prefix)), 'host')
    return dict(unit=row['Id'], owner=owner,
                state='attention' if reasons else state or 'no-current-failure',
                reasons=reasons, restarts=int(row.get('NRestarts') or 0),
                backup_proven=False)


def backup(row):
    """Consumer-owned summary, never infer a receipt from an active timer."""
    if (set(row) != {'id', 'local_verified', 'offsite_verified', 'restore_verified', 'overdue'}
            or not isinstance(row['id'], str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}', row['id'])
            or any(type(row[k]) is not bool for k in row if k != 'id')):
        raise ValueError('Unsupported backup summary')
    reasons = [key for key in ('local_verified', 'offsite_verified', 'restore_verified') if not row[key]]
    if row['overdue']:
        reasons.append('overdue')
    return dict(id=row['id'], state='attention' if reasons else 'verified', reasons=reasons)


def command(argv):
    p = subprocess.run(argv, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                       env=dict(os.environ, LC_ALL='C'), timeout=15, check=True)
    return p.stdout


def collect(scope):
    prefix = ['systemctl', '--no-ask-password', *(['--user'] if scope == 'user' else [])]
    try:
        names = [r['unit'] for r in json.loads(command(prefix + [
            'list-units', '--all', '--type=service', '--output=json', '--no-pager']))]
        if len(names) > 2048 or any(not re.fullmatch(r'[A-Za-z0-9_@.\\:-]+\.service', n) for n in names):
            raise ValueError('Unsupported unit inventory')
        rows = []
        for i in range(0, len(names), 100):
            text = command(prefix + ['show', '--property=' + PROPERTIES, '--', *names[i:i + 100]])
            for block in text.strip().split('\n\n'):
                row = dict(line.split('=', 1) for line in block.splitlines() if '=' in line)
                if row.get('Id') not in names or set(row) != set(PROPERTIES.split(',')):
                    raise ValueError('Incomplete service properties')
                rows.append(service(row))
        if len(rows) != len(names):
            raise ValueError('Incomplete service inventory')
        return dict(scope=scope, available=True, services=rows)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        return dict(scope=scope, available=False, services=None)


def add_parser(subs):
    parser = subs.add_parser('health', help='Saúde pontual de serviços; não inicia nem reinicia unidades')
    parser.add_argument('--scope', choices=('user', 'system', 'both'), default='both')
    parser.add_argument('--backup-summary', type=Path, help='Resumo JSON sanitizado fornecido pelo projeto')
    parser.add_argument('--json', action='store_true')


def handle(args):
    scopes = ('user', 'system') if args.scope == 'both' else (args.scope,)
    result = dict(schema=1, sources=[collect(s) for s in scopes], backups=None,
                  backup_evidence='not-provided', deduplication='one row per scope/unit; no notifications emitted')
    if args.backup_summary:
        try:
            path = args.backup_summary.absolute()
            if any(p.is_symlink() for p in (path, *path.parents)) or path.stat().st_size > 131072:
                raise ValueError('Unsafe backup summary')
            data = json.loads(path.read_text())
            if not isinstance(data, list) or len(data) > 100:
                raise ValueError('Unsupported backup summary')
            result['backups'] = [backup(row) for row in data]
            if len({r['id'] for r in result['backups']}) != len(data):
                raise ValueError('Duplicate backup ids')
            result['backup_evidence'] = 'provided-by-project'
        except (OSError, ValueError, TypeError, KeyError):
            result.update(backups=None, backup_evidence='unavailable')
    print(json.dumps(result, indent=2))
    return int(any(not s['available'] or any(r['reasons'] for r in s['services'] or [])
                   for s in result['sources']) or result['backup_evidence'] == 'unavailable'
               or any(r['reasons'] for r in result['backups'] or []))
