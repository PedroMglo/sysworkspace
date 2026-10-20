"""Guest-only reconstruction check. Refuses the workstation before any mutation."""
import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
STATE = Path('/home/fedora/sysworkspace-test/state.json')
TARGET = Path('/etc/systemd/journald.conf.d/60-storage-limits.conf')
ORIGINAL = 'original disposable VM configuration\n'


def guard(run_id, root_phase=False):
    if not re.fullmatch('[a-f0-9]{32}', run_id):
        raise ValueError('Invalid VM test identity')
    if ((os.geteuid() == 0) != root_phase or ROOT != Path('/home/fedora/sysworkspace-test/repository')
            or (not root_phase and Path.home() != Path('/home/fedora'))
            or Path('/sys/class/dmi/id/product_name').read_text().strip() != 'sysworkspace-disposable'):
        raise ValueError('This program only runs as the account inside the disposable test VM')
    marker = Path('/var/lib/sysworkspace-rebuild/identity.json')
    info = marker.lstat()
    if marker.is_symlink() or info.st_uid != 0 or info.st_mode & 0o022 or json.loads(marker.read_text()) != {'run_id': run_id}:
        raise ValueError('Guest identity marker is missing, writable or different')
    release = dict(line.split('=', 1) for line in Path('/etc/os-release').read_text().splitlines() if '=' in line)
    if release['ID'].strip('"') != 'fedora' or release['VERSION_ID'].strip('"') != '44':
        raise ValueError('Expected Fedora 44 test guest')


def execute(argv, expected=0):
    result = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180)
    if result.returncode != expected:
        raise ValueError('Guest command failed: ' + Path(argv[0]).name + '\n' + result.stdout[-3000:] + result.stderr[-3000:])
    return result.stdout


def boot_id():
    return Path('/proc/sys/kernel/random/boot_id').read_text().strip()


def save(value):
    fd = os.open(STATE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(value, stream)


def python_provider_check(home):
    """Exercise metadata capture only inside the identity-checked disposable guest."""
    name = 'sysworkspace-test-provider'
    version = f'{sys.version_info.major}.{sys.version_info.minor}'
    site = home / ('.local/lib/python' + version + '/site-packages')
    metadata = site / 'sysworkspace_test_provider-1.0.dist-info'
    command = home / '.local/bin' / name
    startup = site / 'sysworkspace_test_provider.pth'
    marker = home / 'unexpected-user-site-startup'
    if any(path.exists() for path in (metadata, command, startup, marker)):
        raise ValueError('A fresh guest provenance fixture is required')
    desired = [ROOT / 'manifests' / (part + '.json') for part in ('files', 'system', 'packages', 'tooling')]
    before = [hashlib.sha256(path.read_bytes()).hexdigest() for path in desired]
    metadata.mkdir(parents=True)
    files = {command: '#!/bin/sh\nexit 99\n', metadata / 'METADATA':
             'Name: sysworkspace-test-provider\nVersion: 1.0\n',
             metadata / 'RECORD': '../../../bin/' + name + ',,\n', metadata / 'INSTALLER': 'pip\n',
             startup: 'import pathlib; pathlib.Path(' + repr(str(marker)) + ').touch()\n'}
    try:
        for path, content in files.items():
            path.write_text(content)
        command.chmod(0o700)
        cli = str(home / '.local/bin/sysworkspace')
        report = json.loads(execute([cli, 'binary', name, '--write', '--json']))
        provider = next(c['provider'] for c in report['candidates'] if c['location'] == 'account-local-bin')
        assert provider['kind'] == 'python-user' and provider['package'] == name and provider['registry'] == 'unknown'
        item = json.loads(execute([cli, 'inspect', 'observed-python:' + version + ':' + name + ':1.0', '--json']))['resource']
        assert item['classification'] == 'OBSERVED' and not item['declarative'] and 'desired' not in item
        assert [hashlib.sha256(path.read_bytes()).hexdigest() for path in desired] == before
        assert not marker.exists(), 'CLI must ignore user-site startup code'
    finally:
        for path in files:
            path.unlink(missing_ok=True)
        metadata.rmdir()
    return dict(binary_python_user_provenance_verified=True, provenance_capture_remains_observed=True,
                cli_ignores_user_site_startup=True)


def check(run_id, phase):
    guard(run_id, root_phase=phase == 'interrupt-root')
    if phase in ('reboot', 'poweroff'):
        execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    sys.path.insert(0, str(ROOT / 'scripts'))
    import manage
    import system
    if phase == 'interrupt-root':
        # A deterministic process interruption in this identity-checked VM only.
        # Production managers gain no failure-injection switch or alternate root.
        import system_root
        env = system_root.Env()
        payload = system.transaction(['journald'], compile_selinux=False)
        assert [entry['path'] for entry in payload['files']] == [str(TARGET)] and not TARGET.exists()
        with system_root.locked(env):
            previous = system_root.last(env)
            assert previous is None or previous['status'] in system_root.FINAL
            problems, wanted = system_root.preflight(env, payload)
            assert not problems
            transaction = system_root.begin(env, payload, wanted)
            transaction.apply_files(wanted)
            assert transaction.j['status'] == 'files' and TARGET.exists()
            os._exit(99)
    home = Path.home()
    original = home / '.config/hypr/hyprland.lua'
    root_command = ['sudo', '-n', sys.executable, '-I', str(ROOT / 'scripts/system_root.py')]
    if phase == 'apply':
        if STATE.exists() or original.exists() or TARGET.exists():
            raise ValueError('A fresh test overlay is required; existing guest state is preserved')
        original.parent.mkdir(parents=True)
        original.write_text(ORIGINAL)
        with contextlib.redirect_stdout(io.StringIO()):
            manage.plan(home, 'portable')
            backup = manage.apply(home, 'portable')
            assert backup and manage.apply(home, 'portable') is None
            system.plan(['journald'])
        payload = system.transaction(['journald'], compile_selinux=False)
        if (payload['groups'] != ['journald'] or [f['path'] for f in payload['files']] != [str(TARGET)]
                or any(a.get('unit') not in (None, 'systemd-journald.service') for a in payload['actions'])):
            raise ValueError('VM exercise is limited to the declared journald group')
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json') as transaction:
            json.dump(payload, transaction)
            transaction.flush()
            execute([*root_command, 'apply', transaction.name])
        last = system.last_transaction()
        assert last and last['status'] == 'done' and last['files_changed'] == 1
        assert system.nothing_to_do(['journald'])
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.apply(['journald']) == 0
        assert system.last_transaction()['dir'] == last['dir']
        assert execute(['systemctl', 'is-active', 'systemd-journald.service']).strip() == 'active'
        execute(['matchpathcon', '-V', str(TARGET)])
        execute([str(home / '.local/bin/sysworkspace'), 'paths', '--domain', 'networking', '--json'])
        provenance = json.loads(execute([str(home / '.local/bin/sysworkspace'), 'binary', 'python3', '--json']))
        assert any(c['provider'] and c['provider']['kind'] == 'rpm' for c in provenance['candidates'])
        python_check = python_provider_check(home)
        kernel_check = json.loads(execute([str(home / '.local/bin/sysworkspace'), 'drift', '--system-group',
            'performance', '--component', 'check:sysctl:vm.swappiness', '--json']))
        assert kernel_check['summary']['unknown'] == 0 and kernel_check['summary']['persistent_drift'] == 0
        assert len(kernel_check['resources']) == 1 and type(kernel_check['resources'][0]['current']) is int
        assert kernel_check['resources'][0]['desired'] == 20
        assert not Path('/etc/sysctl.d/99-swappiness.conf').exists()
        assert not Path('/etc/sysctl.d/99-sys-config-performance.conf').exists()
        boot_report = json.loads(execute([str(home / '.local/bin/sysworkspace'), 'boot', '--json']))
        runtime = boot_report['sources']['runtime']
        assert runtime['available'] and runtime['exists'] and not boot_report['desired_state_declared']
        generated = json.loads(execute([str(home / '.local/bin/sysworkspace'), 'generated', '--json']))
        assert generated['scopes']['system']['enumeration_available']
        assert any(row['scope'] == 'system' and row['confirmed_generated'] and row['input']['kind'] == 'fstab'
                   for row in generated['units'])
        # journald.conf.d is daemon configuration, not a systemd unit drop-in.
        # Use an installed HOME fragment, without starting its application.
        inactive = ['systemctl', '--user', 'is-active', 'protonvpn-app.service']
        assert execute(inactive, expected=3).strip() == 'inactive'
        inspected = json.loads(execute([str(home / '.local/bin/sysworkspace'), 'inspect',
            'service:user:protonvpn-app.service', '--live', '--json']))
        configuration = inspected['effective_systemd']['units'][0]['configuration']
        assert configuration['complete'] and not configuration['content_verified']
        assert any(declared['resource'] == 'home:.config/systemd/user/protonvpn-app.service'
                   for declared in configuration['fragment']['declarations'])
        assert execute(inactive, expected=3).strip() == 'inactive'
        # A minimal guest need not have a user manager. Preserve partial metadata,
        # without starting a bus, executing a generator or publishing host policy.
        save(dict(run_id=run_id, phase='applied', home_backup=str(backup), system_backup=last['dir'], boot=boot_id(),
                  selected_boot_arguments=runtime['data']['selected_arguments']))
        return dict(phase=phase, home_restored=True, idempotent=True, system_applied=True,
                    journal_done=True, journald_active=True, selinux_label_valid=True,
                    binary_rpm_provenance_verified=True,
                    numeric_sysctl_readonly_verified=True,
                    boot_metadata_readonly_verified=True,
                    boot_metadata_complete_in_supported_scope=boot_report['complete_in_supported_scope'],
                    generated_metadata_readonly_verified=True,
                    generated_metadata_complete_in_supported_scope=generated['complete_in_supported_scope'],
                    loaded_home_unit_configuration_target_verified=True,
                    inspected_application_remained_inactive=True,
                    **python_check,
                    kernel=platform.release(), selinux=execute(['getenforce']).strip())
    state = json.loads(STATE.read_text())
    assert state['run_id'] == run_id and state['boot'] != boot_id()
    if phase == 'rollback':
        assert state['phase'] == 'applied' and system.nothing_to_do(['journald'])
        with contextlib.redirect_stdout(io.StringIO()):
            assert manage.apply(home, 'portable') is None
        assert system.last_transaction()['dir'] == state['system_backup']
        execute([*root_command, 'rollback', state['system_backup']])
        with contextlib.redirect_stdout(io.StringIO()):
            manage.rollback(home, Path(state['home_backup']))
        assert original.read_text() == ORIGINAL and not TARGET.exists()
        assert not (home / '.local/bin/sysworkspace').exists()
        assert system.last_transaction()['status'] in ('undone', 'rolled_back')
        execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, 'interrupt-root'], expected=99)
        assert system.last_transaction()['status'] == 'files'
        state.update(phase='interrupted', boot=boot_id())
        save(state)
        return dict(phase=phase, survived_reboot=True, home_rollback=True, system_rollback=True,
                    controlled_process_interruption=True)
    assert phase == 'verify' and state['phase'] == 'interrupted'
    with contextlib.redirect_stdout(io.StringIO()):
        assert system.apply(['journald']) == 2  # unfinished journal blocks new work
    before = execute(['systemctl', 'show', 'systemd-journald.service', '--property=MainPID', '--value']).strip()
    execute([*root_command, 'recover'])
    after = execute(['systemctl', 'show', 'systemd-journald.service', '--property=MainPID', '--value']).strip()
    assert before != '0' and after != '0' and before != after, 'Recovered files must also refresh the service after a reboot'
    assert original.read_text() == ORIGINAL and not TARGET.exists()
    assert not (home / '.local/bin/sysworkspace').exists()
    assert system.last_transaction()['status'] == 'recovered'
    assert execute(['systemctl', 'is-active', 'systemd-journald.service']).strip() == 'active'
    boot_report = json.loads(execute([str(ROOT / 'sysworkspace'), 'boot', '--json']))
    runtime = boot_report['sources']['runtime']
    assert runtime['available'] and runtime['exists']
    assert runtime['data']['selected_arguments'] == state['selected_boot_arguments']
    return dict(phase=phase, rollback_survived_reboot=True, journald_active=True,
                boot_metadata_after_reboots_verified=True,
                interrupted_journal_recovered_after_reboot=True, new_work_blocked_until_recover=True,
                workstation_critical_policies_not_exercised=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=('apply', 'rollback', 'verify', 'reboot', 'poweroff', 'interrupt-root'))
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
