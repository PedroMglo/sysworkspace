"""Guarded real desktop bootstrap; native DNF store/replay and exact recovery."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess

import vm_common as vm
import vm_guest as guest
import vm_guest_packages as bundle
import vm_runtime as runtime
import vm_session_packages as artifacts

DIRECTORY = Path('/var/lib/sysworkspace-rebuild/session-bootstrap')
JOURNAL = DIRECTORY / 'checkpoint.json'
STATES = ('prepared', 'installed', 'restoring', 'rolled-back')


def execute(run_id, argv):
    guest.guard(run_id, root_phase=True)
    result = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                            timeout=900, env=dict(os.environ, LC_ALL='C'))
    if result.returncode:
        raise ValueError('Guest session command failed: ' + Path(argv[0]).name + '\n' + result.stdout[-2500:] + result.stderr[-2500:])
    return result.stdout


def keys(run):
    rows = run(['/usr/bin/rpmkeys', *runtime.RPM_OPTIONS, '--list']).splitlines()
    values = [line.split()[0].upper() for line in rows]
    if len(set(values)) != len(values) or not values or any(not re.fullmatch('[0-9A-F]{40}|[0-9A-F]{64}', v) for v in values):
        raise ValueError('Unexpected guest public-key inventory')
    return sorted(values)


def inventory():
    # RPM also exposes keyring entries as virtual gpg-pubkey package headers.
    # Trust has its own complete fingerprint baseline; keep real RPMs separate.
    return [row for row in bundle.inventory(guest) if row.split('\t', 1)[0] != 'gpg-pubkey']


def layout(spec, before):
    """No replacements except the explicit C++ pair; full remaining baseline preserved."""
    if bundle.records('\n'.join(before)) != before or not before:
        raise ValueError('Invalid session package baseline')
    change, = spec['replacements']
    old, new = change['name'] + '\t' + change['before'], change['name'] + '\t' + change['after']
    if [row for row in before if row.startswith(change['name'] + '\t')] != [old]:
        raise ValueError('Session C++ baseline differs; no automatic adoption/upgrade')
    added = []
    for value in spec['packages']:
        existing = [row for row in before if row.startswith(value['name'] + '\t')]
        if not existing:
            added.append(bundle.expected(value))
        elif value['name'] != change['name'] and existing != [bundle.expected(value)]:
            raise ValueError('An undeclared session baseline replacement is required')
    return sorted(added), old, new


def consistent(data, current, present_keys):
    unchanged = set(data['before']) - {data['old']}
    current = set(current)
    if (not unchanged <= current or not current <= set(data['before']) | set(data['added']) | {data['new']}
            or len(current & {data['old'], data['new']}) != 1
            or not set(data['keys_before']) <= set(present_keys)
            or not set(present_keys) <= set(data['keys_before']) | set(data['keys_added'])):
        raise ValueError('Guest packages/trust changed independently; preserve the checkpoint')


def save(data):
    vm.write_private(JOURNAL, json.dumps(data, indent=2) + '\n')


def private_directory(path):
    vm.safe(path)
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o700:
        raise ValueError('Expected a private root-owned session bootstrap directory')


def checkpoint(run_id, spec):
    if not os.path.lexists(JOURNAL):
        return None
    info = vm.safe(JOURNAL).lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o600 or info.st_size > 1024**2:
        raise ValueError('Untrusted session bootstrap checkpoint')
    data = json.loads(JOURNAL.read_text())
    digest = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
    if (not isinstance(data, dict) or set(data) != {'schema', 'run_id', 'phase', 'spec_sha256', 'before', 'added', 'old', 'new', 'keys_before', 'keys_added'}
            or data['schema'] != 1 or data['run_id'] != run_id or data['phase'] not in STATES or data['spec_sha256'] != digest):
        raise ValueError('Session bootstrap checkpoint identity differs')
    added, old, new = layout(spec, data['before'])
    if (data['added'], data['old'], data['new']) != (added, old, new):
        raise ValueError('Session checkpoint scope differs')
    wanted_keys = {d['key']['fingerprint'] for d in spec['copr_authorities'].values()}
    if (data['keys_before'] != sorted(set(data['keys_before']))
            or any(not re.fullmatch('[0-9A-F]{40}|[0-9A-F]{64}', k) for k in data['keys_before'])
            or data['keys_added'] != sorted(wanted_keys - set(data['keys_before']))):
        raise ValueError('Session checkpoint trust scope differs')
    return data


def snapshots(run_id, spec, run):
    private_directory(DIRECTORY / 'artifacts')
    pairs = []
    for value in [*spec['packages'], *spec['rollback_packages']]:
        target = DIRECTORY / 'artifacts' / value['filename']
        if not os.path.lexists(target):
            body = runtime.verified_bytes(guest.ROOT / 'local' / artifacts.STAGING / value['filename'], value)
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(body)
                stream.flush()
                os.fsync(stream.fileno())
        info = vm.safe(target).lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o600:
            raise ValueError('Session RPM snapshot ownership differs')
        pairs.append((value, target))
    artifacts.verify(guest.ROOT, pairs, run)
    return pairs


def store_inputs(spec, pairs):
    # Native --store references ./packages but this DNF version does not copy
    # command-line local RPMs there. Supply the verified files without editing
    # the transaction JSON or replacing DNF's solver/replay semantics.
    directory = DIRECTORY / 'forward-plan' / 'packages'
    private_directory(directory.parent)
    private_directory(directory)
    result = []
    for value, source in pairs:
        if value in spec['packages']:
            runtime.verified_bytes(source, value)
            target = directory / value['filename']
            os.link(source, target, follow_symlinks=False)  # No replacement; root-owned snapshots, same private filesystem.
            result.append((value, target))
    return result


def install(run_id):
    guest.guard(run_id, root_phase=True)  # Before paths, metadata, trust or DNF.
    def run(argv):
        return execute(run_id, argv)
    if run(['getenforce']).strip() != 'Enforcing':
        raise ValueError('Session bootstrap requires Enforcing')
    spec = artifacts.specification(guest.ROOT)
    private_directory(DIRECTORY)
    data = checkpoint(run_id, spec)
    current, trust = inventory(), keys(run)
    if data is None:
        added, old, new = layout(spec, current)
        data = dict(schema=1, run_id=run_id, phase='prepared', spec_sha256=hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest(),
                    before=current, added=added, old=old, new=new, keys_before=trust,
                    keys_added=sorted({d['key']['fingerprint'] for d in spec['copr_authorities'].values()} - set(trust)))
        save(data)  # Before any guest trust or RPM transaction.
    if data['phase'] in ('restoring', 'rolled-back'):
        raise ValueError('Session bootstrap recovery started; use a fresh guest to install')
    consistent(data, current, trust)
    expected = sorted((set(data['before']) - {data['old']}) | set(data['added']) | {data['new']})
    if data['phase'] == 'installed':
        if current != expected or set(trust) != set(data['keys_before']) | set(data['keys_added']):
            raise ValueError('Installed session bootstrap changed independently')
        return dict(changed=False, packages=len(data['added']), explicit_cpp_replacement=True)
    pairs = snapshots(run_id, spec, run)
    for definition in spec['copr_authorities'].values():
        key = definition['key']
        if key['fingerprint'] not in trust:
            key_path = DIRECTORY / 'artifacts' / Path(key['source']).name
            if not os.path.lexists(key_path):
                key_path.write_bytes(runtime.verified_bytes(guest.ROOT / key['source'], key))
                key_path.chmod(0o600)
            runtime.verified_bytes(vm.safe(key_path), key)
            run(['/usr/bin/rpmkeys', *runtime.RPM_OPTIONS, '--import', str(key_path)])
    if set(keys(run)) != set(data['keys_before']) | set(data['keys_added']):
        raise ValueError('Unexpected trust result in session guest')
    plan = DIRECTORY / 'forward-plan'
    if plan.exists():
        raise ValueError('Stored session plan exists; recover before attempting another install')
    inputs = store_inputs(spec, pairs)
    forward = [str(path) for _, path in inputs]
    options = ['/usr/bin/dnf5', '--assumeyes', '--no-plugins', '--disablerepo=*', '--setopt=localpkg_gpgcheck=1',
               '--setopt=install_weak_deps=False', bundle.protect(data['before'])]
    output = run([*options, 'install', '--store=' + str(plan), *forward])
    vm.write_private(DIRECTORY / 'store-output.log', output)
    if inventory() != current:
        raise ValueError('DNF store unexpectedly changed packages')
    if not (plan / 'transaction.json').is_file():
        raise ValueError('DNF store did not produce a replayable transaction; inspect store-output.log')
    for value, path in inputs:
        runtime.verified_bytes(path, value)
    run([*options, 'replay', str(plan)])  # Strict native replay; no ignore/skip flags.
    if inventory() != expected:
        raise ValueError('Session DNF result differs; preserve checkpoint for recovery')
    data['phase'] = 'installed'
    save(data)
    return dict(changed=True, native_dnf_store_replay=True, offline_local_packages=True,
                packages=len(data['added']), explicit_cpp_replacement=True, other_baseline_versions_preserved=True,
                guest_public_keys_added=len(data['keys_added']), host_configuration_changed=False)


def rollback(run_id, *, interrupt_after_removal=False):
    guest.guard(run_id, root_phase=True)
    def run(argv):
        return execute(run_id, argv)
    if run(['getenforce']).strip() != 'Enforcing':
        raise ValueError('Session bootstrap recovery requires Enforcing')
    spec = artifacts.specification(guest.ROOT)
    data = checkpoint(run_id, spec)
    if data is None:
        raise ValueError('No session bootstrap checkpoint')
    current, trust = inventory(), keys(run)
    consistent(data, current, trust)
    if data['phase'] == 'rolled-back':
        if current != data['before'] or trust != data['keys_before']:
            raise ValueError('Session state changed after recovery')
        return dict(original_inventory_and_trust_restored=True)
    for unit in ('gdm.service', 'greetd.service'):
        if run(['systemctl', 'show', '--property=ActiveState', '--value', unit]).strip() not in ('inactive', 'failed'):
            raise ValueError('Stop the owned guest greeter consumers before package recovery')
    pairs = snapshots(run_id, spec, run)  # Includes the signed old C++ RPM before removals.
    data['phase'] = 'restoring'
    save(data)
    remove = [r.split('\t')[0] for r in data['added'] if r in current]
    options = ['/usr/bin/dnf5', '--assumeyes', '--no-plugins', '--disablerepo=*', '--setopt=localpkg_gpgcheck=1',
               '--setopt=clean_requirements_on_remove=False', bundle.protect(data['before'])]
    if remove:
        run([*options, 'remove', *remove])
    if interrupt_after_removal:
        os._exit(99)  # Only an identity-guarded test; completed remove, old-RPM/trust recovery still pending.
    if data['new'] in inventory():
        old = next(path for value, path in pairs if value in spec['rollback_packages'])
        run([*options, 'downgrade', str(old)])
    if inventory() != data['before']:
        raise ValueError('Session RPM baseline not recovered')
    for fingerprint in data['keys_added']:
        if fingerprint in keys(run):
            run(['/usr/bin/rpmkeys', *runtime.RPM_OPTIONS, '--delete', fingerprint])
    if keys(run) != data['keys_before']:
        raise ValueError('Guest public trust baseline not recovered')
    data['phase'] = 'rolled-back'
    save(data)
    return dict(original_inventory_and_trust_restored=True, removed_only_added_packages=len(remove),
                exact_cpp_downgrade=True, host_configuration_changed=False, rpm_scriptlet_state_fully_restored=False)
