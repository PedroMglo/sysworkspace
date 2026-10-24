"""Pinned Fedora test-runtime RPMs; only the guarded disposable guest installs."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile

import vm_common as vm

RPM_OPTIONS = ['--noplugins', '--rcfile', '/usr/lib/rpm/rpmrc', '--macros', '/usr/lib/rpm/macros']


def packages(root=vm.ROOT):
    data = json.loads(vm.safe(root / 'automation/testing/runtime-packages.json').read_text())
    if (not isinstance(data, dict) or set(data) != {'schema', 'packages'}
            or type(data['schema']) is not int or data['schema'] != 1
            or not isinstance(data['packages'], list) or not 1 <= len(data['packages']) <= 8):
        raise ValueError('Invalid disposable runtime package manifest')
    names = set()
    for value in data['packages']:
        if not isinstance(value, dict) or set(value) != {'name', 'evra', 'filename', 'url', 'size', 'sha256'}:
            raise ValueError('Invalid disposable runtime package fields')
        if (not isinstance(value['name'], str) or not re.fullmatch(r'python3-[a-z0-9-]+', value['name'])
                or value['name'] in names or not isinstance(value['evra'], str)
                or not re.fullmatch(r'0:[0-9A-Za-z._+-]+\.noarch', value['evra'])
                or value['filename'] != value['name'] + '-' + value['evra'][2:] + '.rpm'
                or value['url'] != 'https://dl.fedoraproject.org/pub/fedora/linux/releases/44/Everything/x86_64/os/Packages/'
                                  + value['name'][0] + '/' + value['filename']
                or type(value['size']) is not int or not 1 <= value['size'] <= 10 * 1024 * 1024
                or not isinstance(value['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', value['sha256'])):
            raise ValueError('Unpinned or unsupported disposable runtime RPM')
        names.add(value['name'])
    return data['packages']


def verified_bytes(path, spec):
    vm.safe(path)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size != spec['size']:
            raise ValueError('Runtime RPM type or size differs')
        raw = stream.read(spec['size'] + 1)
    if len(raw) != spec['size'] or hashlib.sha256(raw).hexdigest() != spec['sha256']:
        raise ValueError('Runtime RPM hash differs')
    return raw


def signature(path, fingerprint, execute):
    # Existing host trust is read-only; no host key import or RPM transaction.
    result = execute(['/usr/bin/rpmkeys', *RPM_OPTIONS, '--checksig', '--verbose', str(path)])
    if 'key fingerprint: ' + fingerprint.lower() + ': OK' not in result:
        raise ValueError('Expected Fedora runtime RPM signature was not verified')


def prepare(root, cache, download=False):
    values = packages(root)
    spec = vm.environment()
    directory = vm.safe(cache / 'runtime')
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    result = []
    for value in values:
        path = vm.safe(directory / value['filename'])
        if download:
            vm.fetch(value['url'], path, value['size'])
        if not path.exists():
            raise ValueError('Pinned VM runtime RPM missing; use --fetch')
        verified_bytes(path, value)
        signature(path, spec['signer_fingerprint'], vm.run)
        result.append((value, path))
    return result


def install(run_id):
    import vm_guest as guest
    guest.guard(run_id, root_phase=True)  # Before any reads, RPM database or DNF.
    root = guest.ROOT
    spec = vm.environment()
    installed = []
    for value in packages(root):
        source = root / 'local/runtime' / value['filename']
        raw = verified_bytes(source, value)
        with tempfile.TemporaryDirectory(prefix='sysworkspace-guest-runtime-') as temporary:
            snapshot = Path(temporary) / 'artifact.rpm'
            snapshot.write_bytes(raw)
            snapshot.chmod(0o600)
            certificate = root / spec['certificate_source']
            guest.execute(['/usr/bin/rpmkeys', *RPM_OPTIONS, '--import', str(certificate)])
            signature(snapshot, spec['signer_fingerprint'], guest.execute)
            guest.execute(['/usr/bin/dnf', '--assumeyes', '--disablerepo=*',
                           '--setopt=localpkg_gpgcheck=1', 'install', str(snapshot)])
        have = guest.execute(['/usr/bin/rpm', *RPM_OPTIONS, '-q', '--qf',
                              '%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}', value['name']]).strip()
        if have != value['evra']:
            raise ValueError('Disposable runtime package version differs after install')
        installed.append(dict(name=value['name'], evra=have, sha256=value['sha256'], signature_verified=True))
        source.unlink()
    version = guest.execute(['/usr/bin/python3', '-I', '-c', 'import tomlkit; print(tomlkit.__version__)']).strip()
    return dict(runtime_packages=installed, tomlkit_version=version, offline_local_packages=True,
                scope='Guarded Fedora44 guest only; public pinned RPMs; no host package or trust changes')
