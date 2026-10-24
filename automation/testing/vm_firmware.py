"""Pinned public OVMF inputs; only private copies reach disposable QEMU pflash."""
import hashlib
import json
import os
from pathlib import Path
import re

import vm_common as vm
import vm_runtime

PATHS = {
    'descriptor': '/usr/share/qemu/firmware/31-edk2-ovmf-2m-raw-x64-sb-enrolled.json',
    'code': '/usr/share/edk2/ovmf/OVMF_CODE.secboot.fd',
    'variables': '/usr/share/edk2/ovmf/OVMF_VARS.secboot.fd',
}


def specification(root=vm.ROOT):
    value = json.loads(vm.safe(root / 'automation/testing/uefi-firmware.json').read_text())
    if (not isinstance(value, dict) or set(value) != {'schema', 'version', 'source_reference', 'files'}
            or type(value['schema']) is not int or value['schema'] != 1
            or not isinstance(value['version'], str) or not re.fullmatch(r'[0-9]{8}-[0-9]+\.fc44', value['version'])
            or not isinstance(value['files'], dict) or set(value['files']) != set(PATHS)):
        raise ValueError('Unsupported disposable OVMF specification')
    version, release = value['version'].split('-', 1)
    reference = ('https://kojipkgs.fedoraproject.org/packages/edk2/' + version + '/' + release
                 + '/noarch/edk2-ovmf-' + value['version'] + '.noarch.rpm')
    if value['source_reference'] != reference:
        raise ValueError('OVMF source must identify the exact public Fedora RPM')
    for role, expected in PATHS.items():
        row = value['files'][role]
        if (not isinstance(row, dict) or set(row) != {'path', 'size', 'sha256'}
                or row['path'] != expected or type(row['size']) is not int or not 1 <= row['size'] <= 8 * 1024 * 1024
                or not isinstance(row['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', row['sha256'])):
            raise ValueError('OVMF inputs must be bounded pinned public vendor files')
    return value


def input_bytes(root, cache):
    spec = specification(root)
    raw, sources = {}, {}
    for role, row in spec['files'].items():
        cached = vm.safe(cache / 'firmware' / Path(row['path']).name)
        path = cached if cached.exists() else vm.safe(Path(row['path']))
        raw[role] = vm_runtime.verified_bytes(path, row)
        sources[role] = str(path)
    descriptor = json.loads(raw['descriptor'])
    if (descriptor.get('interface-types') != ['uefi']
            or descriptor.get('mapping') != dict(device='flash', mode='split',
                executable=dict(filename=PATHS['code'], format='raw'),
                **{'nvram-template':dict(filename=PATHS['variables'], format='raw')})
            or not {'secure-boot', 'enrolled-keys', 'requires-smm'} <= set(descriptor.get('features', []))
            or descriptor.get('targets') != [dict(architecture='x86_64', machines=['pc-q35-*'])]):
        raise ValueError('The pinned OVMF descriptor must require SMM and enrolled Secure Boot keys')
    return spec, raw, sources


def prepare(root, cache, directory):
    directory = vm.safe(directory)
    info = directory.stat()
    if info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('OVMF copies require this account\'s private run directory')
    spec, raw, sources = input_bytes(root, cache)
    result = dict(directory=str(directory), sources=sources, specification=spec, source_reference=spec['source_reference'],
                  code_sha256=spec['files']['code']['sha256'])
    for role, filename, mode in (('code', 'firmware-code.fd', 0o400), ('variables', 'firmware-vars.fd', 0o600)):
        path = vm.safe(directory / filename)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(raw[role])
            stream.flush()
            os.fsync(stream.fileno())
        result[role] = str(path)
    return result


def configure(command, firmware):
    result = list(command)
    if result.count('-machine') != 1 or any(value in result for value in ('-bios', '-pflash', '-drive')):
        raise ValueError('OVMF requires the isolated QEMU blockdev command')
    index = result.index('-machine') + 1
    if not result[index].startswith('q35,') or 'smm=' in result[index] or 'pflash' in result[index]:
        raise ValueError('OVMF requires the reviewed q35 machine without previous firmware')
    directory = vm.safe(Path(firmware['directory']))
    for role, name in (('code', 'firmware-code.fd'), ('variables', 'firmware-vars.fd')):
        if Path(firmware[role]) != directory / name:
            raise ValueError('Only private OVMF copies may be mapped to QEMU')
        vm.safe(Path(firmware[role]))
    result[index] += ',smm=on,pflash0=fwcode,pflash1=fwvars'
    result += ['-global', 'driver=cfi.pflash01,property=secure,value=on']
    for role, node, readonly in (('code', 'fwcode', True), ('variables', 'fwvars', False)):
        result += ['-blockdev', json.dumps({'driver':'raw', 'node-name':node, 'read-only':readonly,
            'file':{'driver':'file', 'filename':firmware[role]}})]
    return result


def verify_unchanged(root, cache, firmware):
    spec = specification(root)
    if firmware['specification'] != spec or set(firmware['sources']) != set(PATHS):
        raise ValueError('OVMF specification or recorded source set changed')
    # Verify the sources actually consumed, even if another valid copy appears later.
    for role, row in spec['files'].items():
        path = Path(firmware['sources'][role])
        if path not in (Path(row['path']), cache / 'firmware' / Path(row['path']).name):
            raise ValueError('Unapproved recorded OVMF source')
        vm_runtime.verified_bytes(path, row)
    path = vm.safe(Path(firmware['code']))
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != firmware['code_sha256']:
            raise ValueError('Read-only disposable firmware code changed')
