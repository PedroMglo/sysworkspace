"""Persistent fixture mounts and configuration recovery, exclusively in the test VM."""
import argparse
import base64
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_guest as guest

DIRECTORY = Path('/var/lib/sysworkspace-rebuild/storage-fixture')
IMAGE = DIRECTORY / 'filesystem.img'
MOUNT = Path('/mnt/sysworkspace-storage-fixture')
FSTAB = Path('/etc/fstab')
DATA = b'Persistent data belongs to this disposable fixture only.\n'
COMMENT = b'# Independent fixture edit: rollback must refuse to replace it.\n'
ENTRY = f'\n# sysworkspace disposable storage fixture\n{IMAGE} {MOUNT} btrfs loop,nofail,nodev,nosuid,noexec 0 0\n'.encode()


def payload(original, mode):
    content = original + ENTRY
    return dict(version=2, user='disposable-storage-fixture', groups=['storage-fixture'],
        files=[dict(path=str(FSTAB), group='storage-fixture', owner='root:root', mode=oct(mode),
                    content_b64=base64.b64encode(content).decode(), sha256=hashlib.sha256(content).hexdigest())],
        actions=[dict(kind='daemon-reload', group='storage-fixture', watch=[str(FSTAB)])])


def quiet(function, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*args)


def mounted():
    result = json.loads(guest.execute(['findmnt', '--json', '--mountpoint', str(MOUNT),
                                       '--output', 'TARGET,FSTYPE,OPTIONS']))
    row, = result['filesystems']
    assert row['target'] == str(MOUNT) and row['fstype'] == 'btrfs'
    assert {'nodev', 'nosuid', 'noexec'} <= set(row['options'].split(','))


def unmounted():
    guest.execute(['findmnt', '--noheadings', '--mountpoint', str(MOUNT)], expected=1)


def retained_data():
    guest.execute(['mount', '-t', 'btrfs', '-o', 'loop,ro,nodev,nosuid,noexec', str(IMAGE), str(MOUNT)])
    try:
        mounted()
        assert (MOUNT / 'fixture-data').read_bytes() == DATA
    finally:
        guest.execute(['umount', '--', str(MOUNT)])
    unmounted()


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if phase in ('apply', 'rollback', 'verify'):
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, phase + '-root']))
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import system_root as api
    env = api.Env(out=io.StringIO())
    if phase == 'apply-root':
        assert guest.execute(['getenforce']).strip() == 'Enforcing'
        if guest.STATE.exists() or DIRECTORY.exists() or os.path.lexists(MOUNT) or api.last(env):
            raise ValueError('A fresh disposable storage overlay is required')
        before = api.file_state(env, str(FSTAB))
        assert before['type'] == 'file' and before['uid'] == before['gid'] == 0
        original = FSTAB.read_bytes()
        DIRECTORY.mkdir(mode=0o700)
        with IMAGE.open('xb') as stream:
            stream.truncate(256 * 1024 * 1024)
        IMAGE.chmod(0o600)
        guest.execute(['mkfs.btrfs', '--quiet', '--', str(IMAGE)])
        MOUNT.mkdir(mode=0o755)
        desired = payload(original, before['mode'])
        assert not api.verify_fstab(env, b'invalid-fstab-row\n')
        assert api.verify_fstab(env, original + ENTRY)
        assert quiet(api.apply, env, desired) == 0
        backup = api.last(env)['dir']
        assert quiet(api.apply, env, desired) == 0
        assert api.last(env)['files_changed'] == 0 and not api.last(env)['actions_done']
        unit = guest.execute(['systemd-escape', '--path', '--suffix=mount', str(MOUNT)]).strip()
        guest.execute(['systemctl', 'start', unit])
        mounted()
        (MOUNT / 'fixture-data').write_bytes(DATA)
        guest.execute(['sync', '-f', str(MOUNT / 'fixture-data')])
        guest.execute(['matchpathcon', '-V', str(FSTAB)])
        guest.save(dict(run_id=run_id, scenario='storage-mounts', phase='applied', boot=guest.boot_id(),
                        backup=backup, before=before, unit=unit))
        return dict(phase='apply', candidate_parser_verified=True, invalid_candidate_rejected=True,
            image_created_inside_guest_only=True, filesystem='btrfs', fixture_mount_active=True,
            idempotent=True, selinux='Enforcing', fstab_default_label_valid=True, awaiting_reboot=True)
    state = json.loads(guest.STATE.read_text())
    assert state['run_id'] == run_id and state['scenario'] == 'storage-mounts'
    original = (Path(state['backup']) / 'files/etc/fstab').read_bytes()
    desired = payload(original, state['before']['mode'])
    if phase == 'interrupt-root':
        assert state['phase'] == 'before-interruption'
        with api.locked(env):
            errors, wanted = api.preflight(env, desired)
            assert not errors
            transaction = api.begin(env, desired, wanted)
            quiet(transaction.apply_files, wanted)
            assert transaction.j['status'] == 'files'
            print(json.dumps(dict(files_written=True, actions_not_applied=True)), flush=True)
            os._exit(99)
    assert state['boot'] != guest.boot_id()
    mounted()
    assert FSTAB.read_bytes() == original + ENTRY and (MOUNT / 'fixture-data').read_bytes() == DATA
    guest.execute(['systemctl', 'stop', state['unit']])
    unmounted()
    if phase == 'rollback-root':
        assert state['phase'] == 'applied'
        assert quiet(api.rollback, env, state['backup']) == 0
        assert api.file_state(env, str(FSTAB)) == state['before']
        retained_data()
        assert quiet(api.apply, env, desired) == 0
        conflict_backup = api.last(env)['dir']
        api.put_file(env, str(FSTAB), original + ENTRY + COMMENT, state['before']['mode'], 0, 0)
        assert quiet(api.rollback, env, conflict_backup) == 0
        assert FSTAB.read_bytes() == original + ENTRY + COMMENT
        assert api.Transaction.load(env, Path(conflict_backup)).j['files'][0]['status'] == 'kept'
        # The public manager intentionally returns success with a kept edit.
        # Manually clean only this exact controlled fixture from its reviewed backup.
        api.put_file(env, str(FSTAB), original, state['before']['mode'], 0, 0)
        guest.execute(['systemctl', 'daemon-reload'])
        assert api.file_state(env, str(FSTAB)) == state['before']
        state.update(phase='before-interruption', boot=guest.boot_id())
        guest.save(state)
        result = json.loads(guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'interrupt-root'], expected=99))
        assert result == dict(files_written=True, actions_not_applied=True)
        assert api.last(env)['status'] == 'files'
        state['phase'] = 'interrupted'
        guest.save(state)
        return dict(phase='rollback', persistent_mount_after_reboot=True, data_retained=True,
            independent_fstab_edit_protected=True, original_fstab_restored=True,
            data_preserved_after_configuration_rollback=True, kept_edit_requires_journal_review=True,
            interrupted_after_files_before_reload=True)
    assert phase == 'verify-root' and state['phase'] == 'interrupted'
    try:
        quiet(api.apply, env, desired)
    except api.StepError as error:
        assert 'transação interrompida' in str(error)
    else:
        raise ValueError('Incomplete transaction did not block new work')
    assert quiet(api.recover, env) == 0 and api.last(env)['status'] == 'recovered'
    journal = api.Transaction.load(env, Path(api.last(env)['dir'])).j
    action, = journal['actions']
    assert action['status'] == 'reapplied' and action['reapplied_after_boot']
    assert not (Path('/run/systemd/generator') / state['unit']).exists()
    assert api.file_state(env, str(FSTAB)) == state['before']
    assert quiet(api.recover, env) == 0
    guest.execute(['matchpathcon', '-V', str(FSTAB)])
    unmounted()
    retained_data()
    IMAGE.unlink()
    DIRECTORY.rmdir()
    MOUNT.rmdir()
    return dict(phase='verify', interrupted_mount_survived_reboot=True,
        new_work_blocked_until_recovery=True, original_fstab_recovered=True,
        recovery_idempotent=True, data_preserved_after_recovery=True,
        pending_reload_reapplied_after_reboot=True, generated_unit_removed=True,
        fixture_mount_and_image_removed=True, force_not_used=True, host_configuration_changed=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=('apply', 'rollback', 'verify', 'reboot', 'poweroff',
                                        'apply-root', 'rollback-root', 'verify-root', 'interrupt-root'))
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
