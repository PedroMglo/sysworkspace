"""Offline RPM bundle fixtures shared by fixed scenarios in the guarded test VM.

DNF retains package management. This helper preserves a complete guest baseline
and delegates signature/header checks; it has no host or general installer CLI.
"""
import json
import os
from pathlib import Path
import re
import stat
import tempfile

import vm_common as vm
import vm_runtime as runtime

PACKAGE = re.compile(r'[A-Za-z0-9][A-Za-z0-9+_.-]{0,199}\Z')
EVRA = re.compile(r'[0-9]+:[A-Za-z0-9._+~^%-]+\.[A-Za-z0-9_()]+\Z')


def records(text):
    if not isinstance(text, str) or len(text) > 512 * 1024:
        raise ValueError('Unsupported guest RPM inventory')
    rows = text.splitlines()
    if len(rows) > 4096 or len(set(rows)) != len(rows):
        raise ValueError('Ambiguous guest RPM inventory')
    for row in rows:
        fields = row.split('\t')
        if len(fields) != 2 or not PACKAGE.fullmatch(fields[0]) or not EVRA.fullmatch(fields[1]):
            raise ValueError('Malformed guest RPM identity')
    return sorted(rows)


def inventory(guest):
    return records(guest.execute(['/usr/bin/rpm', *runtime.RPM_OPTIONS, '-qa', '--qf',
                                  '%{NAME}\t%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\n']))


def expected(value):
    return value['name'] + '\t' + value['evra']


def artifact_identity(path, value, execute):
    identity = execute(['/usr/bin/rpm', *runtime.RPM_OPTIONS, '-qp', '--qf',
                        '%{NAME}\t%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\n', '--', str(path)])
    if identity.strip() != expected(value):
        raise ValueError('Guest RPM identity differs from its pinned scope')


def protect(before):
    names = ','.join(sorted({row.split('\t')[0] for row in before}))
    if not names or len(names) > 65536:
        raise ValueError('Unsupported guest package protection scope')
    return '--setopt=protected_packages=' + names


def unchanged_base(data, current):
    before, present = set(data['before']), set(current)
    if not before <= present or not present <= before | set(data['added']):
        raise ValueError('Guest RPM inventory changed independently; preserve and review')


def prepare(api, root, cache, download=False):
    values = api.packages(root)
    signer = vm.environment()['signer_fingerprint']
    directory = vm.safe(cache / api.CACHE)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    result = []
    for value in values:
        path = vm.safe(directory / value['filename'])
        if download:
            vm.fetch(value['url'], path, value['size'])
        if not path.exists():
            raise ValueError('Pinned guest bundle RPM missing; use --fetch')
        runtime.verified_bytes(path, value)
        runtime.signature(path, signer, vm.run)
        api.artifact_identity(path, value, vm.run)
        result.append((value, path))
    return result


def checkpoint(api, run_id, values):
    if not api.JOURNAL.exists():
        return None
    vm.safe(api.JOURNAL)
    info = api.JOURNAL.stat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != 0o600 or info.st_size > 1024 * 1024):
        raise ValueError('Unsafe guest package checkpoint')
    data = json.loads(api.JOURNAL.read_text())
    if (not isinstance(data, dict) or set(data) != {'schema', 'run_id', 'phase', 'before', 'added', 'specs'}
            or type(data['schema']) is not int or data['schema'] != 1 or data['run_id'] != run_id
            or data['phase'] not in ('prepared', 'installed', 'rolled-back') or data['specs'] != values
            or not isinstance(data['before'], list) or not data['before']
            or any(not isinstance(row, str) for row in data['before'])
            or api.records('\n'.join(data['before'])) != data['before']
            or data['added'] != sorted(api.expected(v) for v in values if api.expected(v) not in data['before'])):
        raise ValueError('Guest package checkpoint differs')
    for value in values:
        providers = [row for row in data['before'] if row.startswith(value['name'] + '\t')]
        if providers and providers != [api.expected(value)]:
            raise ValueError('Guest checkpoint contains a different prerequisite version')
    return data


def save(api, data):
    vm.write_private(api.JOURNAL, json.dumps(data, indent=2) + '\n')


def install(api, run_id):
    import vm_guest as guest
    guest.guard(run_id, root_phase=True)  # Before package, checkpoint or RPM reads.
    values = api.packages(guest.ROOT)
    data = api.checkpoint(run_id, values)
    current = api.inventory(guest)
    if data is None:
        for value in values:
            providers = [row for row in current if row.startswith(value['name'] + '\t')]
            if providers and providers != [api.expected(value)]:
                raise ValueError('Guest prerequisite already has a different version; no upgrade is allowed')
        data = dict(schema=1, run_id=run_id, phase='prepared', before=current,
                    added=sorted(api.expected(v) for v in values if api.expected(v) not in current), specs=values)
        if not current:
            raise ValueError('Guest package baseline is unavailable')
    elif data['phase'] == 'rolled-back':
        raise ValueError('Guest package exercise already recovered; use a fresh guest')
    api.unchanged_base(data, current)
    wanted = sorted(set(data['before']) | set(data['added']))
    changed = current != wanted
    if data['phase'] == 'installed' and changed:
        raise ValueError('Installed guest bundle prerequisites changed; preserve and review')
    if data['phase'] != 'installed':
        # Snapshot and verify the complete bundle BEFORE a DNF transaction. Trust
        # was imported by the existing signed shared-runtime bootstrap, in guest.
        with tempfile.TemporaryDirectory(prefix='sysworkspace-guest-bundle-rpms-') as temporary:
            snapshots = []
            for value in values:
                source = guest.ROOT / ('local/' + api.STAGING) / value['filename']
                raw = runtime.verified_bytes(source, value)
                snapshot = Path(temporary) / value['filename']
                snapshot.write_bytes(raw)
                snapshot.chmod(0o600)
                runtime.signature(snapshot, vm.environment()['signer_fingerprint'], guest.execute)
                api.artifact_identity(snapshot, value, guest.execute)
                snapshots.append(str(snapshot))
            api.save(data)
            if changed:
                guest.guard(run_id, root_phase=True)
                guest.execute(['/usr/bin/dnf', '--assumeyes', '--disablerepo=*',
                    '--setopt=localpkg_gpgcheck=1', '--setopt=install_weak_deps=False',
                    api.protect(data['before']), 'install', *snapshots])
            if api.inventory(guest) != wanted:
                raise ValueError('Unexpected guest RPM transaction result; preserve the checkpoint')
        data['phase'] = 'installed'
        api.save(data)
    return dict(changed=changed, offline_local_packages=True, existing_packages_protected=True,
                packages=[dict(name=v['name'], evra=v['evra'], sha256=v['sha256'], signature_verified=True)
                          for v in values], added_packages=[row.split('\t')[0] for row in data['added']])


def rollback(api, run_id):
    import vm_guest as guest
    guest.guard(run_id, root_phase=True)
    values = api.packages(guest.ROOT)
    data = api.checkpoint(run_id, values)
    if data is None:
        raise ValueError('No guest prerequisite checkpoint')
    current = api.inventory(guest)
    api.unchanged_base(data, current)
    if data['phase'] == 'rolled-back':
        if current != data['before']:
            raise ValueError('Guest packages changed after recovery; preserve and review')
        return dict(original_package_inventory_restored=True, removed_only_added_packages=[],
                    staged_artifacts_removed=True, host_packages_changed=False)
    remove = [row.split('\t')[0] for row in data['added'] if row in current]
    if remove:
        guest.guard(run_id, root_phase=True)
        guest.execute(['/usr/bin/dnf', '--assumeyes', '--disablerepo=*',
            '--setopt=clean_requirements_on_remove=False', api.protect(data['before']), 'remove', *remove])
    if api.inventory(guest) != data['before']:
        raise ValueError('Guest package baseline was not restored')
    for value in values:
        source = vm.safe(guest.ROOT / ('local/' + api.STAGING) / value['filename'])
        source.unlink(missing_ok=True)
    data['phase'] = 'rolled-back'
    api.save(data)
    return dict(original_package_inventory_restored=True, removed_only_added_packages=remove,
                staged_artifacts_removed=True, host_packages_changed=False)
