"""File-only libvirt USB policy lifecycle in the disposable guest; no devices."""
import argparse
import contextlib
import grp
import io
import json
import os
from pathlib import Path
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_common as vm
import vm_guest as guest
import vm_pam_behavior as accounts

GROUP = 'libvirt-usb-access'
TARGET = Path('/etc/udev/rules.d/99-sandisk-extreme-libvirt.rules')
STATE = Path('/var/lib/sysworkspace-rebuild/libvirt-usb-fixture.json')
NSS_GROUP, GID = 'libvirt', 21004  # Disposable parser prerequisite, never host policy.
SENTINEL = b'# Independent policy written after the completed fixture transaction.\n'
PHASES = ('apply', 'rollback', 'verify', 'reboot', 'poweroff',
          'apply-root', 'rollback-root', 'verify-root', 'interrupt-root')


def policy(system):
    payload = system.transaction([GROUP], compile_selinux=False)
    if (payload['groups'] != [GROUP] or len(payload['files']) != 1
            or payload['files'][0]['path'] != str(TARGET)
            or payload['files'][0]['owner'] != 'root:root'
            or int(payload['files'][0]['mode'], 8) != 0o644
            or payload['actions'] != [dict(kind='daemon-reload', group='*', watch=['/etc/systemd/'])]):
        raise ValueError('Libvirt USB fixture accepts only its file-only declared policy')
    return payload


def group_preflight():
    for query, value in ((grp.getgrnam, NSS_GROUP), (grp.getgrgid, GID)):
        try:
            query(value)
        except KeyError:
            continue
        raise ValueError('Libvirt USB fixture refuses an existing group or GID')


def owned_group():
    row = grp.getgrnam(NSS_GROUP)
    if row.gr_gid != GID or row.gr_mem or grp.getgrgid(GID).gr_name != NSS_GROUP:
        raise ValueError('Disposable NSS group changed; preserve the guest')


def verify_file(system):
    vm.safe(TARGET)
    info = TARGET.lstat()
    if not stat.S_ISREG(info.st_mode) or (info.st_uid, info.st_gid, info.st_mode & 0o7777) != (0, 0, 0o644):
        raise ValueError('Disposable rule attributes differ')
    if TARGET.read_bytes() != system.wanted(str(TARGET)):
        raise ValueError('Disposable rule differs from its declared source')
    guest.execute(['matchpathcon', '-V', str(TARGET)])
    guest.execute(['udevadm', 'verify', '--resolve-names=early', '--no-summary', '--', str(TARGET)])


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))  # Before NSS, paths or commands.
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if not phase.endswith('-root'):
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, phase + '-root']))
    if guest.execute(['getenforce']).strip() != 'Enforcing':
        raise ValueError('Libvirt USB proof requires SELinux Enforcing')
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import system
    import system_root as root
    payload = policy(system)
    env = root.Env(out=io.StringIO())
    if phase == 'apply-root':
        if os.path.lexists(STATE) or os.path.lexists(TARGET):
            raise ValueError('Fresh libvirt USB fixture state and destination required')
        group_preflight()
        before_accounts = accounts.table_hashes()
        if root.verify_udev_rule(env, str(TARGET), system.wanted(str(TARGET))):
            raise ValueError('Expected missing NSS prerequisite to fail before publication')
        assert not os.path.lexists(TARGET)
        guest.execute(['groupadd', '--gid', str(GID), NSS_GROUP])
        owned_group()
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.plan([GROUP]) == 0
        assert root.apply(env, payload) == 0
        summary = root.last(env)
        assert summary['status'] == 'done' and summary['files_changed'] == 1
        assert summary['actions_done'] == []  # Global reload watch does not match /etc/udev.
        verify_file(system)
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.apply([GROUP]) == 0
        assert root.last(env)['dir'] == summary['dir']
        vm.write_private(STATE, json.dumps(dict(run_id=run_id, boot=guest.boot_id(), phase='applied',
            backup=summary['dir'], before_accounts=before_accounts)))
        return dict(phase='apply', missing_nss_prerequisite_refused=True, synthetic_nss_group=True,
            native_parser=True, idempotent=True, root_attributes_and_labels=True, selinux_enforcing=True,
            udev_trigger_or_control=False, libvirt_daemon_or_guests=False, usb_device_access=False)
    state = json.loads(vm.safe(STATE).read_text())
    assert state['run_id'] == run_id
    owned_group()
    if phase == 'interrupt-root':
        assert not os.path.lexists(TARGET)
        with root.locked(env):
            errors, desired = root.preflight(env, payload)
            assert not errors
            transaction = root.begin(env, payload, desired)
            transaction.apply_files(desired)
            assert transaction.j['status'] == 'files'
            os._exit(99)
    assert state['boot'] != guest.boot_id()
    if phase == 'rollback-root':
        assert state['phase'] == 'applied'
        verify_file(system)
        assert root.rollback(env, state['backup']) == 0
        assert not os.path.lexists(TARGET)
        assert root.apply(env, payload) == 0
        backup = root.last(env)['dir']
        root.put_file(env, str(TARGET), SENTINEL, 0o644, 0, 0)
        assert root.rollback(env, backup) == 0 and TARGET.read_bytes() == SENTINEL
        journal = json.loads((env.p(backup) / 'journal.json').read_text())
        assert journal['files'][0]['status'] == 'kept'
        TARGET.unlink()  # Only the exact synthetic policy just checked, no real device state.
        guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'interrupt-root'], expected=99)
        assert root.last(env)['status'] == 'files'
        verify_file(system)
        state.update(phase='interrupted', boot=guest.boot_id())
        vm.write_private(STATE, json.dumps(state))
        return dict(phase='rollback', persisted_after_reboot=True, rollback_restored_absence=True,
            later_policy_preserved=True, interrupted_after_publication=True, selinux_enforcing=True)
    assert phase == 'verify-root' and state['phase'] == 'interrupted'
    verify_file(system)
    with contextlib.redirect_stdout(io.StringIO()):
        assert system.apply([GROUP]) == 2
    assert root.recover(env) == 0
    assert root.last(env)['status'] == 'recovered' and not os.path.lexists(TARGET)
    guest.execute(['groupdel', NSS_GROUP])
    group_preflight()
    assert accounts.table_hashes() == state['before_accounts']
    return dict(phase='verify', recovered_after_reboot=True, new_apply_blocked_until_recovery=True,
        active_account_tables_restored=True, synthetic_nss_group_removed=True, selinux_enforcing=True,
        native_host_changed=False, physical_usb_acl_selinux_or_passthrough_proven=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=PHASES)
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
