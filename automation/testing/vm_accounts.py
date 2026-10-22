"""Rehearse native identity/data recovery only in the guarded disposable guest."""
import argparse
import base64
import errno
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_guest as guest

SCENARIO = 'accounts'
USER = 'sysworkspace-account-user'
PRIMARY = 'sysworkspace-account-primary'
EXTRA = 'sysworkspace-account-extra'
CONFLICT = 'sysworkspace-account-conflict'
UID, GID, EXTRA_GID = 20001, 20001, 20002
SUB_START, SUB_COUNT = 8000000, 65536
HOME = Path('/home/sysworkspace-account-fixture')
MAIL = Path('/var/spool/mail') / USER
DIRECTORY = Path('/srv/sysworkspace-account-fixture')
OWNED, RESTRICTED = DIRECTORY / 'owned-data', DIRECTORY / 'group-data'
DATA = b'Synthetic account data; no workstation or workload content.\n'
ACL = 'system.posix_acl_access'
ACL_BYTES = struct.pack('<I', 2) + b''.join(struct.pack('<HHI', tag, permission, identity) for
    tag, permission, identity in ((1, 6, 0xffffffff), (4, 0, 0xffffffff),
                                 (8, 4, EXTRA_GID), (16, 4, 0xffffffff), (32, 0, 0xffffffff)))


def identities():
    from workstation_core import account_state
    users = account_state.table(Path('/'), 'passwd', 7)
    groups = account_state.table(Path('/'), 'group', 4)
    return users, groups


def preflight(users, groups):
    """Refuse every name/ID collision before producing any write command."""
    for row in users:
        if (row[0] == USER or int(row[2]) == UID) and (
                row[0] != USER or int(row[2]) != UID or int(row[3]) != GID
                or row[5] != str(HOME) or row[6] != '/usr/sbin/nologin'):
            raise ValueError('Disposable account identity collision')
    for name, identity in ((PRIMARY, GID), (EXTRA, EXTRA_GID)):
        for row in groups:
            if (row[0] == name or int(row[2]) == identity) and (
                    row[0] != name or int(row[2]) != identity
                    or set(filter(None, row[3].split(','))) - {USER}):
                raise ValueError('Disposable group identity collision')


def commands(users, groups, subids, *, creation_only=False):
    preflight(users, groups)
    wanted = []
    for name, identity in ((PRIMARY, GID), (EXTRA, EXTRA_GID)):
        if not any(row[0] == name for row in groups):
            wanted.append(['groupadd', '--gid', str(identity), name])
    if not any(row[0] == USER for row in users):
        wanted.append(['useradd', '--uid', str(UID), '--gid', str(GID), '--no-user-group',
            '--no-create-home', '--no-log-init', '--home-dir', str(HOME), '--shell', '/usr/sbin/nologin',
            '--password', '!',  # Invalid locked placeholder, never a real credential.
            '-K', 'SUB_UID_COUNT=0', '-K', 'SUB_GID_COUNT=0', USER])
    if creation_only:
        return wanted
    if not any(row[0] == EXTRA and USER in row[3].split(',') for row in groups):
        wanted.append(['usermod', '--append', '--groups', EXTRA, USER])
    for filename, option in (('subuid', '--add-subuids'), ('subgid', '--add-subgids')):
        expected = [dict(start=SUB_START, count=SUB_COUNT)]
        existing = subids[filename]
        if existing not in ([], expected):
            raise ValueError('Unexpected disposable subordinate identity ranges')
        if not existing:
            wanted.append(['usermod', option, f'{SUB_START}-{SUB_START + SUB_COUNT - 1}', USER])
    return wanted


def recipe(*, creation_only=False):
    from workstation_core import account_state
    users, groups = identities()
    subids = {}
    for filename in ('subuid', 'subgid'):
        rows = account_state.table(Path('/'), filename, 3)
        # Only file-based delegation is accepted; conflicts with other owners
        # cannot be solved by changing the fixture recipe or native account IDs.
        for owner, start, count in rows:
            if owner not in (USER, str(UID)) and max(int(start), SUB_START) < min(
                    int(start) + int(count), SUB_START + SUB_COUNT):
                raise ValueError('Disposable subordinate range collision')
        subids[filename] = [dict(start=int(start), count=int(count)) for owner, start, count in rows
                            if owner in (USER, str(UID))]
    return commands(users, groups, subids, creation_only=creation_only)


def converge(*, creation_only=False):
    planned = recipe(creation_only=creation_only)
    for argv in planned:
        guest.execute(argv)
    return planned


def baseline():
    from workstation_core import account_state
    data = account_state.collect(uid=1000)
    return dict(users=data['users'], groups=data['groups'], subids={name: account_state.table(Path('/'), name, 3)
                for name in ('subuid', 'subgid')})


def unrelated():
    result = baseline()
    result['users'] = [row for row in result['users'] if row['name'] != USER]
    result['groups'] = [row for row in result['groups'] if row['name'] not in (PRIMARY, EXTRA, CONFLICT)]
    result['subids'] = {name: [row for row in rows if row[0] not in (USER, str(UID))]
                        for name, rows in result['subids'].items()}
    return result


def files():
    # The production HOME reader deliberately refuses foreign ownership. These
    # two newly-created VM fixtures include a different UID and need a root read.
    # Keep xattrs opaque; do not parse ACLs or weaken the production reader.
    result = {}
    for path in (OWNED, RESTRICTED):
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > 4096:
                raise ValueError('Unsupported synthetic account data file')
            data = stream.read(4097)
            if len(data) > 4096:
                raise ValueError('Oversized synthetic account data file')
            attributes = {}
            for name in ('security.selinux', ACL, 'user.sysworkspace-fixture'):
                try:
                    attributes[name] = base64.b64encode(os.getxattr(stream.fileno(), name)).decode()
                except OSError as error:
                    if name != ACL or error.errno != errno.ENODATA:
                        raise
                    attributes[name] = None
            after = os.fstat(stream.fileno())
            if (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns) != (
                    after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
                raise ValueError('Synthetic data changed during metadata read')
            result[str(path)] = dict(sha256=hashlib.sha256(data).hexdigest(), uid=info.st_uid,
                gid=info.st_gid, mode=stat.S_IMODE(info.st_mode), attributes=attributes)
    return result


def access(expected):
    program = ('import json,os,pathlib\n'
               f'try: readable=pathlib.Path({str(RESTRICTED)!r}).read_bytes()=={DATA!r}\n'
               'except PermissionError: readable=False\n'
               'print(json.dumps(dict(uid=os.getuid(),groups=sorted(os.getgroups()),readable=readable)))')
    # Native credential switch only, not PAM/login; no retained DAC capabilities.
    result = json.loads(guest.execute(['setpriv', '--reuid', str(UID), '--regid', str(GID), '--init-groups',
        '--no-new-privs', '--bounding-set=-all', '--inh-caps=-all', '--ambient-caps=-all',
        '/usr/bin/python3', '-I', '-c', program]))
    assert result['uid'] == UID and result['readable'] == expected
    assert (EXTRA_GID in result['groups']) == expected


def remove_identity():
    users, groups = identities()
    preflight(users, groups)
    guest.execute(['userdel', USER])  # No --remove/--force: data is a separate responsibility.
    for name in (EXTRA, PRIMARY):
        guest.execute(['groupdel', name])


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if phase in ('apply', 'rollback', 'verify'):
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, phase + '-root']))
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    from workstation_core import account_state
    assert guest.execute(['getenforce']).strip() == 'Enforcing'
    if phase == 'apply-root':
        if guest.STATE.exists() or any(os.path.lexists(path) for path in (HOME, DIRECTORY, MAIL)):
            raise ValueError('A fresh disposable accounts overlay is required')
        users, groups = identities()
        if any(row[0] == USER or int(row[2]) == UID for row in users) or any(
                row[0] in (PRIMARY, EXTRA, CONFLICT) or int(row[2]) in (GID, EXTRA_GID) for row in groups):
            raise ValueError('Disposable account fixture is already allocated')
        entries = [line.split('#', 1)[0].partition(':') for line in Path('/etc/nsswitch.conf').read_text().splitlines()]
        settings = [value.strip() for key, separator, value in entries if separator and key.strip() == 'subid']
        if len(settings) > 1 or any(value != 'files' for value in settings):
            raise ValueError('This fixture requires local file-based subordinate identities')
        before = baseline()
        preview = recipe()
        assert baseline() == before and not HOME.exists() and not DIRECTORY.exists()
        state = dict(run_id=run_id, scenario=SCENARIO, phase='prepared', boot=guest.boot_id(), baseline=before)
        guest.save(state)
        assert converge(creation_only=True)
        HOME.mkdir(mode=0o750)
        os.chown(HOME, UID, GID)
        HOME.chmod(0o750)
        DIRECTORY.mkdir(mode=0o710)
        os.chown(DIRECTORY, 0, GID)
        DIRECTORY.chmod(0o710)
        for path in (HOME, DIRECTORY):
            guest.execute(['restorecon', '-F', str(path)])
        for path, uid in ((OWNED, UID), (RESTRICTED, 0)):
            with path.open('xb') as stream:
                stream.write(DATA)
            os.chown(path, uid, GID)
            path.chmod(0o640)
            os.setxattr(path, 'user.sysworkspace-fixture', b'fixture metadata')
            guest.execute(['restorecon', '-F', str(path)])
        os.setxattr(RESTRICTED, ACL, ACL_BYTES)
        access(False)
        assert converge() and not converge()
        access(True)
        assert unrelated() == before
        state.update(phase='applied', files=files())
        guest.save(state)
        return dict(phase='apply', native_account_created=True, locked_nologin_fixture=True,
                    preview_unchanged=True, native_commands=len(preview), group_acl_access_verified=True,
                    selected_subids_verified=True, idempotent=True, management_account_preserved=True,
                    credentials_or_login_proven=False)
    state = json.loads(guest.STATE.read_text())
    assert state['run_id'] == run_id and state['scenario'] == SCENARIO
    if phase == 'interrupt-root':
        assert state['phase'] == 'prepared-interruption'
        written = converge(creation_only=True)
        assert len(written) == 3
        print(json.dumps(dict(groups_and_uid_restored=True, membership_and_subids_pending=True)), flush=True)
        os._exit(99)
    assert state['boot'] != guest.boot_id() and files() == state['files']
    if phase == 'rollback-root':
        assert state['phase'] == 'applied' and not recipe()
        access(True)
        remove_identity()
        assert files() == state['files'] and baseline() == state['baseline']
        guest.execute(['groupadd', '--gid', str(EXTRA_GID), CONFLICT])
        collision = baseline()
        try:
            converge()
        except ValueError as error:
            assert 'collision' in str(error)
        else:
            raise ValueError('Identity recovery accepted an occupied GID')
        assert baseline() == collision and files() == state['files']
        guest.execute(['groupdel', CONFLICT])
        state.update(phase='prepared-interruption', boot=guest.boot_id())
        guest.save(state)
        result = json.loads(guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'interrupt-root'], expected=99))
        assert result == dict(groups_and_uid_restored=True, membership_and_subids_pending=True)
        access(False)
        assert files() == state['files']
        state['phase'] = 'interrupted'
        guest.save(state)
        return dict(phase='rollback', account_metadata_survived_reboot=True,
                    data_survived_identity_removal=True, uid_gid_acl_xattr_bytes_preserved=True,
                    occupied_gid_refused_before_writes=True, partial_recovery_interrupted=True)
    assert phase == 'verify-root' and state['phase'] == 'interrupted'
    access(False)
    pending = recipe()
    assert pending and all(argv[0] == 'usermod' for argv in pending)
    assert converge() == pending and not converge()
    access(True)
    assert files() == state['files'] and unrelated() == state['baseline']
    observed = account_state.collect(uid=UID)['current_account']
    assert observed['available'] and observed['gid'] == GID
    for name in ('subuid', 'subgid'):
        assert observed['subordinate_ids'][name]['ranges'] == [dict(start=SUB_START, count=SUB_COUNT)]
    for path in (OWNED, RESTRICTED):
        guest.execute(['matchpathcon', '-V', str(path)])
    remove_identity()
    assert files() == state['files'] and baseline() == state['baseline']
    for path in (OWNED, RESTRICTED):
        path.unlink()
    DIRECTORY.rmdir()
    HOME.rmdir()
    if os.path.lexists(MAIL):
        info = MAIL.lstat()
        assert stat.S_ISREG(info.st_mode) and info.st_uid == UID and info.st_size == 0
        MAIL.unlink()
    return dict(phase='verify', partial_identity_survived_reboot=True,
                recovery_completed_by_native_tools=True, recovery_idempotent=True,
                data_owner_acl_xattrs_context_preserved=True, management_identities_preserved=True,
                fixture_identities_and_data_removed=True, force_or_recursive_chown_used=False,
                shadow_or_credentials_exported=False, login_or_workload_mapping_proven=False,
                host_configuration_changed=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=('apply', 'rollback', 'verify', 'reboot', 'poweroff',
                                        'apply-root', 'rollback-root', 'verify-root', 'interrupt-root'))
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
