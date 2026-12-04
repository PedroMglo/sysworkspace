"""Read-only kernel filesystem error counters; no polling daemon or root prompt."""
from pathlib import Path
import re

from . import mounts


def collect(rows=None, sysfs=Path('/sys/fs')):
    rows = rows if rows is not None else mounts.inventory().get('mounts', [])
    result, seen = [], set()
    for row in rows:
        kind, uuid = row.get('fstype'), row.get('uuid')
        if kind not in ('btrfs', 'ext4') or not uuid or uuid in seen:
            continue
        seen.add(uuid)
        entry = {'filesystem': kind, 'uuid': uuid, 'devices': [], 'ok': False,
                 'authority': 'kernel filesystem counters; not SMART or a restore test'}
        try:
            if kind == 'btrfs' and re.fullmatch(r'[0-9a-f-]{36}', uuid):
                for device in list((sysfs / 'btrfs' / uuid / 'devinfo').iterdir())[:16]:
                    counters = dict(line.split() for line in (device / 'error_stats').read_text()[:4096].splitlines())
                    entry['devices'].append({'devid': device.name,
                                             'error_counters': {k: int(v) for k, v in counters.items()}})
            elif kind == 'ext4':
                device = Path(row.get('source', '')).name
                if not re.fullmatch(r'[A-Za-z0-9._-]+', device):
                    raise ValueError('unknown block device name')
                count = int((sysfs / 'ext4' / device / 'errors_count').read_text()[:64])
                entry['devices'].append({'device': device, 'error_counters': {'filesystem_errors': count}})
            entry['ok'] = bool(entry['devices'])
            entry['errors_detected'] = any(value > 0 for d in entry['devices'] for value in d['error_counters'].values())
        except (OSError, ValueError):
            entry['reason'] = 'kernel-counters-unavailable'
        result.append(entry)
    return result
