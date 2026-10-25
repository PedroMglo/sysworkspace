"""Durable HOME transactions; the manager supplies its existing plan and file IO.

Locks and discovery are scoped to one HOME, independent of checkout. Recovery
uses recorded writes, never today's manifest or execution of captured scripts.
"""
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile

from .paths import safe_path
from . import home_metadata

STATE = '.local/state/hyprland-setup'
TERMINAL = {'rolled-back', 'recovered', 'reverted-after-error'}
PHASES = {'pending', 'writing', 'done', 'restoring', 'restored'}


def emit(api, *args, **kwargs):
    """Adapters may handle messages without redirecting process-wide stdout."""
    getattr(api, 'output', print)(*args, **kwargs)


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def makedirs(path):
    missing = []
    current = path
    while not current.exists():
        missing.append(current)
        current = current.parent
    for directory in reversed(missing):
        directory.mkdir(mode=0o700)
        sync_directory(directory.parent)


def identity(path):
    info = path.lstat()
    filesystem = os.statvfs(path.parent).f_fsid
    if not filesystem or info.st_ino <= 0:
        raise ValueError('Filesystem does not provide the required HOME publication identity')
    return dict(inode=info.st_ino, filesystem=filesystem)


def valid_identity(value):
    return (isinstance(value, dict) and set(value) == {'inode', 'filesystem'}
            and all(type(number) is int for number in value.values()) and value['inode'] > 0)


def regular(path, private=False, limit=64 * 1024 * 1024):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1
            or (private and info.st_mode & 0o077) or info.st_size > limit):
        raise ValueError('Unsafe HOME transaction file: ' + str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        if (opened.st_ino, opened.st_dev) != (info.st_ino, info.st_dev):
            raise ValueError('HOME transaction file changed while opening')
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError('HOME transaction file exceeds its size bound')
    return data


def read_json(path):
    return json.loads(regular(path, private=True, limit=4 * 1024 * 1024))


def location(home, suffix):
    return safe_path(home, STATE + '/' + suffix)


@contextlib.contextmanager
def locked(home):
    if not home.is_absolute() or home == Path('/') or '..' in home.parts:
        raise ValueError('HOME transaction requires a non-root absolute home without traversal')
    directory = location(home, 'manage.lock').parent
    safe_path(home, STATE + '/check')
    makedirs(directory)
    for path in (home, home / '.local', home / '.local/state', directory):
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
            raise ValueError('Unsafe HOME transaction directory: ' + str(path))
    fd = os.open(directory / 'manage.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1 or info.st_mode & 0o077:
            raise ValueError('Unsafe HOME transaction lock')
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Another HOME transaction is running') from None
        yield
    finally:
        os.close(fd)


def _load(home, backup):
    backup = backup.absolute()
    info = backup.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('HOME backup must be a private owned directory')
    data = read_json(safe_path(backup, 'transaction.json'))
    if not isinstance(data, dict) or not isinstance(data.get('status'), str):
        raise ValueError('Invalid HOME transaction envelope')
    if (data.get('home') != str(home) or data.get('schema') not in (None, 1, 2, 3)
            or (data.get('schema') is not None and type(data['schema']) is not int)):
        raise ValueError('Backup belongs to a different home or has an unsupported schema')
    if not isinstance(data.get('records'), list) or len(data['records']) > 4096:
        raise ValueError('Invalid HOME transaction records')
    known = TERMINAL | {'preparing', 'prepared', 'writing', 'applied', 'rolling-back', 'recovery-required'}
    if data['status'] not in known:
        raise ValueError('Unsupported HOME transaction status')
    if data.get('schema') in (None, 1) and data['status'] not in TERMINAL | {'prepared', 'applied'}:
        raise ValueError('Legacy journal lacks a supported write/restore contract')
    seen = set()
    for row in data['records']:
        if not isinstance(row, dict) or not isinstance(row.get('target'), str):
            raise ValueError('Invalid HOME transaction record')
        target = row['target']
        relative = Path(target)
        if relative.is_absolute() or '..' in relative.parts or not relative.parts or str(relative) != target:
            raise ValueError('Unsafe HOME journal target')
        if target == STATE or target.startswith(STATE + '/') or target in seen:
            raise ValueError('Unsafe or duplicate HOME journal target')
        seen.add(target)
        for key in ('before', 'after'):
            value = row[key]
            if not isinstance(value, dict):
                raise ValueError('Invalid recorded HOME state')
            if value['type'] == 'file':
                if not re.fullmatch('[0-9a-f]{64}', value['sha256']) or type(value['mode']) is not int or not 0 <= value['mode'] <= 0o7777:
                    raise ValueError('Invalid recorded HOME file state')
            elif value['type'] == 'symlink':
                if not isinstance(value['link'], str) or '\0' in value['link']:
                    raise ValueError('Invalid recorded HOME link')
            elif value['type'] != 'absent':
                raise ValueError('Unsupported recorded HOME state')
        if data.get('schema') in (2, 3) and row.get('phase') not in PHASES:
            raise ValueError('Invalid recorded HOME progress')
        if 'publication' in row:
            value = row['publication']
            if not valid_identity(value):
                raise ValueError('Invalid recorded HOME publication identity')
        if 'restore_source' in row:
            value = row['restore_source']
            if (data.get('schema') not in (2, 3) or row.get('phase') not in ('restoring', 'restored')
                    or (value is not None and not valid_identity(value))):
                raise ValueError('Invalid recorded HOME restore identity')
        if data.get('schema') in (2, 3) and row['phase'] == 'writing' and not row.get('reviewed_owned') and 'publication' not in row:
            raise ValueError('HOME write lacks publication evidence')
        if data.get('schema') in (2, 3) and data['status'] == 'applied' and row['phase'] != 'done':
            raise ValueError('Incomplete committed HOME progress')
        if data.get('schema') in (2, 3) and data['status'] in ('preparing', 'prepared') and row['phase'] != 'pending':
            raise ValueError('Contradictory HOME preparation progress')
        if data.get('schema') in (2, 3) and data['status'] in TERMINAL and row['phase'] not in ('pending', 'restored'):
            raise ValueError('Incomplete terminal HOME recovery progress')
        if data.get('schema') == 3:
            metadata = row['metadata']
            if not isinstance(metadata, dict) or set(metadata) != {'before', 'after', 'policy'}:
                raise ValueError('Missing HOME metadata recovery contract')
            for key in ('before', 'after'):
                if metadata[key] is not None:
                    home_metadata.validate(metadata[key])
            if (row['before']['type'] == 'absent') != (metadata['before'] is None):
                raise ValueError('HOME original metadata does not match its inode state')
            if row['phase'] != 'pending' and metadata['after'] is None:
                raise ValueError('HOME publication lacks metadata evidence')
            policy = metadata['policy']
            if (not isinstance(policy, dict) or set(policy) != {'basis', 'context'} or
                    policy['basis'] not in ('preserve-existing', 'policy-default', 'creation-context-only')):
                raise ValueError('Invalid HOME metadata policy')
            if policy['context'] is not None:
                home_metadata.validate(dict(uid=0, gid=0, xattrs={home_metadata.SELINUX: policy['context']}))
            if (policy['basis'] == 'policy-default') != (policy['context'] is not None):
                raise ValueError('Inconsistent HOME SELinux metadata policy')
            home_metadata.checksum(row)
        elif 'metadata' in row or 'metadata_sha256' in row:
            raise ValueError('Legacy HOME schema cannot claim the new metadata contract')
        if 'staged' in row:
            staged = Path(row['staged'])
            if staged.is_absolute() or '..' in staged.parts or str(staged) != row['staged']:
                raise ValueError('Unsafe HOME staging path')
            if staged.parent != Path(target).parent or not staged.name.startswith('.' + Path(target).name + '.'):
                raise ValueError('Invalid recorded HOME staging path')
    return data


def load(home, backup):
    try:
        return _load(home, backup)
    except (KeyError, TypeError, AttributeError):
        raise ValueError('Malformed HOME transaction metadata; preserve and review it') from None


def unfinished(data):
    return data['status'] not in TERMINAL and (data['status'] != 'applied' or data.get('apply_failed', False))


def active(home):
    path = location(home, 'active.json')
    if not os.path.lexists(path):
        return None
    data = read_json(path)
    if (not isinstance(data, dict) or data.get('home') != str(home)
            or not isinstance(data.get('backup'), str) or not Path(data['backup']).is_absolute()):
        raise ValueError('Invalid HOME active transaction reference')
    return Path(data['backup'])


def history(home, *, details=False):
    base = location(home, 'backups')
    if base.is_symlink():
        raise ValueError('Symbolic HOME backup directory refused')
    rows = []
    if base.exists():
        entries = list(base.iterdir())
        if len(entries) > 4096:
            raise ValueError('HOME transaction discovery bound exceeded')
        for path in sorted(entries):
            if not path.name.startswith('repo-'):
                continue
            try:
                data = load(home, path)
                rows.append(dict(backup=str(path), status=data['status'], schema=data.get('schema', 1),
                                 metadata_scope='owner-selinux-acl-user-xattrs' if data.get('schema') == 3 else 'historical-metadata-not-recorded',
                                 incomplete=unfinished(data), records=len(data['records'])))
                if details:
                    rows[-1].update(updated=data.get('updated'), profile=data.get('profile'),
                                    targets=[row['target'] for row in data['records']])
            except (OSError, ValueError, KeyError, TypeError):
                rows.append(dict(backup=str(path), status='unknown', incomplete=True, records=None))
    pointer = active(home)
    if pointer and not any(row['backup'] == str(pointer) for row in rows):
        rows.append(dict(backup=str(pointer), status='external-or-missing-uninspected', incomplete=True, records=None))
    return rows


def clear(api, home, backup):
    if active(home) == backup:
        location(home, 'active.json').unlink()
        sync_directory(location(home, 'active.json').parent)


def guard(api, home):
    rows = history(home)
    if any(row['incomplete'] for row in rows):
        raise ValueError('Unfinished HOME transaction; inspect history and recover before new writes')
    pointer = active(home)
    if pointer:
        clear(api, home, pointer)


def save(api, backup, data):
    data['updated'] = dt.datetime.now(dt.timezone.utc).isoformat()
    content = (json.dumps(data, separators=(',', ':')) + '\n').encode()
    if len(content) > 4 * 1024 * 1024:
        raise ValueError('HOME journal size bound exceeded')
    api.atomic_file(backup / 'transaction.json', content, 0o600)


def mark_active(api, home, backup):
    previous = active(home)
    if previous and previous != backup:
        raise ValueError('Recover the other active HOME transaction first')
    api.atomic_file(location(home, 'active.json'), json.dumps(dict(home=str(home), backup=str(backup))).encode(), 0o600)


def backup_data(backup, row):
    data = regular(safe_path(backup / 'files', row['target']))
    if hashlib.sha256(data).hexdigest() != row['before']['sha256']:
        raise ValueError('Backup checksum mismatch: ' + row['target'])
    return data


def cleanup_stage(home, row):
    if 'staged' not in row or 'publication' not in row:
        return
    path = safe_path(home, row['staged'])
    if os.path.lexists(path) and identity(path) == row['publication']:
        path.unlink()
        sync_directory(path.parent)


def observed_inode(api, home, row):
    """Private preflight data for one declared target, never an inventory record."""
    path = safe_path(home, row['target'])
    current = api.state(path)
    return dict(state=current, metadata=home_metadata.snapshot(path) if 'metadata' in row else None,
                identity=None if current['type'] == 'absent' else identity(path))


def matches_before(source, row):
    return (source['state'] == row['before'] and
            ('metadata' not in row or source['metadata'] == row['metadata']['before']))


def preflight_record(api, home, backup, row, force):
    source = observed_inode(api, home, row)
    after = (source['state'] == row['after'] and
             ('metadata' not in row or source['metadata'] == row['metadata']['after']))
    if not matches_before(source, row):
        if (row.get('phase') == 'writing' and not row.get('reviewed_owned')
                and (source['identity'] is None or source['identity'] != row.get('publication'))):
            raise ValueError('Unconfirmed HOME write identity; preserve/review target: ' + row['target'])
        if row.get('phase') == 'restoring':
            # Old interrupted journals may prove the original publication only.
            # An absent/changed inode is never ownership evidence from its hash.
            expected = row.get('restore_source', row.get('publication'))
            if (source['identity'] != expected or
                    (expected is None and 'restore_source' not in row)):
                raise ValueError('Unconfirmed HOME restore identity; preserve/review target: ' + row['target'])
        if not after and not force:
            raise ValueError('Changed after installation; preserve/review it first: ' + row['target'])
    if row['before']['type'] == 'file':
        backup_data(backup, row)
    return source


def preflight(api, home, backup, data, force):
    eligible = [row for row in data['records'] if row.get('phase', 'done') not in ('pending', 'restored')]
    # Preflight every owned write before restoring any target.
    for row in eligible:
        preflight_record(api, home, backup, row, force)
    return eligible


def preview(api, home, backup, force, operation, legacy_owned=None):
    if backup is None:
        pending = [row for row in history(home) if row['incomplete']]
        if not pending:
            return dict(operation=operation, execute=False, records=[], pending=False)
        if len(pending) != 1 or pending[0]['status'] == 'external-or-missing-uninspected':
            raise ValueError('Select an interrupted HOME backup explicitly with --backup')
        backup = Path(pending[0]['backup'])
    backup = backup.absolute()
    data = load(home, backup)
    if operation == 'rollback':
        if any(row['incomplete'] and row['backup'] != str(backup) for row in history(home)):
            raise ValueError('Recover the other unfinished HOME transaction first')
        if data['status'] != 'applied' and (data.get('schema') not in (2, 3) or not unfinished(data)):
            raise ValueError('Backup is not applied; use recover for an interrupted operation')
    if active(home) not in (None, backup):
        raise ValueError('Recover the other active HOME transaction first')
    if operation == 'recover' and not unfinished(data):
        return dict(operation=operation, execute=False, backup=str(backup), records=[], pending=False)
    if data.get('schema') in (None, 1) and data['status'] == 'prepared':
        if legacy_owned is None:
            return dict(operation=operation, execute=False, backup=str(backup),
                        legacy_review_required=True, recorded_targets=[row['target'] for row in data['records']])
        if len(legacy_owned) != len(set(legacy_owned)) or not set(legacy_owned) <= {r['target'] for r in data['records']}:
            raise ValueError('Legacy ownership review must select recorded targets only')
        for row in data['records']:
            row.update(phase='writing' if row['target'] in legacy_owned else 'pending', reviewed_owned=row['target'] in legacy_owned)
    elif legacy_owned is not None:
        raise ValueError('--legacy-owned only migrates an old prepared journal')
    preflight(api, home, backup, data, force)
    return dict(operation=operation, execute=False, backup=str(backup), force=force,
        records=[dict(target=row['target'], phase=row.get('phase', 'done'),
                      action='preserve-unwritten' if row.get('phase') == 'pending' else
                             'preserve-completed-restore' if row.get('phase') == 'restored' else 'restore-or-confirm-before')
                 for row in data['records']],
        metadata_scope='owner-selinux-acl-user-xattrs' if data.get('schema') == 3 else 'historical-metadata-not-recorded',
        limitations=['Read-only point-in-time preflight; no writer lock acquired; future concurrent edits can change the result',
                     'Metadata write permissions and policy transitions are only tested when staging the real operation'])


def restore(api, home, backup, data, force, final):
    if data.get('schema') in (None, 1) and data['status'] == 'applied':
        data.update(schema=2, legacy_applied=True)
        for row in data['records']:
            row.setdefault('phase', 'done')
    eligible = preflight(api, home, backup, data, force)
    if data.get('schema') != 3:
        data['metadata_warnings'] = ['Original ownership/SELinux/ACL/xattrs were not recorded; preserve current metadata or use current policy for recreated types']
        emit(api, 'Warning:', data['metadata_warnings'][0])
    data['status'] = 'rolling-back'
    save(api, backup, data)
    for row in reversed(eligible):
        # A noncooperating application can edit a later target after the global
        # preflight while earlier targets are being restored. Check it again.
        source = preflight_record(api, home, backup, row, force)
        if not matches_before(source, row):
            row.update(phase='restoring', restore_source=source['identity'])
            save(api, backup, data)
            api.restore_one(home, backup, row, source)
            if (api.state(safe_path(home, row['target'])) != row['before']
                    or ('metadata' in row and not home_metadata.at(safe_path(home, row['target']), row, 'before'))):
                raise ValueError('HOME restore verification failed: ' + row['target'])
        row['phase'] = 'restored'
        cleanup_stage(home, row)
        save(api, backup, data)
    for row in data['records']:
        cleanup_stage(home, row)
    data['status'] = final
    save(api, backup, data)
    clear(api, home, backup)
    emit(api, 'Restored', len(eligible), 'paths. Packages and services unchanged.')


def apply(api, home, profile, targets):
    with locked(home):
        guard(api, home)
        changes = api.plan(home, profile, targets) if targets else api.plan(home, profile)
        if not changes:
            return None
        records = [dict(target=relative, before=before, after=after.get('seed', after), phase='pending',
                        metadata=home_metadata.prepare(path, before, after.get('seed', after)))
                   for relative, path, before, after, _ in changes]
        for row in records:
            home_metadata.seal(row)
        if len(json.dumps(records).encode()) > 1024 * 1024:
            raise ValueError('HOME metadata transaction size bound exceeded; select fewer targets')
        base = location(home, 'backups')
        makedirs(base)
        backup = Path(tempfile.mkdtemp(prefix='repo-' + dt.datetime.now().strftime('%Y%m%d-%H%M%S-'), dir=base))
        sync_directory(base)
        data = dict(schema=3, home=str(home), profile=profile, status='preparing', records=records)
        save(api, backup, data)
        mark_active(api, home, backup)
        try:
            for relative, path, before, _, _ in changes:
                if before['type'] == 'file':
                    if path.lstat().st_uid != os.getuid():
                        raise ValueError('HOME target belongs to another account: ' + relative)
                    content = regular(path)
                    if api.digest(content) != before['sha256']:
                        raise ValueError('File changed since preview (during HOME backup): ' + relative)
                    api.atomic_file(safe_path(backup / 'files', relative), content, 0o600)
            data['status'] = 'prepared'
            save(api, backup, data)
            for item, row in zip(changes, data['records']):
                relative, _, before, wanted, content = item
                path = safe_path(home, relative)
                if api.state(path) != before or not home_metadata.at(path, row, 'before'):
                    raise ValueError('File changed since preview: ' + str(path))
                def publishing(staged):
                    if api.state(safe_path(home, relative)) != before or not home_metadata.at(safe_path(home, relative), row, 'before'):
                        raise ValueError('File changed since preview: ' + str(path))
                    home_metadata.stage(staged, row)
                    home_metadata.seal(row)
                    sync_directory(staged.parent)
                    if api.state(safe_path(home, relative)) != before or not home_metadata.at(safe_path(home, relative), row, 'before'):
                        raise ValueError('File changed since preview: ' + str(path))
                    row.update(phase='writing', publication=identity(staged), staged=str(staged.relative_to(home)))
                    data['status'] = 'writing'
                    save(api, backup, data)
                try:
                    if wanted['type'] == 'file':
                        api.atomic_file(path, content, row['after']['mode'],
                                        exclusive=wanted.get('install_policy') == 'create-only', before_publish=publishing)
                    else:
                        api.atomic_link(path, content, before_publish=publishing)
                except FileExistsError:
                    if (wanted.get('install_policy') == 'create-only' and os.path.lexists(path)
                            and identity(path) != row.get('publication')):
                        row['phase'] = 'pending'  # exclusive publication provably did not replace this file
                    raise
                row['phase'] = 'done'
                save(api, backup, data)
        except Exception as error:
            data.update(status='recovery-required', apply_failed=True, error=type(error).__name__)
            try:
                save(api, backup, data)
                restore(api, home, backup, data, False, 'reverted-after-error')
            except (OSError, ValueError) as restoration:
                data.update(status='recovery-required', restoration_error=str(restoration))
                with contextlib.suppress(OSError):
                    save(api, backup, data)
                emit(api, 'Automatic rollback blocked; review preserved changes. Backup:', backup, file=api.sys.stderr)
            raise
        data['status'] = 'applied'
        save(api, backup, data)
        clear(api, home, backup)
        emit(api, 'Backup:', backup)
        emit(api, 'No running service or compositor was reloaded.')
        return backup


def rollback(api, home, backup, force=False, dry_run=False, *, precondition=None):
    if dry_run:
        return preview(api, home, backup, force, 'rollback')
    with locked(home):
        if precondition:
            precondition()
        backup = backup.absolute()
        if any(row['incomplete'] and row['backup'] != str(backup) for row in history(home)):
            raise ValueError('Recover the other unfinished HOME transaction first')
        data = load(home, backup)
        if data['status'] != 'applied' and (data.get('schema') not in (2, 3) or not unfinished(data)):
            raise ValueError('Backup is not applied; use recover for an interrupted operation')
        mark_active(api, home, backup)
        # Establish the operation before any restore, so a conflict is resumable.
        try:
            restore(api, home, backup, data, force, 'rolled-back')
        except (OSError, ValueError):
            if data['status'] == 'applied':
                clear(api, home, backup)  # preflight failed; no rollback write occurred
            raise


def recover(api, home, backup=None, force=False, legacy_owned=None, dry_run=False, *, precondition=None):
    if legacy_owned is not None and backup is None:
        raise ValueError('Legacy ownership review requires an explicit backup')
    if dry_run:
        return preview(api, home, backup, force, 'recover', legacy_owned)
    with locked(home):
        if precondition:
            precondition()
        if backup is None:
            pending = [row for row in history(home) if row['incomplete']]
            if not pending:
                pointer = active(home)
                if pointer:
                    clear(api, home, pointer)
                emit(api, 'No interrupted HOME transaction.')
                return None
            if len(pending) != 1 or pending[0]['status'] == 'external-or-missing-uninspected':
                raise ValueError('Select an interrupted HOME backup explicitly with --backup')
            backup = Path(pending[0]['backup'])
        backup = backup.absolute()
        data = load(home, backup)
        if not unfinished(data):
            clear(api, home, backup)
            emit(api, 'HOME transaction already complete; recover did not roll it back.')
            return None
        if data.get('schema') in (None, 1) and data['status'] == 'prepared':
            if legacy_owned is None:
                raise ValueError('Legacy prepared journal has no write evidence; review --legacy-owned explicitly')
            known = {row['target'] for row in data['records']}
            if len(legacy_owned) != len(set(legacy_owned)) or not set(legacy_owned) <= known:
                raise ValueError('Legacy ownership review must select recorded targets only')
            original = regular(safe_path(backup, 'transaction.json'), private=True)
            archive = safe_path(backup, 'legacy-transaction.json')
            if os.path.lexists(archive):
                if regular(archive, private=True) != original:
                    raise ValueError('Original legacy journal differs from its preserved copy')
            else:
                api.atomic_file(archive, original, 0o600, exclusive=True)
            for row in data['records']:
                row.update(phase='writing' if row['target'] in legacy_owned else 'pending', reviewed_owned=row['target'] in legacy_owned)
            data.update(schema=2, status='recovery-required', legacy_review=dict(owned=legacy_owned, original_sha256=api.digest(original)))
            save(api, backup, data)
        elif legacy_owned is not None:
            raise ValueError('--legacy-owned only migrates an old prepared journal')
        mark_active(api, home, backup)
        restore(api, home, backup, data, force, 'recovered')
        return backup
