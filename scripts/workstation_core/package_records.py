"""Authority and paths shared by native RPM writers and read-only projections."""
import json
import os
from pathlib import Path
import re
import stat

from .package_transactions import regular_bytes, unique_object
from .paths import safe_path

STATE = '/var/lib/fedora-hyprland/package-operations'
ACTIVE = '/var/lib/fedora-hyprland/package-active.json'
STATUSES = {'applied', 'running', 'needs-review', 'reviewed'}
UUID = re.compile('[0-9a-f]{32}')


def trusted(root, path, *, directory=False):
    relative = path.relative_to(root)
    if relative.parts:
        safe_path(root, str(relative))
    expected_uid = 0 if root == Path('/') else os.geteuid()
    current = root
    for part in ('', *relative.parts):
        current = current / part
        info = current.lstat()
        is_directory = current != path or directory
        if (info.st_uid != expected_uid or info.st_mode & 0o022
                or (not stat.S_ISDIR(info.st_mode) if is_directory else not stat.S_ISREG(info.st_mode))):
            raise ValueError('Registo RPM ou ancestral sem autoridade segura')
    return path


def selected(root, path):
    path = Path(path)
    relative = path.relative_to(root / STATE.lstrip('/'))
    if len(relative.parts) != 2 or relative.name != 'journal.json' or not UUID.fullmatch(relative.parts[0]):
        raise ValueError('Escolher o caminho exato de um journal RPM')
    trusted(root, path)
    return path


def read(path, user_uid, *, root=Path('/')):
    path = selected(root, path)
    data = json.loads(regular_bytes(path.parent, path.name), object_pairs_hook=unique_object)
    if (not isinstance(data, dict) or type(data.get('schema')) is not int or data['schema'] != 1
            or data.get('kind') != 'native-rpm-operation' or data.get('operation_id') != path.parent.name
            or not isinstance(data.get('status'), str) or data['status'] not in STATUSES
            or type(data.get('user_uid')) is not int or data['user_uid'] != user_uid):
        raise ValueError('Registo RPM inválido ou de outro utilizador')
    return data


def marker(root):
    path = root / ACTIVE.lstrip('/')
    try:
        trusted(root, path)
    except FileNotFoundError:
        return None
    value = json.loads(regular_bytes(path.parent, path.name, limit=65536), object_pairs_hook=unique_object)
    if (not isinstance(value, dict) or set(value) != {'operation_id', 'status'}
            or not isinstance(value['operation_id'], str) or not UUID.fullmatch(value['operation_id'])
            or not isinstance(value['status'], str) or value['status'] not in STATUSES):
        raise ValueError('Marcador RPM ilegível ou inválido; não presumir ausência de operação')
    return value
