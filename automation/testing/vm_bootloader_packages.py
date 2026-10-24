"""Three signed vendor RPMs for same-version repair in the disposable UEFI guest."""
import json
import re
import sys

import vm_common as vm
import vm_guest_packages as bundle

NAMES = ('shim-x64', 'grub2-efi-x64', 'grub2-common')
IDENTITIES = ('0:16.1-5.x86_64', '1:2.12-56.fc44.x86_64', '1:2.12-56.fc44.noarch')
CACHE = 'bootloader'
STAGING = 'bootloader-rpms'
MANIFEST = 'bootloader-packages.json'
artifact_identity = bundle.artifact_identity


def packages(root=vm.ROOT):
    data = json.loads(vm.safe(root / 'automation/testing' / MANIFEST).read_text())
    if (not isinstance(data, dict) or set(data) != {'schema', 'packages'}
            or type(data['schema']) is not int or data['schema'] != 1
            or not isinstance(data['packages'], list) or len(data['packages']) != len(NAMES)):
        raise ValueError('Invalid UEFI repair package manifest')
    for name, evra, value in zip(NAMES, IDENTITIES, data['packages']):
        filename = name + '-' + evra.split(':', 1)[1] + '.rpm'
        if (not isinstance(value, dict)
                or set(value) != {'name', 'evra', 'filename', 'url', 'size', 'sha256'}
                or value['name'] != name or value['evra'] != evra or value['filename'] != filename
                or value['url'] != 'https://dl.fedoraproject.org/pub/fedora/linux/releases/44/Everything/x86_64/os/Packages/'
                                  + name[0] + '/' + filename
                or type(value['size']) is not int or not 1 <= value['size'] <= 16 * 1024 * 1024
                or not isinstance(value['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', value['sha256'])):
            raise ValueError('Unpinned or unsupported UEFI repair RPM')
    return data['packages']


def prepare(root, cache, download=False):
    return bundle.prepare(sys.modules[__name__], root, cache, download)
