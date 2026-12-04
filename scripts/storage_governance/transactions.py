"""Read-only retention report for HOME/system transaction backups; never deletes."""
import datetime as dt
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from workstation_core import home_transactions  # noqa: E402

SYSTEM_BACKUPS = Path('/var/backups/fedora-hyprland')
SYSTEM_FINAL = {'done', 'rolled_back', 'recovered', 'preflight_failed', 'undone'}
SYSTEM_ROLLBACK = {'done', 'rollback_incomplete'}
HOME_ROLLBACK = {'applied'}


def age_days(path, now):
    return max(0.0, (now - path.stat(follow_symlinks=False).st_mtime) / 86400)


def classify(rows, rule):
    """rows: dicts with path, status, incomplete, rollback (bool), targets, age_days."""
    newest = {}
    for row in sorted(rows, key=lambda r: r['path']):
        if row['rollback'] and row['targets'] is not None:
            for target in row['targets']:
                newest[target] = row['path']
    ordered = sorted(rows, key=lambda r: r['path'], reverse=True)
    keep = {row['path'] for row in ordered[:rule['keep_latest']]}
    for row in rows:
        if row['incomplete']:
            row['class'] = 'required-for-recovery'
        elif row['targets'] is None:
            row['class'] = 'unrecognized'
        elif row['rollback'] and any(newest.get(t) == row['path'] for t in row['targets']):
            row['class'] = 'current-rollback'
        elif row['path'] in keep or row['age_days'] < rule['min_age_days']:
            row['class'] = 'recent'
        else:
            row['class'] = 'expirable-candidate'
    return rows


def home_rows(home, now):
    rows = []
    base = home_transactions.location(home, 'backups')
    known = {}
    for row in home_transactions.history(home, details=True):
        known[row['backup']] = row
    if base.is_dir():
        for path in sorted(base.iterdir()):
            row = known.pop(str(path), None)
            if row is None or row['status'] == 'unknown':
                # Legacy/manual snapshots and unreadable journals are preserved for review.
                rows.append({'path': str(path), 'status': 'legacy-or-unknown', 'incomplete': False,
                             'rollback': False, 'targets': None, 'age_days': age_days(path, now)})
                continue
            rows.append({'path': str(path), 'status': row['status'], 'incomplete': row['incomplete'],
                         'rollback': row['status'] in HOME_ROLLBACK, 'targets': row.get('targets') or [],
                         'age_days': age_days(path, now)})
    for row in known.values():  # active pointer outside the backup directory
        rows.append({'path': row['backup'], 'status': row['status'], 'incomplete': True,
                     'rollback': False, 'targets': None, 'age_days': 0.0})
    return rows


def system_rows(base, now):
    rows = []
    if not base.is_dir():
        return rows
    for path in sorted(base.iterdir()):
        if path.is_symlink() or not path.is_dir():
            continue
        journal = path / 'journal.json'
        try:
            data = json.loads(journal.read_text())
            status = data['status']
            targets = sorted({f['path'] for f in data.get('files', []) if f.get('change')})
        except FileNotFoundError:
            rows.append({'path': str(path), 'status': 'legacy-no-journal', 'incomplete': False,
                         'rollback': False, 'targets': None, 'age_days': age_days(path, now)})
            continue
        except (OSError, ValueError, KeyError, TypeError):
            rows.append({'path': str(path), 'status': 'unreadable', 'incomplete': True,
                         'rollback': False, 'targets': None, 'age_days': age_days(path, now)})
            continue
        rows.append({'path': str(path), 'status': status, 'incomplete': status not in SYSTEM_FINAL,
                     'rollback': status in SYSTEM_ROLLBACK, 'targets': targets,
                     'age_days': age_days(path, now)})
    return rows


def report(spec, home=None, system_base=SYSTEM_BACKUPS, now=None):
    home = Path(home or Path.home())
    now = time.time() if now is None else now
    rules = spec['transaction_retention']
    scopes = {'home': classify(home_rows(home, now), rules['home']),
              'system': classify(system_rows(Path(system_base), now), rules['system'])}
    summary = {}
    for name, rows in scopes.items():
        counts = {}
        for row in rows:
            counts[row['class']] = counts.get(row['class'], 0) + 1
        summary[name] = {'entries': len(rows), 'classes': counts,
                         'candidates': [r['path'] for r in rows if r['class'] == 'expirable-candidate']}
    return {'schema': 1, 'generated': dt.datetime.fromtimestamp(now, dt.timezone.utc).isoformat(),
            'deletes': False, 'survives_internal_disk_loss': False,
            'rules': rules, 'summary': summary, 'entries': scopes}


def render(data):
    lines = ['Backups/journals de transação (só leitura; nada é apagado).',
             'Ficam no NVMe interno: protegem contra erros de aplicação, não contra a perda do disco.']
    for name, info in data['summary'].items():
        rule = data['rules'][name]
        classes = ', '.join(f'{k}={v}' for k, v in sorted(info['classes'].items())) or 'vazio'
        lines.append(f"{name}: {info['entries']} entradas ({classes}); "
                     f"regra: manter as {rule['keep_latest']} mais recentes e < {rule['min_age_days']} dias")
        for path in info['candidates'][:10]:
            lines.append('  candidato: ' + path)
        if len(info['candidates']) > 10:
            lines.append(f"  … mais {len(info['candidates']) - 10}; usar --json")
    lines.append('Eliminação exige lista revista e autorização; required-for-recovery e current-rollback nunca são candidatos.')
    return '\n'.join(lines)
