"""Six fixed, signed firewall prerequisites for the disposable guest only."""
import json
from pathlib import Path
import re
import sys

import vm_common as vm
import vm_guest_packages as bundle

NAMES = ('bubblewrap', 'firewalld', 'firewalld-filesystem', 'python3-firewall',
         'python3-gobject-base', 'python3-nftables')
ARCHITECTURES = ('x86_64', 'noarch', 'noarch', 'noarch', 'x86_64', 'noarch')
EPOCHS = (0, 0, 0, 0, 0, 1)
JOURNAL = Path('/var/lib/sysworkspace-rebuild/firewall-packages.json')
CACHE = 'firewall'
STAGING = 'firewall-rpms'
MANIFEST = 'firewall-packages.json'
records = bundle.records
inventory = bundle.inventory
expected = bundle.expected
artifact_identity = bundle.artifact_identity
protect = bundle.protect
unchanged_base = bundle.unchanged_base


def packages(root=vm.ROOT):
    data = json.loads(vm.safe(root / 'automation/testing' / MANIFEST).read_text())
    if (not isinstance(data, dict) or set(data) != {'schema', 'packages'}
            or type(data['schema']) is not int or data['schema'] != 1
            or not isinstance(data['packages'], list) or len(data['packages']) != len(NAMES)):
        raise ValueError('Invalid firewall prerequisite manifest')
    for name, arch, epoch, value in zip(NAMES, ARCHITECTURES, EPOCHS, data['packages']):
        if (not isinstance(value, dict)
                or set(value) != {'name', 'evra', 'filename', 'url', 'size', 'sha256'}
                or value['name'] != name or not isinstance(value['evra'], str)
                or not re.fullmatch(str(epoch) + r':[0-9A-Za-z._+~-]+\.fc44\.' + arch, value['evra'])
                or value['filename'] != name + '-' + value['evra'].split(':', 1)[1] + '.rpm'
                or value['url'] != 'https://dl.fedoraproject.org/pub/fedora/linux/releases/44/Everything/x86_64/os/Packages/'
                                  + name[0] + '/' + value['filename']
                or type(value['size']) is not int or not 1 <= value['size'] <= 10 * 1024 * 1024
                or not isinstance(value['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', value['sha256'])):
            raise ValueError('Unpinned or unsupported firewall prerequisite RPM')
    return data['packages']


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
