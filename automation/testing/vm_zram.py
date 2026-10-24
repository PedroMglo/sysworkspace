"""Only the identity-checked disposable guest may exercise native Zram."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_common as vm
import vm_guest as guest
import vm_zram_packages as packages

TARGET = Path('/etc/systemd/zram-generator.conf')
STATE = Path('/var/lib/sysworkspace-rebuild/zram-fixture.json')
PREVIOUS = b'[zram0]\nzram-size = ram / 4\ncompression-algorithm = zstd\n'
PHASES = ('apply', 'rollback', 'recover', 'cleanup', 'verify', 'reboot', 'poweroff',
          'apply-root', 'rollback-root', 'recover-root', 'cleanup-root', 'verify-root', 'interrupt-root')


def policy(system):
    payload = system.transaction(['zram'], compile_selinux=False)
    if (payload['actions'] or payload['groups'] != ['zram'] or len(payload['files']) != 1
            or payload['files'][0]['path'] != str(TARGET)
            or payload['files'][0]['validation'] != 'zram-input'
            or payload['files'][0]['owner'] != 'root:root' or payload['files'][0]['mode'] != '0o644'):
        raise ValueError('Zram VM accepts only its isolated, deferred input')
    return payload


def swap_state():
    path = Path('/sys/block/zram0')
    values = dict(present=path.exists(), active=any(line.split()[0] == '/dev/zram0'
        for line in Path('/proc/swaps').read_text().splitlines()[1:] if line.split()))
    if values['present']:
        values['bytes'] = int((path / 'disksize').read_text())
        algorithms = (path / 'comp_algorithm').read_text().split()
        values['selected_algorithm'] = [a[1:-1] for a in algorithms if a.startswith('[') and a.endswith(']')]
    return values


def verify_runtime(divisor):
    total = next(int(line.split()[1]) for line in Path('/proc/meminfo').read_text().splitlines()
                 if line.startswith('MemTotal:')) // 1024
    expected = ((total * 1024**2) // divisor + os.sysconf('SC_PAGE_SIZE') - 1) // os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PAGE_SIZE')
    values = swap_state()
    if values != dict(present=True, active=True, bytes=expected, selected_algorithm=['zstd']):
        raise ValueError('Guest Zram size, algorithm or activation differs from the selected boot input')
    return values


def file_state(data, mode):
    info = vm.safe(TARGET).lstat()
    if (not stat.S_ISREG(info.st_mode) or (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) != (0, 0, mode)
            or TARGET.read_bytes() != data):
        raise ValueError('Guest Zram input content or attributes differ')
    guest.execute(['matchpathcon', '-V', str(TARGET)])


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if not phase.endswith('-root'):
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, phase + '-root']))
    if guest.execute(['getenforce']).strip() != 'Enforcing':
        raise ValueError('Zram proof requires SELinux Enforcing')
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import system
    import system_root as root
    env = root.Env(out=io.StringIO())
    payload = policy(system)
    if phase == 'apply-root':
        if any(os.path.lexists(p) for p in (TARGET, STATE)):
            raise ValueError('Fresh Zram fixture requires no administrative input or checkpoint')
        initial = swap_state()
        prerequisites = packages.install(run_id)
        vm.write_private(TARGET, PREVIOUS.decode())
        guest.execute(['restorecon', '--', str(TARGET)])
        file_state(PREVIOUS, 0o600)
        before = swap_state()
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.plan(['zram']) == 0
        assert root.apply(env, payload) == 0
        summary = root.last(env)
        assert summary['status'] == 'done' and summary['actions_done'] == []
        file_state(system.wanted(str(TARGET)), 0o644)
        assert swap_state() == before
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.apply(['zram']) == 0
        assert root.last(env)['dir'] == summary['dir']
        backup = env.p(summary['dir']) / 'files' / str(TARGET).lstrip('/')
        assert backup.read_bytes() == PREVIOUS and stat.S_IMODE(backup.stat().st_mode) == 0o600
        vm.write_private(STATE, json.dumps(dict(run_id=run_id, phase='applied', boot=guest.boot_id(),
            backup=summary['dir'], initial_runtime=initial)))
        return dict(phase='apply', file_only_no_activation=True, idempotent=True,
                    previous_input_private_backup=True, prerequisites=prerequisites, selinux_enforcing=True)
    state = json.loads(vm.safe(STATE).read_text())
    assert state['run_id'] == run_id
    if phase == 'interrupt-root':
        file_state(PREVIOUS, 0o600)
        before = swap_state()
        with root.locked(env):
            errors, wanted = root.preflight(env, payload)
            assert not errors
            transaction = root.begin(env, payload, wanted)
            transaction.apply_files(wanted)
            assert swap_state() == before
            os._exit(99)  # Durable file journal, no swap or generator action.
    assert state['boot'] != guest.boot_id()
    if phase == 'rollback-root':
        assert state['phase'] == 'applied'
        before = verify_runtime(2)
        file_state(system.wanted(str(TARGET)), 0o644)
        assert root.rollback(env, state['backup']) == 0
        file_state(PREVIOUS, 0o600)
        assert swap_state() == before
        state.update(phase='rolled-back', boot=guest.boot_id())
        vm.write_private(STATE, json.dumps(state))
        return dict(phase='rollback', native_half_ram_zstd_swap_after_reboot=True,
                    previous_input_and_attributes_restored=True, live_swap_preserved=True, selinux_enforcing=True)
    if phase == 'recover-root':
        assert state['phase'] == 'rolled-back'
        verify_runtime(4)
        guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'interrupt-root'], expected=99)
        assert root.last(env)['status'] == 'files'
        state.update(phase='interrupted', boot=guest.boot_id())
        vm.write_private(STATE, json.dumps(state))
        return dict(phase='recover', native_quarter_ram_after_rollback_reboot=True,
                    interrupted_after_input_write=True, selinux_enforcing=True)
    if phase == 'cleanup-root':
        assert state['phase'] == 'interrupted'
        before = verify_runtime(2)
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.apply(['zram']) == 2
        assert root.recover(env) == 0
        file_state(PREVIOUS, 0o600)
        assert swap_state() == before
        vm.safe(TARGET).unlink()  # The exact synthetic fixture; original absence was recorded.
        recovery = packages.rollback(run_id)
        state.update(phase='cleaned', boot=guest.boot_id())
        vm.write_private(STATE, json.dumps(state))
        return dict(phase='cleanup', interrupted_input_recovered_after_reboot=True,
                    live_swap_preserved_during_recovery=True, prerequisite_recovery=recovery, selinux_enforcing=True)
    assert phase == 'verify-root' and state['phase'] == 'cleaned'
    assert not os.path.lexists(TARGET)
    assert swap_state() == state['initial_runtime']
    recovery = packages.rollback(run_id)
    return dict(phase='verify', original_file_absence_and_runtime_after_reboot=True,
                prerequisite_recovery=recovery, selinux_enforcing=True, native_host_changed=False,
                host_hardware_pressure_hibernation_or_writeback_proven=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=PHASES)
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
