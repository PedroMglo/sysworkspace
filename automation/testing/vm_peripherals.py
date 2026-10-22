"""Recover declared udev files inside the disposable guest; never trigger devices."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_guest as guest

GROUP = 'peripheral-rules'
TARGETS = ('/etc/udev/rules.d/70-openlogi.rules', '/etc/udev/rules.d/99-powercap.rules',
           '/etc/udev/rules.d/99-ugreen-pcie-power.rules')
SENTINEL_PATH = Path(TARGETS[1])
SENTINEL = b'# Independent disposable fixture created after interruption; preserve it.\n'


def policy(system):
    payload = system.transaction([GROUP], compile_selinux=False)
    expected = [dict(kind='daemon-reload', group='*', watch=['/etc/systemd/'])]
    if (payload['groups'] != [GROUP] or tuple(row['path'] for row in payload['files']) != TARGETS
            or payload['actions'] != expected
            or any(row['owner'] != 'root:root' or int(row['mode'], 8) != 0o644 for row in payload['files'])):
        raise ValueError('Peripheral VM payload exceeds its reviewed files, modes or actions')
    return payload


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase in ('interrupt-root', 'sentinel-root', 'cleanup-root'))
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import system
    payload = policy(system)
    root_command = ['sudo', '-n', sys.executable, '-I', str(guest.ROOT / 'scripts/system_root.py')]
    if phase in ('interrupt-root', 'sentinel-root', 'cleanup-root'):
        import system_root
        env = system_root.Env()
        if phase == 'sentinel-root':
            assert system_root.last(env)['status'] == 'files'
            assert not os.path.lexists(SENTINEL_PATH)
            system_root.put_file(env, str(SENTINEL_PATH), SENTINEL, 0o644, 0, 0)
            return dict(independent_pending_file_created=True)
        if phase == 'cleanup-root':
            assert system_root.last(env)['status'] == 'recovered'
            assert SENTINEL_PATH.read_bytes() == SENTINEL
            SENTINEL_PATH.unlink()
            return dict(independent_fixture_removed=True)
        assert all(not os.path.lexists(path) for path in TARGETS)
        with system_root.locked(env):
            previous = system_root.last(env)
            assert previous is None or previous['status'] in system_root.FINAL
            errors, desired = system_root.preflight(env, payload)
            assert not errors
            transaction = system_root.begin(env, payload, desired)
            save = transaction.save
            def interrupt_after_first_write(status=None):
                save(status)
                done = [row for row in transaction.j['files'] if row['status'] == 'done']
                if done:
                    assert [row['path'] for row in done] == [TARGETS[0]]
                    print(json.dumps(dict(written_before_crash=1, pending_before_crash=2)), flush=True)
                    os._exit(99)
            transaction.save = interrupt_after_first_write
            transaction.apply_files(desired)
        raise ValueError('Controlled interruption did not occur')
    if phase == 'apply':
        if guest.STATE.exists() or any(os.path.lexists(path) for path in TARGETS):
            raise ValueError('A fresh peripheral-rules overlay is required')
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.plan([GROUP]) == 0
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json') as source:
            json.dump(payload, source)
            source.flush()
            guest.execute([*root_command, 'apply', source.name])
        summary = system.last_transaction()
        assert summary['status'] == 'done' and summary['files_changed'] == len(TARGETS)
        assert summary['actions_done'] == [], 'No reload/trigger is part of this file-only group'
        for path in TARGETS:
            assert Path(path).read_bytes() == system.wanted(path)
            guest.execute(['matchpathcon', '-V', path])
        guest.execute(['udevadm', 'verify', '--resolve-names=early', '--no-summary', '--', *TARGETS])
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.apply([GROUP]) == 0
        assert system.last_transaction()['dir'] == summary['dir']
        guest.save(dict(run_id=run_id, scenario=GROUP, phase='applied', boot=guest.boot_id(), backup=summary['dir']))
        return dict(phase=phase, files_applied=len(TARGETS), idempotent=True, selinux_labels_valid=True,
                    native_rule_parser_passed=True, udev_version=guest.execute(['udevadm', '--version']).strip(),
                    explicit_udev_control_or_trigger=False, physical_device_effects_proven=False)
    state = json.loads(guest.STATE.read_text())
    assert state['run_id'] == run_id and state['scenario'] == GROUP and state['boot'] != guest.boot_id()
    if phase == 'rollback':
        assert state['phase'] == 'applied' and system.nothing_to_do([GROUP])
        for path in TARGETS:
            assert Path(path).read_bytes() == system.wanted(path)
        guest.execute(['udevadm', 'verify', '--resolve-names=early', '--no-summary', '--', *TARGETS])
        guest.execute([*root_command, 'rollback', state['backup']])
        assert all(not os.path.lexists(path) for path in TARGETS)
        partial = json.loads(guest.execute([
            'sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, 'interrupt-root'], expected=99))
        assert partial == dict(written_before_crash=1, pending_before_crash=2)
        assert system.last_transaction()['status'] == 'files'
        assert [p for p in TARGETS if os.path.lexists(p)] == [TARGETS[0]]
        guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, 'sentinel-root'])
        state.update(phase='interrupted', boot=guest.boot_id())
        guest.save(state)
        return dict(phase=phase, files_survived_reboot=True, rollback_restored_absence=True,
                    controlled_partial_write=True, independent_pending_file_created=True)
    assert phase == 'verify' and state['phase'] == 'interrupted'
    assert [p for p in TARGETS if os.path.lexists(p)] == list(TARGETS[:2])
    with contextlib.redirect_stdout(io.StringIO()):
        assert system.apply([GROUP]) == 2
    guest.execute([*root_command, 'recover'])
    assert system.last_transaction()['status'] == 'recovered'
    assert not os.path.lexists(TARGETS[0]) and not os.path.lexists(TARGETS[2])
    assert SENTINEL_PATH.read_bytes() == SENTINEL
    guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, 'cleanup-root'])
    assert all(not os.path.lexists(path) for path in TARGETS)
    return dict(phase=phase, interrupted_file_recovery_after_reboot=True,
                independent_pending_file_preserved=True, new_work_blocked_until_recovery=True,
                rollback_survived_reboot=True, physical_device_effects_proven=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=('apply', 'rollback', 'verify', 'reboot', 'poweroff',
                                        'interrupt-root', 'sentinel-root', 'cleanup-root'))
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
