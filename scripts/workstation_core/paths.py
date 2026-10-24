"""Shared path validation; legacy manage.safe_path remains an alias."""
from pathlib import Path


def pulse_auth_cookie(value):
    """Conventional PulseAudio credentials, including the pre-XDG locations."""
    path = Path(value)
    return path.name == '.pulse-cookie' or (path.name == 'cookie' and path.parent.name in ('pulse', '.pulse'))


def safe_path(root, relative):
    # A target nested below a symlink can escape even when root itself is not
    # a symlink (for example /tmp/alias/user). Check the entire ancestry.
    for parent in (root, *root.parents):
        if parent.is_symlink():
            raise ValueError(f'Refusing symlink ancestor: {parent}')
    path = Path(relative)
    if path.is_absolute() or '..' in path.parts or not path.parts:
        raise ValueError(f'Unsafe relative path: {relative}')
    result = root / path
    # Do not follow parent symlinks, including ones pointing back into HOME.
    current = root
    for part in path.parts[:-1]:
        current /= part
        if current.is_symlink():
            raise ValueError(f'Refusing symlink parent: {current}')
    return result
