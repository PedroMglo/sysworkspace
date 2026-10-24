"""Actual PAM calls with one synthetic identity, solely in the disposable guest."""
import hashlib
import os
from pathlib import Path
import pwd
import grp
import secrets
import stat
import subprocess

import vm_common as vm
import vm_guest as guest

USER = 'sysworkspace-pam-fixture'
UID, GID = 21001, 65534
HOME = Path('/nonexistent/sysworkspace-pam-fixture')
SHELL = '/usr/sbin/nologin'
MAIL = Path('/var/spool/mail') / USER
TABLES = tuple(Path('/etc') / name for name in ('passwd', 'shadow', 'group', 'gshadow', 'subuid', 'subgid'))
SERVICES = ('sudo-password', 'password-auth', 'sudo-yubikey', 'system-auth')


def identity():
    try:
        row = pwd.getpwnam(USER)
    except KeyError:
        return None
    return (row.pw_name, row.pw_uid, row.pw_gid, row.pw_gecos, row.pw_dir, row.pw_shell)


def table_hashes():
    """Compare active guest account tables in memory; never return their contents."""
    result = {}
    for path in TABLES:
        vm.safe(path)
        if not path.exists():
            result[str(path)] = None
            continue
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > 512 * 1024:
                raise ValueError('Unsupported guest identity table')
            result[str(path)] = hashlib.sha256(stream.read(512 * 1024 + 1)).hexdigest()
    return result


def _invoke(run_id, argv, data, expected=0):
    guest.guard(run_id, root_phase=True)
    # Neither child output nor credentials enter logs, argv or exceptions.
    try:
        result = subprocess.run(argv, input=data, text=True, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=30,
                                env={'PATH': '/usr/sbin:/usr/bin', 'LC_ALL': 'C'})
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError('Synthetic PAM fixture process failed or timed out') from None
    if result.returncode != expected:
        label = Path(argv[0]).name
        if label == 'pamtester' and argv[1] in SERVICES:
            label += '/' + argv[1]
        raise ValueError(f'Synthetic PAM fixture returned an unexpected result: {label}, '
                         f'expected {expected}, received {result.returncode}')


def authenticate(run_id, service, password, *, accepted):
    guest.guard(run_id, root_phase=True)
    if service not in SERVICES or not isinstance(password, str) or '\n' in password or '\0' in password:
        raise ValueError('Unsupported synthetic PAM request')
    operations = ['authenticate', 'acct_mgmt'] if accepted else ['authenticate']
    _invoke(run_id, ['/usr/bin/pamtester', service, USER, *operations], password + '\n',
            expected=0 if accepted else 1)


def exercise(run_id):
    guest.guard(run_id, root_phase=True)  # Before NSS, tables, secrets or child processes.
    if identity() is not None or any(os.path.lexists(path) for path in (HOME, MAIL, Path('/etc/u2f_mappings'))):
        raise ValueError('A fresh unenrolled synthetic PAM identity is required')
    try:
        pwd.getpwuid(UID)
    except KeyError:
        pass
    else:
        raise ValueError('Synthetic PAM UID is already in use')
    if grp.getgrgid(GID).gr_name != 'nobody':
        raise ValueError('Expected unprivileged guest primary group is unavailable')
    before = table_hashes()
    owned = (USER, UID, GID, '', str(HOME), SHELL)
    password = secrets.token_urlsafe(32)
    wrong = password + '-wrong'
    try:
        guest.execute(['/usr/sbin/useradd', '--system', '--uid', str(UID), '--gid', str(GID), '--no-user-group',
                       '--no-create-home', '--no-log-init', '--home-dir', str(HOME), '--shell', SHELL,
                       '--password', '!', '-K', 'SUB_UID_COUNT=0',
                       '-K', 'SUB_GID_COUNT=0', USER])
        if identity() != owned:
            raise ValueError('Synthetic PAM identity differs after creation')
        _invoke(run_id, ['/usr/sbin/chpasswd', '--crypt-method', 'YESCRYPT'], USER + ':' + password + '\n')
        # The declared Unix-only service is the positive/negative harness control.
        # No fixture PAM service or replacement conversation implementation is used.
        for service in ('sudo-password', 'password-auth'):
            authenticate(run_id, service, password, accepted=True)
            authenticate(run_id, service, wrong, accepted=False)
        for service in ('sudo-yubikey', 'system-auth'):
            authenticate(run_id, service, password, accepted=False)
    finally:
        current = identity()
        if current is not None:
            if current != owned:
                raise ValueError('Synthetic PAM identity changed independently; preserve for review')
            guest.execute(['/usr/sbin/userdel', USER])  # Never --remove/--force or workload data.
        if identity() is not None or table_hashes() != before:
            raise ValueError('Synthetic PAM account table baseline was not restored')
        if any(os.path.lexists(path) for path in (HOME, MAIL, Path('/etc/u2f_mappings'))):
            raise ValueError('Unexpected synthetic PAM home, mail or enrollment state')
    return dict(pam_authenticate_invoked=True, successful_cases_include_acct_mgmt=True,
                unix_password_positive_and_negative_controls=True,
                password_auth_password_fallback_accepted=True, password_auth_wrong_password_rejected=True,
                sudo_yubikey_without_enrollment_rejected=True,
                system_auth_requires_u2f_despite_correct_password=True,
                fixture_identity_removed=True, active_account_tables_restored=True,
                real_identity_or_token_used=False, sessions_or_full_login_tested=False)
