"""Narrow, reviewable remediation plans. Existing data needs explicit approval."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import time

from .common import command, contains, lock, plain_path, private_directory, write_json
from .discovery import process_snapshot

MESA_DIRS = {'mesa_shader_cache', 'mesa_shader_cache_db', 'mesa_shader_cache_sf'}


def signature(path):
    info = path.stat(follow_symlinks=False)
    return {'device': info.st_dev, 'inode': info.st_ino, 'mtime_ns': info.st_mtime_ns,
            'ctime_ns': info.st_ctime_ns, 'uid': info.st_uid}


def allowed_shader(project, path):
    project, path = plain_path(project), plain_path(path)
    if (not contains(project / '.build', path) or path.name not in MESA_DIRS
            or path.parent.name != 'cache' or path.parent.parent.name != 'profile'
            or not path.is_dir() or path.stat().st_uid != os.getuid()):
        raise ValueError('not an owned Mesa cache beneath a reviewed .build QA profile')
    return path


def activity(profile, runtime):
    hits = []
    for row in runtime['processes']:
        values = [row.get('cwd', ''), *row.get('path_environment', {}).values(),
                  *[r['path'].removesuffix(' (deleted)') for r in row.get('files', [])]]
        if any(value and contains(profile, value) for value in values):
            hits.append({'pid': row['pid'], 'start_ticks': row['start_ticks'], 'comm': row['comm']})
        if ('coucou' in row['comm'].lower() and not row.get('path_environment')
                and ('/.build/' in row.get('exe', '') or not row.get('exe'))):
            hits.append({'pid': row['pid'], 'start_ticks': row['start_ticks'], 'comm': row['comm'],
                         'reason': 'QA process with unavailable path environment'})
    return hits


def digest(plan):
    payload = {key: value for key, value in plan.items() if key != 'sha256'}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def shader_plan(project, state, spec):
    project = plain_path(project)
    inventory = json.loads(plain_path(state / 'build-inventory.json').read_text())
    if inventory['project'] != str(project):
        raise ValueError('build inventory belongs to another project')
    runtime = process_snapshot(spec)
    if not runtime.get('complete'):
        raise ValueError('runtime scope incomplete; no retirement plan can be authorized')
    rows, blocked = [], []
    for node in inventory['nodes']:
        if node['kind'] != 'protected-test-profile':
            continue
        profile = Path(node['path'])
        for name in sorted(MESA_DIRS):
            path = profile / 'cache' / name
            if not path.is_dir():
                continue
            allowed_shader(project, path)
            refs = activity(profile, runtime)
            row = {'path': str(path), 'profile': str(profile), 'identity': signature(path)}
            (blocked if refs else rows).append(dict(row, runtime_references=refs))
    rows = sorted({row['path']: row for row in rows}.values(), key=lambda row: row['path'])
    if rows:
        probe = command(['du', '-x', '-B1', '-s', '--', *[r['path'] for r in rows]], timeout=120)
        if not probe['ok']:
            raise ValueError('cache allocation measurement incomplete')
        sizes = {path: int(size) for line in probe['stdout'].splitlines() for size, path in [line.split('\t', 1)]}
        for row in rows:
            row['accounted_bytes'] = sizes[row['path']]
    plan = {'schema': 1, 'kind': 'coucou-qa-mesa-shaders', 'timestamp': time.time(),
            'project': str(project), 'paths': rows, 'blocked': blocked,
            'accounted_bytes': sum(r['accounted_bytes'] for r in rows), 'recoverable_bytes': None,
            'action': 'quarantine then delete only the listed generated Mesa shader caches',
            'protected': 'all source, target trees, SDKs, release checkpoints, profiles and their other data',
            'justification': 'Mesa documents these exact directories as generated compiled shader caches; scoped to recorded QA profiles',
            'source': 'https://docs.mesa3d.org/envvars.html#envvar-MESA_SHADER_CACHE_DIR',
            'impact': 'next execution recompiles shaders locally; graphics startup may be slower',
            'rollback': 'before deletion restore the quarantined directory if its old name remains absent; after deletion regenerate shaders offline',
            'risk': 'physical recovery may be small due to compression/reflinks; historical QA performance changes',
            'destructive_approval_required': True}
    plan['sha256'] = digest(plan)
    write_json(state / 'shader-plan.json', plan)
    return plan


def shader_prune(state, approved, spec):
    plan = json.loads(plain_path(state / 'shader-plan.json').read_text())
    if approved != plan.get('sha256') or digest(plan) != approved or plan['kind'] != 'coucou-qa-mesa-shaders':
        raise ValueError('approval does not match the exact current plan')
    project = plain_path(plan['project'])
    if not shutil.rmtree.avoids_symlink_attacks:
        raise ValueError('descriptor-safe directory removal unavailable')
    with lock(project / '.build/podman-shared-mount.lock', private_parent=False):
        runtime = process_snapshot(spec)
        if not runtime.get('complete'):
            raise ValueError('runtime scope incomplete; deletion refused')
        for row in plan['paths']:
            path = allowed_shader(project, Path(row['path']))
            if signature(path) != row['identity'] or activity(row['profile'], runtime):
                raise ValueError('cache identity or active references changed; prepare a new plan')
        quarantine = private_directory(project / '.build/storage-governance/shader-quarantine') / approved
        if os.path.lexists(quarantine):
            raise ValueError('quarantine exists; preserve and inspect the previous operation')
        quarantine.mkdir(mode=0o700)
        before = os.statvfs(project)
        receipt = {'schema': 1, 'plan_sha256': approved, 'phase': 'quarantining',
                   'quarantine': str(quarantine), 'moved': 0, 'deleted': 0,
                   'timestamp': time.time(), 'approved_paths': len(plan['paths'])}
        write_json(state / 'shader-prune.json', receipt)
        for index, row in enumerate(plan['paths']):
            source, dest = Path(row['path']), quarantine / str(index)
            fd = os.open(source, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                current = os.fstat(fd)
                if (current.st_dev, current.st_ino) != (row['identity']['device'], row['identity']['inode']):
                    raise ValueError('cache changed before quarantine')
                os.rename(source, dest)
                if (dest.stat().st_dev, dest.stat().st_ino) != (current.st_dev, current.st_ino):
                    raise ValueError('quarantine identity mismatch; no deletion performed')
            finally:
                os.close(fd)
            receipt['moved'] += 1
            if index % 100 == 0:
                write_json(state / 'shader-prune.json', receipt)
        receipt['phase'] = 'deleting-approved-caches'
        write_json(state / 'shader-prune.json', receipt)
        for index, row in enumerate(plan['paths']):
            path = quarantine / str(index)
            if signature(path)['inode'] != row['identity']['inode']:
                raise ValueError('quarantined cache changed; deletion stopped')
            shutil.rmtree(path)
            receipt['deleted'] += 1
            if index % 100 == 0:
                write_json(state / 'shader-prune.json', receipt)
        quarantine.rmdir()
        after = os.statvfs(project)
        receipt.update(phase='complete', completed=time.time(),
                       observed_filesystem_free_delta=(after.f_bavail - before.f_bavail) * after.f_frsize,
                       metric_limit='global statvfs delta includes concurrent activity and pending BTRFS transactions')
        write_json(state / 'shader-prune.json', receipt)
    return receipt
