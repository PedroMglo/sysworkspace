"""Root bundle/account/systemd rehearsal in the disposable guest, without models.

This is not a production runtime installer. Native system file transactions keep
their existing manager; runtime/account setup is a closed, fresh-guest fixture.
"""
import argparse
import contextlib
import grp
import io
import json
import os
from pathlib import Path
import pwd
import shutil
import socket
import stat
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ollama_bundle as bundle
import vm_common as vm
import vm_guest as guest
import vm_ollama_packages as packages
import vm_ollama_tuning as tuning
import vm_pam_behavior as accounts

GROUP = 'ollama-service'
UNIT = 'ollama.service'
TARGET = Path('/etc/systemd/system') / UNIT
BIN = Path('/usr/local/bin/ollama')
LIB = Path('/usr/local/lib/ollama')
USER, UID = 'ollama', 21003
BASE = Path('/var/lib/sysworkspace-rebuild/ollama-fixture')
ACCOUNT = BASE / 'account'
MODELS = ACCOUNT / 'models'
MAIL = Path('/var/spool/mail') / USER
STAGE = LIB.parent / '.sysworkspace-ollama-stage'
STATE = BASE / 'state.json'
ARTIFACT = 'ollama-test-artifact.tar.zst'
DROPIN = Path('/run/systemd/system/ollama.service.d/99-sysworkspace-fixture.conf')
PROC = Path('/proc')
PHASES = ('apply', 'rollback', 'recover', 'verify', 'reboot', 'poweroff',
          'apply-root', 'rollback-root', 'recover-root', 'verify-root', 'interrupt-root',
          'tuning-interrupt-root', 'api-root')


def candidate(root):
    return bundle.contract(root, json.loads(vm.safe(root / bundle.RECIPE).read_text()))


def policy(system):
    payload = system.transaction([GROUP], compile_selinux=False)
    if (payload['groups'] != [GROUP] or len(payload['files']) != 1
            or payload['files'][0]['path'] != str(TARGET)
            or payload['files'][0]['owner'] != 'root:root'
            or int(payload['files'][0]['mode'], 8) != 0o644
            or payload['files'][0].get('validation') != 'systemd-unit'
            or payload['actions'] != [dict(kind='daemon-reload', group='*', watch=['/etc/systemd/'])]):
        raise ValueError('Ollama VM accepts only the existing file-only service group')
    return payload


def account_identity():
    try:
        row = pwd.getpwnam(USER)
    except KeyError:
        return None
    return (row.pw_uid, row.pw_gid, row.pw_dir, row.pw_shell)


def account_preflight():
    if account_identity() is not None:
        raise ValueError('Ollama fixture refuses an existing account')
    for query, value in ((pwd.getpwuid, UID), (grp.getgrgid, UID), (grp.getgrnam, USER)):
        try:
            query(value)
        except KeyError:
            continue
        raise ValueError('Ollama fixture refuses an existing identity/group')


def owned_account():
    if account_identity() != (UID, UID, str(ACCOUNT), '/usr/sbin/nologin'):
        raise ValueError('Disposable Ollama identity changed; preserve the guest')
    row = grp.getgrnam(USER)
    if row.gr_gid != UID or row.gr_mem:
        raise ValueError('Disposable Ollama group changed; preserve the guest')


def remove_account():
    owned_account()
    guest.execute(['userdel', USER])  # No --remove/--force; only the fresh synthetic identity.
    if account_identity() is not None:
        raise ValueError('Disposable Ollama account was not removed')
    try:
        row = grp.getgrnam(USER)
    except KeyError:
        return  # USERGROUPS_ENAB can remove this same-name primary group itself.
    if row.gr_gid != UID or row.gr_mem:
        raise ValueError('Disposable Ollama group changed; preserve the guest')
    guest.execute(['groupdel', USER])


def installed(entries):
    library = {name[len('lib/ollama/'):]: row for name, row in entries.items() if name.startswith('lib/ollama/')}
    values = bundle.inventory(LIB, library)
    meta = BIN.lstat()
    if not stat.S_ISREG(meta.st_mode):
        raise ValueError('Installed fixture executable is not regular')
    result = {'bin/ollama': dict(sha256=bundle.digest(BIN, entries['bin/ollama']['size']),
                                size=meta.st_size, mode=stat.S_IMODE(meta.st_mode))}
    result.update({'lib/ollama/' + name: row for name, row in values.items()})
    paths = [BIN, LIB, *(LIB / name for name in library)]
    for path in paths:
        info = path.lstat()
        if (info.st_uid, info.st_gid) != (0, 0) or (not stat.S_ISLNK(info.st_mode) and info.st_mode & 0o022):
            raise ValueError('Installed fixture ownership or write permission differs')
    guest.execute(['matchpathcon', '-V', *map(str, paths)])
    return result


def isolation():
    """Runtime test overrides only; never a desired host policy or persistent unit."""
    return ('[Service]\nPrivateNetwork=yes\nPrivateDevices=yes\nNoNewPrivileges=yes\n'
            'StandardOutput=null\nStandardError=null\n'
            f'Environment="HOME={ACCOUNT}" "OLLAMA_MODELS={MODELS}" '
            '"OLLAMA_HOST=127.0.0.1:11434" "OLLAMA_NO_CLOUD=1" "OLLAMA_NOPRUNE=1"\n')


def prepare_private():
    owned_account()
    if os.path.lexists(DROPIN) or (DROPIN.parent.exists() and list(DROPIN.parent.iterdir())):
        raise ValueError('Fresh runtime-only Ollama isolation override required')
    vm.write_private(DROPIN, isolation())


def start_private():
    prepare_private()
    try:
        return activate_private()
    except (OSError, ValueError):
        stop_private()
        raise


def activate_private():
    guest.execute(['systemctl', 'daemon-reload'])
    guest.execute(['systemctl', 'start', UNIT])
    return private_pid()


def private_pid():
    fields = ('MainPID', 'User', 'Group', 'PrivateNetwork', 'PrivateDevices', 'NoNewPrivileges', 'ActiveState')
    text = guest.execute(['systemctl', 'show', UNIT, *('--property=' + field for field in fields)])
    rows = dict(line.split('=', 1) for line in text.splitlines() if '=' in line)
    if (any(rows.get(field) != value for field, value in dict(User=USER, Group=USER,
            PrivateNetwork='yes', PrivateDevices='yes', NoNewPrivileges='yes', ActiveState='active').items())
            or not rows.get('MainPID', '').isdigit() or int(rows['MainPID']) < 2):
        raise ValueError('Disposable Ollama effective isolation differs')
    pid = int(rows['MainPID'])
    # Type=simple reports the fork before credentials/exec complete. /proc/PID
    # directory ownership can also become root for nondumpable processes: it is
    # not the process credential contract. Require all real/effective/saved/fs
    # IDs and the selected executable, with a bounded wait for the actual exec.
    deadline = time.monotonic() + 5
    while not process_matches(pid):
        if time.monotonic() >= deadline:
            raise ValueError('Disposable Ollama process credentials/executable differ or did not become ready')
        time.sleep(0.1)
    return pid


def process_matches(pid):
    if type(pid) is not int or pid < 2:
        return False
    try:
        with (PROC / str(pid) / 'status').open() as stream:
            text = stream.read(65537)
        if len(text) > 65536:
            return False
        fields = dict(line.split(':', 1) for line in text.splitlines() if line.startswith(('Uid:', 'Gid:')))
        return (all(fields.get(key, '').split() == [str(UID)] * 4 for key in ('Uid', 'Gid'))
                and os.path.samefile(PROC / str(pid) / 'exe', BIN))
    except OSError:
        return False


def stop_private():
    if DROPIN.exists():
        if DROPIN.read_text() != isolation():
            raise ValueError('Disposable runtime isolation changed; preserve the guest')
        guest.execute(['systemctl', 'stop', UNIT])
        DROPIN.unlink()
        DROPIN.parent.rmdir()
        guest.execute(['systemctl', 'daemon-reload'])


def api(run_id, version):
    pid = start_private()
    try:
        wait_api(run_id, version, pid)
    finally:
        stop_private()


def wait_api(run_id, version, pid):
    deadline = time.monotonic() + 30
    while True:
        reply = json.loads(guest.execute(['nsenter', '--target', str(pid), '--net', '--', sys.executable,
            '-I', str(Path(__file__)), run_id, 'api-root']))
        if reply.get('ready') is True:
            if reply != dict(ready=True, version=version, empty_models=True):
                raise ValueError('Disposable Ollama API controls differ')
            return
        if reply != {'ready': False} or time.monotonic() >= deadline:
            raise ValueError('Disposable Ollama readiness timed out or differed')
        time.sleep(0.1)


def remove_bundle(entries, expected):
    if installed(entries) != expected:
        raise ValueError('Disposable bundle changed; refuse removal')
    BIN.unlink()
    # Only the already inventoried public library tree, with no extra names.
    for name in sorted((n for n in entries if n.startswith('lib/ollama/')), key=lambda n: (n.count('/'), n), reverse=True):
        path = LIB / name[len('lib/ollama/'):]
        if entries[name]['kind'] == 'd':
            path.rmdir()
        else:
            path.unlink()
    LIB.rmdir()


def publish_stage(expected):
    """Prepare each inode on its destination filesystem, including Btrfs subvolumes."""
    if STAGE.parent != LIB.parent or any(os.path.lexists(p) for p in (BIN, LIB)):
        raise ValueError('Fresh adjacent bundle publication destinations required')
    descriptor, name = tempfile.mkstemp(prefix='.sysworkspace-ollama-', dir=BIN.parent)
    os.close(descriptor)
    temporary = Path(name)
    temporary.unlink()  # snapshot creates its output exclusively, without following links.
    try:
        value = expected['bin/ollama']
        bundle.snapshot(STAGE / 'bin/ollama', temporary, size=value['size'], sha256=value['sha256'])
        temporary.chmod(value['mode'])
        (STAGE / 'lib/ollama').rename(LIB)
        temporary.rename(BIN)
    finally:
        temporary.unlink(missing_ok=True)
    (STAGE / 'bin/ollama').unlink()
    for relative in ('bin', 'lib'):
        (STAGE / relative).rmdir()  # Refuse extra/unrecognised staging entries.
    STAGE.rmdir()


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))  # Before paths, NSS, accounts, packages or requests.
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if not phase.endswith('-root'):
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, phase + '-root']))
    if phase != 'api-root' and guest.execute(['getenforce']).strip() != 'Enforcing':
        raise ValueError('Ollama service proof requires SELinux Enforcing before every root phase')
    spec = candidate(guest.ROOT)
    if phase == 'api-root':
        if {name for _, name in socket.if_nameindex()} != {'lo'}:
            raise ValueError('Ollama VM API requires the private loopback-only service namespace')
        try:
            version = bundle.daemon_response(11434, '/api/version')
        except OSError:
            return dict(ready=False)
        bundle.daemon_contract(version, '/api/version', spec['version'])
        for endpoint in ('/api/tags', '/api/ps'):
            bundle.daemon_contract(bundle.daemon_response(11434, endpoint), endpoint, spec['version'])
        return dict(ready=True, version=spec['version'], empty_models=True)
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import system
    import system_root
    payload = policy(system)
    tuning_payload, tuning_preferences = tuning.policy(system)
    service = sys.modules[__name__]
    env = system_root.Env(out=io.StringIO())
    if phase == 'apply-root':
        account_preflight()
        if any(os.path.lexists(path) for path in (BASE, STAGE, BIN, LIB, TARGET, DROPIN.parent, MAIL, tuning.TARGET.parent)):
            raise ValueError('A fresh Ollama runtime/service guest is required')
        before_accounts = accounts.table_hashes()
        BASE.mkdir(mode=0o700)
        public = BASE / ARTIFACT
        bundle.snapshot(guest.ROOT / 'local' / ARTIFACT, public,
                        size=spec['artifact_size'], sha256=spec['artifact_sha256'])
        entries = bundle.members(bundle.run(['/usr/bin/tar', '--zstd', '--list', '--verbose', '--numeric-owner',
            '--full-time', '--quoting-style=escape', '--file', str(public)]))
        for parent in (BIN.parent, LIB.parent):
            vm.safe(parent)
            parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        if os.statvfs(STAGE.parent).f_bavail * os.statvfs(STAGE.parent).f_frsize < 2 * sum(r['size'] for r in entries.values()):
            raise ValueError('Insufficient disposable guest disk space')
        STAGE.mkdir(mode=0o700)
        bundle.run(['/usr/bin/tar', '--zstd', '--extract', '--no-same-owner', '--no-same-permissions',
            '--keep-old-files', '--delay-directory-restore', '--file', str(public), '--directory', str(STAGE)])
        expected = bundle.inventory(STAGE, entries)
        if expected['bin/ollama']['sha256'] != spec['member_sha256']:
            raise ValueError('Guest executable differs from its pinned recipe')
        publish_stage(expected)
        guest.execute(['restorecon', '-RF', '--', str(BIN), str(LIB)])
        if installed(entries) != expected:
            raise ValueError('Root-owned bundle differs after publication')
        guest.execute(['groupadd', '--gid', str(UID), USER])
        guest.execute(['useradd', '--system', '--uid', str(UID), '--gid', str(UID), '--no-user-group',
            '--no-create-home', '--no-log-init', '--home-dir', str(ACCOUNT), '--shell', '/usr/sbin/nologin',
            '--password', '!', '-K', 'SUB_UID_COUNT=0', '-K', 'SUB_GID_COUNT=0', USER])
        if os.path.lexists(MAIL):
            raise ValueError('System identity unexpectedly created a mail spool; preserve the guest')
        # The daemon must traverse its fixture parent, but not read root state.
        BASE.chmod(0o711)
        ACCOUNT.mkdir(mode=0o700)
        MODELS.mkdir(mode=0o700)
        for path in (ACCOUNT, MODELS):
            os.chown(path, UID, UID)
        guest.execute(['restorecon', '-RF', '--', str(ACCOUNT)])
        prerequisites = packages.install(run_id)
        with contextlib.redirect_stdout(io.StringIO()):
            result = system_root.apply(env, payload)
        if result:
            vm.write_private(BASE / 'system-action.log', env.out.getvalue())
            raise ValueError('Ollama unit apply failed; see the private guest fixture system-action.log')
        summary = system_root.last(env)
        assert summary['status'] == 'done' and summary['files_changed'] == 1
        assert summary['actions_done'] == ['daemon-reload']
        assert guest.execute(['systemctl', 'is-enabled', UNIT], expected=1).strip() == 'disabled'
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.apply([GROUP]) == 0
        assert system_root.last(env)['dir'] == summary['dir']
        guest.execute(['matchpathcon', '-V', str(TARGET)])
        api(run_id, spec['version'])
        applied = tuning.exercise(service, run_id, spec['version'],
            lambda: system_root.apply(env, tuning_payload), {}, tuning_preferences)
        tuning_summary = system_root.last(env)
        assert tuning_summary['status'] == 'done' and tuning_summary['files_changed'] == 1
        assert tuning_summary['actions_done'] == ['daemon-reload', 'restart ' + UNIT]
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.apply([GROUP, tuning.GROUP]) == 0
        assert system_root.last(env)['dir'] == tuning_summary['dir']
        guest.execute(['matchpathcon', '-V', str(tuning.TARGET)])
        vm.write_private(STATE, json.dumps(dict(run_id=run_id, boot=guest.boot_id(), phase='applied',
            backup=summary['dir'], tuning_backup=tuning_summary['dir'], before_accounts=before_accounts,
            entries=entries, expected=expected)))
        public.unlink()
        (guest.ROOT / 'local' / ARTIFACT).unlink()
        return dict(phase='apply', root_bundle_verified=True, account_isolated=True, system_service_applied=True,
            native_unit_parser=True, idempotent=True, disabled_preserved=True, native_private_api=True,
            bundle_selinux_labels=True, service_selinux_label=True, selinux_enforcing=True, prerequisites=prerequisites,
            tuning_applied=applied, tuning_idempotent=True)
    state = json.loads(vm.safe(STATE).read_text())
    assert state['run_id'] == run_id
    if phase in ('interrupt-root', 'tuning-interrupt-root'):
        if phase == 'interrupt-root':
            assert not os.path.lexists(TARGET) and not os.path.lexists(tuning.TARGET)
            interrupted = payload
        else:
            assert TARGET.read_bytes() == system.wanted(str(TARGET)) and not os.path.lexists(tuning.TARGET)
            interrupted = tuning_payload
        with system_root.locked(env):
            errors, wanted = system_root.preflight(env, interrupted)
            assert not errors
            transaction = system_root.begin(env, interrupted, wanted)
            transaction.apply_files(wanted)
            assert transaction.j['status'] == 'files'
            os._exit(99)
    assert state['boot'] != guest.boot_id()
    if phase == 'rollback-root':
        assert state['phase'] == 'applied' and TARGET.read_bytes() == system.wanted(str(TARGET))
        assert tuning.TARGET.read_bytes() == system.wanted(str(tuning.TARGET))
        assert installed(state['entries']) == state['expected']
        restored = tuning.exercise(service, run_id, spec['version'],
            lambda: system_root.rollback(env, state['tuning_backup']), tuning_preferences, {})
        assert not os.path.lexists(tuning.TARGET)
        inactive = tuning.exercise_inactive(service, run_id, system_root, env, tuning_payload)
        with contextlib.redirect_stdout(io.StringIO()):
            assert system_root.rollback(env, state['backup']) == 0
        assert not os.path.lexists(TARGET)
        guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'interrupt-root'], expected=99)
        assert system_root.last(env)['status'] == 'files' and TARGET.exists()
        state.update(phase='base-interrupted', boot=guest.boot_id())
        vm.write_private(STATE, json.dumps(state))
        return dict(phase='rollback', survived_reboot=True, native_private_api_after_reboot=True,
            service_rollback=True, controlled_interruption_after_file=True, no_automatic_activation=True,
            selinux_enforcing=True, tuning_rollback=restored, tuning_inactive_preserved=inactive)
    if phase == 'recover-root':
        assert state['phase'] == 'base-interrupted'
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.apply([GROUP]) == 2
            assert system_root.recover(env) == 0
        assert system_root.last(env)['status'] == 'recovered' and not os.path.lexists(TARGET)
        assert not os.path.lexists(tuning.TARGET)
        assert system_root.apply(env, payload) == 0
        recovery_base = system_root.last(env)['dir']
        guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'tuning-interrupt-root'], expected=99)
        assert system_root.last(env)['status'] == 'files' and tuning.TARGET.exists()
        state.update(phase='tuning-interrupted', boot=guest.boot_id(), recovery_base=recovery_base,
                     base_recovery_passed=True)
        vm.write_private(STATE, json.dumps(state))
        return dict(phase='recover', base_unit_recovered_after_reboot=True,
                    new_apply_blocked_until_recovery=True, tuning_interruption_before_actions=True,
                    selinux_enforcing=True)
    assert phase == 'verify-root' and state['phase'] == 'tuning-interrupted' and state['base_recovery_passed']
    with contextlib.redirect_stdout(io.StringIO()):
        assert system.apply([GROUP, tuning.GROUP]) == 2
    recovered = tuning.exercise(service, run_id, spec['version'],
        lambda: system_root.recover(env), tuning_preferences, {})
    assert system_root.last(env)['status'] == 'recovered' and not os.path.lexists(tuning.TARGET)
    assert system_root.rollback(env, state['recovery_base']) == 0
    assert not os.path.lexists(TARGET)
    assert not DROPIN.exists()
    owned_account()
    if not shutil.rmtree.avoids_symlink_attacks:
        raise ValueError('Safe removal of the synthetic account home is unavailable')
    remove_account()
    assert accounts.table_hashes() == state['before_accounts']
    shutil.rmtree(ACCOUNT)
    remove_bundle(state['entries'], state['expected'])
    package_recovery = packages.rollback(run_id)
    assert not BIN.exists() and not LIB.exists() and not TARGET.exists()
    return dict(phase='verify', managed_service_recovered_after_reboot=True, new_apply_blocked_until_recovery=True,
        active_account_tables_restored=True, synthetic_account_and_bundle_removed=True,
        prerequisite_recovery=package_recovery, actual_gpu_or_models_tested=False,
        native_host_changed=False, runtime_bundle_power_loss_proven=False, selinux_enforcing=True,
        tuning_recovery_after_reboot=recovered)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=PHASES)
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
