"""Fixed Fedora tuned prerequisites; reuse the existing PyGObject artifact pin."""
import json
from pathlib import Path
import re
import sys

import vm_common as vm
import vm_firewall_packages
import vm_guest_packages as bundle

OWN = {'dmidecode': (1, 'x86_64'), 'duktape': (0, 'x86_64'), 'ethtool': (2, 'x86_64'),
       'hdparm': (0, 'x86_64'), 'polkit': (0, 'x86_64'), 'polkit-libs': (0, 'x86_64'),
       'python3-inotify': (0, 'noarch'), 'python3-linux-procfs': (0, 'noarch'),
       'python3-pyudev': (0, 'noarch'), 'tuned': (0, 'noarch'), 'virt-what': (0, 'x86_64')}
NAMES = tuple(sorted([*OWN, 'python3-gobject-base']))
JOURNAL = Path('/var/lib/sysworkspace-rebuild/power-packages.json')
CACHE, STAGING = 'power', 'power-rpms'
records = bundle.records
inventory = bundle.inventory
expected = bundle.expected
artifact_identity = bundle.artifact_identity
protect = bundle.protect
unchanged_base = bundle.unchanged_base


def packages(root):
    data = json.loads(vm.safe(root / 'automation/testing/power-packages.json').read_text())
    if (not isinstance(data, dict) or set(data) != {'schema', 'packages'}
            or type(data['schema']) is not int or data['schema'] != 1
            or not isinstance(data['packages'], list) or len(data['packages']) != len(OWN)):
        raise ValueError('Invalid power prerequisite manifest')
    for name, value in zip(OWN, data['packages']):
        epoch, arch = OWN[name]
        if (not isinstance(value, dict) or set(value) != {'name', 'evra', 'filename', 'url', 'size', 'sha256'}
                or value['name'] != name or not isinstance(value['evra'], str)
                or not re.fullmatch(str(epoch) + r':[0-9A-Za-z._+~-]+\.fc44(?:\.[0-9]+)?\.' + arch, value['evra'])
                or value['filename'] != name + '-' + value['evra'].split(':', 1)[1] + '.rpm'
                or value['url'] != 'https://dl.fedoraproject.org/pub/fedora/linux/releases/44/Everything/x86_64/os/Packages/'
                                  + name[0] + '/' + value['filename']
                or type(value['size']) is not int or not 1 <= value['size'] <= 10 * 1024**2
                or not isinstance(value['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', value['sha256'])):
            raise ValueError('Unpinned or unsupported power prerequisite')
    shared = [v for v in vm_firewall_packages.packages(root) if v['name'] == 'python3-gobject-base']
    if len(shared) != 1:
        raise ValueError('Power fixture requires the existing shared PyGObject pin')
    return sorted([*data['packages'], *shared], key=lambda v: v['name'])


def prepare(root, cache, download=False):
    return bundle.prepare(sys.modules[__name__], root, cache, download)


def checkpoint(run_id, values):
    return bundle.checkpoint(sys.modules[__name__], run_id, values)


def save(data):
    return bundle.save(sys.modules[__name__], data)


def install(run_id):
    return bundle.install(sys.modules[__name__], run_id)


def rollback(run_id):
    return bundle.rollback(sys.modules[__name__], run_id)
