"""Apply and recover the declared Docker JSON in a guest, without a daemon."""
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
import vm_docker_packages as packages
import vm_docker_parser as parser_fixture
import vm_guest as guest

GROUP = 'docker-daemon'
TARGET = Path('/etc/docker/daemon.json')
PARSER = Path('/usr/bin/dockerd')
PROXY = Path('/usr/bin/docker-proxy')
STATE = Path('/var/lib/sysworkspace-rebuild/docker-fixture.json')
BASELINE = b'{"log-driver":"json-file"}\n'
SENTINEL = b'{"log-driver":"journald"}\n'
PHASES = ('apply', 'rollback', 'verify', 'reboot', 'poweroff',
          'apply-root', 'rollback-root', 'verify-root', 'interrupt-root')


def policy(system):
    payload = system.transaction([GROUP], compile_selinux=False)
    if (payload['groups'] != [GROUP] or len(payload['files']) != 1
            or payload['files'][0]['path'] != str(TARGET)
            or payload['files'][0]['owner'] != 'root:root'
            or int(payload['files'][0]['mode'], 8) != 0o644
            or payload['actions'] != [dict(kind='daemon-reload', group='*', watch=['/etc/systemd/'])]):
        raise ValueError('Docker VM accepts only its existing file-only configuration group')
    return payload


def no_runtime_state():
    if any(os.path.lexists(path) for path in ('/var/lib/docker', '/run/docker.sock',
                                            '/etc/systemd/system/docker.service', '/usr/lib/systemd/system/docker.service')):
        raise ValueError('Docker runtime state or units appeared; preserve the guest')


def verify_file(root, env, data, mode):
    vm.safe(TARGET)
    info = TARGET.lstat()
    if not stat.S_ISREG(info.st_mode) or (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) != (0, 0, mode):
        raise ValueError('Disposable Docker JSON attributes differ')
    if TARGET.read_bytes() != data:
        raise ValueError('Disposable Docker JSON differs')
    guest.execute(['matchpathcon', '-V', str(TARGET)])
    if not root.verify_docker_config(env, data):
        raise ValueError('Native isolated Docker parser rejected the guest JSON')


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))  # Before paths, artifacts or commands.
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if not phase.endswith('-root'):
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, phase + '-root']))
    if guest.execute(['getenforce']).strip() != 'Enforcing':
        raise ValueError('Docker configuration proof requires SELinux Enforcing')
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import system
    import system_root as root
    from workstation_core.artifact_review import snapshot
    spec = parser_fixture.specification(guest.ROOT)
    payload = policy(system)
    env = root.Env(out=io.StringIO())
    no_runtime_state()
    if phase == 'apply-root':
        if any(os.path.lexists(path) for path in (STATE, TARGET, PARSER, PROXY)):
            raise ValueError('Fresh Docker parser, JSON and guest fixture state required')
        prerequisites = packages.install(run_id)
        for role, filename in parser_fixture.ARTIFACTS.items():
            source = guest.ROOT / 'local' / filename
            target = Path(spec[role]['path'])
            snapshot(source, target, size=spec[role]['size'], sha256=spec[role]['sha256'])
            target.chmod(0o755)
            guest.execute(['restorecon', '--', str(target)])
            guest.execute(['matchpathcon', '-V', str(target)])
            with target.open('rb') as stream:
                os.fsync(stream.fileno())
            descriptor = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
            source.unlink()
        for rejected in (b'{"sysworkspace-unknown-option":true}', b'{"debug":true,"debug":false}', b'[]'):
            if root.verify_docker_config(env, rejected):
                raise ValueError('Docker parser accepted an invalid fixture candidate')
        assert not os.path.lexists(TARGET) and root.last(env) is None
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.plan([GROUP]) == 0
        assert root.apply(env, payload) == 0
        summary = root.last(env)
        assert summary['status'] == 'done' and summary['files_changed'] == 1 and summary['actions_done'] == []
        wanted = system.wanted(str(TARGET))
        verify_file(root, env, wanted, 0o644)
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.apply([GROUP]) == 0
        assert root.last(env)['dir'] == summary['dir']
        vm.write_private(STATE, json.dumps(dict(run_id=run_id, boot=guest.boot_id(), phase='applied', backup=summary['dir'])))
        no_runtime_state()
        return dict(phase='apply', native_private_parser=True, invalid_candidates_rejected=True,
            fresh_file_applied=True, root_attributes_and_labels=True, idempotent=True,
            parser_from_pinned_public_rpm=True, parser_rpm_installed=False, prerequisites=prerequisites,
            docker_daemon_or_workloads=False, selinux_enforcing=True)
    state = json.loads(vm.safe(STATE).read_text())
    assert state['run_id'] == run_id
    if phase == 'interrupt-root':
        verify_file(root, env, BASELINE, 0o640)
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
        verify_file(root, env, system.wanted(str(TARGET)), 0o644)
        assert root.rollback(env, state['backup']) == 0 and not os.path.lexists(TARGET)
        TARGET.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        root.put_file(env, str(TARGET), BASELINE, 0o640, 0, 0)
        assert root.apply(env, payload) == 0
        previous = root.last(env)['dir']
        backup = env.p(previous) / ('files' + str(TARGET))
        assert backup.read_bytes() == BASELINE and stat.S_IMODE(backup.stat().st_mode) == 0o600
        assert root.rollback(env, previous) == 0
        verify_file(root, env, BASELINE, 0o640)
        TARGET.unlink()
        assert root.apply(env, payload) == 0
        previous = root.last(env)['dir']
        root.put_file(env, str(TARGET), SENTINEL, 0o600, 0, 0)
        assert root.rollback(env, previous) == 0
        verify_file(root, env, SENTINEL, 0o600)
        journal = json.loads((env.p(previous) / 'journal.json').read_text())
        assert journal['files'][0]['status'] == 'kept'
        root.put_file(env, str(TARGET), BASELINE, 0o640, 0, 0)
        guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'interrupt-root'], expected=99)
        assert root.last(env)['status'] == 'files'
        verify_file(root, env, system.wanted(str(TARGET)), 0o644)
        state.update(phase='interrupted', boot=guest.boot_id())
        vm.write_private(STATE, json.dumps(state))
        no_runtime_state()
        return dict(phase='rollback', persisted_after_reboot=True, creation_rollback=True,
            previous_json_and_mode_restored=True, private_backup=True, later_edit_preserved=True,
            interrupted_after_publication=True, selinux_enforcing=True)
    assert phase == 'verify-root' and state['phase'] == 'interrupted'
    with contextlib.redirect_stdout(io.StringIO()):
        assert system.apply([GROUP]) == 2
    assert root.recover(env) == 0 and root.last(env)['status'] == 'recovered'
    verify_file(root, env, BASELINE, 0o640)
    TARGET.unlink()  # Only the exact public baseline fixture just verified.
    from vm_runtime import verified_bytes
    for role in parser_fixture.ARTIFACTS:
        target = Path(spec[role]['path'])
        verified_bytes(target, spec[role])
        info = target.lstat()
        assert stat.S_ISREG(info.st_mode) and (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) == (0, 0, 0o755)
        target.unlink()
    recovered = packages.rollback(run_id)
    no_runtime_state()
    return dict(phase='verify', recovery_after_reboot=True, new_apply_blocked_until_recovery=True,
        previous_json_and_mode_restored=True, parser_and_public_fixture_removed=True,
        prerequisite_recovery=recovered, native_host_changed=False, selinux_enforcing=True,
        daemon_flags_gpu_or_workloads_proven=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=PHASES)
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
