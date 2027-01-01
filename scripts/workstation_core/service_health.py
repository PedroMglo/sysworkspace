"""Read-only service health: current failures, restart loops and explicit backup evidence."""
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess

PROPERTIES = 'Id,LoadState,ActiveState,SubState,Result,NRestarts'


PROJECT_HINTS = (('pif-', 'PIF (legacy)'), ('pdkp-', 'Knowledge (verify repository)'),
                 ('postgres-ops-', 'PostgreSQL'))


def declared_fragments(scope):
    # A direct fragment declaration is evidence of a host writer, not a live
    # installation, application owner, or authorization to mutate a workload.
    root = Path(__file__).resolve().parents[2]
    try:
        if scope == 'user':
            entries = json.loads((root / 'manifests/files.json').read_text())['files']
            paths = [entry['target'] for entry in entries]
            prefix = '.config/systemd/user/'
        else:
            entries = json.loads((root / 'manifests/system.json').read_text())['files']
            paths = [entry['path'] for entry in entries]
            prefix = '/etc/systemd/system/'
        return {name for path in paths if path.startswith(prefix)
                for name in [path[len(prefix):]]
                if re.fullmatch(r'[A-Za-z0-9_@.\\:-]+\.service', name)}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return set()


def service(row, declared=()):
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
    hint = next((owner for prefix, owner in PROJECT_HINTS if row['Id'].startswith(prefix)), None)
    if hint:
        owner, ownership = hint, 'project-name-hint'
    elif row['Id'] in declared:
        owner, ownership = 'host', 'host-declared-fragment'
    else:
        owner, ownership = 'unknown', 'unknown'
    return dict(unit=row['Id'], owner=owner, ownership=ownership,
                management='observe-only', application_health='not-assessed',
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
        declared = declared_fragments(scope)
        for i in range(0, len(names), 100):
            text = command(prefix + ['show', '--property=' + PROPERTIES, '--', *names[i:i + 100]])
            for block in text.strip().split('\n\n'):
                row = dict(line.split('=', 1) for line in block.splitlines() if '=' in line)
                if row.get('Id') not in names or set(row) != set(PROPERTIES.split(',')):
                    raise ValueError('Incomplete service properties')
                rows.append(service(row, declared))
        if len(rows) != len(names):
            raise ValueError('Incomplete service inventory')
        return dict(scope=scope, available=True, services=rows)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        return dict(scope=scope, available=False, services=None)


REASONS = {'failed-or-dependency': 'falhou ou dependência falhou', 'auto-restart': 'em ciclo de reinício',
           'unavailable': 'unidade não carregada', 'overdue': 'atrasado', 'local_verified': 'cópia local por verificar',
           'offsite_verified': 'cópia externa por verificar', 'restore_verified': 'restauro por verificar'}


def render(result):
    lines = []
    for source in result['sources']:
        label = 'Utilizador' if source['scope'] == 'user' else 'Sistema'
        if not source['available']:
            lines.append(f'{label}: INDISPONÍVEL (systemctl não respondeu)')
            continue
        rows = source['services']
        bad = [r for r in rows if r['reasons']]
        lines.append(f'{label}: {len(rows)} serviços; ' + (f'{len(bad)} com atenção' if bad else 'nenhuma falha atual'))
        flag = ' --user' if source['scope'] == 'user' else ''
        for row in bad:
            owner = f' [{row["owner"]}; {row["ownership"]}]'
            restarts = f'; {row["restarts"]} reinícios' if row['restarts'] else ''
            lines.append(f'  ✗ {row["unit"]}{owner}: ' + ', '.join(REASONS.get(r, r) for r in row['reasons']) + restarts)
        if bad:
            lines.append(f'  → systemctl{flag} status {bad[0]["unit"]}')
    for row in result['backups'] or []:
        state = 'verificado' if row['state'] == 'verified' else ', '.join(REASONS.get(r, r) for r in row['reasons'])
        lines.append(f'Backup {row["id"]}: {state}')
    if result['backup_evidence'] == 'unavailable':
        lines.append('Backups: resumo fornecido inválido ou ilegível')
    lines.append('Estado de unidades, não saúde das aplicações. Só leitura; nada foi iniciado ou reiniciado. Desktop: desktop-doctor. Detalhe: --json')
    return '\n'.join(lines)


def add_parser(subs):
    parser = subs.add_parser('health', help='Saúde pontual de serviços; não inicia nem reinicia unidades')
    parser.add_argument('--scope', choices=('user', 'system', 'both'), default='both')
    parser.add_argument('--backup-summary', type=Path, help='Resumo JSON sanitizado fornecido pelo projeto')
    parser.add_argument('--json', action='store_true')


def handle(args):
    scopes = ('user', 'system') if args.scope == 'both' else (args.scope,)
    result = dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(), sources=[collect(s) for s in scopes], backups=None,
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
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(render(result))
    return int(any(not s['available'] or any(r['reasons'] for r in s['services'] or [])
                   for s in result['sources']) or result['backup_evidence'] == 'unavailable'
               or any(r['reasons'] for r in result['backups'] or []))
