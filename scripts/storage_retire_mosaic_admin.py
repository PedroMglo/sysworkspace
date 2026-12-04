#!/usr/bin/env python3
"""Retire only the reviewed obsolete MOSAIC bind alias; preserve all data."""
import argparse
import json
import os
from pathlib import Path
import pwd
import shutil
import stat
import subprocess
import tempfile
import time

STATE = Path('/var/lib/sysworkspace-storage-governance')


def command(argv):
    result = subprocess.run(argv, capture_output=True, timeout=30,
                            env={'PATH': '/usr/sbin:/usr/bin', 'LC_ALL': 'C'})
    if result.returncode:
        raise ValueError(f'{Path(argv[0]).name} failed: {result.returncode}; no forced unmount or deletion')
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--uuid', required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    caller = int(os.environ.get('PKEXEC_UID', '0'))
    if os.geteuid() != 0 or caller <= 0:
        raise ValueError('native root authentication of the account owner required')
    account = pwd.getpwuid(caller)
    home = Path(account.pw_dir)
    target = home / 'MOSAIC-out'
    external = Path('/mnt/sdisk-ssd-ext/MOSAIC-out')
    for path in (home, target, external, STATE, Path('/etc/fstab')):
        if any(p.is_symlink() for p in (path, *path.parents)):
            raise ValueError('redirected retirement path')
    mount = json.loads(command(['findmnt', '-J', '-T', str(target), '-o', 'TARGET,SOURCE,UUID,FSTYPE']))['filesystems'][0]
    if mount['target'] != str(target) or mount['uuid'] != args.uuid or mount['fstype'] != 'ext4' or mount['source'].split('[', 1)[-1] != '/MOSAIC-out]':
        raise ValueError('the exact reviewed MOSAIC bind is not mounted')
    primary = json.loads(command(['findmnt', '-J', '-T', str(external.parent), '-o', 'TARGET,UUID,FSTYPE']))['filesystems'][0]
    if primary != {'target': str(external.parent), 'uuid': args.uuid, 'fstype': 'ext4'}:
        raise ValueError('primary external mount identity differs')
    fstab = Path('/etc/fstab')
    original = fstab.read_bytes()
    expected = f'{external} {target} none bind,nofail,noauto,x-systemd.requires-mounts-for=/mnt/sdisk-ssd-ext 0 0\n'.encode()
    if original.splitlines(keepends=True).count(expected) != 1:
        raise ValueError('fstab entry differs from the reviewed exact obsolete line')
    STATE.mkdir(mode=0o700, exist_ok=True)
    if STATE.stat().st_uid != 0 or stat.S_IMODE(STATE.stat().st_mode) != 0o700:
        raise ValueError('unsafe administrative journal directory')
    operation = STATE / ('mosaic-retirement-' + str(time.time_ns()))
    # Plan reports mount identity only; it performs no host mutation.
    if not args.apply:
        print(json.dumps({'target': str(target), 'remove_exact_fstab_line': True,
                          'data_action': 'rename hidden internal directory and external directory to retired archive names; no deletion'}))
        return
    operation.mkdir(mode=0o700)
    backup = operation / 'fstab.before'
    backup.write_bytes(original)
    backup.chmod(0o600)
    archive = home / '.local/share/retired-workloads'
    if archive.is_symlink() or any(p.is_symlink() for p in archive.parents):
        raise ValueError('redirected internal archive path')
    archive.mkdir(parents=True, mode=0o700, exist_ok=True)
    if archive.stat().st_uid != caller or archive.stat().st_mode & 0o077:
        os.chown(archive, caller, account.pw_gid)
        archive.chmod(0o700)
    internal_archive = archive / ('mosaic-internal-' + str(time.time_ns()))
    external_archive = external.parent / ('.retired-mosaic-' + str(time.time_ns()))
    journal = {'phase': 'prepared', 'target': str(target), 'external': str(external),
               'internal_archive': str(internal_archive), 'external_archive': str(external_archive),
               'fstab_backup': str(backup), 'uuid': args.uuid}
    receipt = operation / 'receipt.json'
    def save():
        receipt.write_text(json.dumps(journal, indent=2) + '\n')
        receipt.chmod(0o600)
    save()
    # A normal unmount refuses active users. Never lazy/force unmount, never
    # unmount the shared primary SSD, and never touch other fstab entries.
    command(['umount', '--', str(target)])
    journal['phase'] = 'alias-unmounted'
    save()
    if target.stat().st_dev != home.stat().st_dev:
        raise ValueError('hidden directory is not on the internal filesystem')
    target.rename(internal_archive)
    journal['phase'] = 'internal-data-preserved'
    save()
    external.rename(external_archive)
    journal['phase'] = 'external-data-preserved'
    save()
    fd, pending = tempfile.mkstemp(prefix='.fstab-storage-', dir='/etc')
    os.close(fd)
    try:
        shutil.copy2(fstab, pending)
        with open(pending, 'wb') as stream:
            stream.write(b''.join(line for line in original.splitlines(keepends=True) if line != expected))
            stream.flush()
            os.fsync(stream.fileno())
        if fstab.read_bytes() != original:
            raise ValueError('fstab changed concurrently; original backup and data retained')
        os.replace(pending, fstab)
    finally:
        if os.path.exists(pending):
            os.unlink(pending)
    command(['systemctl', 'daemon-reload'])
    journal.update(phase='complete', no_data_deleted=True, primary_ssd_still_mounted=True)
    save()
    print(json.dumps(journal, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        raise SystemExit(f'MOSAIC retirement: {error}')
