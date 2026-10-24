"""Ollama enablement policy with an owned sleep consumer, never models or runtime."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_common as vm
import vm_guest as guest

GROUP = 'ollama-startup'
UNIT = 'ollama.service'
TARGET = Path('/etc/systemd/system') / UNIT
LINK = Path('/etc/systemd/system/multi-user.target.wants') / UNIT
STATE = Path('/var/lib/sysworkspace-rebuild/ollama-startup-fixture.json')
SOURCE = ('[Unit]\nDescription=Disposable Ollama startup policy consumer\n'
          '[Service]\nType=simple\nUser=fedora\nExecStart=/usr/bin/sleep infinity\n'
          'NoNewPrivileges=yes\nPrivateNetwork=yes\nPrivateDevices=yes\n'
          '[Install]\nWantedBy=multi-user.target\n')
PHASES = ('apply', 'rollback', 'verify', 'reboot', 'poweroff',
          'apply-root', 'rollback-root', 'verify-root', 'interrupt-root')


def policy(system):
    payload = system.transaction([GROUP], compile_selinux=False)
    if (payload['groups'] != [GROUP] or payload['files'] or payload['actions'] != [
            dict(kind='daemon-reload', group='*', watch=['/etc/systemd/']),
            dict(kind='enable', group=GROUP, unit=UNIT)]):
        raise ValueError('Startup proof requires only the declared Ollama enable action')
    return payload


def expected(enabled, active):
    state = guest.execute(['systemctl', 'is-enabled', UNIT], expected=0 if enabled else 1).strip()
    if state != ('enabled' if enabled else 'disabled'):
        raise ValueError('Unexpected startup enablement state')
    state = guest.execute(['systemctl', 'is-active', UNIT], expected=0 if active else 3).strip()
    if state != ('active' if active else 'inactive'):
        raise ValueError('Unexpected synthetic consumer runtime state')
    if LINK.is_symlink() != enabled or (not enabled and os.path.lexists(LINK)):
        raise ValueError('Unexpected persistent startup link')
    if enabled and os.readlink(LINK) != str(TARGET):
        raise ValueError('Unexpected startup link target')


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))  # Before files, services or code import.
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if not phase.endswith('-root'):
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, phase + '-root']))
    if guest.execute(['getenforce']).strip() != 'Enforcing':
        raise ValueError('Startup proof requires SELinux Enforcing')
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import system
    import system_root as root
    payload = policy(system)
    env = root.Env(out=io.StringIO())
    if phase == 'apply-root':
        if any(os.path.lexists(path) for path in (TARGET, LINK, STATE)):
            raise ValueError('Fresh owned startup fixture paths required')
        # This fixture tests enablement, not the Ollama daemon. No runtime is installed.
        vm.write_private(TARGET, SOURCE)
        TARGET.chmod(0o644)
        guest.execute(['restorecon', '--', str(TARGET)])
        guest.execute(['systemctl', 'daemon-reload'])
        expected(False, False)
        with contextlib.redirect_stdout(io.StringIO()):
            assert root.apply(env, payload) == 0
            first = root.last(env)['dir']
            expected(True, False)
            assert system.apply([GROUP]) == 0
            assert root.last(env)['dir'] == first
            assert root.rollback(env, first) == 0
        expected(False, False)
        vm.write_private(STATE, json.dumps(dict(run_id=run_id, phase='interrupted-enable', boot=guest.boot_id())))
        guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'interrupt-root'], expected=99)
        expected(True, False)
        assert root.last(env)['status'] == 'actions'
        return dict(phase='apply', declared_enable_only=True, native_enable_link=True,
            enable_did_not_start_consumer=True, idempotent=True, rollback_passed=True,
            interrupted_after_native_enable=True, synthetic_sleep_consumer=True,
            ollama_runtime_models_or_host_touched=False, selinux_enforcing=True)
    state = json.loads(vm.safe(STATE).read_text())
    assert state['run_id'] == run_id
    if phase == 'interrupt-root':
        expected(False, False)
        with root.locked(env):
            errors, desired = root.preflight(env, payload)
            assert not errors
            tx = root.begin(env, payload, desired)
            tx.apply_files(desired)
            original = tx.do
            def crash(action, restoring=False):
                original(action, restoring)
                if action['kind'] == 'enable':
                    os._exit(99)
            tx.do = crash
            tx.apply_actions()
        raise ValueError('Expected controlled enable interruption')
    assert state['boot'] != guest.boot_id()
    if phase == 'rollback-root':
        assert state['phase'] == 'interrupted-enable'
        expected(True, True)
        try:
            root.apply(env, payload)
        except root.StepError as error:
            assert 'interrompida' in str(error)
        else:
            raise ValueError('Interrupted transaction did not block new work')
        with contextlib.redirect_stdout(io.StringIO()):
            assert root.recover(env) == 0
        expected(False, True)  # Undo enablement never stops a consumer started by boot.
        guest.execute(['systemctl', 'stop', UNIT])  # Only our known synthetic sleep consumer.
        expected(False, False)
        state.update(phase='recovered-and-consumer-stopped', boot=guest.boot_id())
        vm.write_private(STATE, json.dumps(state))
        return dict(phase='rollback', automatic_start_after_reboot=True, new_apply_blocked=True,
            interrupted_enable_recovered=True, recovery_preserved_running_consumer=True,
            owned_synthetic_consumer_explicitly_stopped=True, selinux_enforcing=True)
    assert phase == 'verify-root' and state['phase'] == 'recovered-and-consumer-stopped'
    expected(False, False)
    vm.safe(TARGET)
    info = TARGET.lstat()
    assert (info.st_uid, info.st_gid, info.st_mode & 0o777) == (0, 0, 0o644)
    assert TARGET.read_text() == SOURCE
    guest.execute(['matchpathcon', '-V', str(TARGET)])
    assert root.last(env)['status'] == 'recovered'
    TARGET.unlink()
    guest.execute(['systemctl', 'daemon-reload'])
    return dict(phase='verify', disabled_persisted_after_reboot=True, owned_fixture_removed=True,
        native_host_changed=False, actual_ollama_daemon_or_model_loading_proven=False,
        selinux_enforcing=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=PHASES)
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
