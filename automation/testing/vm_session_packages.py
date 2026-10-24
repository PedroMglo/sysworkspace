"""Pinned real desktop artifacts: validate/prepare only; no package installation."""
import json
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit

import vm_common as vm
import vm_runtime as runtime
import vm_guest_packages as bundle

CACHE = 'session'
STAGING = 'session-rpms'
AUTHORITIES = ('avengemedia/danklinux', 'lionheartp/Hyprland')
FIELDS = {'name', 'evra', 'filename', 'url', 'size', 'sha256', 'authority'}


def specification(root=vm.ROOT):
    data = json.loads(vm.safe(root / 'automation/testing/session-packages.json').read_text())
    if (not isinstance(data, dict) or set(data) != {'schema', 'scope', 'copr_authorities', 'packages', 'replacements', 'rollback_packages'}
            or type(data['schema']) is not int or data['schema'] != 1 or data['scope'] != 'disposable-session-bootstrap'
            or not isinstance(data['copr_authorities'], dict) or set(data['copr_authorities']) != set(AUTHORITIES)):
        raise ValueError('Unsupported session artifact specification')
    for provider, definition in data['copr_authorities'].items():
        if not isinstance(definition, dict) or not isinstance(definition.get('key'), dict):
            raise ValueError('Invalid session signing authority')
        key = definition.get('key', {})
        source = 'automation/testing/keys/' + provider.replace('/', '-') + '.asc'
        if (set(definition) != {'repository', 'key'} or definition['repository'] != 'copr:copr.fedorainfracloud.org:' + provider.replace('/', ':')
                or set(key) != {'source', 'url', 'size', 'sha256', 'fingerprint'} or key['source'] != source
                or key['url'] != 'https://download.copr.fedorainfracloud.org/results/' + provider + '/pubkey.gpg'
                or not isinstance(key['fingerprint'], str) or not re.fullmatch('[0-9A-F]{40}', key['fingerprint'])
                or type(key['size']) is not int or not 1 <= key['size'] <= 32768
                or not isinstance(key['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', key['sha256'])):
            raise ValueError('Unpinned session signing authority')
    if (not isinstance(data['packages'], list) or not 1 <= len(data['packages']) <= 512
            or not isinstance(data['rollback_packages'], list) or len(data['rollback_packages']) != 1):
        raise ValueError('Unsupported session artifact set')
    names = set()
    for row in [*data['packages'], *data['rollback_packages']]:
        if (not isinstance(row, dict) or set(row) != FIELDS or not isinstance(row['name'], str)
                or not bundle.PACKAGE.fullmatch(row['name']) or not isinstance(row['evra'], str)
                or not bundle.EVRA.fullmatch(row['evra']) or not row['evra'].endswith(('.x86_64', '.noarch'))
                or row['filename'] != row['name'] + '-' + row['evra'].split(':', 1)[1] + '.rpm'
                or type(row['size']) is not int or not 1 <= row['size'] <= 256 * 1024**2
                or not isinstance(row['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', row['sha256'])
                or row['authority'] not in ('fedora44', *AUTHORITIES) or not isinstance(row['url'], str)):
            raise ValueError('Unpinned session RPM')
        url = urlsplit(row['url'])
        if url.query or url.fragment or url.username or url.password or url.port or '..' in Path(url.path).parts:
            raise ValueError('Session RPM URL has credentials or unexpected routing')
        if row['authority'] == 'fedora44':
            bases = ('https://dl.fedoraproject.org/pub/fedora/linux/releases/44/Everything/x86_64/os/Packages/',
                     'https://dl.fedoraproject.org/pub/fedora/linux/updates/44/Everything/x86_64/Packages/')
            if row['url'] not in [base + row['name'][0].lower() + '/' + row['filename'] for base in bases]:
                raise ValueError('Unexpected Fedora session RPM URL')
        elif not (row['url'].startswith('https://download.copr.fedorainfracloud.org/results/' + row['authority'] + '/fedora-44-x86_64/')
                  and Path(url.path).name == row['filename']):
            raise ValueError('Session RPM is outside its signing provider')
    for row in data['packages']:
        if row['name'] in names:
            raise ValueError('Duplicate session package')
        names.add(row['name'])
    if not {'gdm', 'greetd', 'greetd-selinux', 'dms-greeter', 'hyprland', 'quickshell', 'lua', 'mesa-dri-drivers'} <= names:
        raise ValueError('Missing real greeter stack prerequisite')
    replacement = data['replacements']
    if (not isinstance(replacement, list) or len(replacement) != 1 or not isinstance(replacement[0], dict)
            or set(replacement[0]) != {'name', 'before', 'after'} or replacement[0]['name'] != 'libstdc++'):
        raise ValueError('Only the explicit session C++ baseline replacement is supported')
    old, new = data['rollback_packages'][0], next((r for r in data['packages'] if r['name'] == 'libstdc++'), None)
    if (new is None or old['name'] != 'libstdc++' or old['authority'] != 'fedora44' or new['authority'] != 'fedora44'
            or old['evra'] == new['evra'] or replacement[0] != dict(name='libstdc++', before=old['evra'], after=new['evra'])):
        raise ValueError('Session replacement and rollback artifacts differ')
    return data


def packages(root=vm.ROOT):
    data = specification(root)
    return [*data['packages'], *data['rollback_packages']]


def signature_blocks(output):
    result, current = {}, None
    for line in output.splitlines():
        if line.endswith('.rpm:'):
            current = Path(line[:-1]).name
            if current in result:
                raise ValueError('Duplicate RPM signature output')
            result[current] = []
        elif current:
            result[current].append(line)
    return result


def prepare(root, cache, download=False):
    data = specification(root)
    values = [*data['packages'], *data['rollback_packages']]
    directory = vm.safe(cache / CACHE)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    result = []
    for value in values:
        path = vm.safe(directory / value['filename'])
        if download:
            vm.fetch(value['url'], path, value['size'])
        if not path.exists():
            raise ValueError('Pinned session RPM missing; use explicit fetch')
        runtime.verified_bytes(path, value)
        result.append((value, path))
    verify(root, result, vm.run)
    return result


def verify(root, result, execute):
    """Same byte/identity/signer checks on host cache or root-owned guest snapshots."""
    data, environment = specification(root), vm.environment()
    values = [*data['packages'], *data['rollback_packages']]
    if [value for value, _ in result] != values:
        raise ValueError('Session verification requires the complete ordered artifact set')
    for value, path in result:
        runtime.verified_bytes(path, value)
    with tempfile.TemporaryDirectory(prefix='sysworkspace-session-public-trust-') as temporary:
        temporary = Path(temporary)
        database = temporary / 'rpmdb'
        database.mkdir(mode=0o700)
        keys = [dict(source=environment['certificate_source'], size=(root / environment['certificate_source']).stat().st_size,
                     sha256=environment['certificate_sha256'])]
        keys += [definition['key'] for definition in data['copr_authorities'].values()]
        snapshots = []
        for index, key in enumerate(keys):
            target = temporary / (str(index) + '.asc')
            target.write_bytes(runtime.verified_bytes(vm.safe(root / key['source']), key))
            target.chmod(0o600)
            snapshots.append(str(target))
        command = ['/usr/bin/rpmkeys', *runtime.RPM_OPTIONS, '--dbpath', str(database)]
        execute([*command, '--import', *snapshots])  # Public keys, private ephemeral DB only; never host trust.
        signatures = signature_blocks(execute([*command, '--checksig', '--verbose', *[str(p) for _, p in result]]))
        if set(signatures) != {v['filename'] for v in values}:
            raise ValueError('Missing session RPM signature result')
        for value in values:
            fingerprint = (environment['signer_fingerprint'] if value['authority'] == 'fedora44'
                           else data['copr_authorities'][value['authority']]['key']['fingerprint'])
            if not any('key fingerprint: ' + fingerprint.lower() + ': OK' in line for line in signatures[value['filename']]):
                raise ValueError('Session RPM signer differs: ' + value['name'])
        headers = execute(['/usr/bin/rpm', *runtime.RPM_OPTIONS, '-qp', '--qf',
                          '%{NAME}\t%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\n', '--', *[str(p) for _, p in result]])
        if headers.splitlines() != [v['name'] + '\t' + v['evra'] for v in values]:
            raise ValueError('Session RPM headers differ from their pinned identities')
