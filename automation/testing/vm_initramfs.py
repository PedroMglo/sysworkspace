"""Rebuild one guest initramfs with native dracut; never a host boot manager."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_boot
import vm_common as vm
import vm_guest as guest

BOOT = Path('/boot')
DRACUT, LSINITRD = '/usr/bin/dracut', '/usr/bin/lsinitrd'
HOOK_TARGET = '/var/lib/dracut/hooks/pre-pivot/99-sysworkspace-initramfs.sh'
MAX_IMAGE = 256 * 1024 * 1024
PHASES = ('apply', 'rollback', 'recover', 'verify', 'reboot', 'poweroff',
          'apply-root', 'rollback-root', 'recover-root', 'verify-root', 'interrupt-root')


def locations(run_id, kernel):
    if (not isinstance(run_id, str) or not re.fullmatch('[a-f0-9]{32}', run_id)
            or not isinstance(kernel, str) or kernel in ('ALL', 'DEFAULT')
            or not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.+-]{0,127}', kernel)):
        raise ValueError('Only a concrete guest kernel and test identity are supported')
    directory = BOOT / ('.sysworkspace-initramfs-' + run_id)
    return dict(directory=directory, target=BOOT / ('initramfs-' + kernel + '.img'),
                original=directory / 'original.img', seed=directory / 'generated.img',
                candidate=directory / 'candidate.img', restore=directory / 'restore.img',
                hook=directory / 'hook.sh')


def build_command(run_id, kernel):
    paths = locations(run_id, kernel)
    # No --force, default image, all-kernels regeneration or arbitrary modules.
    return [DRACUT, '--hostonly', '--include', str(paths['hook']), HOOK_TARGET,
            str(paths['candidate']), kernel]


def verify_candidate(candidate, expected_hook):
    # lsinitrd can return zero for a missing member. Require the actual bytes;
    # use the canonical archive path, not the usr/lib alias in the guest image.
    content = guest.execute([LSINITRD, '-f', HOOK_TARGET, str(candidate)])
    if content != expected_hook:
        raise ValueError('Native initramfs hook bytes are missing or different')
    modules = guest.execute([LSINITRD, '-m', str(candidate)])
    if 'dracut modules:' not in modules or 'systemd' not in modules:
        raise ValueError('Native initramfs module listing is unavailable or unsupported')


def selected_initrd(text, kernel):
    lines = [line for line in text.splitlines() if re.match(r'^initrd\s', line)]
    values = shlex.split(lines[0].split(None, 1)[1]) if len(lines) == 1 else []
    if (len(values) != 1 or not re.fullmatch(
            r'/(?:boot/){0,2}initramfs-' + re.escape(kernel) + r'\.img', values[0])):
        raise ValueError('One literal conventional initramfs for the current kernel is required')
    return BOOT / Path(values[0]).name


def image_stamp(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_uid, value.st_gid,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def image_state(path):
    from workstation_core.home_transactions import identity

    vm.safe(path)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or not 1 <= before.st_size <= MAX_IMAGE:
            raise ValueError('Expected a bounded regular guest initramfs')
        data = stream.read(before.st_size + 1)
        attrs = {name: os.getxattr(stream.fileno(), name).hex() for name in sorted(os.listxattr(stream.fileno()))}
        publication = identity(path)  # Stable filesystem+inode, already used by HOME recovery.
        if publication['inode'] != before.st_ino or publication['filesystem'] != os.fstatvfs(stream.fileno()).f_fsid:
            raise ValueError('Guest initramfs filesystem identity changed')
        after = os.fstat(stream.fileno())
        if (len(data) != before.st_size or image_stamp(before) != image_stamp(after)
                or image_stamp(path.lstat()) != image_stamp(after)):
            raise ValueError('Guest initramfs changed during inspection')
    return dict(identity=publication, mode=stat.S_IMODE(before.st_mode),
                uid=before.st_uid, gid=before.st_gid, size=before.st_size,
                sha256=hashlib.sha256(data).hexdigest(), xattrs=attrs)


def sync_directory(path):
    descriptor = os.open(vm.safe(path), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def restore_original(state):
    paths = locations(state['run_id'], state['kernel'])
    if image_state(paths['original']) != state['original']:
        raise ValueError('Guest initramfs preimage changed; preserve all evidence')
    current = image_state(paths['target'])
    if current == state['original']:
        return False
    if current != state['generated']:
        raise ValueError('Guest initramfs conflict; independent edits must be preserved')
    os.link(paths['original'], paths['restore'], follow_symlinks=False)
    os.replace(paths['restore'], paths['target'])
    sync_directory(BOOT)
    assert image_state(paths['target']) == state['original']
    return True


def save(state):
    guest.save(state)
    guest.execute(['sync', '-f', str(guest.STATE)])


def unchanged_boot(state, boot):
    assert platform.release() == state['kernel']
    assert vm_boot.identity(guest.execute([vm_boot.GRUBBY, '--info=DEFAULT'])) == state['default']
    assert vm_boot.entries(boot) == state['entries']
    assert {p: vm_boot.snapshot(Path(p), boot) for p in vm_boot.INPUTS} == state['inputs']


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))  # Before any tool, image or state IO.
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if phase in ('apply', 'rollback', 'recover', 'verify'):
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, phase + '-root']))
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    from workstation_core import boot_policy as boot
    assert guest.execute(['getenforce']).strip() == 'Enforcing'
    kernel = platform.release()
    paths = locations(run_id, kernel)
    marker = Path('/run/initramfs') / ('sysworkspace-initramfs-' + run_id)
    if phase == 'apply-root':
        if guest.STATE.exists() or paths['directory'].exists() or marker.exists():
            raise ValueError('A fresh initramfs guest overlay is required')
        selected = vm_boot.identity(guest.execute([vm_boot.GRUBBY, '--info=DEFAULT']))
        assert selected['kernel'] == '/boot/vmlinuz-' + kernel
        entries = vm_boot.entries(boot)
        entry = entries[selected['id'] + '.conf']['text']
        assert selected_initrd(entry, kernel) == paths['target']
        original = image_state(paths['target'])
        assert original['uid'] == original['gid'] == 0 and original['mode'] in (0o600, 0o644)
        state = dict(run_id=run_id, scenario='initramfs', phase='prepared', boot=guest.boot_id(),
                     kernel=kernel, default=selected, entries=entries, original=original,
                     inputs={p: vm_boot.snapshot(Path(p), boot) for p in vm_boot.INPUTS})
        paths['directory'].mkdir(mode=0o700)
        os.link(paths['target'], paths['original'], follow_symlinks=False)
        hook = "#!/bin/sh\nmkdir -p /run/initramfs\nprintf '%s\\n' '" + run_id + "' > " + str(marker) + '\n'
        vm.write_private(paths['hook'], hook)
        paths['hook'].chmod(0o700)
        save(state)  # Private preimage and intent exist before native generation.
        guest.execute(build_command(run_id, kernel))
        verify_candidate(paths['candidate'], hook)
        os.chmod(paths['candidate'], original['mode'])
        # A private filename has its own default label, and restorecon alone
        # need not restore the SELinux user/role/range of the booted preimage.
        guest.execute(['chcon', '--reference=' + str(paths['original']), '--', str(paths['candidate'])])
        generated = image_state(paths['candidate'])
        assert generated['uid'] == generated['gid'] == 0
        assert generated['xattrs'].get('security.selinux') == original['xattrs'].get('security.selinux')
        assert generated['sha256'] != original['sha256']
        os.link(paths['candidate'], paths['seed'], follow_symlinks=False)
        state.update(generated=generated)
        save(state)
        assert image_state(paths['target']) == original
        guest.execute(['sync', '-f', str(paths['candidate'])])
        os.replace(paths['candidate'], paths['target'])
        sync_directory(BOOT)
        assert image_state(paths['target']) == generated
        unchanged_boot(state, boot)
        assert not marker.exists(), 'A rebuilt file is not evidence of runtime consumption'
        state.update(phase='applied')
        save(state)
        return dict(phase='apply', native_dracut=True, candidate_verified_with_lsinitrd=True,
                    private_preimage=True, selinux='Enforcing', current_kernel_only=True,
                    boot_entries_and_inputs_unchanged=True, runtime_marker_absent_before_reboot=True)
    state = json.loads(guest.STATE.read_text())
    assert state['run_id'] == run_id and state['scenario'] == 'initramfs' and state['kernel'] == kernel
    unchanged_boot(state, boot)
    if phase == 'interrupt-root':
        assert state['phase'] == 'prepared-interruption'
        assert image_state(paths['target']) == state['original']
        assert image_state(paths['seed']) == state['generated']
        os.link(paths['seed'], paths['candidate'], follow_symlinks=False)
        os.replace(paths['candidate'], paths['target'])
        sync_directory(BOOT)
        print(json.dumps(dict(image_published=True, completion_checkpoint_not_written=True)), flush=True)
        os._exit(99)
    assert state['boot'] != guest.boot_id()
    if phase in ('rollback-root', 'recover-root'):
        assert marker.read_text() == run_id + '\n'
        assert image_state(paths['target']) == state['generated']
    if phase == 'rollback-root':
        assert state['phase'] == 'applied'
        os.setxattr(paths['target'], 'user.sysworkspace-foreign', b'synthetic-independent-edit')
        try:
            restore_original(state)
        except ValueError as error:
            assert 'conflict' in str(error)
        else:
            raise AssertionError('Later metadata edits must block restoration')
        assert os.getxattr(paths['target'], 'user.sysworkspace-foreign') == b'synthetic-independent-edit'
        os.removexattr(paths['target'], 'user.sysworkspace-foreign')
        assert restore_original(state) and not restore_original(state)
        state.update(phase='prepared-interruption', boot=guest.boot_id())
        save(state)
        result = json.loads(guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'interrupt-root'], expected=99))
        assert result == dict(image_published=True, completion_checkpoint_not_written=True)
        assert json.loads(guest.STATE.read_text())['phase'] == 'prepared-interruption'
        return dict(phase='rollback', rebuilt_image_consumed_after_reboot=True,
                    later_metadata_conflict_preserved=True, original_inode_and_attributes_restored=True,
                    rollback_idempotent=True, interrupted_publication_before_completion_checkpoint=True)
    if phase == 'recover-root':
        assert state['phase'] == 'prepared-interruption'
        assert restore_original(state) and not restore_original(state)
        state.update(phase='recovered', boot=guest.boot_id())
        save(state)
        return dict(phase='recover', interrupted_image_consumed_after_reboot=True,
                    original_image_recovered=True, recovery_idempotent=True,
                    boot_entries_and_inputs_unchanged=True)
    assert phase == 'verify-root' and state['phase'] == 'recovered'
    assert image_state(paths['target']) == state['original'] and not marker.exists()
    return dict(phase='verify', original_image_booted_after_recovery=True,
                runtime_marker_absent=True, original_inode_and_attributes_retained=True,
                selinux='Enforcing', private_preimages_retained_in_guest=True,
                host_boot_configuration_changed=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=PHASES)
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
