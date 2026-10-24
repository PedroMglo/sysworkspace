"""Private, bounded inode metadata for selected HOME transactions.

Never scans directories, copies metadata into Git, follows a leaf symlink or
reimplements SELinux policy / POSIX ACL parsing. The kernel applies ACLs; Fedora
libselinux supplies default labels for new objects.
"""
import base64
import errno
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess

from .paths import safe_path

MAX_BYTES = 64 * 1024
MAX_ATTRIBUTES = 64
SELINUX = 'security.selinux'
ACL = 'system.posix_acl_access'
UNSUPPORTED = (errno.ENOTSUP, errno.EOPNOTSUPP)


def supported(name):
    # Capabilities, integrity signatures and trusted.* need their own owner.
    return name in (SELINUX, ACL) or name.startswith('user.')


def seal(record):
    record['metadata_sha256'] = hashlib.sha256(json.dumps(record['metadata'], sort_keys=True).encode()).hexdigest()


def checksum(record):
    expected = hashlib.sha256(json.dumps(record['metadata'], sort_keys=True).encode()).hexdigest()
    if record.get('metadata_sha256') != expected:
        raise ValueError('HOME metadata checksum mismatch')


def validate(value):
    if not isinstance(value, dict) or set(value) != {'uid', 'gid', 'xattrs'}:
        raise ValueError('Invalid HOME inode metadata')
    if any(type(value[k]) is not int or not 0 <= value[k] < 2**32 - 1 for k in ('uid', 'gid')):
        raise ValueError('Invalid HOME ownership metadata')
    attrs = value['xattrs']
    if attrs is None:
        return  # Explicitly unsupported filesystem, not an empty attribute set.
    if not isinstance(attrs, dict) or len(attrs) > MAX_ATTRIBUTES:
        raise ValueError('Invalid HOME extended attributes')
    total = 0
    for name, encoded in attrs.items():
        if (not isinstance(name, str) or '\0' in name or not 1 <= len(os.fsencode(name)) <= 255
                or not supported(name) or not isinstance(encoded, str) or len(encoded) > 4 * MAX_BYTES // 3 + 4):
            raise ValueError('Unsupported or oversized HOME extended attribute; manual review required')
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, TypeError):
            raise ValueError('Invalid HOME extended attribute encoding') from None
        if base64.b64encode(raw).decode('ascii') != encoded:
            raise ValueError('Noncanonical HOME extended attribute encoding')
        total += len(raw)
    if total > MAX_BYTES:
        raise ValueError('HOME extended attribute size bound exceeded')


def snapshot(path):
    """Values are private backup data, never inventory / console output."""
    path = safe_path(Path('/'), str(path.absolute()).lstrip('/'))
    try:
        initial = path.lstat()
    except FileNotFoundError:
        return None
    if not (stat.S_ISREG(initial.st_mode) or stat.S_ISLNK(initial.st_mode)) or initial.st_uid != os.getuid():
        raise ValueError('HOME metadata requires an owned regular file or leaf link')
    descriptor = None
    try:
        if stat.S_ISREG(initial.st_mode):
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            opened = os.fstat(descriptor)
            if (opened.st_dev, opened.st_ino) != (initial.st_dev, initial.st_ino):
                raise ValueError('HOME inode changed while opening metadata')
        target = descriptor if descriptor is not None else path
        options = {} if descriptor is not None else dict(follow_symlinks=False)
        try:
            names = os.listxattr(target, **options)
        except OSError as error:
            if error.errno not in UNSUPPORTED:
                raise
            attrs = None
        else:
            if len(names) > MAX_ATTRIBUTES or any(not supported(name) for name in names):
                raise ValueError('Unsupported HOME security/integrity metadata; manual review required')
            attrs, total = {}, 0
            for name in sorted(names):
                raw = os.getxattr(target, name, **options)
                total += len(raw)
                if total > MAX_BYTES:
                    raise ValueError('HOME extended attribute size bound exceeded')
                attrs[name] = base64.b64encode(raw).decode('ascii')
        final = path.lstat()
        if (initial.st_dev, initial.st_ino, initial.st_ctime_ns) != (final.st_dev, final.st_ino, final.st_ctime_ns):
            raise ValueError('HOME metadata changed while reading')
        result = dict(uid=initial.st_uid, gid=initial.st_gid, xattrs=attrs)
        validate(result)
        return result
    finally:
        if descriptor is not None:
            os.close(descriptor)


def default_context(path, kind):
    """Use lexical libselinux lookup: matchpathcon may follow a leaf symlink."""
    try:
        import selinux
    except ImportError:
        # A hidden/disabled SELinux namespace has no policy to validate here.
        # Its creation context is retained and explicitly reported as inherited.
        if not Path('/sys/fs/selinux/enforce').exists():
            return None
        # The modern CLI uses selabel_lookup_raw with -N and honors -m, unlike
        # the deprecated C matchpathcon API. It lstats, never follows the leaf.
        try:
            result = subprocess.run(['/usr/sbin/matchpathcon', '-n', '-N', '-m',
                                     'file' if kind == 'file' else 'lnk_file', str(path)],
                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            raise ValueError('SELinux policy lookup unavailable; no HOME publication') from None
        if result.returncode:
            raise ValueError('SELinux policy lookup unavailable; no HOME publication')
        context = result.stdout.strip()
        if context == '<<none>>':
            return None
    else:
        if not selinux.is_selinux_enabled():
            return None
        handle = selinux.selabel_open(selinux.SELABEL_CTX_FILE, None, 0)
        if handle is None:
            raise ValueError('SELinux policy handle unavailable; no HOME publication')
        try:
            code, context = selinux.selabel_lookup_raw(handle, str(path), stat.S_IFREG if kind == 'file' else stat.S_IFLNK)
        except OSError as error:
            if error.errno == errno.ENOENT:
                return None  # No file-context rule (including <<none>>): retain creation context.
            raise ValueError('SELinux default lookup unavailable; no HOME publication') from None
        finally:
            selinux.selabel_close(handle)
        if code or not context:
            raise ValueError('SELinux default lookup unavailable; no HOME publication')
    if not context or any(c.isspace() or c == '\0' for c in context) or ':' not in context:
        raise ValueError('Invalid SELinux default response')
    return base64.b64encode(context.encode('ascii') + b'\0').decode('ascii')


def prepare(path, before, after):
    previous = snapshot(path)
    if (before['type'] == 'absent') != (previous is None):
        raise ValueError('HOME target changed during metadata preflight')
    same = before['type'] == after['type']
    if not same and previous and previous['xattrs'] and set(previous['xattrs']) - {SELINUX}:
        raise ValueError('Changing HOME inode type would lose application attributes; manual review required')
    context = None if same else default_context(path, after['type'])
    return dict(before=previous, after=None, policy=dict(
        basis='preserve-existing' if same else 'policy-default' if context else 'creation-context-only',
        context=context))


def install(path, desired, mode=None, *, exact=True):
    """Only the unpublished sibling inode; callers validate safe parent paths."""
    validate(desired)
    current = snapshot(path)
    if current is None or desired['uid'] != os.getuid():
        raise ValueError('HOME metadata cannot change account ownership')
    link = path.is_symlink()
    if (current['uid'], current['gid']) != (desired['uid'], desired['gid']):
        os.chown(path, desired['uid'], desired['gid'], follow_symlinks=False)
    attrs, wanted = current['xattrs'], desired['xattrs']
    if (attrs is None) != (wanted is None):
        raise ValueError('HOME filesystem metadata support changed; manual review required')
    if attrs is not None:
        for name in set(attrs) - set(wanted):
            os.removexattr(path, name, follow_symlinks=False)
        for name, encoded in wanted.items():
            if attrs.get(name) != encoded:
                os.setxattr(path, name, base64.b64decode(encoded, validate=True), follow_symlinks=False)
    if not link:
        os.chmod(path, mode, follow_symlinks=False)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    result = snapshot(path)
    comparable = dict(desired, xattrs=dict(wanted) if wanted is not None else None)
    if not exact and comparable['xattrs'] is not None and result['xattrs'] is not None:
        # chmod controls the ACL mask via the kernel; keep all named entries.
        if ACL in result['xattrs']:
            comparable['xattrs'][ACL] = result['xattrs'][ACL]
    if result != comparable:
        raise ValueError('HOME metadata verification failed before publication')
    return result


def stage(path, record):
    metadata = record['metadata']
    previous, policy = metadata['before'], metadata['policy']
    desired = previous if policy['basis'] == 'preserve-existing' else snapshot(path)
    desired = dict(desired, xattrs=dict(desired['xattrs']) if desired['xattrs'] is not None else None)
    if previous:
        desired.update(uid=previous['uid'], gid=previous['gid'])
    if policy['context']:
        if desired['xattrs'] is None:
            raise ValueError('SELinux policy requires unsupported filesystem metadata')
        desired['xattrs'][SELINUX] = policy['context']
    metadata['after'] = install(path, desired, record['after'].get('mode'), exact=False)


def at(path, record, which):
    return snapshot(path) == record['metadata'][which]


def legacy_stage(path, destination, before, current):
    # Original attributes are unknown. Preserve current ones when type matches;
    # otherwise use current policy for this new type, without claiming history.
    record = dict(before=current, after=before, metadata=prepare(destination, current, before))
    stage(path, record)
