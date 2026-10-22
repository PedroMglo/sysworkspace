"""Apply and recover owned numeric sysctl policy inside the verified disposable VM."""
import argparse
import base64
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile

# An explicit reviewed sibling, with -I startup; no user-site or ambient imports.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_guest as guest

TARGETS = {'/etc/sysctl.d/99-swappiness.conf', '/etc/sysctl.d/99-sys-config-performance.conf'}
KEYS = {'vm.swappiness', 'vm.vfs_cache_pressure'}


def policy(system, checks):
    definitions = checks.definitions(guest.ROOT, system.MANIFEST)
    definitions = [row for row in definitions if row['group'] == 'performance']
    if {row['key'] for row in definitions} != KEYS:
        raise ValueError('Performance VM scenario requires exactly the reviewed numeric keys')
    payload = system.transaction(['performance'], compile_selinux=False)
    if (payload['groups'] != ['performance'] or {row['path'] for row in payload['files']} != TARGETS
            or len(payload['files']) != len(TARGETS)
            or [(a['kind'], a.get('unit')) for a in payload['actions']] != [
                ('daemon-reload', None), ('restart', 'systemd-sysctl.service')]):
        raise ValueError('Performance VM payload exceeds its reviewed files/actions')
    return definitions, payload


def values(definitions, checks):
    result = {row['key']: checks.observe(row) for row in definitions}
    if any(row['status'] == 'unknown' or type(row['current']) is not int for row in result.values()):
        raise ValueError('Guest numeric kernel policy is unreadable')
    return {key: row['current'] for key, row in result.items()}


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase in ('interrupt-root', 'existing-root'))
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import system
    from workstation_core import sysctl_checks
    definitions, payload = policy(system, sysctl_checks)
    desired = {row['key']: row['desired'] for row in definitions}
    root_command = ['sudo', '-n', sys.executable, '-I', str(guest.ROOT / 'scripts/system_root.py')]
    if phase == 'existing-root':
        import system_root
        assert all(not Path(path).exists() for path in TARGETS)
        initial = values(definitions, sysctl_checks)
        before = {'vm.swappiness': 50, 'vm.vfs_cache_pressure': 140}
        original = b'vm.swappiness=30\nvm.vfs_cache_pressure=125\n'
        scalar = ('vm.swappiness=' + str(desired['vm.swappiness']) + '\n').encode()
        removed = dict(payload, files=[dict(row, content_b64=base64.b64encode(scalar).decode(),
                                           sha256=hashlib.sha256(scalar).hexdigest()) for row in payload['files']])
        alternate_value = 37 if desired['vm.swappiness'] != 37 else 38
        alternate_scalar = ('vm.swappiness=' + str(alternate_value) + '\n').encode()
        alternate = dict(payload, files=[
            dict(row, content_b64=base64.b64encode(alternate_scalar).decode(),
                 sha256=hashlib.sha256(alternate_scalar).hexdigest())
            if row['path'] == '/etc/sysctl.d/99-swappiness.conf' else dict(row) for row in payload['files']])
        with contextlib.redirect_stdout(io.StringIO()):
            env = system_root.Env()
            for path in sorted(TARGETS):
                system_root.put_file(env, path, original, 0o644, 0, 0)
            for key, value in before.items():
                env.check(['sysctl', '-w', '--', key + '=' + str(value)])
            for transaction in (payload, removed, alternate):
                assert system_root.apply(env, transaction) == 0
                current = values(definitions, sysctl_checks)
                assert current['vm.swappiness'] == (alternate_value if transaction is alternate else desired['vm.swappiness'])
                assert current['vm.vfs_cache_pressure'] == (before if transaction is removed else desired)['vm.vfs_cache_pressure']
                journal = system_root.Transaction.load(env, env.p(system_root.last(env)['dir']))
                runtime = next(action['sysctl_runtime'] for action in journal.j['actions'] if 'sysctl_runtime' in action)
                assert runtime['before'] == before
                assert set(runtime['desired']) == ({'vm.swappiness'} if transaction is removed else KEYS)
                assert system_root.rollback(env) == 0
                assert values(definitions, sysctl_checks) == before
                assert all(Path(path).read_bytes() == original for path in TARGETS)
            for path in sorted(TARGETS):
                Path(path).unlink()
            for key, value in initial.items():
                env.check(['sysctl', '-w', '--', key + '=' + str(value)])
        return dict(existing_policy_and_distinct_runtime_recovered=True, removed_assignment_recovered=True,
                    independent_swappiness_change_recovered=True)
    if phase == 'interrupt-root':
        import system_root
        env = system_root.Env()
        assert all(not Path(path).exists() for path in TARGETS)
        with system_root.locked(env):
            previous = system_root.last(env)
            assert previous is None or previous['status'] in system_root.FINAL
            problems, wanted = system_root.preflight(env, payload)
            assert not problems
            transaction = system_root.begin(env, payload, wanted)
            transaction.apply_files(wanted)
            assert transaction.j['status'] == 'files' and all(Path(path).exists() for path in TARGETS)
            os._exit(99)
    if phase == 'apply':
        if guest.STATE.exists() or any(Path(path).exists() for path in TARGETS):
            raise ValueError('A fresh performance test overlay is required')
        before = values(definitions, sysctl_checks)
        with contextlib.redirect_stdout(io.StringIO()):
            system.plan(['performance'])
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json') as source:
            json.dump(payload, source)
            source.flush()
            guest.execute([*root_command, 'apply', source.name])
        last = system.last_transaction()
        assert last and last['status'] == 'done' and last['files_changed'] == len(TARGETS)
        assert values(definitions, sysctl_checks) == desired
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.apply(['performance']) == 0
        assert system.last_transaction()['dir'] == last['dir']
        for path in sorted(TARGETS):
            guest.execute(['matchpathcon', '-V', path])
        guest.save(dict(run_id=run_id, scenario='performance', phase='applied', boot=guest.boot_id(),
                        system_backup=last['dir'], runtime_before=before, runtime_desired=desired))
        return dict(phase=phase, system_applied=True, runtime_before=before, runtime_desired=desired,
                    runtime_matches=True, idempotent=True, selinux_labels_valid=True)
    state = json.loads(guest.STATE.read_text())
    assert state['run_id'] == run_id and state['scenario'] == 'performance' and state['boot'] != guest.boot_id()
    assert values(definitions, sysctl_checks) == state['runtime_desired'], 'Policy must be effective after reboot'
    if phase == 'rollback':
        assert state['phase'] == 'applied' and system.nothing_to_do(['performance'])
        guest.execute([*root_command, 'rollback', state['system_backup']])
        assert all(not Path(path).exists() for path in TARGETS)
        restored = values(definitions, sysctl_checks)
        state['rollback_runtime'] = restored
        guest.save(state)
        assert restored == state['runtime_before'], 'Removed sysctl files must not leave their kernel values active'
        guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, 'interrupt-root'], expected=99)
        assert system.last_transaction()['status'] == 'files'
        state.update(phase='interrupted', boot=guest.boot_id())
        guest.save(state)
        return dict(phase=phase, survived_reboot=True, files_rolled_back=True, runtime_restored=True,
                    controlled_process_interruption=True)
    assert phase == 'verify' and state['phase'] == 'interrupted'
    with contextlib.redirect_stdout(io.StringIO()):
        assert system.apply(['performance']) == 2
    guest.execute([*root_command, 'recover'])
    assert system.last_transaction()['status'] == 'recovered' and all(not Path(path).exists() for path in TARGETS)
    restored = values(definitions, sysctl_checks)
    state['recovered_runtime'] = restored
    guest.save(state)
    assert restored == state['runtime_before'], 'Recovery must restore kernel values after removing pending policy'
    existing = json.loads(guest.execute([
        'sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, 'existing-root']))
    return dict(phase=phase, rollback_survived_reboot=True, interrupted_journal_recovered_after_reboot=True,
                runtime_restored=True, new_work_blocked_until_recover=True, **existing)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=('apply', 'rollback', 'verify', 'reboot', 'poweroff', 'interrupt-root', 'existing-root'))
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
