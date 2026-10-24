"""Native SSH generation in the disposable guest; never activate fixture sockets."""
import argparse
import configparser
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_common as vm
import vm_guest as guest
import vm_ssh_generator_packages as packages

PROGRAM = '/usr/lib/systemd/system-generators/systemd-ssh-generator'
TEMPLATE = '/usr/lib/systemd/system/sshd@.service'
LOCAL = '/run/ssh-unix-local/socket'
EXTRA = '/run/sysworkspace-ssh-probe/socket'
PHASES = ('verify', 'verify-root', 'reboot', 'poweroff')


def public_file(path, limit=1024 * 1024):
    path = vm.safe(Path(path))
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022 or info.st_size > limit:
        raise ValueError('Unexpected public guest file type, owner, mode or size')
    raw = path.read_bytes()
    if len(raw) > limit:
        raise ValueError('Public guest file exceeds its bound')
    return raw


def rpm_digest(path, package):
    raw = public_file(path, limit=8 * 1024 * 1024)
    args = ['/usr/bin/rpm', '--noplugins', '--rcfile', '/usr/lib/rpm/rpmrc',
            '--macros', '/usr/lib/rpm/macros', '-q', '--qf', '[%{FILENAMES}\t%{FILEDIGESTS}\n]', '--', package]
    rows = [line.split('\t') for line in guest.execute(args).splitlines() if line.split('\t')[0] == path]
    if rows != [[path, hashlib.sha256(raw).hexdigest()]]:
        raise ValueError('Selected guest file does not match its RPM header digest')
    return dict(path=path, package=package, header_sha256_matches=True, signature_verified=False)


def socket_input(raw):
    if len(raw) > 64 * 1024 or b'\0' in raw:
        raise ValueError('Generated socket exceeds its bounds')
    try:
        parser = configparser.RawConfigParser(strict=True)
        parser.read_string(raw.decode('utf-8'))
        if parser.defaults() or parser['Socket'].get('Accept') != 'yes':
            raise ValueError
        value = parser['Socket']['ListenStream']
        if value not in (LOCAL, EXTRA):
            raise ValueError
        return value
    except (UnicodeError, KeyError, ValueError, configparser.Error):
        raise ValueError('Unexpected generated socket input; raw values omitted') from None


def generate(cmdline, credential=None):
    """Public synthetic inputs only, in a fresh private namespace inside the VM."""
    with tempfile.TemporaryDirectory(prefix='sysworkspace-ssh-generator-') as directory:
        root = Path(directory)
        credentials, output = root / 'credentials', root / 'output'
        credentials.mkdir(mode=0o700)
        output.mkdir(mode=0o700)
        for phase in ('normal', 'early', 'late'):
            (output / phase).mkdir(mode=0o700)
        if credential is not None:
            (credentials / 'ssh.listen').write_text(credential + '\n')
        argv = ['/usr/bin/bwrap', '--unshare-all', '--new-session', '--die-with-parent', '--cap-drop', 'ALL',
            '--clearenv', '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin',
            '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
            '--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp', '--dir', '/etc', '--dir', '/run',
            '--ro-bind', str(credentials), '/credentials', '--bind', str(output), '/output', '--chdir', '/tmp',
            '--setenv', 'PATH', '/usr/sbin:/usr/bin', '--setenv', 'HOME', '/tmp',
            '--setenv', 'CREDENTIALS_DIRECTORY', '/credentials',
            '--setenv', 'ENCRYPTED_CREDENTIALS_DIRECTORY', '/empty-encrypted-credentials',
            '--setenv', 'SYSTEMD_PROC_CMDLINE', cmdline, '--setenv', 'SYSTEMD_IN_INITRD', '0',
            '--', PROGRAM, '/output/normal', '/output/early', '/output/late']
        try:
            result = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ValueError('Guest SSH generator sandbox unavailable or timed out: ' + type(exc).__name__) from None
        if result.returncode:
            raise ValueError('Guest SSH generator rejected its synthetic input; raw output omitted')
        sockets = {}
        for path in (output / 'normal').glob('*.socket'):
            sockets[path.name] = socket_input(public_file(path, limit=64 * 1024))
        aliases = {}
        for path in (output / 'normal').glob('sshd*@.service'):
            if not path.is_symlink() or os.readlink(path) != TEMPLATE:
                raise ValueError('Guest generator did not use its expected public vendor template')
            aliases[path.name] = TEMPLATE
        return dict(sockets=sockets, aliases=aliases, fixture_sockets_activated=False,
                    private_credentials_only=True, host_home_network_or_manager_shared=False)


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if phase == 'verify':
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, 'verify-root']))
    if guest.execute(['getenforce']).strip() != 'Enforcing':
        raise ValueError('SSH generation proof requires SELinux Enforcing')
    providers = [rpm_digest(PROGRAM, 'systemd'), rpm_digest(TEMPLATE, 'openssh-server')]
    prerequisites = packages.install(run_id)
    # The ordinary clean guest boot has already generated this local AF_UNIX socket.
    original = public_file('/run/systemd/generator/sshd-unix-local.socket', limit=64 * 1024)
    assert socket_input(original) == LOCAL
    assert os.readlink('/run/systemd/generator/sshd-unix-local@.service') == TEMPLATE
    cases = {}
    for name, cmdline, credential, sockets, aliases in [
            ('automatic', 'systemd.ssh_auto=1', None, {'sshd-unix-local.socket': LOCAL}, {'sshd-unix-local@.service': TEMPLATE}),
            ('disabled', 'systemd.ssh_auto=0', None, {}, {}),
            ('extra-cmdline', 'systemd.ssh_auto=0 systemd.ssh_listen=' + EXTRA, None,
             {'sshd-extra.socket': EXTRA}, {'sshd-extra@.service': TEMPLATE}),
            ('extra-credential', 'systemd.ssh_auto=0', EXTRA,
             {'sshd-extra.socket': EXTRA}, {'sshd-extra@.service': TEMPLATE})]:
        result = generate(cmdline, credential)
        assert result['sockets'] == sockets and result['aliases'] == aliases
        cases[name] = result
    assert public_file('/run/systemd/generator/sshd-unix-local.socket', limit=64 * 1024) == original
    recovery = packages.rollback(run_id)
    assert public_file('/run/systemd/generator/sshd-unix-local.socket', limit=64 * 1024) == original
    return dict(phase='verify', clean_guest_boot_local_socket_and_alias=True, providers=providers,
                prerequisites=prerequisites, prerequisite_recovery=recovery,
                synthetic_cases=cases, loaded_guest_unit_unchanged=True, selinux_enforcing=True,
                native_host_changed=False, real_credentials_read=False, authentication_proven=False,
                host_listener_or_input_policy_proven=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=PHASES)
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
