"""One signed DNS fixture server for the guarded guest; never a host installer."""
import json
from pathlib import Path
import re
import sys

import vm_common as vm
import vm_guest_packages as bundle

NAMES = ('dnsmasq',)
JOURNAL = Path('/var/lib/sysworkspace-rebuild/dns-packages.json')
CACHE = 'dns'
STAGING = 'dns-rpms'
MANIFEST = 'dns-packages.json'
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
            or not isinstance(data['packages'], list) or len(data['packages']) != 1):
        raise ValueError('Invalid DNS prerequisite manifest')
    value, = data['packages']
    if (not isinstance(value, dict) or set(value) != {'name', 'evra', 'filename', 'url', 'size', 'sha256'}
            or value['name'] != 'dnsmasq' or not isinstance(value['evra'], str)
            or not re.fullmatch(r'0:[0-9A-Za-z._+~-]+\.fc44\.x86_64', value['evra'])
            or value['filename'] != 'dnsmasq-' + value['evra'][2:] + '.rpm'
            or value['url'] != 'https://dl.fedoraproject.org/pub/fedora/linux/releases/44/Everything/x86_64/os/Packages/d/'
                              + value['filename']
            or type(value['size']) is not int or not 1 <= value['size'] <= 10 * 1024 * 1024
            or not isinstance(value['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', value['sha256'])):
        raise ValueError('Unpinned or unsupported DNS prerequisite RPM')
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
