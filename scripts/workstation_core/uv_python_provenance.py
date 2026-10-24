"""Explicit uv-list report import; never discover or execute Python installations."""
import json
import os
from pathlib import Path
import re
import stat

from .paths import safe_path

BASE = '.local/share/uv/python'
VERSION = re.compile(r'3\.([0-9]{1,2})\.([0-9]{1,3})\Z')
ARCHES = {'x86_64', 'aarch64'}


def provider(value):
    version, arch = value.get('version'), value.get('architecture')
    if (value.get('kind') != 'uv-python' or value.get('package') != 'cpython'
            or not isinstance(version, str) or not VERSION.fullmatch(version)
            or not isinstance(arch, str) or arch not in ARCHES
            or value.get('installation_key') != f'cpython-{version}-linux-{arch}-gnu'):
        raise ValueError('Unsupported uv Python report identity')
    return dict(kind='uv-python', package='cpython', version=version, architecture=arch,
                installation_key=value['installation_key'])


def load(path, home, read):
    """Read one bounded user-supplied JSON; unused fields/paths are never published."""
    try:
        rows = json.loads(read(path))
        if not isinstance(rows, list) or not 1 <= len(rows) <= 128:
            raise ValueError('Unsupported uv Python report size')
        result = {}
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError('Invalid uv Python report row')
            if (row.get('implementation') != 'cpython' or row.get('variant') != 'default'
                    or row.get('os') != 'linux' or row.get('libc') != 'gnu'
                    or row.get('path') is None):
                continue
            value = provider(dict(kind='uv-python', package='cpython', version=row.get('version'),
                architecture=row.get('arch'), installation_key=row.get('key')))
            minor = VERSION.fullmatch(value['version'])[1]
            expected = home / BASE / value['installation_key'] / 'bin' / ('python3.' + minor)
            alias = home / BASE / f'cpython-3.{minor}-linux-{value["architecture"]}-gnu' / 'bin' / ('python3.' + minor)
            if row['path'] not in (str(expected), str(alias)) or row.get('symlink') is not None:
                raise ValueError('Unsupported uv Python report path or indirection')
            if row['path'] in result:
                raise ValueError('Duplicate uv Python report path')
            result[row['path']] = value
        if not result:
            raise ValueError('No supported installed uv Python report entries')
        return result
    except (OSError, ValueError, TypeError, KeyError, UnicodeError):
        raise ValueError('Invalid, unreadable or unsupported explicit uv Python report; no raw data retained') from None


def matched(home, path, target, name, index):
    """Exact report/link association, not report authenticity, byte or history proof."""
    value = index.get(str(target)) if index is not None else None
    if value is None or path.parent != home / '.local/bin':
        return None
    value = provider(value)
    minor = VERSION.fullmatch(value['version'])[1]
    if name != 'python3.' + minor:
        return None
    versioned = home / BASE / value['installation_key']
    physical = versioned / 'bin' / name
    alias = home / BASE / f'cpython-3.{minor}-linux-{value["architecture"]}-gnu'
    alias_before = None
    if target == alias / 'bin' / name:
        safe_path(home, str(alias.relative_to(home)))
        alias_before = alias.lstat()
        if (not stat.S_ISLNK(alias_before.st_mode) or alias_before.st_uid != os.getuid()
                or Path(os.path.normpath(str(alias.parent / alias.readlink()))) != versioned):
            raise ValueError('Unsupported uv minor-version alias')
    elif target != physical:
        return None
    # Never stat through the alias. Inspect only the exact reported versioned prefix.
    safe_path(home, str(physical.relative_to(home)))
    before, info = path.lstat(), physical.lstat()
    if (not stat.S_ISLNK(before.st_mode) or before.st_uid != os.getuid()
            or not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or info.st_mode & 0o22 or not info.st_mode & 0o111
            or Path(os.path.normpath(str(path.parent / path.readlink()))) != target):
        raise ValueError('Unsupported uv Python link metadata')
    after, final = path.lstat(), physical.lstat()
    fields = ('st_dev', 'st_ino', 'st_uid', 'st_gid', 'st_mode', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    if any(getattr(before, k) != getattr(after, k) or getattr(info, k) != getattr(final, k) for k in fields):
        raise ValueError('uv Python metadata changed during observation')
    if alias_before is not None:
        alias_after = alias.lstat()
        if (any(getattr(alias_before, k) != getattr(alias_after, k) for k in fields)
                or Path(os.path.normpath(str(alias.parent / alias.readlink()))) != versioned):
            raise ValueError('uv minor-version alias changed during observation')
    return dict(value, evidence='Explicit uv-list report matches account link and exact versioned prefix, with at most one verified uv minor directory alias; report authenticity, freshness and installed bytes unverified')
