"""Verify the declared S0ix flag through the loaded driver's read-only proc entry."""
import os
from pathlib import Path
import re
import stat

from .paths import safe_path
from .sources import system_source

TARGET = '/etc/modprobe.d/nvidia-s0ix.conf'
KEY = 'NVreg_EnableS0ixPowerManagement'
REPORTED_KEY = b'EnableS0ixPowerManagement'
LIMIT = 64 * 1024


def definitions(root, manifest):
    entries = [entry for entry in manifest['files'] if entry['path'] == TARGET]
    if not entries:
        return []
    if len(entries) != 1:
        raise ValueError('One authoritative NVIDIA S0ix source is required')
    selected = entries[0]
    assignment = None
    for entry in manifest['files']:
        path = Path(entry['path'])
        if path.parent != Path('/etc/modprobe.d') or path.suffix != '.conf':
            continue
        source = system_source(root, entry)
        text = source.read_text()
        if entry is not selected and KEY not in text:
            continue
        if entry is selected and len(text.encode()) > LIMIT:
            raise ValueError('Managed module source exceeds the supported size')
        lines = [(number, line.strip()) for number, line in enumerate(text.splitlines(), 1)
                 if line.strip() and not line.lstrip().startswith('#')]
        if entry is not selected:
            if any(re.search(r'\b' + KEY + r'\s*=', line) for _, line in lines):
                raise ValueError('Duplicate managed NVIDIA S0ix assignment; review ownership and precedence')
            continue
        if len(lines) != 1:
            raise ValueError('Unsupported NVIDIA S0ix source; only one literal option is supported')
        number, line = lines[0]
        match = re.fullmatch(r'options\s+nvidia\s+' + KEY + r'=([01])', line)
        if not match:
            raise ValueError('Unsupported NVIDIA S0ix source; extend the verifier explicitly')
        assignment = dict(id='check:nvidia-s0ix', name='Loaded NVIDIA S0ix parameter',
            domain=entry.get('domain', 'hardware'), group=entry['group'], key=KEY,
            verifier='nvidia-s0ix', comparison_scope='effective-driver-parameter', desired=int(match[1]),
            evidence=[dict(resource='system:' + TARGET, path=str(source.relative_to(root)), line=number)])
    return [assignment]


def observe(resource, root=None, proc_root=Path('/proc')):
    """No NVML/nvidia-smi, commands, module loading, device queries or writes."""
    try:
        if resource['key'] != KEY or type(resource['desired']) is not int or resource['desired'] not in (0, 1):
            raise ValueError('Unsupported NVIDIA parameter contract')
        path = safe_path(proc_root, 'driver/nvidia/params')
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError('Not a regular driver parameter entry')
            data = stream.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError('Driver parameter response exceeds size limit')
        # Unrelated parameter values may contain private/non-ASCII paths. Decode
        # and retain only this one selected line, never the complete response.
        rows = [line for line in data.splitlines() if line.split(b':', 1)[0].strip() == REPORTED_KEY]
        if len(rows) != 1:
            raise ValueError('Selected driver parameter unavailable or ambiguous')
        match = re.fullmatch(REPORTED_KEY + rb':\s*([01])\s*', rows[0].strip())
        if not match:
            raise ValueError('Unsupported driver parameter value')
        current = int(match[1])
        return dict(status='ok' if current == resource['desired'] else 'drift', current=current,
            reason='One loaded driver parameter only; no source attribution, S0ix capability, suspend/resume, energy or reboot proof')
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return dict(status='unknown', current=None,
            reason='Driver parameter unreadable, module not loaded or unsupported response; no GPU absence or default inferred')
