"""User retention rules for chosen paths: age/size limits, receipts, never outside the rule root."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time

from . import mounts
from .common import contains, lock, plain_path, private_directory, write_json
from .policy import ROOT, expand

RULES = ROOT / 'domains/storage/policies/retention-rules.json'
RECENT_WRITE_SECONDS = 600
RECEIPTS_KEPT = 200
UNITS = {'m': 60, 'h': 3600, 'd': 86400}
SIZES = {'K': 1024, 'M': 1024 ** 2, 'G': 1024 ** 3, 'T': 1024 ** 4}


def duration(text):
    match = re.fullmatch(r'(\d+)([mhd])', text)
    if not match or int(match[1]) == 0:
        raise ValueError('duration must look like 30m, 48h or 7d')
    return int(match[1]) * UNITS[match[2]]


def size(text):
    match = re.fullmatch(r'(\d+)([KMGT])i?B?', text)
    if not match or int(match[1]) == 0:
        raise ValueError('size must look like 500M or 10G (binary units)')
    return int(match[1]) * SIZES[match[2]]


def human_duration(seconds):
    for suffix, unit in (('d', 86400), ('h', 3600), ('m', 60)):
        if seconds % unit == 0:
            return f'{seconds // unit}{suffix}'
    return f'{seconds}s'


def human_size(value):
    for suffix in ('T', 'G', 'M', 'K'):
        if value >= SIZES[suffix]:
            return f'{value / SIZES[suffix]:.4g} {suffix}iB'
    return f'{value} B'


def load(path=RULES):
    data = json.loads(plain_path(path).read_text())
    if data.get('schema') != 1 or not isinstance(data.get('rules'), list):
        raise ValueError('unsupported retention rules file')
    seen = set()
    for rule in data['rules']:
        validate_rule(rule)
        if rule['id'] in seen:
            raise ValueError('duplicate retention rule id')
        seen.add(rule['id'])
    return data


def save(data, path=RULES):
    for rule in data['rules']:
        validate_rule(rule)
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')


def validate_rule(rule):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,40}', str(rule.get('id', ''))):
        raise ValueError('rule id must be a short lowercase slug')
    if rule.get('max_age_seconds') is None and rule.get('max_bytes') is None:
        raise ValueError('a rule needs an age and/or size limit')
    for key in ('max_age_seconds', 'max_bytes', 'every_seconds'):
        value = rule.get(key)
        if value is not None and (type(value) is not int or value <= 0):
            raise ValueError(f'invalid {key}')
    if type(rule.get('enabled')) is not bool or not str(rule.get('path', '')).startswith(('/', '@HOME@/')):
        raise ValueError('rule needs an absolute path and enabled flag')
    return rule


def forbidden(root, spec, home):
    """Refuse roots that are, contain or sit inside critical locations."""
    home = Path(home)
    critical = [Path(p) for p in spec['critical_paths']]
    critical += [Path(r['path']) for r in spec['resources'] if r['tier'] in ('T0', 'T1')]
    critical += [home / '.local/state', ROOT]
    if root in (Path('/'), home) or contains(root, home):
        return 'rule root would include HOME or the filesystem root'
    for path in critical:
        if contains(root, path):
            return f'rule root contains protected path {path}'
        if path in (home / '.local/state', ROOT) or str(path) in spec['critical_paths']:
            if contains(path, root):
                return f'rule root is inside protected path {path}'
    return None


def open_paths(root):
    """Paths below root held open by any readable process; scope is reported."""
    held, partial = set(), False
    for pid in os.listdir('/proc'):
        if not pid.isdigit():
            continue
        try:
            fds = os.listdir(f'/proc/{pid}/fd')
        except OSError:
            partial = True
            continue
        for fd in fds:
            try:
                target = os.readlink(f'/proc/{pid}/fd/{fd}')
            except OSError:
                continue
            if target.startswith(str(root) + '/'):
                held.add(target.removesuffix(' (deleted)'))
    return held, partial


def sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def released(path, root, marker):
    # Producers release one subtree at a time; a marker at the rule root never releases everything.
    for directory in [path.parent, *path.parent.parents]:
        if directory == root:
            break
        marker_path = directory / marker
        if marker_path.is_file() and not marker_path.is_symlink():
            return True
    return False


def scan(rule, root, now, external, home):
    files, preserved = [], {}

    def keep(reason):
        preserved[reason] = preserved.get(reason, 0) + 1

    device = root.stat().st_dev
    held, partial = open_paths(root)
    copy_root = Path(expand(rule['verified_copy'], home)) if rule.get('verified_copy') else None
    copy_ok = None
    if copy_root:
        try:
            if not external or not contains(Path(external['mountpoint']), copy_root):
                raise ValueError('verified copy must live on the configured external mount')
            mounts.validate(external)
            copy_ok = copy_root.is_dir()
        except (OSError, ValueError):
            copy_ok = False
    stack = [root]
    while stack:
        with os.scandir(stack.pop()) as entries:
            for entry in entries:
                info = entry.stat(follow_symlinks=False)
                path = Path(entry.path)
                if stat.S_ISLNK(info.st_mode):
                    keep('symlink')
                elif stat.S_ISDIR(info.st_mode):
                    if info.st_dev != device:
                        keep('other-filesystem')
                    else:
                        stack.append(path)
                elif not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
                    keep('not-owned-regular-file')
                else:
                    files.append((path, info))
    rows = []
    for path, info in files:
        reason = None
        if info.st_nlink > 1:
            reason = 'hardlink'
        elif now - info.st_mtime < RECENT_WRITE_SECONDS:
            reason = 'recent-write'
        elif str(path) in held:
            reason = 'in-use'
        elif rule.get('release_marker') and path.name != rule['release_marker'] and not released(path, root, rule['release_marker']):
            reason = 'not-released'
        elif rule.get('release_marker') and path.name == rule['release_marker']:
            reason = 'release-marker'
        elif copy_root is not None:
            if not copy_ok:
                reason = 'external-copy-unavailable'
            else:
                copy = copy_root / path.relative_to(root)
                try:
                    if copy.is_symlink() or copy.stat().st_size != info.st_size or sha256(copy) != sha256(path):
                        reason = 'copy-mismatch'
                except OSError:
                    reason = 'copy-missing'
        rows.append({'path': str(path), 'bytes': info.st_blocks * 512, 'mtime': info.st_mtime,
                     'identity': [info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size], 'protected': reason})
        if reason:
            keep(reason)
    return rows, preserved, partial


def decide(rule, rows, now):
    removable = sorted((r for r in rows if not r['protected']), key=lambda r: r['mtime'])
    chosen = {}
    if rule.get('max_age_seconds'):
        for row in removable:
            if now - row['mtime'] >= rule['max_age_seconds']:
                chosen[row['path']] = dict(row, reason='age')
    total = sum(r['bytes'] for r in rows) - sum(r['bytes'] for r in chosen.values())
    if rule.get('max_bytes'):
        for row in removable:
            if total <= rule['max_bytes']:
                break
            if row['path'] not in chosen:
                chosen[row['path']] = dict(row, reason='size')
                total -= row['bytes']
    over = max(0, total - rule['max_bytes']) if rule.get('max_bytes') else 0
    return sorted(chosen.values(), key=lambda r: r['mtime']), total, over


def evaluate(rule, spec, home=None, now=None, external=None):
    home = Path(home or Path.home())
    now = time.time() if now is None else now
    root = plain_path(expand(rule['path'], home))
    problem = forbidden(root, spec, home)
    if problem:
        raise ValueError(problem)
    if not root.is_dir() or root.stat().st_uid != os.getuid():
        raise ValueError('rule path must be an existing directory owned by this user')
    rows, preserved, partial = scan(rule, root, now, external, home)
    chosen, total, over = decide(rule, rows, now)
    return {'rule': rule['id'], 'root': str(root), 'files': len(rows), 'bytes': sum(r['bytes'] for r in rows),
            'remove': chosen, 'preserved': preserved, 'bytes_after': total, 'bytes_over_limit': over,
            'in_use_scan': 'partial' if partial else 'complete'}


def remove(plan):
    removed, failed = [], []
    for row in plan['remove']:
        path = Path(row['path'])
        try:
            info = path.lstat()
            if [info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size] != row['identity'] or info.st_nlink != 1:
                failed.append({'path': row['path'], 'reason': 'changed-since-plan'})
                continue
            path.unlink()
            removed.append({'path': row['path'], 'bytes': row['bytes'], 'reason': row['reason']})
        except OSError as error:
            failed.append({'path': row['path'], 'reason': type(error).__name__})
    return removed, failed


def run(rule, spec, state, home=None, now=None, external=None):
    now = time.time() if now is None else now
    directory = private_directory(Path(state) / 'retention' / rule['id'])
    try:
        with lock(directory / 'run.lock'):
            return _run_locked(rule, spec, directory, home, now, external)
    except BlockingIOError:
        return {'rule': rule['id'], 'error': 'another run of this rule is in progress', 'removed': []}


def _run_locked(rule, spec, directory, home, now, external):
    try:
        plan = evaluate(rule, spec, home, now, external)
        removed, failed = remove(plan)
        receipt = {'time': dt.datetime.fromtimestamp(now, dt.timezone.utc).isoformat(), 'rule': rule['id'],
                   'root': plan['root'], 'removed': removed, 'failed': failed,
                   'preserved': plan['preserved'], 'bytes_removed': sum(r['bytes'] for r in removed),
                   'bytes_over_limit': plan['bytes_over_limit'], 'in_use_scan': plan['in_use_scan']}
    except (OSError, ValueError) as error:
        receipt = {'time': dt.datetime.fromtimestamp(now, dt.timezone.utc).isoformat(), 'rule': rule['id'],
                   'error': str(error), 'removed': []}
    log = directory / 'receipts.jsonl'
    lines = log.read_text().splitlines()[-(RECEIPTS_KEPT - 1):] if log.exists() else []
    log.write_text('\n'.join([*lines, json.dumps(receipt, ensure_ascii=False)]) + '\n')
    log.chmod(0o600)
    write_json(directory / 'last.json', dict(receipt, epoch=now))
    return receipt


def last(rule, state):
    path = Path(state) / 'retention' / rule['id'] / 'last.json'
    return json.loads(path.read_text()) if path.exists() else None


def due(rule, state, now):
    previous = last(rule, state)
    return rule['enabled'] and (previous is None or now - previous['epoch'] >= rule.get('every_seconds', 3600))
