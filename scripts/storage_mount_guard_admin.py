#!/usr/bin/env python3
"""Root-only, reversible protection of the internal directory beneath the SSD.

Run with native authentication. Bind the parent ONLY inside a private mount
namespace; never chmod the mounted EXT4 root, unmount the real disk or edit fstab.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import time

TARGET = Path('/mnt/sdisk-ssd-ext')
STATE = Path('/var/lib/sysworkspace-storage-governance')
ENV = {'PATH': '/usr/sbin:/usr/bin', 'LC_ALL': 'C', 'LANG': 'C'}


def run(argv, data=None):
    result = subprocess.run(argv, input=data, capture_output=True, timeout=30, env=ENV)
    if result.returncode:
        raise ValueError(f'{Path(argv[0]).name} failed, rc={result.returncode}; no stderr export')
    return result.stdout


def regular_parents(path):
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('redirected administrative path')


def save(value, name='underlay.json'):
    if name != 'underlay.json':
        raise ValueError('unknown administrative journal')
    regular_parents(STATE)
    STATE.mkdir(mode=0o700, exist_ok=True)
    info = STATE.stat()
    if info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o700:
        raise ValueError('administrative state must be root:root 0700')
    destination = STATE / name
    regular_parents(destination)
    fd, name = tempfile.mkstemp(prefix='.pending-', dir=STATE)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(value, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, destination)
        directory = os.open(STATE, os.O_DIRECTORY | os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def metadata(fd):
    info = os.fstat(fd)
    return {'uid': info.st_uid, 'gid': info.st_gid, 'mode': stat.S_IMODE(info.st_mode),
            'device': info.st_dev, 'inode': info.st_ino}


def same_metadata(current, saved):
    # st_dev is a kernel allocation and may change at reboot. The caller must
    # separately verify the persistent filesystem identity before comparing.
    return isinstance(saved, dict) and all(current[k] == saved.get(k)
                                          for k in ('uid', 'gid', 'mode', 'inode'))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--uuid', required=True)
    parser.add_argument('--action', choices=['plan', 'apply', 'rollback'], default='plan')
    parser.add_argument('--adopt-underlay-uuid', help='explicit filesystem identity for a reviewed schema-1 journal')
    args = parser.parse_args(argv)
    if os.geteuid() != 0:
        raise ValueError('native root authentication required; no privilege fallback')
    if not re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', args.uuid):
        raise ValueError('invalid filesystem UUID')
    target, journal_name = TARGET, 'underlay.json'
    regular_parents(target)
    regular_parents(STATE)
    probe = json.loads(run(['findmnt', '--json', '--target', str(target), '--output', 'TARGET,UUID,FSTYPE,OPTIONS,SOURCE']))['filesystems'][0]
    if (probe['target'] != str(target) or probe['uuid'] != args.uuid
            or probe['fstype'] != 'ext4' or 'rw' not in probe['options'].split(',')):
        raise ValueError('exact approved EXT4 mount required before administrative operation')
    external_info = target.stat()
    parent_fs = json.loads(run(['findmnt', '--json', '--target', str(target.parent),
                               '--output', 'UUID,FSTYPE,FSROOT']))['filesystems'][0]
    underlay_identity = {key: parent_fs[key] for key in ('uuid', 'fstype', 'fsroot')}
    if not underlay_identity['uuid'] or underlay_identity['fstype'] != 'btrfs':
        raise ValueError('identified internal BTRFS underlay required')
    # This process has a private copy of the mount table; host workloads continue
    # on their existing mounted filesystem throughout the operation.
    os.unshare(os.CLONE_NEWNS)
    run(['mount', '--make-rprivate', '/'])
    with tempfile.TemporaryDirectory(prefix='sysworkspace-storage-', dir='/run') as temporary:
        alias = Path(temporary) / 'parent'
        alias.mkdir(mode=0o700)
        run(['mount', '--bind', str(target.parent), str(alias)])
        try:
            bare = alias / target.name
            fd = os.open(bare, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                before = metadata(fd)
                if before['device'] == external_info.st_dev or before['device'] != target.parent.stat().st_dev:
                    raise ValueError('projection is not the internal underlay; refusing metadata changes')
                acl = run(['getfacl', '-cpn', '--', str(bare)]).decode()
                lock_fd = os.open('/run/lock/sysworkspace-storage-governance.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
                try:
                    if os.fstat(lock_fd).st_uid != 0:
                        raise ValueError('administrative lock is not root-owned')
                    fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    result = {'schema': 2, 'timestamp': time.time(), 'target': str(target),
                              'uuid': args.uuid, 'before': before, 'before_acl': acl,
                              'underlay_identity': underlay_identity,
                              'requested': {'uid': 0, 'gid': 0, 'mode': 0}, 'action': args.action,
                              'external_root_unchanged': True, 'applied': False}
                    if args.action == 'apply':
                        journal = STATE / journal_name
                        if journal.exists():
                            regular_parents(journal)
                            prior = json.loads(journal.read_text())
                            verify_journal(prior, target, args, underlay_identity)
                            if prior.get('applied') and same_metadata(before, prior.get('after')):
                                if prior.get('schema') == 1:
                                    prior.update(schema=2, underlay_identity=underlay_identity,
                                                 identity_adopted_at=time.time())
                                    save(prior, journal_name)
                                print(json.dumps({'status': 'already-protected', 'metadata': before,
                                                  'underlay_identity': underlay_identity}))
                                return 0
                            if prior.get('phase') != 'rolled-back' or not same_metadata(before, prior.get('after')):
                                raise ValueError('previous administrative journal requires review before replacement')
                        save(dict(result, phase='prepared'), journal_name)
                        try:
                            os.fchown(fd, 0, 0)
                            os.fchmod(fd, 0)
                        except BaseException:
                            os.fchown(fd, before['uid'], before['gid'])
                            os.fchmod(fd, before['mode'])
                            run(['setfacl', '--set-file=-', '--', str(bare)], acl.encode())
                            raise
                        result.update(applied=True, phase='complete', after=metadata(fd))
                        save(result, journal_name)
                    elif args.action == 'rollback':
                        journal = STATE / journal_name
                        regular_parents(journal)
                        prior = json.loads(journal.read_text())
                        verify_journal(prior, target, args, underlay_identity)
                        if not prior.get('applied') or not same_metadata(before, prior.get('after')):
                            raise ValueError('underlay changed after application; rollback refused')
                        old = prior['before']
                        os.fchown(fd, old['uid'], old['gid'])
                        os.fchmod(fd, old['mode'])
                        run(['setfacl', '--set-file=-', '--', str(bare)], prior['before_acl'].encode())
                        result.update(applied=False, phase='rolled-back', after=metadata(fd),
                                      restored_from_timestamp=prior['timestamp'], requested=old)
                        save(result, journal_name)
                    after = metadata(fd)
                    mounted_after = target.stat()
                    if (mounted_after.st_ino, mounted_after.st_uid, mounted_after.st_mode) != (external_info.st_ino, external_info.st_uid, external_info.st_mode):
                        raise ValueError('mounted external root metadata changed; inspect administrative journal')
                    print(json.dumps({'action': args.action, 'underlay': after,
                                      'underlay_identity': underlay_identity,
                                      'external_root_unchanged': True, 'applied': result['applied']}, indent=2))
                finally:
                    os.close(lock_fd)
            finally:
                os.close(fd)
        finally:
            run(['umount', str(alias)])
    return 0


def verify_journal(prior, target, args, identity):
    if prior.get('uuid') != args.uuid or prior.get('target') != str(target):
        raise ValueError('administrative journal has a different target')
    if prior.get('schema') == 1:
        if args.adopt_underlay_uuid != identity['uuid']:
            raise ValueError('legacy journal needs explicit reviewed --adopt-underlay-uuid')
    elif prior.get('schema') != 2 or prior.get('underlay_identity') != identity:
        raise ValueError('underlay persistent filesystem identity changed')


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f'storage underlay guard: {error}', file=__import__('sys').stderr)
        raise SystemExit(1)
