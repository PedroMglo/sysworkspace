"""Native persistent/runtime unit recovery; only an owned synthetic guest unit."""
import argparse
import io
import json
import os
from pathlib import Path
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_common as vm
import vm_guest as guest

UNIT = 'sysworkspace-runtime-probe.service'
TARGET = Path('/etc/systemd/system') / UNIT
LINKS = {scope: Path(prefix) / 'multi-user.target.wants' / UNIT
         for scope, prefix in [('persistent', '/etc/systemd/system'), ('runtime', '/run/systemd/system')]}
STATE = Path('/var/lib/sysworkspace-rebuild/unit-state-fixture.json')
SOURCE = ('[Service]\nType=simple\nUser=fedora\nExecStart=/usr/bin/sleep infinity\n'
          'NoNewPrivileges=yes\nPrivateNetwork=yes\nPrivateDevices=yes\n'
          '[Install]\nWantedBy=multi-user.target\n')
PHASES = ('apply', 'rollback', 'verify', 'reboot', 'poweroff',
          'apply-root', 'rollback-root', 'verify-root', 'interrupt-root')


def payload():
    return dict(version=2, user='fedora', groups=['unit-state-fixture'], files=[],
                actions=[dict(kind='disable', group='unit-state-fixture', unit=UNIT, now=True)])


def expected(scope, active):
    enabled = scope in ('persistent', 'runtime', 'both')
    value = guest.execute(['systemctl', 'is-enabled', UNIT], expected=0 if enabled else 1).strip()
    want = 'enabled-runtime' if scope == 'runtime' else 'enabled' if enabled else 'disabled'
    if value != want:
        raise ValueError('Guest unit enablement scope differs')
    value = guest.execute(['systemctl', 'is-active', UNIT], expected=0 if active else 3).strip()
    if value != ('active' if active else 'inactive'):
        raise ValueError('Guest unit runtime differs')
    for name, path in LINKS.items():
        wanted = scope == name or scope == 'both'
        if path.is_symlink() != wanted or (not wanted and os.path.lexists(path)):
            raise ValueError('Guest enablement links do not match their expected scope')


def clear():
    for extra in (['--runtime'], []):
        guest.execute(['systemctl', 'disable', *extra, '--now', UNIT])
    expected('disabled', False)


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if not phase.endswith('-root'):
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, phase + '-root']))
    if guest.execute(['getenforce']).strip() != 'Enforcing':
        raise ValueError('Unit recovery proof requires SELinux Enforcing')
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import system_root as root
    env = root.Env(out=io.StringIO())
    if phase == 'apply-root':
        if any(os.path.lexists(p) for p in (TARGET, STATE, *LINKS.values())):
            raise ValueError('Fresh unit recovery fixture paths required')
        vm.write_private(TARGET, SOURCE)
        TARGET.chmod(0o644)
        guest.execute(['restorecon', '--', str(TARGET)])
        guest.execute(['systemctl', 'daemon-reload'])
        for scope, extra in [('persistent', []), ('runtime', ['--runtime'])]:
            guest.execute(['systemctl', 'enable', *extra, '--now', UNIT])
            expected(scope, True)
            assert root.apply(env, payload()) == 0
            expected('disabled', False)
            assert root.rollback(env) == 0
            expected(scope, True)
            clear()
        guest.execute(['systemctl', 'enable', '--runtime', '--now', UNIT])
        guest.execute(['systemctl', 'enable', UNIT])
        expected('both', True)
        assert root.apply(env, payload()) == 1
        assert root.last(env)['status'] == 'rolled_back'
        expected('both', True)  # Ambiguous mixed scopes are refused and both are preserved.
        clear()
        guest.execute(['systemctl', 'enable', '--runtime', '--now', UNIT])
        vm.write_private(STATE, json.dumps(dict(run_id=run_id, phase='prepared', boot=guest.boot_id())))
        guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'interrupt-root'], expected=99)
        expected('disabled', False)
        assert root.last(env)['status'] == 'actions'
        return dict(phase='apply', persistent_and_runtime_roundtrips=True, mixed_scopes_refused_and_preserved=True,
            runtime_roundtrip_without_persistent_links=True, legacy_running_action_interrupted=True, selinux_enforcing=True)
    state = json.loads(vm.safe(STATE).read_text())
    assert state['run_id'] == run_id
    if phase == 'interrupt-root':
        expected('runtime', True)
        with root.locked(env):
            errors, desired = root.preflight(env, payload())
            assert not errors
            transaction = root.begin(env, payload(), desired)
            transaction.j['version'] = 1  # The existing before.enabled/active fields suffice.
            transaction.save()
            transaction.apply_files(desired)
            original = transaction.do
            def crash(action, restoring=False):
                original(action, restoring)
                os._exit(99)  # Preserve the legacy action running record, after the actual disable.
            transaction.do = crash
            transaction.apply_actions()
        raise ValueError('Expected controlled unit-state interruption')
    assert state['boot'] != guest.boot_id()
    if phase == 'rollback-root':
        assert state['phase'] == 'prepared'
        expected('disabled', False)
        try:
            root.apply(env, payload())
        except root.StepError as error:
            assert 'interrompida' in str(error)
        else:
            raise ValueError('New transaction was not blocked during legacy recovery')
        assert root.recover(env) == 0
        expected('runtime', True)
        state.update(phase='recovered-runtime', boot=guest.boot_id())
        vm.write_private(STATE, json.dumps(state))
        return dict(phase='rollback', legacy_runtime_recovery_after_reboot=True, new_apply_blocked=True,
            runtime_active_without_persistent_links=True, selinux_enforcing=True)
    assert phase == 'verify-root' and state['phase'] == 'recovered-runtime'
    expected('disabled', False)  # The restored /run activation must expire at the next reboot.
    vm.safe(TARGET)
    info = TARGET.lstat()
    assert stat.S_ISREG(info.st_mode) and (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) == (0, 0, 0o644)
    assert TARGET.read_text() == SOURCE and root.last(env)['status'] == 'recovered'
    TARGET.unlink()
    guest.execute(['systemctl', 'daemon-reload'])
    return dict(phase='verify', runtime_activation_expired_after_next_reboot=True,
        owned_fixture_removed=True, no_native_host_changed=True, selinux_enforcing=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=PHASES)
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
