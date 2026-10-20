"""Selected Python user RECORD membership; no imports, scripts or project environments."""
import csv
from email.parser import HeaderParser
import io
import os
from pathlib import Path
import re
import stat

import tooling
from .paths import safe_path

MAX_CHILDREN = 8192
MAX_DISTRIBUTIONS = 512
MAX_VERSIONS = 16
MAX_BYTES = 64 * 1024 * 1024
PYTHON = re.compile(r'python(3\.\d{1,2}t?)\Z')


def resource_id(provider):
    name = re.sub(r'[-_.]+', '-', provider['package']).lower()
    return 'observed-python:' + provider['python'] + ':' + name + ':' + provider['version']


def children(path):
    safe_path(Path('/'), str(path.absolute() / 'metadata-boundary').lstrip('/'))
    if not path.exists():
        return []
    result = []
    for item in path.iterdir():
        if len(result) >= MAX_CHILDREN:
            raise ValueError('Directory entry limit exceeded')
        result.append(item)
    return sorted(result)


def scan(home, names, read):
    """Index only selected global bin paths; other RECORD paths are never opened."""
    targets = {home / relative / name: (name, location)
               for relative, location in (('.local/bin', 'account-local-bin'), ('bin', 'account-bin'))
               for name in names}
    matches, scopes = {}, []
    count, byte_count, complete, root_failures = 0, 0, True, 0

    def text(path):
        nonlocal byte_count
        value = read(path)
        byte_count += len(value.encode('utf-8'))
        if byte_count > MAX_BYTES:
            raise ValueError('Metadata byte limit exceeded')
        return value

    for relative in ('.local/lib', '.local/lib64'):
        try:
            versions = [p for p in children(home / relative) if PYTHON.fullmatch(p.name)]
            if len(versions) > MAX_VERSIONS:
                raise ValueError('Python version limit exceeded')
        except (OSError, ValueError):
            complete = False
            root_failures += 1
            continue
        for version in versions:
            scope = dict(python=PYTHON.fullmatch(version.name)[1], distributions=0, unavailable=0, complete=True)
            scopes.append(scope)
            site = version / 'site-packages'
            try:
                distributions = [p for p in children(site) if p.name.endswith('.dist-info')]
            except (OSError, ValueError):
                scope.update(complete=False, unavailable=1)
                complete = False
                continue
            for directory in distributions:
                if count >= MAX_DISTRIBUTIONS or byte_count > MAX_BYTES:
                    scope['complete'] = complete = False
                    break
                count += 1
                scope['distributions'] += 1
                try:
                    safe_path(home, str((directory / 'METADATA').relative_to(home)))
                    if not stat.S_ISDIR(directory.lstat().st_mode):
                        raise ValueError('External distribution metadata')
                    metadata = HeaderParser().parsestr(text(directory / 'METADATA'), headersonly=True)
                    if any(len(metadata.get_all(key, [])) != 1 for key in ('Name', 'Version')):
                        raise ValueError('Ambiguous distribution identity')
                    name, release = metadata.get('Name', ''), metadata.get('Version', '')
                    if not tooling.NAME.fullmatch(name) or not tooling.VERSION.fullmatch(release):
                        raise ValueError('Invalid distribution name/version')
                    owned = set()
                    for row in csv.reader(io.StringIO(text(directory / 'RECORD')), strict=True):
                        if len(row) != 3:
                            raise ValueError('Unsupported RECORD row')
                        if Path(row[0]).name not in names:
                            continue
                        target = Path(os.path.normpath(str(site / row[0])))
                        if target in targets:
                            owned.add(targets[target])
                    installer = 'unknown'
                    try:
                        value = text(directory / 'INSTALLER').strip()
                        installer = value if value in ('pip', 'uv', 'installer', 'poetry') else 'other'
                    except (OSError, ValueError):
                        pass  # optional informational metadata; never infer PyPI origin
                    if byte_count > MAX_BYTES:
                        scope['complete'] = complete = False
                    provider = dict(kind='python-user', package=name, version=release, python=scope['python'],
                        installer=installer, registry='unknown',
                        evidence='Python user .dist-info RECORD membership; bytes, interpreter and registry unverified')
                    for command, location in owned:
                        slot = matches.setdefault(command, {}).setdefault(location, {})
                        slot[resource_id(provider)] = provider
                except (OSError, ValueError, csv.Error):
                    scope['unavailable'] += 1
                    scope['complete'] = complete = False
    return dict(matches={name: {location: list(items.values()) for location, items in locations.items()}
                         for name, locations in matches.items()},
                summary=dict(complete=complete, distributions=count, metadata_bytes=byte_count,
                             root_failures=root_failures, scopes=scopes,
                             limits=dict(distributions=MAX_DISTRIBUTIONS, metadata_bytes=MAX_BYTES),
                             note='Selected RECORD membership only; no imports, .pth, direct_url.json or scripts; no install/upgrade policy'))
