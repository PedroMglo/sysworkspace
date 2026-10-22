"""Selected local identity metadata; no NSS, shadow, HOME or account writes."""
import os
from pathlib import Path
import re
import stat

from .paths import safe_path

LIMIT = 1024 * 1024
MAX_ID = 2**32 - 2


def number(value):
    if not re.fullmatch(r'[0-9]{1,10}', value) or int(value) > MAX_ID:
        raise ValueError('Unsupported local identity number')
    return int(value)


def name(value):
    if not value or len(value) > 256 or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError('Unsupported local identity name')
    return value


def table(root, filename, columns):
    if filename not in ('passwd', 'group', 'subuid', 'subgid'):
        raise ValueError('Local identity table outside allowlist')
    path = safe_path(root, 'etc/' + filename)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > LIMIT:
            raise ValueError('Unsupported local identity file')
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError('Oversized local identity file')
    rows = [line.split(':') for line in raw.decode().splitlines() if line and not line.startswith('#')]
    if any(len(row) != columns for row in rows):
        raise ValueError('Unsupported local identity table')
    return rows


def subordinate(root, filename, selectors):
    try:
        ranges = []
        for owner, start, count in table(root, filename, 3):
            name(owner)
            start, count = number(start), number(count)
            if not count or start + count - 1 > MAX_ID:
                raise ValueError('Unsupported subordinate identity range')
            if owner in selectors:
                ranges.append(dict(start=start, count=count))
        return dict(available=True, exists=True, ranges=ranges)
    except FileNotFoundError:
        return dict(available=True, exists=False, ranges=None)
    except (OSError, ValueError):
        return dict(available=False, exists=None, ranges=None)


def collect(root=Path('/'), uid=None):
    uid = os.getuid() if uid is None else uid
    if type(uid) is not int or not 0 <= uid <= MAX_ID:
        raise ValueError('Unsupported selected UID')
    users = [dict(name=name(row[0]), uid=number(row[2]), gid=number(row[3]))
             for row in table(root, 'passwd', 7)]
    groups = [dict(name=name(row[0]), gid=number(row[2]),
                   members=sorted({name(member) for member in row[3].split(',')}) if row[3] else [])
              for row in table(root, 'group', 4)]
    if any(len({row['name'] for row in rows}) != len(rows) for rows in (users, groups)):
        raise ValueError('Ambiguous local identity names')
    selected = [row for row in users if row['uid'] == uid]
    current = dict(available=False, uid=uid, reason='Local UID absent or ambiguous; no NSS lookup')
    if len(selected) == 1:
        user = selected[0]
        membership = [dict(name=row['name'], gid=row['gid'], primary=row['gid'] == user['gid'],
                           explicit_membership=user['name'] in row['members']) for row in groups
                      if row['gid'] == user['gid'] or user['name'] in row['members']]
        ranges = {filename: subordinate(root, filename, {user['name'], str(uid)})
                  for filename in ('subuid', 'subgid')}
        runtime = dict(available=uid == os.getuid(), scope='Current diagnostic process, not every session',
                       ids=sorted({os.getgid(), *os.getgroups()}) if uid == os.getuid() else None)
        current = dict(available=True, **user, local_groups=membership, runtime_groups=runtime,
                       subordinate_ids=ranges)
    complete = current['available'] and all(row['available'] for row in current['subordinate_ids'].values())
    return dict(users=users, groups=groups, current_account=current,
                complete_in_supported_scope=complete,
                scope='Local passwd/group tables and selected UID subuid/subgid entries only',
                nss_or_subid_backend_verified=False, global_subid_overlap_checked=False,
                desired_state_adopted=False)
