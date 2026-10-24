"""Real desktop bootstrap and interrupted recovery, before session policy adoption."""
import argparse
import json
import os
from pathlib import Path
import pwd
import stat
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_common as vm
import vm_guest as guest
import vm_graphics as graphics
import vm_session_bootstrap as bootstrap

STATE = Path('/var/lib/sysworkspace-rebuild/session-fixture.json')
PHASES = ('apply', 'verify', 'reboot', 'poweroff', 'apply-root', 'verify-root', 'interrupt-root')


def delegate(run_id, phase, expected=0):
    guest.guard(run_id, root_phase=os.geteuid() == 0)
    command = [sys.executable, '-I', str(Path(__file__)), run_id, phase]
    if os.geteuid() != 0:
        command = ['sudo', '-n', *command]
    result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=1200)
    if result.returncode != expected:
        raise ValueError('Guest session phase failed\n' + result.stdout[-3500:] + result.stderr[-3500:])
    return result.stdout


def compositor_version(run_id):
    guest.guard(run_id, root_phase=True)
    account = pwd.getpwnam('fedora')
    directory = vm.safe(Path('/run/user') / str(account.pw_uid))
    info = directory.lstat()
    if (account.pw_uid == 0 or account.pw_dir != '/home/fedora'
            or not stat.S_ISDIR(info.st_mode) or info.st_uid != account.pw_uid or stat.S_IMODE(info.st_mode) != 0o700):
        raise ValueError('Expected the test account runtime directory')
    return guest.execute(['/usr/sbin/runuser', '-u', 'fedora', '--', '/usr/bin/env', '-i',
        'HOME=/home/fedora', 'PATH=/usr/bin:/bin', 'LC_ALL=C', 'XDG_RUNTIME_DIR=' + str(directory),
        '/usr/bin/Hyprland', '--version'])


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if not phase.endswith('-root'):
        return json.loads(delegate(run_id, phase + '-root'))
    if guest.execute(['getenforce']).strip() != 'Enforcing':
        raise ValueError('Session bootstrap proof requires Enforcing')
    if phase == 'apply-root':
        if os.path.lexists(STATE):
            raise ValueError('Fresh session fixture required')
        display = graphics.check(run_id, 'verify-root')
        installed = bootstrap.install(run_id)
        assert installed['changed'] and not bootstrap.install(run_id)['changed']
        # This executes the signed native compositor's version path; no frontend or login claim.
        version = compositor_version(run_id)
        assert '0.56.2' in version
        vm.write_private(STATE, json.dumps(dict(run_id=run_id, boot=guest.boot_id(), phase='removal-interrupted')))
        delegate(run_id, 'interrupt-root', expected=99)
        data = bootstrap.checkpoint(run_id, bootstrap.artifacts.specification(guest.ROOT))
        assert data['phase'] == 'restoring'
        return dict(phase='apply', native_desktop_packages_installed=True, package_bootstrap=installed,
            idempotent=True, native_hyprland_abi_loaded=True, graphics=display,
            interrupted_after_native_removal_before_cpp_and_trust_recovery=True,
            frontend_or_authentication_proven=False, host_configuration_changed=False)
    if phase == 'interrupt-root':
        bootstrap.rollback(run_id, interrupt_after_removal=True)
        raise ValueError('Expected session recovery interruption')
    state = json.loads(vm.safe(STATE).read_text())
    assert state['run_id'] == run_id and state['boot'] != guest.boot_id()
    try:
        bootstrap.install(run_id)
    except ValueError as error:
        assert 'recovery started' in str(error)
    else:
        raise ValueError('New bootstrap was not blocked during recovery')
    result = bootstrap.rollback(run_id)
    assert bootstrap.rollback(run_id)['original_inventory_and_trust_restored']
    return dict(phase='verify', recovery_after_reboot=True, new_install_blocked_until_recovery=True,
                recovery=result, selinux_enforcing=True, host_configuration_changed=False,
                full_session_configuration_or_login_proven=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=PHASES)
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
