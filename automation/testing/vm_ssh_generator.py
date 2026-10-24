"""Native SSH generation in the disposable guest; never activate fixture sockets."""
import argparse
import configparser
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import sys
import tempfile
import time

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


def instances():
    raw = guest.execute(['systemctl', 'list-units', '--all', '--output=json', '--no-pager',
                         '--type=service', '--', 'sshd-unix-local@*.service', 'sshd@*.service'])
    if len(raw) > 65536:
        raise ValueError('Guest SSH instance list exceeds its bound')
    rows = json.loads(raw)
    if not isinstance(rows, list) or len(rows) > 32 or any(not isinstance(row, dict) for row in rows):
        raise ValueError('Unexpected guest SSH instance list')
    result = {}
    for row in rows:
        name, active = row.get('unit'), row.get('active')
        if (not isinstance(name, str) or not re.fullmatch(r'sshd(?:-unix-local)?@[A-Za-z0-9_.:\\-]{1,200}\.service', name)
                or name in result or active not in ('active', 'activating', 'reloading', 'deactivating', 'inactive', 'failed')):
            raise ValueError('Unsupported guest SSH instance metadata; raw values omitted')
        result[name] = active
    return result


def local_activation(run_id):
    """One pre-auth connection to the ordinary guest socket; no fixture or host target."""
    guest.guard(run_id, root_phase=True)
    if guest.execute(['getenforce']).strip() != 'Enforcing':
        raise ValueError('Guest SSH socket proof requires SELinux Enforcing')
    if guest.execute(['systemctl', 'is-active', 'sshd-unix-local.socket']).strip() != 'active':
        raise ValueError('Clean guest local SSH socket is not active')
    path = vm.safe(Path(LOCAL))
    info = path.lstat()
    if not stat.S_ISSOCK(info.st_mode) or info.st_uid != 0:
        raise ValueError('Expected the root-owned ordinary guest Unix socket')
    before = instances()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(5)
        connection.connect(LOCAL)
        banner = b''
        while b'\n' not in banner and len(banner) < 255:
            block = connection.recv(255 - len(banner))
            if not block:
                raise ValueError('Guest SSH identification unavailable; raw data omitted')
            banner += block
        if not banner.startswith(b'SSH-2.0-') or b'\n' not in banner:
            raise ValueError('Unexpected guest SSH identification; raw data omitted')
        added = set(instances()) - set(before)
        if len(added) != 1:
            raise ValueError('Expected exactly one new local SSH instance')
        unit, = added
        metadata = guest.execute(['systemctl', 'show', '--no-pager',
            '--property=Id,Names,FragmentPath,ActiveState,SubState,MainPID', '--', unit])
        fields = dict(line.split('=', 1) for line in metadata.splitlines() if '=' in line)
        expected_alias = 'sshd-unix-local@' + unit.split('@', 1)[1]
        checks = dict(identity=fields.get('Id') == unit,
            fragment=fields.get('FragmentPath') in (TEMPLATE, '/run/systemd/generator/sshd-unix-local@.service'),
            alias=expected_alias in fields.get('Names', '').split(),
            active=fields.get('ActiveState') == 'active', running=fields.get('SubState') == 'running',
            process=fields.get('MainPID', '').isdigit() and int(fields['MainPID']) >= 2)
        if not all(checks.values()):
            raise ValueError('Guest SSH instance checks failed: ' + ', '.join(key for key, ok in checks.items() if not ok))
    deadline = time.monotonic() + 8
    while True:
        after = instances()
        state = after.get(unit)
        if state not in ('active', 'activating', 'reloading', 'deactivating'):
            if state == 'failed':
                guest.execute(['systemctl', 'reset-failed', '--', unit])
            break
        if time.monotonic() >= deadline:
            raise ValueError('Own guest SSH instance did not stop after closing the probe')
        time.sleep(0.05)
    return dict(ordinary_guest_socket_activated=True, vendor_template_alias_resolved=True,
        ssh_protocol_identification_received=True, credentials_sent=False, authentication_attempted=False,
        own_instance_terminated=True, personal_host_credentials_read=False, host_socket_contacted=False,
        fixture_socket_activated=False)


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
    activation = local_activation(run_id)
    recovery = packages.rollback(run_id)
    assert public_file('/run/systemd/generator/sshd-unix-local.socket', limit=64 * 1024) == original
    return dict(phase='verify', clean_guest_boot_local_socket_and_alias=True, providers=providers,
                prerequisites=prerequisites, prerequisite_recovery=recovery,
                synthetic_cases=cases, loaded_guest_unit_unchanged=True, selinux_enforcing=True,
                local_activation=activation,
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
