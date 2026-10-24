"""Rebuild repository bootstrap in the disposable Fedora guest; never invoke DNF."""
import argparse
import base64
import io
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_guest as guest

SCENARIO = 'package-repositories'
FIXTURE_PATHS = ('/etc/yum.repos.d/sysworkspace-bootstrap-owned.repo',
                 '/etc/yum.repos.d/sysworkspace-bootstrap-foreign.repo')
PHASES = ('apply', 'rollback', 'verify', 'reboot', 'poweroff', 'interrupt-root', 'cleanup-root')
KEY_ALIAS = Path('/etc/pki/rpm-gpg/SYSWORKSPACE-BOOTSTRAP-ALIAS')
KEY_CANONICAL = KEY_ALIAS.with_name('SYSWORKSPACE-BOOTSTRAP-CANONICAL')
PHASES += ('key-alias-root',)
VARIANTS = ('base', 'chatgpt')


def policy(packages, bootstrap, variant='base'):
    manifest = packages.load()
    if variant not in VARIANTS:
        raise ValueError('Unknown repository VM variant')
    component_targets = {}
    if variant == 'chatgpt':
        from workstation_core import repository_sources
        group = manifest['grupos']['chatgpt']
        if (group.get('omissao') is not False or group.get('manual') is not True
                or group['pacotes'] != ['chatgpt'] or group.get('repos') != ['chatgpt.repo']):
            raise ValueError('ChatGPT VM requires the explicit opt-in package group')
        spec = repository_sources.declarations(guest.ROOT, manifest)['chatgpt.repo']
        if len(spec['keys']) != 1:
            raise ValueError('ChatGPT bootstrap proof requires its one reviewed public key')
        component_targets[spec['source']] = '/etc/yum.repos.d/chatgpt.repo'
        component_targets.update({path: '/etc/pki/rpm-gpg/' + name for name, path in spec['keys'].items()})
    commands, _ = packages.plan(manifest, ['chatgpt'] if variant == 'chatgpt' else ['rede'], False)
    commands = [command for command in commands if command[1] == 'install']
    if component_targets:
        commands = [c for c in commands if Path(c[-2]) in component_targets]
        if len(commands) != len(component_targets):
            raise ValueError('Component bootstrap commands do not cover the exact declared sources')
    directories = packages.package_directories(guest.ROOT, manifest)
    targets = []
    for command in commands:
        source = Path(command[-2])
        if component_targets:
            target = component_targets[source]
        else:
            kinds = [kind for kind, directory in directories.items() if source.parent == directory]
            if len(kinds) != 1:
                raise ValueError('Repository VM source is outside the declared package directories')
            target = ('/etc/pki/rpm-gpg/' if kinds[0] == 'keys' else '/etc/yum.repos.d/') + source.name
        if command[-1] != target:
            raise ValueError('Repository VM source/destination mapping changed')
        targets.append(target)
    links = bootstrap.key_links(guest.ROOT, manifest)
    payload = bootstrap.transaction(guest.ROOT, commands, key_links=links)
    if (payload['version'] != 3 or payload['groups'] != [SCENARIO] or payload['actions']
            or not 1 <= len(payload['files']) <= 32 or [f['path'] for f in payload['files']] != targets
            or any(f['install_policy'] != 'create-or-verify' or f['mode'] != '0o644'
                   or f['owner'] != 'root:root' or f.get('existing_key_link') != (
                       links.get(Path(f['path']).name) if f['path'].startswith('/etc/pki/rpm-gpg/') else None)
                   for f in payload['files'])):
        raise ValueError('Repository VM payload exceeds the file-only bootstrap contract')
    return payload


def fixture(bootstrap):
    import hashlib
    files = []
    for path, name in zip(FIXTURE_PATHS, ('owned', 'foreign')):
        data = ('[sysworkspace-bootstrap-' + name + ']\nname=Disposable recovery fixture\n'
                'baseurl=https://example.invalid/disabled\nenabled=0\ngpgcheck=1\n').encode()
        files.append(dict(path=path, group=SCENARIO, owner='root:root', mode='0o644',
            install_policy=bootstrap.POLICY, sha256=hashlib.sha256(data).hexdigest(),
            content_b64=base64.b64encode(data).decode()))
    return dict(version=3, user='fedora', groups=[SCENARIO], files=files, actions=[])


def alias_fixture(payload):
    original = next(f for f in payload['files'] if f['path'].startswith('/etc/pki/rpm-gpg/'))
    file = dict(original, path=str(KEY_ALIAS), existing_key_link=KEY_CANONICAL.name)
    return dict(version=3, user='fedora', groups=[SCENARIO], files=[file], actions=[])


def snapshot(sr, payload):
    return {f['path']: sr.bootstrap_state(sr.Env(), f['path'], f.get('existing_key_link')) for f in payload['files']}


def identities(sr, payload):
    return {f['path']: sr.publication_identity(Path(f['path'])) for f in payload['files']
            if os.path.lexists(f['path'])}


def verify_files(sr, payload):
    actual = snapshot(sr, payload)
    for f in payload['files']:
        state = actual[f['path']]
        if state['type'] == 'symlink':
            assert state['link'] == f['existing_key_link'] and state['uid'] == state['gid'] == 0
            state = state['key_target']
        assert state == dict(type='file', sha256=f['sha256'], mode=0o644, uid=0, gid=0)
        guest.execute(['matchpathcon', '-V', f['path']])
    assert guest.execute(['getenforce']).strip() == 'Enforcing'


def journal(sr):
    env = sr.Env()
    return sr.Transaction.load(env, env.p(sr.last(env)['dir']))


def apply_payload(command, payload, expected=0):
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json') as stream:
        json.dump(payload, stream)
        stream.flush()
        return guest.execute([*command, 'apply', stream.name], expected=expected)


def check(run_id, phase, variant='base'):
    guest.guard(run_id, root_phase=phase in ('interrupt-root', 'cleanup-root', 'key-alias-root'))
    if phase not in PHASES or variant not in VARIANTS:
        raise ValueError('Unknown repository VM phase')
    variant_args = [] if variant == 'base' else ['--variant', variant]
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import packages
    import system_root as sr
    from workstation_core import repository_bootstrap as bootstrap
    payload = policy(packages, bootstrap, variant)
    synthetic = fixture(bootstrap)
    command = ['sudo', '-n', sys.executable, '-I', str(guest.ROOT / 'scripts/system_root.py')]
    if phase == 'key-alias-root':
        assert not os.path.lexists(KEY_ALIAS) and not os.path.lexists(KEY_CANONICAL)
        key_payload = alias_fixture(payload)
        data = base64.b64decode(key_payload['files'][0]['content_b64'])
        descriptor = os.open(KEY_CANONICAL, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(data)
            os.fchmod(stream.fileno(), 0o644)
        KEY_ALIAS.symlink_to(KEY_CANONICAL.name)
        env = sr.Env(out=io.StringIO())
        for path in (KEY_ALIAS, KEY_CANONICAL):
            env.check(['restorecon', '-F', str(path)])
            guest.execute(['matchpathcon', '-V', str(path)])
        before = [sr.publication_identity(path) for path in (KEY_ALIAS, KEY_CANONICAL)]
        assert sr.apply(env, key_payload) == 0 and journal(sr).changed() == []
        assert [sr.publication_identity(path) for path in (KEY_ALIAS, KEY_CANONICAL)] == before
        KEY_CANONICAL.write_bytes(b'different public key fixture')
        rejected = False
        try:
            sr.apply(env, key_payload)
        except sr.StepError:
            rejected = True
        assert rejected
        KEY_CANONICAL.write_bytes(data)
        assert [sr.publication_identity(path) for path in (KEY_ALIAS, KEY_CANONICAL)] == before
        KEY_ALIAS.unlink()
        KEY_CANONICAL.unlink()
        return dict(reviewed_public_key_alias_preserved=True, canonical_hash_owner_mode_checked=True,
                    changed_canonical_key_refused=True, alias_fixture_labels_valid=True,
                    alias_fixture_cleanup_verified=True)
    if phase == 'interrupt-root':
        assert all(not os.path.lexists(path) for path in FIXTURE_PATHS)
        env = sr.Env(out=io.StringIO())
        link = os.link
        def interrupt(source, target, **kwargs):
            if str(target) != FIXTURE_PATHS[1]:
                return link(source, target, **kwargs)
            data = base64.b64decode(synthetic['files'][1]['content_b64'])
            descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
            with os.fdopen(descriptor, 'wb') as stream:
                stream.write(data)
                os.fchmod(stream.fileno(), 0o644)
                os.fsync(stream.fileno())
            env.check(['restorecon', '-F', str(target)])
            assert Path(source).exists() and Path(target).read_bytes() == data
            print(json.dumps(dict(owned_files_done=1, independent_identical_file_created=True,
                                  staged_publication_not_claimed=True)), flush=True)
            os._exit(99)
        sr.os.link = interrupt
        sr.apply(env, synthetic)
        raise ValueError('Controlled interruption did not occur')
    if phase == 'cleanup-root':
        state = json.loads(guest.STATE.read_text())
        assert state['run_id'] == run_id and state['scenario'] == SCENARIO and state.get('variant', 'base') == variant
        target = Path(FIXTURE_PATHS[1])
        assert sr.publication_identity(target) == state['foreign_identity']
        assert sr.bootstrap_state(sr.Env(), str(target))['sha256'] == synthetic['files'][1]['sha256']
        assert not os.path.lexists(FIXTURE_PATHS[0])
        target.unlink()
        return dict(independent_fixture_removed=True)
    if phase == 'apply':
        if guest.STATE.exists() or any(os.path.lexists(path) for path in FIXTURE_PATHS):
            raise ValueError('A fresh repository-bootstrap overlay is required')
        before = snapshot(sr, payload)
        original_identities = identities(sr, payload)
        apply_payload(command, payload)
        first = journal(sr)
        assert first.j['version'] == 3 and first.j['status'] == 'done' and first.j['actions'] == []
        verify_files(sr, payload)
        installed_identities = identities(sr, payload)
        assert all(installed_identities[path] == value for path, value in original_identities.items())
        alias_proof = json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)),
                                               run_id, 'key-alias-root', *variant_args]))
        assert all(alias_proof.values()) and len(alias_proof) == 5
        apply_payload(command, payload)
        assert journal(sr).changed() == [] and identities(sr, payload) == installed_identities
        guest.save(dict(run_id=run_id, scenario=SCENARIO, phase='applied', boot=guest.boot_id(),
            variant=variant,
            backup=str(first.dir), before=before, original_identities=original_identities,
            installed_identities=installed_identities))
        return dict(phase=phase, variant=variant, declared_files=len(payload['files']),
            files_created=sum(s['type'] == 'absent' for s in before.values()),
            preexisting_identical_preserved=len(original_identities), idempotent_same_inodes=True,
            root_owner_mode_verified=True, selinux_enforcing=True, selinux_labels_valid=True,
            journal_version=3, public_key_alias_preserved=True, changed_canonical_key_refused=True,
            dnf_invoked=False, key_import_or_service_actions=False)
    state = json.loads(guest.STATE.read_text())
    assert (state['run_id'] == run_id and state['scenario'] == SCENARIO and state['boot'] != guest.boot_id()
            and state.get('variant', 'base') == variant)
    if phase == 'rollback':
        assert state['phase'] == 'applied'
        verify_files(sr, payload)
        assert identities(sr, payload) == state['installed_identities']
        guest.execute([*command, 'rollback', state['backup']])
        assert snapshot(sr, payload) == state['before']
        assert identities(sr, payload) == state['original_identities']
        result = json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)),
                                         run_id, 'interrupt-root', *variant_args], expected=99))
        assert result == dict(owned_files_done=1, independent_identical_file_created=True,
                              staged_publication_not_claimed=True)
        partial = journal(sr)
        assert partial.j['version'] == 3 and partial.j['status'] == 'files'
        assert [f['status'] for f in partial.j['files']] == ['done', 'writing']
        staged = Path(partial.j['files'][1]['staged_path'])
        assert sr.publication_identity(staged) == partial.j['files'][1]['publication']
        foreign = sr.publication_identity(Path(FIXTURE_PATHS[1]))
        assert foreign != partial.j['files'][1]['publication']
        apply_payload(command, payload, expected=2)
        state.update(phase='interrupted', boot=guest.boot_id(), foreign_identity=foreign,
                     staged_path=str(staged), interrupted_backup=str(partial.dir))
        guest.save(state)
        return dict(phase=phase, bootstrap_survived_reboot=True, rollback_restored_baseline=True,
            journal_interrupted_after_owned_file=True, independent_identical_file_created=True,
            owned_staging_present=True, new_work_blocked_until_recovery=True, dnf_invoked=False)
    assert phase == 'verify' and state['phase'] == 'interrupted'
    assert snapshot(sr, payload) == state['before']
    assert Path(state['staged_path']).exists()
    verify_files(sr, synthetic)
    guest.execute([*command, 'recover'])
    restored = journal(sr)
    assert restored.j['status'] == 'recovered'
    assert [f['status'] for f in restored.j['files']] == ['restored', 'kept']
    assert not os.path.lexists(FIXTURE_PATHS[0]) and not os.path.lexists(state['staged_path'])
    assert sr.publication_identity(Path(FIXTURE_PATHS[1])) == state['foreign_identity']
    guest.execute([*command, 'rollback', state['interrupted_backup'], '--force'])
    assert sr.publication_identity(Path(FIXTURE_PATHS[1])) == state['foreign_identity']
    assert journal(sr).j['files'][1]['status'] == 'kept'
    guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, 'cleanup-root', *variant_args])
    assert all(not os.path.lexists(path) for path in FIXTURE_PATHS)
    assert snapshot(sr, payload) == state['before'] and identities(sr, payload) == state['original_identities']
    return dict(phase=phase, interrupted_recovery_after_reboot=True, owned_file_removed=True,
        owned_staging_removed=True, independent_identical_file_preserved=True,
        force_preserved_independent_file=True, fixture_cleanup_verified=True,
        original_bootstrap_baseline_preserved=True, dnf_invoked=False, power_loss_proven=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=PHASES)
    parser.add_argument('--variant', choices=VARIANTS, default='base')
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase, args.variant)))


if __name__ == '__main__':
    main()
