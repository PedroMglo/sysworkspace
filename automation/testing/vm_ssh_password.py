"""Native SSH/PAM command sessions in a loopback-only namespace of the test guest.

No real identities, host keys, enrollment, workstation authentication or SSH
configuration are used. A correct password must run id as the synthetic UID;
an incorrect password must fail. Console and graphical login remain separate.
"""
import grp
import os
from pathlib import Path
import pwd
import re
import secrets
import subprocess
import time

import vm_common as vm
import vm_guest as guest
import vm_pam_behavior as pam

USER, UID, GID = 'sysworkspace-ssh-fixture', 21002, 65534
HOME = Path('/nonexistent/sysworkspace-ssh-fixture')
MAIL = Path('/var/spool/mail') / USER
SHELL = '/bin/sh'
PAM = Path('/etc/pam.d/sshd')
CRYPTO = '/etc/crypto-policies/back-ends/opensshserver.config'
ENV = {'PATH': '/usr/sbin:/usr/bin', 'LC_ALL': 'C'}


def identity():
    try:
        row = pwd.getpwnam(USER)
    except KeyError:
        return None
    return (row.pw_name, row.pw_uid, row.pw_gid, row.pw_gecos, row.pw_dir, row.pw_shell)


def locations(run_id):
    if not isinstance(run_id, str) or not re.fullmatch('[a-f0-9]{32}', run_id):
        raise ValueError('Invalid disposable SSH fixture identity')
    base = Path('/run') / ('sysworkspace-ssh-' + run_id)
    key = Path('/etc/ssh') / ('ssh_host_sysworkspace_' + run_id + '_key')
    return dict(directory=base, password=base / 'password', askpass=base / 'askpass',
        known=base / 'known_hosts', log=base / 'server.log', key=key, public=Path(str(key) + '.pub'),
        config=Path('/etc/ssh') / ('sshd_config.sysworkspace-' + run_id),
        namespace='sysworkspace-ssh-' + run_id[:12])


def pam_contract(text):
    if len(text.encode()) > 16 * 1024:
        raise ValueError('Guest SSH PAM input is too large')
    rows = [line.split() for line in text.splitlines() if line.strip() and not line.lstrip().startswith('#')]
    for kind in ('auth', 'account', 'session'):
        if not any(row[:3] in ([kind, 'include', 'password-auth'], [kind, 'substack', 'password-auth']) for row in rows):
            raise ValueError('Native SSH PAM does not have the reviewed password-auth path')


def server_config(paths):
    return '\n'.join([
        'Port 22', 'ListenAddress 127.0.0.1', 'PidFile none', 'UseDNS no',
        'Include ' + CRYPTO, 'HostKey ' + str(paths['key']), 'UsePAM yes',
        'AuthenticationMethods password', 'PasswordAuthentication yes', 'PubkeyAuthentication no',
        'GSSAPIAuthentication no', 'KerberosAuthentication no', 'HostbasedAuthentication no',
        'AuthorizedKeysFile none',
        'KbdInteractiveAuthentication no', 'PermitRootLogin no', 'AllowUsers ' + USER,
        'AllowTcpForwarding no', 'AllowAgentForwarding no', 'X11Forwarding no', 'PermitTunnel no',
        'PermitTTY no', 'PermitUserEnvironment no', 'PermitUserRC no', 'PrintMotd no', 'PrintLastLog no',
        # One client prompt, below the server disconnect threshold: require an
        # authentication denial, not a generic connection/disconnect failure.
        'ForceCommand /usr/bin/id -u', 'LogLevel ERROR', 'MaxAuthTries 2', 'LoginGraceTime 20', ''])


def client(run_id, paths, *, accepted):
    guest.guard(run_id, root_phase=True)
    argv = ['ip', 'netns', 'exec', paths['namespace'], '/usr/bin/ssh', '-F', '/dev/null', '-T',
        '-oBatchMode=no', '-oNumberOfPasswordPrompts=1',
        '-oPreferredAuthentications=password', '-oPasswordAuthentication=yes', '-oPubkeyAuthentication=no',
        '-oKbdInteractiveAuthentication=no', '-oIdentityAgent=none', '-oIdentitiesOnly=yes',
        '-oForwardAgent=no', '-oClearAllForwardings=yes', '-oStrictHostKeyChecking=yes',
        '-oUserKnownHostsFile=' + str(paths['known']), '-oGlobalKnownHostsFile=/dev/null',
        '-oControlMaster=no', '-oConnectTimeout=5', '-oConnectionAttempts=1',
        '-oLogLevel=ERROR',
        USER + '@127.0.0.1', '/usr/bin/id', '-u']
    # No password in argv, input, environment, logs or exceptions. Only the
    # generated askpass program reads its root-private, short-lived file.
    env = dict(ENV, SSH_ASKPASS=str(paths['askpass']), SSH_ASKPASS_REQUIRE='force', DISPLAY='sysworkspace-fixture')
    try:
        result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, env=env, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError('Synthetic SSH session failed or timed out; no child output exported') from None
    if accepted:
        if result.returncode != 0 or result.stdout != (str(UID) + '\n').encode():
            raise ValueError('Synthetic SSH password session did not execute as the expected UID')
    else:
        denied = (USER + '@127.0.0.1: Permission denied (password).').encode()
        if result.returncode != 255 or result.stdout or result.stderr.strip() != denied:
            raise ValueError('Synthetic SSH wrong-password control did not reject authentication')


def exercise(run_id):
    guest.guard(run_id, root_phase=True)  # Before NSS, PAM, paths, passwords or processes.
    paths = locations(run_id)
    pam_contract(vm.safe(PAM).read_text())
    backend = Path(CRYPTO)
    if backend.is_symlink():
        # Explicit Fedora DEFAULT public vendor alias, not arbitrary link traversal.
        target = '/usr/share/crypto-policies/DEFAULT/opensshserver.txt'
        if os.readlink(backend) != target:
            raise ValueError('Guest crypto-policy alias is outside the reviewed DEFAULT backend')
        backend = Path(target)
    if not vm.safe(backend).is_file():
        raise ValueError('Required native guest crypto-policy backend is unavailable')
    owned = (USER, UID, GID, '', str(HOME), SHELL)
    if identity() is not None or any(os.path.lexists(p) for p in
            (HOME, MAIL, paths['directory'], paths['key'], paths['public'], paths['config'])):
        raise ValueError('A fresh synthetic SSH account and fixture paths are required')
    try:
        pwd.getpwuid(UID)
    except KeyError:
        pass
    else:
        raise ValueError('Synthetic SSH UID is already used')
    if grp.getgrgid(GID).gr_name != 'nobody':
        raise ValueError('Expected unprivileged guest primary group is unavailable')
    if paths['namespace'] in [row.split()[0] for row in guest.execute(['ip', 'netns', 'list']).splitlines()]:
        raise ValueError('Synthetic SSH namespace already exists')
    before = pam.table_hashes()
    pam_bytes = PAM.read_bytes()
    password = secrets.token_urlsafe(32)
    namespace, account, server, log, complete = False, False, None, None, False
    created = []
    try:
        paths['directory'].mkdir(mode=0o700)
        guest.execute(['/usr/sbin/useradd', '--system', '--uid', str(UID), '--gid', str(GID), '--no-user-group',
            '--no-create-home', '--no-log-init', '--home-dir', str(HOME), '--shell', SHELL,
            '--password', '!', '-K', 'SUB_UID_COUNT=0', '-K', 'SUB_GID_COUNT=0', USER])
        account = True
        if identity() != owned:
            raise ValueError('Synthetic SSH identity differs after creation')
        pam._invoke(run_id, ['/usr/sbin/chpasswd', '--crypt-method', 'YESCRYPT'], USER + ':' + password + '\n')
        guest.execute(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'sysworkspace-disposable', '-f', str(paths['key'])])
        created.extend([paths['key'], paths['public']])
        vm.write_private(paths['config'], server_config(paths))
        created.append(paths['config'])
        guest.execute(['restorecon', str(paths['key']), str(paths['public']), str(paths['config'])])
        public = paths['public'].read_text().split()
        if len(public) != 3 or public[0] != 'ssh-ed25519' or public[2] != 'sysworkspace-disposable':
            raise ValueError('Unexpected synthetic SSH host public key')
        vm.write_private(paths['known'], '127.0.0.1 ' + ' '.join(public[:2]) + '\n')
        vm.write_private(paths['password'], password + '\n')
        # This generated fixture is trusted test code, never an account script.
        vm.write_private(paths['askpass'], '#!/usr/bin/python3 -I\nimport os,pathlib,sys\n'
            'p=pathlib.Path(__file__).with_name("password")\n'
            'fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)\n'
            'with os.fdopen(fd,"rb") as stream: sys.stdout.buffer.write(stream.read(256))\n')
        paths['askpass'].chmod(0o700)
        guest.execute(['/usr/sbin/sshd', '-t', '-f', str(paths['config'])])
        effective = guest.execute(['/usr/sbin/sshd', '-T', '-f', str(paths['config'])])
        settings = dict(line.split(' ', 1) for line in effective.splitlines() if ' ' in line)
        wanted = dict(usepam='yes', authenticationmethods='password', passwordauthentication='yes',
                      pubkeyauthentication='no', kbdinteractiveauthentication='no', allowusers=USER,
                      permitrootlogin='no', pidfile='none', forcecommand='/usr/bin/id -u')
        if any(settings.get(k) != v for k, v in wanted.items()):
            raise ValueError('Synthetic SSH effective policy differs; no authentication attempted')
        guest.execute(['ip', 'netns', 'add', paths['namespace']])
        namespace = True
        guest.execute(['ip', '-n', paths['namespace'], 'link', 'set', 'lo', 'up'])
        log = paths['log'].open('xb')
        paths['log'].chmod(0o600)
        server = subprocess.Popen(['ip', 'netns', 'exec', paths['namespace'], '/usr/sbin/sshd',
            '-D', '-e', '-f', str(paths['config'])], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=log, env=ENV, start_new_session=True)
        # Readiness is inside the isolated namespace, never guest/host networking.
        for _ in range(50):
            if server.poll() is not None:
                raise ValueError('Synthetic SSH server exited; private guest fixture log retained')
            ready = subprocess.run(['ip', 'netns', 'exec', paths['namespace'], '/usr/bin/python3', '-I', '-c',
                'import socket;s=socket.create_connection(("127.0.0.1",22),.1);s.close()'],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, env=ENV)
            if ready.returncode == 0:
                break
            time.sleep(0.1)
        else:
            raise ValueError('Synthetic SSH readiness deadline exceeded')
        client(run_id, paths, accepted=True)
        vm.write_private(paths['password'], password + '-wrong\n')
        client(run_id, paths, accepted=False)
        complete = True
    finally:
        if server is not None and server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)
        if log is not None:
            log.close()
        if namespace:
            guest.execute(['ip', 'netns', 'delete', paths['namespace']])
        current = identity()
        if current is not None:
            if not account or current != owned:
                raise ValueError('Synthetic SSH identity changed; preserve for review')
            # Only this newly-created UID can own these PAM/logind sessions.
            result = subprocess.run(['loginctl', 'terminate-user', USER], stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, env=ENV)
            if result.returncode not in (0, 1):
                raise ValueError('Synthetic SSH session cleanup failed')
            guest.execute(['/usr/sbin/userdel', USER])  # Never --remove or --force.
        if identity() is not None or pam.table_hashes() != before or PAM.read_bytes() != pam_bytes:
            raise ValueError('Synthetic SSH account tables or PAM input were not restored')
        if any(os.path.lexists(p) for p in (HOME, MAIL)):
            raise ValueError('Unexpected synthetic SSH home or mail data; preserve for review')
        for path in created:
            vm.safe(path).unlink(missing_ok=True)
        for name in ('password', 'askpass', 'known'):
            vm.safe(paths[name]).unlink(missing_ok=True)
        # Retain a private server log only on failure, never keys/passwords.
        if complete:
            paths['log'].unlink(missing_ok=True)
            paths['directory'].rmdir()  # Refuse unexpected contents; never recursive cleanup.
    return dict(native_sshd_password_session=True, native_pam_account_and_session_path=True,
                successful_command_uid=UID, wrong_password_rejected=True, pinned_ephemeral_host_key=True,
                only_loopback_namespace=True, namespace_removed=True, original_pam_input_preserved=True,
                active_account_tables_restored=True, synthetic_identity_removed=True,
                generated_password_and_key_removed=True, console_or_graphical_login_proven=False,
                physical_u2f_success_proven=False, host_authentication_or_network_changed=False)
