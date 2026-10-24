"""Public, signed Docker parser fixture; no host executable or package install."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import vm_common as vm
import vm_runtime as runtime

ARTIFACT = 'docker-test-parser'
PROXY_ARTIFACT = 'docker-test-proxy'
ARTIFACTS = {'member': ARTIFACT, 'proxy': PROXY_ARTIFACT}
CACHE = 'docker-parser'
FINGERPRINT = '060A61C51B558A7F742B77AAC52FEB6B621E9F35'


def specification(root):
    data = json.loads(vm.safe(root / 'automation/testing/docker-parser.json').read_text())
    if (not isinstance(data, dict) or set(data) != {'schema', 'package', 'key', 'member', 'proxy'}
            or type(data['schema']) is not int or data['schema'] != 1):
        raise ValueError('Unsupported Docker parser fixture specification')
    package, key, member, proxy = (data[k] for k in ('package', 'key', 'member', 'proxy'))
    if not all(isinstance(value, dict) for value in (package, key, member, proxy)):
        raise ValueError('Unsupported Docker parser artifact fields')
    if (set(package) != {'name', 'evra', 'filename', 'url', 'size', 'sha256'}
            or package['name'] != 'docker-ce'
            or not isinstance(package['evra'], str)
            or not re.fullmatch(r'3:[0-9]+\.[0-9]+\.[0-9]+-[0-9]+\.fc44\.x86_64', package['evra'])
            or package['filename'] != 'docker-ce-' + package['evra'][2:] + '.rpm'
            or package['url'] != 'https://download.docker.com/linux/fedora/44/x86_64/stable/Packages/' + package['filename']
            or set(key) != {'filename', 'url', 'size', 'sha256', 'fingerprint'}
            or key['filename'] != 'docker-fedora.asc' or key['url'] != 'https://download.docker.com/linux/fedora/gpg'
            or key['fingerprint'] != FINGERPRINT
            or set(member) != {'path', 'size', 'sha256'} or member['path'] != '/usr/bin/dockerd'
            or set(proxy) != {'path', 'size', 'sha256'} or proxy['path'] != '/usr/bin/docker-proxy'):
        raise ValueError('Unpinned Docker parser package, key or member')
    for value, limit in ((package, 64 * 1024**2), (key, 32768), (member, 128 * 1024**2), (proxy, 16 * 1024**2)):
        if (type(value['size']) is not int or not 1 <= value['size'] <= limit
                or not isinstance(value['sha256'], str)
                or not re.fullmatch('[0-9a-f]{64}', value['sha256'])):
            raise ValueError('Unsupported Docker parser artifact size or hash')
    return data


def signed_member(package, key, spec, directory):
    """Trust only the pinned public key in an ephemeral RPM database."""
    database = directory / 'rpmdb'
    database.mkdir(mode=0o700)
    command = ['/usr/bin/rpmkeys', *runtime.RPM_OPTIONS, '--dbpath', str(database)]
    vm.run([*command, '--import', str(key)])
    text = vm.run([*command, '--checksig', '--verbose', str(package)])
    if 'key fingerprint: ' + FINGERPRINT.lower() + ': OK' not in text:
        raise ValueError('Docker parser package signature differs from its reviewed signer')
    text = vm.run(['/usr/bin/rpm', *runtime.RPM_OPTIONS, '-qp', '--qf',
        '%{NAME}\n%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\n%{FILEDIGESTALGO}\n'
        '[%{FILENAMES}\t%{FILESIZES}\t%{FILEMODES:octal}\t%{FILEDIGESTS}\n]', '--', str(package)])
    rows = text.splitlines()
    if len(text) > 512 * 1024 or rows[:3] != ['docker-ce', spec['package']['evra'], '8']:
        raise ValueError('Signed Docker parser member identity or attributes differ')
    for member in (spec['member'], spec['proxy']):
        selected = [row for row in rows[3:] if row.split('\t')[0] == member['path']]
        if selected != [f"{member['path']}\t{member['size']}\t100755\t{member['sha256']}"]:
            raise ValueError('Signed Docker parser member identity or attributes differ')


def extract(package, target, directory, size, member):
    """Native cpio streams only this member to a private file, never extracts paths."""
    environment = dict(PATH='/usr/bin', HOME=str(directory), LC_ALL='C')
    child = subprocess.Popen(['/usr/bin/rpm2cpio', str(package)], stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, cwd=directory, env=environment)
    try:
        with target.open('xb') as stream:
            os.chmod(target, 0o600)
            result = subprocess.run(['/usr/bin/prlimit', '--fsize=' + str(size) + ':' + str(size), '--',
                '/usr/bin/cpio', '--extract', '--to-stdout', '--quiet',
                '--no-absolute-filenames', '.' + member], stdin=child.stdout, stdout=stream,
                stderr=subprocess.DEVNULL, timeout=30, cwd=directory, env=environment, check=False)
        child.stdout.close()
        if child.wait(timeout=10) != 0 or result.returncode:
            raise ValueError('Public Docker parser member extraction failed')
    finally:
        if child.stdout is not None:
            child.stdout.close()
        if child.poll() is None:
            child.kill()
            child.wait(timeout=10)


def prepare(root, cache, download=False):
    from sys import path as module_path
    module_path.insert(0, str(root / 'scripts'))
    from workstation_core.artifact_review import snapshot
    spec = specification(root)
    directory = vm.safe(cache / CACHE)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    paths = {}
    for role in ('package', 'key'):
        value = spec[role]
        path = vm.safe(directory / value['filename'])
        if download:
            vm.fetch(value['url'], path, value['size'])
        if not path.exists():
            raise ValueError('Pinned Docker parser RPM/key missing; use --fetch')
        runtime.verified_bytes(path, value)
        paths[role] = path
    with tempfile.TemporaryDirectory(prefix='sysworkspace-docker-parser-') as temporary:
        temporary = Path(temporary)
        inputs = {}
        for role in ('package', 'key'):
            target = temporary / spec[role]['filename']
            snapshot(paths[role], target, size=spec[role]['size'], sha256=spec[role]['sha256'])
            inputs[role] = target
        signed_member(inputs['package'], inputs['key'], spec, temporary)
        result = {}
        for role, filename in ARTIFACTS.items():
            member = spec[role]
            target = vm.safe(directory / filename)
            if target.exists():
                runtime.verified_bytes(target, member)
            else:
                extracted = temporary / filename
                extract(inputs['package'], extracted, temporary, member['size'], member['path'])
                runtime.verified_bytes(extracted, member)
                snapshot(extracted, target, size=member['size'], sha256=member['sha256'])
            result[role] = target
    return result
