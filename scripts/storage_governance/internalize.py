"""Reversible return of a reviewed external application profile to the NVMe."""
import ctypes
import os
from pathlib import Path
import stat
import time

from .common import command, contains, lock, plain_path, write_json
from . import mounts


def tree_boundary(root, allowed, limit=200000):
    """Follow only links within the reviewed tree, refuse cycles/special files."""
    queue = [(Path(root), frozenset())]
    count = 0
    links = []
    while queue:
        path, ancestors = queue.pop()
        resolved = path.resolve(strict=True)
        if not contains(allowed, resolved):
            raise ValueError('profile contains a link outside the reviewed external subtree')
        info = path.stat()
        count += 1
        if count > limit:
            raise ValueError('profile validation entry limit exceeded')
        if path.is_symlink():
            links.append({'path': str(path), 'resolved': str(resolved)})
        if stat.S_ISDIR(info.st_mode):
            identity = (info.st_dev, info.st_ino)
            if identity in ancestors:
                raise ValueError('cyclic profile link')
            with os.scandir(path) as entries:
                queue.extend((Path(e.path), ancestors | {identity}) for e in entries)
        elif not stat.S_ISREG(info.st_mode):
            raise ValueError('profile contains a socket or another special file; close application first')
    return {'entries': count, 'links': links}


def exchange(left, right):
    libc = ctypes.CDLL(None, use_errno=True)
    rename = libc.renameat2
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(-100, os.fsencode(left), -100, os.fsencode(right), 2):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))


def vscode(home, external, state, apply=False):
    """Only this reviewed migration; never copy authenticated data into Git."""
    home = plain_path(home)
    target = home / '.config/Code'
    plain_path(target.parent)
    expected = Path(external['mountpoint']) / 'Tesy/app-state/vscode'
    allowed = Path(external['mountpoint']) / 'Tesy'
    mounts.validate(external)
    if not target.is_symlink() or target.resolve() != expected:
        raise ValueError('VS Code path does not match the reviewed external profile link')
    # Process names alone can collide with Codex. Check executables for the
    # actual application and preserve all current processes.
    for path in Path('/proc').iterdir():
        if path.name.isdigit():
            try:
                executable = os.readlink(path / 'exe')
                if '/vscode/' in executable or executable.endswith('/code'):
                    raise ValueError('close VS Code before profile migration')
            except (FileNotFoundError, PermissionError):
                pass
    inventory = tree_boundary(expected, allowed)
    result = {'schema': 1, 'component': 'vscode-offline-profile', 'source': str(expected),
              'target': str(target), 'inventory': inventory,
              'original_external_data_preserved': True, 'applied': False,
              'rollback': 'close VS Code; exchange local directory with retained external link; reconcile any newer local changes before rollback'}
    if not apply:
        return result
    with lock(state / 'migration.lock'):
        stage = target.with_name('.Code.internal-' + str(time.time_ns()))
        plain_path(stage)
        stage.mkdir(mode=0o700)
        result['retained_external_link'] = str(stage)
        result['phase'] = 'copying'
        write_json(state / 'vscode-migration.json', result)
        # --copy-links materializes all four old external references. The
        # validated allowlist includes shared-records; do not leave nested SSD
        # dependencies in an otherwise local profile. No owner/group changes.
        argv = ['rsync', '-aHL', '--no-owner', '--no-group', '--', str(expected) + '/', str(stage) + '/']
        copied = command(argv, timeout=600, limit=100000)
        if not copied['ok']:
            result['copy_error'] = {k: v for k, v in copied.items() if k != 'stdout'}
            write_json(state / 'vscode-migration.json', result)
            raise ValueError('profile copy incomplete; source and original link preserved; inspect private receipt')
        # Revalidate source links/device and byte-compare without displaying data.
        mounts.validate(external)
        if tree_boundary(expected, allowed) != inventory:
            raise ValueError('profile topology changed during migration; original preserved')
        verified = command(['rsync', '-aHLnci', '--delete', '--no-owner', '--no-group', '--',
                            str(expected) + '/', str(stage) + '/'], timeout=600, limit=100000)
        if not verified['ok'] or verified['stdout'].strip():
            raise ValueError('profile checksum verification failed; original preserved')
        if any(p.is_symlink() for p in stage.rglob('*')):
            raise ValueError('copied profile still contains links; original preserved')
        if not target.is_symlink() or target.resolve() != expected:
            raise ValueError('profile link changed before publication')
        result['phase'] = 'ready-to-publish'
        write_json(state / 'vscode-migration.json', result)
        # One atomic exchange; the old link is retained at the stage name.
        exchange(stage, target)
        result['applied'] = True
        result['phase'] = 'complete'
        result['verified_with_rsync_checksum'] = True
        write_json(state / 'vscode-migration.json', result)
    return result
