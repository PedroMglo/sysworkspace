"""Read-only answer to: what would a clean reinstall from the remote recover?

Compares the active checkout and live HOME with the published branch. It runs
no manager, takes no lock, writes nothing outside a private temporary
directory and reports target names and states only, never file contents.
"""
import datetime as dt
import io
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import time

import manage

SOURCE_TREES = ('manifests', 'domains', 'profiles')
LIMITATIONS = (
    'Ficheiros de sistema (/etc, /usr/local): comparar com `sysworkspace drift`.',
    'Pacotes, Flatpaks e ferramentas da conta: comparar com `sysworkspace drift`.',
    'Dados pessoais, credenciais, chaves e cofres nunca estão no repositório; dependem de backup fora deste disco.',
    'Backups de transações HOME e journals de sistema ficam no disco interno e perdem-se com ele.',
    'A comparação usa refs remotas em cache; nem disponibilidade atual do GitHub nem ensaio de restauro são comprovados.',
)
# Ordered by how much would be lost with the disk.
HOME_RISK = {'unrecorded': 'lost', 'checkout-only': 'lost', 'mode-only': 'lost-metadata', 'error': 'unknown'}


def git(root, *args, check=True):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS='0', LC_ALL='C', GIT_TERMINAL_PROMPT='0')
    result = subprocess.run(['git', '-c', 'core.fsmonitor=false', '-c', 'core.untrackedCache=false', '-C', str(root), *args], capture_output=True, env=env, stdin=subprocess.DEVNULL, timeout=30, check=False)
    if check and result.returncode:
        raise ValueError(f'git {args[0]} failed: ' + result.stderr.decode(errors='replace').strip()[:200])
    return result.stdout.decode(errors='replace').strip() if result.returncode == 0 else None


def count(root, *args):
    value = git(root, 'rev-list', '--count', *args, check=False)
    return int(value) if value is not None else None


def published_ref(root, remote, ref):
    if ref:
        return ref
    head = git(root, 'symbolic-ref', '--quiet', '--short', f'refs/remotes/{remote}/HEAD', check=False)
    return head or f'{remote}/main'


def checkout(root, remote, ref, now, commit=None):
    common = Path(git(root, 'rev-parse', '--path-format=absolute', '--git-common-dir'))
    fetch_head = common / 'FETCH_HEAD'
    status = git(root, 'status', '--porcelain=v1', '--untracked-files=normal').splitlines()
    behind_ahead = git(root, 'rev-list', '--left-right', '--count', f'{commit or ref}...HEAD', check=False)
    behind, ahead = (int(v) for v in behind_ahead.split()) if behind_ahead else (None, None)
    return dict(path=str(root), branch=git(root, 'branch', '--show-current') or None,
                head=git(root, 'rev-parse', '--short', 'HEAD'),
                upstream=git(root, 'rev-parse', '--abbrev-ref', '@{upstream}', check=False),
                published_ref=ref, behind_published=behind, ahead_of_published=ahead,
                unpublished_commits=count(root, 'HEAD', '--not', f'--remotes={remote}'),
                modified_files=sum(not line.startswith('??') for line in status),
                untracked_files=sum(line.startswith('??') for line in status),
                last_fetch_age_hours=round((now - fetch_head.stat().st_mtime) / 3600, 1) if fetch_head.exists() else None)


def branches(root, remote):
    rows = []
    for name in git(root, 'for-each-ref', '--format=%(refname:short)', 'refs/heads').splitlines():
        unpublished = count(root, f'refs/heads/{name}', '--not', f'--remotes={remote}')
        if unpublished:
            rows.append(dict(branch=name, unpublished_commits=unpublished))
    return rows


def worktrees(root, remote, with_status):
    rows, item = [], {}
    for line in git(root, 'worktree', 'list', '--porcelain', '-z').split('\0'):
        if not line:
            if item:
                rows.append(item)
            item = {}
            continue
        key, _, value = line.partition(' ')
        if key == 'worktree':
            item = dict(path=value, branch=None, prunable=False, dirty=None,
                        unpublished_detached_commits=0)
        elif key == 'HEAD':
            item['head'] = value
        elif key == 'branch':
            item['branch'] = value.removeprefix('refs/heads/')
        elif key == 'detached':
            item['branch'] = '(detached)'
        elif key == 'prunable':
            item['prunable'] = True
    for row in rows:
        if row['branch'] == '(detached)':
            row['unpublished_detached_commits'] = count(root, row['head'], '--not', f'--remotes={remote}')
        if with_status and not row['prunable'] and Path(row['path']).is_dir():
            status = git(row['path'], 'status', '--porcelain=v1', '--untracked-files=normal', check=False)
            row['dirty'] = bool(status) if status is not None else None
    return rows


def published_sources(root, ref, destination):
    present = set((git(root, 'ls-tree', '--name-only', ref) or '').splitlines())
    trees = [name for name in SOURCE_TREES if name in present]
    if 'manifests' not in trees:
        raise ValueError('Published ref has no manifests: ' + ref)
    env = dict(os.environ, GIT_OPTIONAL_LOCKS='0')
    data = subprocess.run(['git', '-C', str(root), 'archive', '--format=tar', ref, '--', *trees],
                          capture_output=True, env=env, stdin=subprocess.DEVNULL, timeout=60, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(destination, filter='data')
    return destination


def evaluate(home, profile, target, source_root):
    relative, _, current, wanted, _ = manage.items(home, profile, [target], source_root=source_root)[0]
    del relative
    return current, wanted


def home_targets(home, profile, root, published_root):
    def manifest(base):
        data = json.loads((base / 'manifests/files.json').read_text())
        return {e['target']: e for e in data['files'] + data['symlinks']}

    local, published = manifest(root), manifest(published_root)
    rows = []
    for target in sorted(set(local) | set(published)):
        entry = published.get(target) or local[target]
        if entry.get('repository_template'):
            continue  # Rewritten from the checkout path; not a recoverable setting.
        try:
            if target in published:
                current, wanted = evaluate(home, profile, target, published_root)
                if current['type'] == 'external':
                    rows.append(dict(target=target, state='external'))
                    continue
                if manage.matches(current, wanted):
                    rows.append(dict(target=target, state='published'))
                    continue
                if current['type'] == 'absent':
                    rows.append(dict(target=target, state='absent'))
                    continue
                if current.get('type') == wanted.get('type') == 'file' and current.get('sha256') == wanted.get('sha256'):
                    rows.append(dict(target=target, state='mode-only'))
                    continue
            if target in local:
                current, wanted = evaluate(home, profile, target, root)
                if current['type'] == 'absent' and target not in published:
                    rows.append(dict(target=target, state='absent'))
                    continue
                if manage.matches(current, wanted):
                    rows.append(dict(target=target, state='checkout-only'))
                    continue
            rows.append(dict(target=target, state='unrecorded'))
        except (OSError, ValueError, KeyError) as error:
            rows.append(dict(target=target, state='error', reason=type(error).__name__ + ': ' + str(error)[:160]))
    return rows


def collect(root, home, profile='original', remote='origin', ref=None, worktree_status=True):
    started, now = time.monotonic(), time.time()
    root = Path(git(root, 'rev-parse', '--show-toplevel'))
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._/-]*', remote) or '..' in remote:
        raise ValueError('Invalid remote name')
    ref = published_ref(root, remote, ref)
    commit = git(root, 'rev-parse', '--verify', '--quiet', '--end-of-options', ref + '^{commit}', check=False)
    if commit is None:
        raise ValueError('Published ref not found locally; run `git fetch` first: ' + ref)
    # A local ref/branch/commit cannot be labelled published unless a cached
    # remote-tracking ref contains it. No network refresh is performed here.
    refs = git(root, 'for-each-ref', '--format=%(refname)', '--contains=' + commit,
               f'refs/remotes/{remote}/', check=False)
    if not refs:
        raise ValueError('Ref not proven published by cached remote branches; review or fetch separately')
    with tempfile.TemporaryDirectory(prefix='sysworkspace-readiness-') as temp:
        published_root = published_sources(root, commit, Path(temp))
        home_rows = home_targets(home, profile, root, published_root)
    trees = worktrees(root, remote, worktree_status)
    report = dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
                  question='What would the locally cached published configuration recover?',
                  publication_evidence='local-remote-tracking-refs-only',
                  compared_commit=commit, full_recovery='not-assessed',
                  checkout=checkout(root, remote, ref, now, commit), unpublished_branches=branches(root, remote),
                  worktrees=trees, home=home_rows, limitations=list(LIMITATIONS))
    states = {}
    for row in home_rows:
        states[row['state']] = states.get(row['state'], 0) + 1
    info = report['checkout']
    risks = []
    if info['unpublished_commits']:
        risks.append(f"{info['unpublished_commits']} commits do checkout ativo não estão em nenhuma branch de {remote}")
    if info['modified_files'] or info['untracked_files']:
        risks.append(f"{info['modified_files']} ficheiros alterados e {info['untracked_files']} não seguidos no checkout ativo")
    if report['unpublished_branches']:
        total = sum(b['unpublished_commits'] for b in report['unpublished_branches'])
        risks.append(f"{len(report['unpublished_branches'])} branches locais com {total} commits não publicados")
    dirty = [w for w in trees if w['dirty']]
    if dirty:
        risks.append(f'{len(dirty)} worktrees com alterações por commitar ou ficheiros não seguidos')
    detached = [w for w in trees if w['unpublished_detached_commits']]
    if detached:
        risks.append(f'{len(detached)} worktrees em HEAD detached com commits fora das refs remotas em cache')
    for state, label in (('unrecorded', 'alvos HOME ativos diferem de todas as fontes'),
                         ('checkout-only', 'alvos HOME ativos só coincidem com o checkout local'),
                         ('mode-only', 'alvos HOME ativos só diferem da fonte publicada nas permissões')):
        if states.get(state):
            risks.append(f'{states[state]} {label}')
    incomplete = (bool(states.get('error')) or info['unpublished_commits'] is None or
                  info['behind_published'] is None or info['ahead_of_published'] is None or
                  any(w['unpublished_detached_commits'] is None or (w['dirty'] is None and not w['prunable'])
                      for w in trees if Path(w['path']) != root))
    report['summary'] = dict(home=states, prunable_worktrees=sum(w['prunable'] for w in trees), risks=risks,
                             complete=not incomplete,
                             verdict='at-risk' if risks else ('incomplete' if incomplete else 'published'),
                             elapsed_seconds=round(time.monotonic() - started, 2))
    return report


def add_parser(subs):
    parser = subs.add_parser('recovery-readiness',
                             help='O que uma reinstalação a partir do remoto recuperaria; só leitura')
    parser.add_argument('--profile', default='original')
    parser.add_argument('--remote', default='origin')
    parser.add_argument('--ref', help='Ref publicada a comparar (omissão: <remote>/HEAD)')
    parser.add_argument('--checkout', type=Path, help='Checkout a avaliar (omissão: o que executa este comando)')
    parser.add_argument('--target-home', type=Path, default=Path.home())
    parser.add_argument('--no-worktree-status', action='store_true', help='Não inspecionar alterações em cada worktree')
    parser.add_argument('--check', action='store_true', help='Sair 1 com risco de perda e 2 se a avaliação ficar incompleta')
    parser.add_argument('--json', action='store_true')


def handle(args, root):
    try:
        report = collect(root, args.target_home.absolute(), args.profile, args.remote, args.ref,
                         not args.no_worktree_status)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print('recovery-readiness: ' + str(error), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        render(report)
    if not args.check:
        return 0
    return {'published': 0, 'at-risk': 1, 'incomplete': 2}[report['summary']['verdict']]


def render(report):
    info, summary = report['checkout'], report['summary']
    print(f"Checkout ativo: {info['path']} ({info['branch'] or 'detached'} @ {info['head']})")
    print(f"Comparado com {info['published_ref']}: {info['behind_published']} atrás, {info['ahead_of_published']} à frente;"
          f" último fetch há {info['last_fetch_age_hours']} h")
    print('Veredito:', {'published': 'HOME e repositório coincidem no âmbito das refs remotas em cache (restauro integral não avaliado)',
                        'at-risk': 'há estado que se perderia com o disco',
                        'incomplete': 'avaliação incompleta'}[summary['verdict']]
          + ('' if summary['complete'] else ' (avaliação incompleta)'))
    for risk in summary['risks']:
        print('  RISCO', risk)
    for branch in report['unpublished_branches']:
        print(f"  BRANCH {branch['branch']}: {branch['unpublished_commits']} commits não publicados")
    for row in report['home']:
        if row['state'] in HOME_RISK:
            print(f"  HOME {row['state']:13} {row['target']}" + (f" ({row['reason']})" if row.get('reason') else ''))
    print('HOME:', ', '.join(f'{k}={v}' for k, v in sorted(summary['home'].items())),
          f"; worktrees prunable={summary['prunable_worktrees']}; {summary['elapsed_seconds']} s")
    print('Fora deste relatório:')
    for line in report['limitations']:
        print('  -', line)
