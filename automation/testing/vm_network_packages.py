"""Minimal signed network-test bundle; reuse firewall and Polkit artifact pins."""
import json
from pathlib import Path
import re
import sys

import vm_common as vm
import vm_firewall_packages as firewall
import vm_power_packages as power
import vm_guest_packages as bundle

OWN = ('cockpit-ws', 'cockpit-ws-selinux', 'json-glib', 'wireguard-tools')
POWER_SHARED = ('duktape', 'polkit', 'polkit-libs')
JOURNAL = Path('/var/lib/sysworkspace-rebuild/network-packages.json')
CACHE, STAGING = 'network', 'network-rpms'
records = bundle.records
inventory = bundle.inventory
expected = bundle.expected
artifact_identity = bundle.artifact_identity
protect = bundle.protect
unchanged_base = bundle.unchanged_base


def packages(root=vm.ROOT):
    data = json.loads(vm.safe(root / 'automation/testing/network-packages.json').read_text())
    if (not isinstance(data, dict) or set(data) != {'schema', 'packages'}
            or type(data['schema']) is not int or data['schema'] != 1
            or not isinstance(data['packages'], list) or len(data['packages']) != len(OWN)):
        raise ValueError('Invalid network prerequisite manifest')
    for name, value in zip(OWN, data['packages']):
        if (not isinstance(value, dict) or set(value) != {'name', 'evra', 'filename', 'url', 'size', 'sha256'}
                or value['name'] != name or not isinstance(value['evra'], str)
                or not re.fullmatch(r'0:[0-9A-Za-z._+~-]+\.fc44\.x86_64', value['evra'])
                or value['filename'] != name + '-' + value['evra'][2:] + '.rpm'
                or value['url'] != 'https://dl.fedoraproject.org/pub/fedora/linux/releases/44/Everything/x86_64/os/Packages/'
                                  + name[0] + '/' + value['filename']
                or type(value['size']) is not int or not 1 <= value['size'] <= 10 * 1024**2
                or not isinstance(value['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', value['sha256'])):
            raise ValueError('Unpinned or unsupported network prerequisite')
    if data['packages'][0]['evra'] != data['packages'][1]['evra']:
        raise ValueError('Cockpit runtime and SELinux policy versions must match')
    shared = [v for v in power.packages(root) if v['name'] in POWER_SHARED]
    if tuple(sorted(v['name'] for v in shared)) != POWER_SHARED:
        raise ValueError('Network fixture requires the existing Polkit pins')
    return sorted([*data['packages'], *firewall.packages(root), *shared], key=lambda v: v['name'])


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
