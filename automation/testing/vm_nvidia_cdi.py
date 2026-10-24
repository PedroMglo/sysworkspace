"""Declared CDI file/action recovery with synthetic consumers, never a GPU runtime."""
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

GROUP = 'nvidia-cdi'
SERVICE, WATCHER = 'nvidia-cdi-refresh.service', 'nvidia-cdi-refresh.path'
DROPIN = Path('/etc/systemd/system/nvidia-cdi-refresh.service.d/20-hardware-present.conf')
HELPER = Path('/usr/local/libexec/nvidia-cdi-present')
FIXTURE = Path('/var/lib/sysworkspace-rebuild/nvidia-cdi')
STATE = FIXTURE / 'state.json'
MARKER, ALLOW = FIXTURE / 'executed', FIXTURE / 'allow'
PCI = FIXTURE / 'pci'
UNITS = {name: Path('/etc/systemd/system') / name for name in (SERVICE, WATCHER)}
SERVICE_TEXT = (f'[Service]\nType=oneshot\nRemainAfterExit=yes\n'
                f'ExecCondition=/usr/bin/test -f {ALLOW}\nExecStart=/usr/bin/touch {MARKER}\n'
                f'BindReadOnlyPaths={PCI}:/sys/bus/pci/devices\n'
                'PrivateDevices=yes\nPrivateNetwork=yes\nNoNewPrivileges=yes\n')
WATCH_TEXT = f'[Path]\nPathChanged={FIXTURE}/trigger\nUnit={SERVICE}\n'
OLD = {DROPIN: (b'[Service]\nEnvironment=SYSWORKSPACE_CDI_FIXTURE_PREVIOUS=1\n', 0o600),
       HELPER: (b'#!/bin/sh\nexit 0\n', 0o700)}
PHASES = ('apply', 'rollback', 'verify', 'reboot', 'poweroff',
          'apply-root', 'rollback-root', 'verify-root', 'interrupt-root')


def policy(system):
    payload = system.transaction([GROUP], compile_selinux=False)
    files = {f['path']: f for f in payload['files']}
    actions = [dict(kind='daemon-reload', group='*', watch=['/etc/systemd/'])]
    actions += [dict(kind='restart', group=GROUP, unit=unit, watch=[str(DROPIN), str(HELPER)])
                for unit in (WATCHER, SERVICE)]
    if (payload['groups'] != [GROUP] or len(payload['files']) != 2
            or set(files) != {str(DROPIN), str(HELPER)} or payload['actions'] != actions
            or any(f['owner'] != 'root:root' or int(f['mode'], 8) != (0o755 if p == str(HELPER) else 0o644)
                   for p, f in files.items())):
        raise ValueError('CDI fixture accepts only the two declared files and watched actions')
    return payload


def attribute_check(path, content, mode):
    vm.safe(path)
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) != (0, 0, mode)
            or path.read_bytes() != content):
        raise ValueError('CDI fixture file bytes/attributes differ: ' + str(path))
    guest.execute(['matchpathcon', '-V', str(path)])


def files_check(system):
    for path, mode in ((DROPIN, 0o644), (HELPER, 0o755)):
        attribute_check(path, system.wanted(str(path)), mode)


def unit_property(unit, name):
    return guest.execute(['systemctl', 'show', '--property=' + name, '--value', unit]).strip()


def active(unit, wanted):
    value = guest.execute(['systemctl', 'is-active', unit], expected=0 if wanted else 3).strip()
    if value != ('active' if wanted else 'inactive'):
        raise ValueError('CDI fixture consumer state differs: ' + unit + ': ' + value)


def stop_consumers():
    guest.execute(['systemctl', 'stop', WATCHER, SERVICE])
    active(WATCHER, False)
    active(SERVICE, False)


def start_consumers():
    guest.execute(['systemctl', 'start', WATCHER, SERVICE])
    active(WATCHER, True)
    active(SERVICE, True)


def condition_check(installed):
    value = unit_property(SERVICE, 'ExecCondition')
    base, extra = '/usr/bin/test', str(HELPER)
    if base not in value or (extra in value) != installed or (installed and value.index(base) > value.index(extra)):
        raise ValueError('The original ExecCondition was replaced or the CDI condition is missing')


def positive_and_base_condition_check():
    """Same installed helper runs under systemd with synthetic read-only PCI metadata."""
    stop_consumers()
    MARKER.unlink(missing_ok=True)
    start_consumers()
    assert MARKER.is_file()
    condition_check(True)
    stop_consumers()
    MARKER.unlink()
    ALLOW.unlink()  # The earlier consumer condition must continue to refuse execution.
    guest.execute(['systemctl', 'start', SERVICE])
    active(SERVICE, False)
    assert not MARKER.exists()
    vm.write_private(ALLOW, 'synthetic consumer permission\n')
    start_consumers()
    assert MARKER.is_file()


def save(state):
    vm.write_private(STATE, json.dumps(state))


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))  # Before paths, fixture setup or commands.
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if not phase.endswith('-root'):
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, phase + '-root']))
    if guest.execute(['getenforce']).strip() != 'Enforcing':
        raise ValueError('CDI proof requires SELinux Enforcing')
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import system
    import system_root as root
    payload, env = policy(system), root.Env(out=io.StringIO())
    if phase == 'apply-root':
        if any(os.path.lexists(p) for p in (FIXTURE, DROPIN, HELPER, *UNITS.values())):
            raise ValueError('Fresh CDI fixture paths required')
        for unit in (SERVICE, WATCHER):
            if unit_property(unit, 'LoadState') != 'not-found':
                raise ValueError('CDI fixture refuses an existing consumer')
        PCI.mkdir(parents=True, mode=0o700)
        vm.write_private(ALLOW, 'synthetic consumer permission\n')
        vm.write_private(FIXTURE / 'trigger', '')
        for unit, text in ((SERVICE, SERVICE_TEXT), (WATCHER, WATCH_TEXT)):
            vm.write_private(UNITS[unit], text)
            UNITS[unit].chmod(0o644)
            guest.execute(['restorecon', '--', str(UNITS[unit])])
        guest.execute(['restorecon', '-R', '--', str(FIXTURE)])
        guest.execute(['systemctl', 'daemon-reload'])
        start_consumers()
        assert MARKER.is_file()
        MARKER.unlink()
        before = unit_property(WATCHER, 'InvocationID')
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.plan([GROUP]) == 0
        assert root.apply(env, payload) == 0
        summary = root.last(env)
        assert summary['status'] == 'done' and summary['files_changed'] == 2
        files_check(system)
        condition_check(True)
        active(WATCHER, True)
        active(SERVICE, False)  # An absent GPU skips the collector, without making it failed.
        assert not MARKER.exists() and before != unit_property(WATCHER, 'InvocationID')
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.apply([GROUP]) == 0
        assert root.last(env)['dir'] == summary['dir']
        device = PCI / '0000:00:00.0'
        device.mkdir()
        vm.write_private(device / 'vendor', '0x10de\n')
        vm.write_private(device / 'class', '0x030200\n')
        guest.execute(['restorecon', '-R', '--', str(PCI)])
        positive_and_base_condition_check()
        save(dict(run_id=run_id, phase='applied', boot=guest.boot_id(), backup=summary['dir']))
        return dict(phase='apply', root_attributes_and_labels=True, native_condition_skip_without_gpu=True,
            synthetic_pci_positive=True, original_condition_preserved=True, active_path_restarted=True,
            idempotent=True, selinux_enforcing=True, nvidia_tools_or_drivers_executed=False)
    state = json.loads(vm.safe(STATE).read_text())
    assert state['run_id'] == run_id
    for unit, text in ((SERVICE, SERVICE_TEXT), (WATCHER, WATCH_TEXT)):
        attribute_check(UNITS[unit], text.encode(), 0o644)
    if phase == 'interrupt-root':
        with root.locked(env):
            errors, desired = root.preflight(env, payload)
            assert not errors
            transaction = root.begin(env, payload, desired)
            transaction.apply_files(desired)
            original = transaction.do
            def crash(action, restoring=False):
                original(action, restoring)
                os._exit(99)  # Real daemon-reload completed; running record and restarts remain.
            transaction.do = crash
            transaction.apply_actions()
        raise ValueError('Expected controlled CDI interruption')
    assert state['boot'] != guest.boot_id()
    if phase == 'rollback-root':
        assert state['phase'] == 'applied'
        files_check(system)
        positive_and_base_condition_check()
        assert root.rollback(env, state['backup']) == 0
        assert not any(os.path.lexists(p) for p in (DROPIN, HELPER))
        condition_check(False)
        active(SERVICE, True)
        active(WATCHER, True)
        stop_consumers()
        for path, (data, mode) in OLD.items():
            root.make_parents(env, env.target(str(path)).parent)  # Creation rollback removed its new directories.
            root.put_file(env, str(path), data, mode, 0, 0)
        assert root.apply(env, payload) == 0
        active(SERVICE, False)
        active(WATCHER, False)  # Watched try-restart never starts inactive consumers.
        assert root.rollback(env) == 0
        for path, (data, mode) in OLD.items():
            attribute_check(path, data, mode)
            path.unlink()  # Only the two synthetic originals just compared.
        guest.execute(['systemctl', 'daemon-reload'])
        start_consumers()
        guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'interrupt-root'], expected=99)
        assert root.last(env)['status'] == 'actions'
        files_check(system)
        save(dict(state, phase='interrupted', boot=guest.boot_id()))
        return dict(phase='rollback', reboot_persistence=True, creation_rollback=True,
            old_file_bytes_modes_restored=True, inactive_consumers_preserved=True,
            interrupted_after_native_reload=True, selinux_enforcing=True)
    assert phase == 'verify-root' and state['phase'] == 'interrupted'
    files_check(system)
    positive_and_base_condition_check()  # A live consumer loaded the interrupted drop-in.
    with contextlib.redirect_stdout(io.StringIO()):
        assert system.apply([GROUP]) == 2
    before = unit_property(SERVICE, 'InvocationID')
    assert root.recover(env) == 0
    assert root.last(env)['status'] == 'recovered' and not any(os.path.lexists(p) for p in (DROPIN, HELPER))
    condition_check(False)
    active(SERVICE, True)
    active(WATCHER, True)
    assert unit_property(SERVICE, 'InvocationID') != before
    stop_consumers()
    for path in UNITS.values():
        path.unlink()
    guest.execute(['systemctl', 'daemon-reload'])
    for unit in UNITS:
        assert unit_property(unit, 'LoadState') == 'not-found'
    return dict(phase='verify', new_apply_blocked_until_recovery=True, recovered_after_reboot=True,
        active_consumers_refreshed_after_recovery=True, synthetic_units_removed=True,
        selinux_enforcing=True, native_host_changed=False, vendor_toolkit_or_physical_gpu_proven=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=PHASES)
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
