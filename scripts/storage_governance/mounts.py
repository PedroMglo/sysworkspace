"""Fail-closed external execution in a private, non-propagating mount namespace."""
import json
import os
from pathlib import Path
import subprocess
import sys

from .common import command, plain_path


def flatten(rows):
    result = []
    for row in rows:
        result.append({k: v for k, v in row.items() if k != 'children'})
        result.extend(flatten(row.get('children', [])))
    return result


def inventory():
    probe = command(['findmnt', '--json', '--output', 'TARGET,SOURCE,FSTYPE,OPTIONS,UUID,MAJ:MIN'])
    if not probe['ok']:
        return {'ok': False, 'probe': probe}
    return {'ok': True, 'mounts': flatten(json.loads(probe['stdout'])['filesystems'])}


def for_path(path, rows):
    path = str(Path(path).resolve())
    matches = [r for r in rows if path == r['target'] or path.startswith(r['target'].rstrip('/') + '/')]
    return max(matches, key=lambda r: len(r['target'])) if matches else None


def validate(config, rows=None):
    target = str(plain_path(config['mountpoint']))
    if not config.get('uuid') or config.get('fstype') != 'ext4':
        raise ValueError('external execution needs an explicit UUID and ext4 policy')
    if rows is None:
        probe = inventory()
        if not probe['ok']:
            raise ValueError('mount inventory unavailable')
        rows = probe['mounts']
    matches = [r for r in rows if r['target'] == target]
    if len(matches) != 1:
        raise ValueError('expected one real mount at the exact external mountpoint')
    mount = matches[0]
    if (mount.get('uuid') != config['uuid'] or mount.get('fstype') != config['fstype']
            or 'rw' not in mount.get('options', '').split(',')):
        raise ValueError('external mount identity, filesystem or read/write state mismatch')
    device = Path('/dev/disk/by-uuid') / config['uuid']
    if not device.exists():
        raise ValueError('external device unavailable')
    # A directory FD pins the mounted filesystem. Do not write a readiness file
    # or create a missing directory below a possibly absent mount.
    fd = os.open(target, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        if os.fstat(fd).st_dev != os.stat(device).st_rdev:
            raise ValueError('device number differs from mounted filesystem')
        os.fstatvfs(fd)
    finally:
        os.close(fd)
    return mount


def effective_probe(config):
    """Check real write/flush/read availability after namespace isolation.

    An anonymous EXT4 inode leaves no readiness filename or user data behind.
    Mount metadata alone can remain cached after a USB failure.
    """
    validate(config)
    directory = os.open(config['mountpoint'], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fd = os.open('.', os.O_TMPFILE | os.O_RDWR, 0o600, dir_fd=directory)
        try:
            value = os.urandom(32)
            if os.write(fd, value) != len(value):
                raise OSError('short external readiness write')
            os.fsync(fd)
            if os.pread(fd, len(value), 0) != value:
                raise OSError('external readiness readback mismatch')
        finally:
            os.close(fd)
    finally:
        os.close(directory)


def external_run(config, argv, cli):
    if not argv:
        raise ValueError('external command is required')
    validate(config)
    # No fallback when namespaces are unsupported. Recheck inside the namespace
    # after unshare has recursively made mounts private. Host umounts cannot
    # expose the internal directory to this child. Device removal yields IO
    # errors on the pinned filesystem, rather than a path on the NVMe.
    return subprocess.call(['unshare', '--user', '--map-current-user', '--mount',
                            '--propagation', 'private', '--', sys.executable, str(cli),
                            '_external-child', '--mountpoint', config['mountpoint'],
                            '--uuid', config['uuid'], '--', *argv])
