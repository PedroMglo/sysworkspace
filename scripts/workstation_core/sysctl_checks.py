"""Compare declared numeric sysctl scalars with bounded read-only procfs values."""
import os
from pathlib import Path
import re
import stat

from .paths import safe_path
from .sources import system_source

KEY = re.compile(r'[a-z][a-z0-9_]*(?:\.[A-Za-z0-9_]+)+\Z')
INTEGER = re.compile(r'-?[0-9]{1,64}\Z')


def assignments(text):
    if len(text.encode()) > 1024 * 1024:
        raise ValueError('Sysctl source exceeds size limit')
    result = []
    for number, physical in enumerate(text.splitlines(), 1):
        line = physical.strip()
        if not line or line.startswith(('#', ';')):
            continue
        key, separator, value = line.partition('=')
        key, value = key.strip(), value.strip()
        if not separator or not KEY.fullmatch(key) or not INTEGER.fullmatch(value):
            raise ValueError('Unsupported sysctl source syntax; numeric scalar adapter needs explicit extension')
        result.append(dict(key=key, value=int(value), line=number))
    return result


def definitions(root, manifest):
    result = {}
    for entry in manifest['files']:
        target = Path(entry['path'])
        if target.parent != Path('/etc/sysctl.d') or target.suffix != '.conf':
            continue
        source = system_source(root, entry)
        for row in assignments(source.read_text()):
            key = row['key']
            evidence = dict(resource='system:' + str(target), path=str(source.relative_to(root)), line=row['line'])
            if key in result:
                item = result[key]
                if item['desired'] != row['value'] or item['group'] != entry['group']:
                    raise ValueError('Conflicting sysctl values or group ownership: ' + key)
                raise ValueError('Duplicate sysctl assignment; one authoritative source is required: ' + key)
            else:
                result[key] = dict(id='check:sysctl:' + key, name='Effective kernel parameter ' + key,
                    domain=entry.get('domain', 'hardware'), group=entry['group'], key=key,
                    verifier='sysctl-scalar', comparison_scope='effective-kernel-parameter',
                    desired=row['value'], evidence=[evidence])
    return list(result.values())


def observe(resource, root=None, proc_root=Path('/proc/sys')):
    """Never invokes sysctl, writes procfs or infers the source of a runtime value."""
    try:
        key = resource['key']
        if not KEY.fullmatch(key):
            raise ValueError('Unsupported sysctl key')
        path = safe_path(proc_root, key.replace('.', '/'))
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError('Not a regular procfs value')
            value = stream.read(4097)
        if len(value) > 4096:
            raise ValueError('Sysctl value exceeds size limit')
        value = value.decode('ascii').strip()
        if not INTEGER.fullmatch(value):
            raise ValueError('Unsupported kernel scalar response')
        current = int(value)
        return dict(status='ok' if current == resource['desired'] else 'drift', current=current,
                    reason='Selected declared scalar versus current kernel value; runtime difference only, not override attribution or reboot proof')
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return dict(status='unknown', current=None,
                    reason='Read-only kernel value unavailable or unsupported; never implies absent parameter')
