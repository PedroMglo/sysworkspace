"""Repair five missing vendor boot inputs only in a guarded disposable UEFI guest.

This fixture is not a production boot manager. It tests same-version offline DNF
reinstallation, content/attribute rollback and a post-transaction interruption.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_boot
import vm_bootloader_packages as packages
import vm_common as vm
import vm_guest as guest
import vm_guest_packages as bundle
import vm_runtime as runtime
import vm_uefi

TARGETS = ('/boot/efi/EFI/BOOT/BOOTX64.EFI', '/boot/efi/EFI/fedora/shimx64.efi',
           '/boot/efi/EFI/fedora/grubx64.efi', '/boot/efi/EFI/fedora/grub.cfg', '/boot/grub2/grub.cfg')
PAYLOADS = dict(zip(TARGETS[:3], (
    '/usr/lib/efi/shim/16.1-5/EFI/BOOT/BOOTX64.EFI',
    '/usr/lib/efi/shim/16.1-5/EFI/fedora/shimx64.efi',
    '/usr/lib/efi/grub2/1:2.12-56.fc44/EFI/fedora/grubx64.efi')))
BACKUP = Path('/var/lib/sysworkspace-rebuild/bootloader-preimages')
MAX_FILE = 8 * 1024 * 1024
PHASES = ('apply', 'rollback', 'recover', 'verify', 'reboot', 'poweroff',
          'apply-root', 'rollback-root', 'recover-root', 'verify-root', 'interrupt-root')


def read_file(path):
    vm.safe(path)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if (not stat.S_ISREG(before.st_mode) or not 1 <= before.st_size <= MAX_FILE
                or before.st_uid != os.geteuid() or before.st_mode & 0o022):
            raise ValueError('Expected a bounded, owned, protected guest boot file')
        raw = stream.read(before.st_size + 1)
        attrs = {n: os.getxattr(stream.fileno(), n).hex() for n in os.listxattr(stream.fileno())}
        def stamp(info):
            return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid,
                    info.st_size, info.st_mtime_ns, info.st_ctime_ns)
        if (len(raw) != before.st_size or stamp(before) != stamp(os.fstat(stream.fileno()))
                or stamp(before) != stamp(path.lstat())):
            raise ValueError('Guest boot file changed during inspection')
    return raw, dict(sha256=hashlib.sha256(raw).hexdigest(), mode=stat.S_IMODE(before.st_mode),
                     uid=before.st_uid, gid=before.st_gid, size=len(raw), xattrs=attrs)


def snapshot():
    return {p: read_file(Path(p))[1] for p in TARGETS}


def sync_directory(path):
    descriptor = os.open(vm.safe(path), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def restore(state):
    # Preflight ALL destinations/preimages before replacing even the first file.
    if snapshot() != state['repaired']:
        raise ValueError('Guest boot rollback conflict; preserve later content/attribute edits')
    images = {}
    for index, target in enumerate(TARGETS):
        raw, _ = read_file(BACKUP / str(index))
        if hashlib.sha256(raw).hexdigest() != state['original'][target]['sha256']:
            raise ValueError('Guest boot preimage changed; preserve all evidence')
        images[target] = raw
    for target, raw in images.items():
        path, value = Path(target), state['original'][target]
        descriptor, temporary = tempfile.mkstemp(prefix='.sysworkspace-restore-', dir=path.parent)
        try:
            with os.fdopen(descriptor, 'wb') as stream:
                stream.write(raw)
                os.fchown(stream.fileno(), value['uid'], value['gid'])
                os.fchmod(stream.fileno(), value['mode'])
                # Match the complete attribute set, including the SELinux label.
                attrs = {n: os.getxattr(stream.fileno(), n) for n in os.listxattr(stream.fileno())}
                for name in attrs:
                    if name not in value['xattrs']:
                        os.removexattr(stream.fileno(), name)
                for name, encoded in value['xattrs'].items():
                    desired = bytes.fromhex(encoded)
                    # FAT exposes an effective SELinux label but cannot set it.
                    # Equal inherited metadata requires no write; real differences
                    # must still fail, never silently ignore EOPNOTSUPP.
                    if attrs.get(name) != desired:
                        os.setxattr(stream.fileno(), name, desired)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
            sync_directory(path.parent)
        finally:
            if os.path.lexists(temporary):
                os.unlink(temporary)
    assert snapshot() == state['original']


def payload_hashes(text):
    lines = text.splitlines()
    if len(text) > 1024 * 1024 or not lines or lines[0] != '8':
        raise ValueError('Expected SHA256 vendor RPM file digests')
    result = {}
    for line in lines[1:]:
        fields = line.split('\t')
        if len(fields) != 2:
            raise ValueError('Malformed vendor file digest record')
        if fields[0] in PAYLOADS.values():
            if fields[0] in result or not re.fullmatch('[a-f0-9]{64}', fields[1]):
                raise ValueError('Ambiguous or missing vendor EFI payload digest')
            result[fields[0]] = fields[1]
    return result


def save(state):
    guest.save(state)
    guest.execute(['sync', '-f', str(guest.STATE)])


def unchanged(state):
    from workstation_core import boot_policy

    assert platform.release() == state['kernel']
    assert bundle.inventory(guest) == state['packages']
    assert vm_boot.identity(guest.execute([vm_boot.GRUBBY, '--info=DEFAULT'])) == state['default']
    assert vm_boot.entries(boot_policy) == state['entries']


def repair(run_id, state):
    # Verify/snapshot the COMPLETE offline bundle before removing any fixture file.
    with tempfile.TemporaryDirectory(prefix='sysworkspace-guest-boot-rpms-') as temporary:
        artifacts, digests = [], {}
        for value in packages.packages(guest.ROOT):
            raw = runtime.verified_bytes(guest.ROOT / ('local/' + packages.STAGING) / value['filename'], value)
            path = Path(temporary) / value['filename']
            path.write_bytes(raw)
            path.chmod(0o600)
            runtime.signature(path, vm.environment()['signer_fingerprint'], guest.execute)
            packages.artifact_identity(path, value, guest.execute)
            current = payload_hashes(guest.execute(['/usr/bin/rpm', *runtime.RPM_OPTIONS, '-qp', '--qf',
                '%{FILEDIGESTALGO}\n[%{FILENAMES}\t%{FILEDIGESTS}\n]', '--', str(path)]))
            if set(digests) & set(current):
                raise ValueError('Multiple vendor EFI payload providers')
            digests.update(current)
            artifacts.append(str(path))
        if set(digests) != set(PAYLOADS.values()):
            raise ValueError('Signed bundle lacks selected EFI payloads')
        if '--no-grubenv-update' not in guest.execute(['/usr/sbin/grub2-mkconfig', '--help']):
            raise ValueError('Native GRUB generator cannot preserve the BLS command lines')
        unchanged(state)
        guest.guard(run_id, root_phase=True)
        for target in TARGETS:
            # Refuse external paths and unexpected edits before every removal.
            if read_file(Path(target))[1] != state['original'][target]:
                raise ValueError('Guest boot input changed before repair fixture')
        for target in TARGETS:
            Path(target).unlink()
            sync_directory(Path(target).parent)
        # The vendor common script regenerates a missing main config with default
        # grubenv/BLS updates. Generate it explicitly first with that effect off;
        # its existence then prevents the scriptlet's broad regeneration.
        guest.execute(['/usr/sbin/grub2-mkconfig', '--no-grubenv-update', '-o', TARGETS[-1]])
        unchanged(state)
        guest.execute(['/usr/bin/dnf', '--assumeyes', '--disablerepo=*',
            '--setopt=localpkg_gpgcheck=1', '--setopt=install_weak_deps=False',
            bundle.protect(state['packages']), 'reinstall', *artifacts])
        repaired = snapshot()
        for target, source in PAYLOADS.items():
            if repaired[target]['sha256'] != digests[source]:
                raise ValueError('Published EFI bytes do not match the signed vendor payload')
        for target in TARGETS[3:]:
            guest.execute(['/usr/bin/grub2-script-check', target])
        unchanged(state)
    return repaired


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if phase in ('apply', 'rollback', 'recover', 'verify'):
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, phase + '-root']))
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    from workstation_core import boot_policy
    mode = vm_uefi.observe()
    if phase == 'apply-root':
        if guest.STATE.exists() or BACKUP.exists() or Path('/run/ostree-booted').exists():
            raise ValueError('A fresh conventional Fedora UEFI guest is required')
        mount = json.loads(guest.execute(['findmnt', '-J', '--mountpoint', '/boot/efi', '--output', 'TARGET,FSTYPE']))
        if mount != {'filesystems': [{'target': '/boot/efi', 'fstype': 'vfat'}]}:
            raise ValueError('A mounted guest FAT ESP is required')
        before = bundle.inventory(guest)
        for value in packages.packages(guest.ROOT):
            if [r for r in before if r.startswith(value['name'] + '\t')] != [bundle.expected(value)]:
                raise ValueError('Only exact, already-installed versions may be reinstalled')
        state = dict(scenario='bootloader-recovery', run_id=run_id, phase='prepared', boot=guest.boot_id(),
            kernel=platform.release(), packages=before, original=snapshot(),
            default=vm_boot.identity(guest.execute([vm_boot.GRUBBY, '--info=DEFAULT'])),
            entries=vm_boot.entries(boot_policy))
        BACKUP.mkdir(mode=0o700)
        for index, target in enumerate(TARGETS):
            raw, metadata = read_file(Path(target))
            assert metadata == state['original'][target]
            path = BACKUP / str(index)
            with path.open('xb') as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            path.chmod(0o600)
        sync_directory(BACKUP)
        save(state)
        state.update(repaired=repair(run_id, state), phase='applied')
        save(state)
        return dict(phase='apply', same_version_offline_reinstall=True, signed_vendor_payloads=3,
                    missing_inputs_reconstructed=5, native_grub_syntax_checks=True,
                    explicit_generator_preserved_bls_command_lines=True,
                    packages_and_bls_preserved=True, **mode)
    state = json.loads(guest.STATE.read_text())
    assert state['scenario'] == 'bootloader-recovery' and state['run_id'] == run_id
    if phase == 'interrupt-root':
        assert state['phase'] == 'prepared-interruption'
        state.update(repaired=repair(run_id, state), phase='repair-return-pending')
        save(state)  # Native DNF completed; final successful-operation receipt deliberately absent.
        print(json.dumps(dict(native_transaction_completed=True, operation_receipt_written=False)), flush=True)
        os._exit(99)
    assert state['boot'] != guest.boot_id()
    unchanged(state)
    if phase == 'rollback-root':
        assert state['phase'] == 'applied' and snapshot() == state['repaired']
        target = Path(TARGETS[-1])
        content = read_file(target)[0]
        target.write_bytes(content + b'\n# independent guest edit\n')
        edited = snapshot()
        try:
            restore(state)
        except ValueError as error:
            assert 'conflict' in str(error) and snapshot() == edited
        else:
            raise ValueError('Rollback discarded an independent content edit')
        target.write_bytes(content)
        restore(state)
        unchanged(state)
        state.update(phase='prepared-interruption', boot=guest.boot_id())
        save(state)
        result = json.loads(guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'interrupt-root'], expected=99))
        assert result == dict(native_transaction_completed=True, operation_receipt_written=False)
        return dict(phase='rollback', repaired_boot_completed=True, content_conflict_refused_before_any_restore=True,
                    original_bytes_and_attributes_restored=True, interrupted_after_native_transaction=True, **mode)
    if phase == 'recover-root':
        assert state['phase'] == 'repair-return-pending' and snapshot() == state['repaired']
        restore(state)
        unchanged(state)
        state.update(phase='recovered', boot=guest.boot_id())
        save(state)
        return dict(phase='recover', interrupted_repair_boot_completed=True,
                    original_bytes_and_attributes_restored=True, **mode)
    assert phase == 'verify-root' and state['phase'] == 'recovered' and snapshot() == state['original']
    for value in packages.packages(guest.ROOT):
        vm.safe(guest.ROOT / ('local/' + packages.STAGING) / value['filename']).unlink()
    return dict(phase='verify', recovered_boot_completed=True, packages_and_bls_preserved=True,
                private_preimages_retained=True, staged_rpms_removed=True, host_boot_changed=False,
                identical_independent_replacements_proven=False, offline_rescue_media_proven=False, **mode)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=PHASES)
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
