"""Read one repository procedure; no private paths, external links or commands."""
import os
from pathlib import PurePosixPath
import stat

from ..paths import safe_path


def read_procedure(root, reference):
    name = PurePosixPath(reference.split('#', 1)[0])
    if name.suffix != '.md' or (name.parts[0] not in ('docs', 'domains') and str(name) != 'README.md'):
        raise ValueError('Consultar apenas procedimentos Markdown do checkout selecionado')
    path = safe_path(root, str(name))
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > 256 * 1024:
            raise ValueError('Procedimento externo, especial ou acima do limite de leitura')
        raw = stream.read(256 * 1024 + 1)
    if len(raw) > 256 * 1024:
        raise ValueError('Procedimento acima do limite de leitura')
    return raw.decode('utf-8')
