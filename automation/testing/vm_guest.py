"""Guest-only reconstruction check. Refuses the workstation before any mutation."""
import argparse
import base64
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
STATE = Path('/home/fedora/sysworkspace-test/state.json')
TARGET = Path('/etc/systemd/journald.conf.d/60-storage-limits.conf')
ORIGINAL = 'original disposable VM configuration\n'


def guard(run_id, root_phase=False):
    if not re.fullmatch('[a-f0-9]{32}', run_id):
        raise ValueError('Invalid VM test identity')
    if ((os.geteuid() == 0) != root_phase or ROOT != Path('/home/fedora/sysworkspace-test/repository')
            or (not root_phase and Path.home() != Path('/home/fedora'))
            or Path('/sys/class/dmi/id/product_name').read_text().strip() != 'sysworkspace-disposable'):
        raise ValueError('This program only runs as the account inside the disposable test VM')
    marker = Path('/var/lib/sysworkspace-rebuild/identity.json')
    info = marker.lstat()
    if marker.is_symlink() or info.st_uid != 0 or info.st_mode & 0o022 or json.loads(marker.read_text()) != {'run_id': run_id}:
        raise ValueError('Guest identity marker is missing, writable or different')
    release = dict(line.split('=', 1) for line in Path('/etc/os-release').read_text().splitlines() if '=' in line)
    if release['ID'].strip('"') != 'fedora' or release['VERSION_ID'].strip('"') != '44':
        raise ValueError('Expected Fedora 44 test guest')


def execute(argv, expected=0):
    result = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180)
    if result.returncode != expected:
        raise ValueError('Guest command failed: ' + Path(argv[0]).name + '\n' + result.stdout[-3000:] + result.stderr[-3000:])
    return result.stdout


def boot_id():
    return Path('/proc/sys/kernel/random/boot_id').read_text().strip()


def save(value):
    fd = os.open(STATE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(value, stream)


def python_provider_check(home):
    """Exercise metadata capture only inside the identity-checked disposable guest."""
    name = 'sysworkspace-test-provider'
    version = f'{sys.version_info.major}.{sys.version_info.minor}'
    site = home / ('.local/lib/python' + version + '/site-packages')
    metadata = site / 'sysworkspace_test_provider-1.0.dist-info'
    command = home / '.local/bin' / name
    startup = site / 'sysworkspace_test_provider.pth'
    marker = home / 'unexpected-user-site-startup'
    if any(path.exists() for path in (metadata, command, startup, marker)):
        raise ValueError('A fresh guest provenance fixture is required')
    desired = [ROOT / 'manifests' / (part + '.json') for part in ('files', 'system', 'packages', 'tooling')]
    before = [hashlib.sha256(path.read_bytes()).hexdigest() for path in desired]
    metadata.mkdir(parents=True)
    files = {command: '#!/bin/sh\nexit 99\n', metadata / 'METADATA':
             'Name: sysworkspace-test-provider\nVersion: 1.0\n',
             metadata / 'RECORD': '../../../bin/' + name + ',,\n', metadata / 'INSTALLER': 'pip\n',
             startup: 'import pathlib; pathlib.Path(' + repr(str(marker)) + ').touch()\n'}
    try:
        for path, content in files.items():
            path.write_text(content)
        command.chmod(0o700)
        cli = str(home / '.local/bin/sysworkspace')
        report = json.loads(execute([cli, 'binary', name, '--write', '--json']))
        provider = next(c['provider'] for c in report['candidates'] if c['location'] == 'account-local-bin')
        assert provider['kind'] == 'python-user' and provider['package'] == name and provider['registry'] == 'unknown'
        item = json.loads(execute([cli, 'inspect', 'observed-python:' + version + ':' + name + ':1.0', '--json']))['resource']
        assert item['classification'] == 'OBSERVED' and not item['declarative'] and 'desired' not in item
        assert [hashlib.sha256(path.read_bytes()).hexdigest() for path in desired] == before
        assert not marker.exists(), 'CLI must ignore user-site startup code'
    finally:
        for path in files:
            path.unlink(missing_ok=True)
        metadata.rmdir()
    return dict(binary_python_user_provenance_verified=True, provenance_capture_remains_observed=True,
                cli_ignores_user_site_startup=True)


def stop_resolver_fixture(run_id):
    """Establish the exact inactive precondition before testing the observer once."""
    guard(run_id, root_phase=True)
    deadline = time.monotonic() + 5
    observed = []
    while True:
        execute(['systemctl', 'stop', 'systemd-resolved.service'])
        result = subprocess.run(['systemctl', 'is-active', 'systemd-resolved.service'],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
        state = result.stdout.strip()
        observed.append(state if re.fullmatch('[a-z-]{1,32}', state) else 'unavailable')
        if result.returncode == 3 and state == 'inactive':
            return dict(stop_attempts=len(observed), observed_states=observed)
        if (result.returncode not in (0, 3) or state not in ('active', 'activating', 'deactivating', 'reloading', 'refreshing')
                or time.monotonic() >= deadline):
            raise ValueError('Resolver inactive precondition unavailable: ' + observed[-1])
        time.sleep(0.1)


def resolver_property_check(run_id):
    """A temporary override in the disposable guest, never host DNS or queries."""
    guard(run_id, root_phase=True)
    sys.path.insert(0, str(ROOT / 'scripts'))
    from workstation_core import network_checks
    manifest = json.loads((ROOT / 'manifests/system.json').read_text())
    resource, = [r for r in network_checks.definitions(ROOT, manifest) if r['id'] == 'check:resolved:llmnr']
    original = network_checks.observe(resource, ROOT)
    if original['status'] == 'unknown':
        raise ValueError('The disposable image must provide a running systemd-resolved for this proof')
    assert execute(['systemctl', 'is-active', 'systemd-resolved.service']).strip() == 'active'
    target = Path('/etc/systemd/resolved.conf.d/99-sysworkspace-test.conf')
    if target.exists() or any(p.is_symlink() for p in (target, *target.parents)):
        raise ValueError('Resolver fixture requires an absent regular destination')
    created_directory = not target.parent.exists()
    target.parent.mkdir(mode=0o755, exist_ok=True)
    try:
        with target.open('x') as stream:
            stream.write('[Resolve]\nLLMNR=' + resource['desired']['LLMNR'] + '\n')
        target.chmod(0o644)
        execute(['restorecon', str(target)])
        execute(['systemctl', 'restart', 'systemd-resolved.service'])
        assert network_checks.observe(resource, ROOT)['status'] == 'ok'
        other = 'yes' if resource['desired']['LLMNR'] == 'no' else 'no'
        target.write_text('[Resolve]\nLLMNR=' + other + '\n')
        # Disk content alone does not change the loaded property.
        assert network_checks.observe(resource, ROOT)['status'] == 'ok'
        execute(['systemctl', 'restart', 'systemd-resolved.service'])
        changed = network_checks.observe(resource, ROOT)
        assert changed['status'] == 'drift' and changed['current'] == {'LLMNR': other}
        stopped = stop_resolver_fixture(run_id)
        assert network_checks.observe(resource, ROOT)['status'] == 'unknown'
        assert execute(['systemctl', 'is-active', 'systemd-resolved.service'], expected=3).strip() == 'inactive'
    finally:
        target.unlink(missing_ok=True)
        if created_directory:
            target.parent.rmdir()
        execute(['systemctl', 'restart', 'systemd-resolved.service'])
    assert network_checks.observe(resource, ROOT)['current'] == original['current']
    return dict(loaded_llmnr_verified=True, unloaded_file_edit_does_not_change_property=True,
                loaded_mismatch_detected=True, stopped_resolver_unknown_without_activation=True,
                resolver_fixture_removed=True, original_global_llmnr_restored=True,
                stopped_precondition=stopped,
                no_dns_queries=True, host_configuration_changed=False)


def system_alias_check(run_id):
    """Real root metadata, isolated transaction tree, and a guest-only reader fixture."""
    guard(run_id, root_phase=True)
    sys.path.insert(0, str(ROOT / 'scripts'))
    import system
    import system_root as sr
    with tempfile.TemporaryDirectory(prefix='sysworkspace-system-alias-', dir='/run') as temporary:
        root = Path(temporary)
        folder = root / 'usr/local/bin'
        folder.mkdir(parents=True)
        alias = root / 'usr/local/sbin'
        alias.symlink_to('bin')
        target = folder / 'fixture-helper'
        target.write_bytes(b'Original fixture; never execute\n')
        target.chmod(0o640)
        path = '/usr/local/sbin/fixture-helper'
        data = b'Updated fixture; never execute\n'
        payload = dict(version=2, groups=['fixture'], actions=[], files=[dict(path=path,
            group='fixture', mode='0o644', owner='root:root', sha256=sr.sha256(data),
            content_b64=base64.b64encode(data).decode())])
        env = sr.Env(root, out=io.StringIO())
        assert sr.apply(env, payload) == 0
        transaction = sr.Transaction.load(env, env.p(sr.last(env)['dir']))
        assert transaction.j['files'][0]['resolved_path'] == '/usr/local/bin/fixture-helper'
        assert transaction.backup_path(path).read_bytes().startswith(b'Original fixture')
        assert sr.rollback(env) == 0 and target.read_bytes().startswith(b'Original fixture')
        problems, wanted = sr.preflight(env, payload)
        assert not problems
        transaction = sr.begin(env, payload, wanted)
        del transaction.j['files'][0]['resolved_path']  # literal legacy journal fixture
        transaction.apply_files(wanted)
        assert sr.recover(env) == 0 and target.read_bytes().startswith(b'Original fixture')
        assert sr.last(env).get('recovery_warnings')
        assert sr.apply(env, payload) == 0
        alias.unlink()
        alias.mkdir()
        decoy = alias / 'fixture-helper'
        decoy.write_bytes(data)
        assert sr.rollback(env, force=True) == 1
        assert target.read_bytes() == data and decoy.read_bytes() == data
        decoy.unlink()
        alias.rmdir()
        alias.symlink_to('bin')
        assert sr.recover(env) == 0 and target.read_bytes().startswith(b'Original fixture')
        nested = folder / 'nested'
        nested_payload = dict(payload, files=[dict(payload['files'][0], path='/usr/local/sbin/nested/helper')])
        assert sr.apply(env, nested_payload) == 0
        assert (nested / 'helper').read_bytes() == data
        assert sr.rollback(env) == 0 and not nested.exists()
        nested.mkdir(mode=0o755)
        for ownership, mode in (((65534, 65534), 0o755), ((0, 0), 0o775)):
            os.chown(nested, *ownership)
            nested.chmod(mode)
            try:
                sr.managed_target('/usr/local/sbin/nested/private/helper', root)
            except sr.StepError:
                pass
            else:
                raise AssertionError('Untrusted nested alias directory accepted')
        os.chown(nested, 0, 0)
        nested.chmod(0o755)
    # Exercise the isolated privileged reader against the guest's actual alias.
    stem = 'sysworkspace-alias-reader-' + run_id
    logical = '/usr/local/sbin/' + stem
    physical = sr.managed_target(logical)
    assert physical == Path('/usr/local/bin') / stem and not os.path.lexists(physical)
    try:
        with physical.open('xb') as stream:
            stream.write(b'Public reader fixture; never execute\n')
        physical.chmod(0o640)
        original_manifest = system.MANIFEST
        try:
            system.MANIFEST = dict(files=[dict(path=logical)])
            assert system.read_privileged([logical]) == {logical: physical.read_bytes()}
        finally:
            system.MANIFEST = original_manifest
    finally:
        physical.unlink(missing_ok=True)
    return dict(alias_apply_rollback_verified=True, logical_backup_paths_preserved=True,
                legacy_journal_recovered_with_warning=True, changed_resolution_blocks_force=True,
                recovery_retried_after_topology_restored=True, actual_guest_alias_reader_verified=True,
                nested_parents_revalidated=True, untrusted_nested_parents_refused=True,
                fixture_files_removed=True, fixture_programs_executed=False)


def timer_trigger_check(run_id):
    """Observe fixture units in the disposable guest; never start a timer/service."""
    guard(run_id, root_phase=True)
    sys.path.insert(0, str(ROOT / 'scripts'))
    from workstation_core import unit_relations
    directory = Path('/run/systemd/system')
    name = 'sysworkspace-trigger-' + run_id
    timer = directory / (name + '.timer')
    service = directory / (name + '.service')
    other = directory / (name + '-other.service')
    dropin = directory / (name + '.timer.d')
    override = dropin / '20-target.conf'
    marker = Path('/run') / (name + '-unexpected-execution')
    if any(os.path.lexists(p) for p in (timer, service, other, dropin, marker)):
        raise ValueError('Fresh timer fixture paths are required')
    created = []
    default = '[Timer]\nOnActiveSec=1d\n'
    def observe(expected):
        execute(['systemctl', 'daemon-reload'])
        fields = dict(line.split('=', 1) for line in execute(['systemctl', 'show', '--no-pager',
            '--property=LoadState,ActiveState,Triggers', '--', timer.name]).splitlines())
        assert fields == dict(LoadState='loaded', ActiveState='inactive', Triggers=expected)
        assert not marker.exists()
    try:
        for path in (service, other):
            path.write_text('[Service]\nType=oneshot\nExecStart=/usr/bin/touch ' + str(marker) + '\n')
            created.append(path)
        timer.write_text(default)
        created.append(timer)
        derived = unit_relations.timer_activation(default, timer.name, fragment=True)
        assert len(derived) == 1 and derived[0]['unit'] == service.name and derived[0]['resolvable']
        observe(derived[0]['unit'])
        explicit = default + 'Unit=' + other.name + '\n'
        timer.write_text(explicit)
        derived = unit_relations.timer_activation(explicit, timer.name, fragment=True)
        assert len(derived) == 1 and derived[0]['unit'] == other.name and derived[0]['resolvable']
        observe(derived[0]['unit'])
        timer.write_text(default)
        dropin.mkdir()
        override.write_text('[Timer]\nUnit=' + other.name + '\n')
        created.append(override)
        observe(other.name)
        # Base source remains a default, not a claim about the merged unit.
        assert unit_relations.timer_activation(default, timer.name, True)[0]['unit'] == service.name
    finally:
        for path in reversed(created):
            path.unlink()
        if dropin.exists():
            dropin.rmdir()
        execute(['systemctl', 'daemon-reload'])
    assert not marker.exists()
    return dict(default_matches_systemd=True, explicit_matches_systemd=True,
                dropin_can_override_base_default=True, units_started=False,
                execution_marker_absent=True, fixture_files_removed=True)


def manual_prefix_check(run_id, home):
    """Literal test files only; never execute the application or its hook."""
    guard(run_id)
    sys.path.insert(0, str(ROOT / 'scripts'))
    import coucou_user_install as installer
    import manage
    from workstation_core import home_metadata
    prefix = home / '.local/opt/coucou/sysworkspace-fixture.1'
    if prefix.exists():
        raise ValueError('A fresh manual prefix fixture is required')
    files = {'usr/bin/coucou': (b'Application fixture; must never execute\n', 0o755),
             'usr/lib/Coucou/coucou-hook': (b'Hook fixture; must never execute\n', 0o755)}
    metadata = dict(version='sysworkspace-fixture.1', artifact={'sha256': '0' * 64},
                    trusted_relay_sha256=installer.digest(files['usr/lib/Coucou/coucou-hook'][0]))
    assert installer.install(files, prefix, metadata) == 'prepared (no writes)' and not prefix.exists()
    assert installer.install(files, prefix, metadata, True) == 'installed'
    assert installer.install(files, prefix, metadata, True) == 'already verified'
    target = '.local/bin/coucou'
    launcher = home / target
    assert not os.path.lexists(launcher), 'The default portable restore must leave Coucou opt-in'
    with contextlib.redirect_stdout(io.StringIO()):
        activation = manage.apply(home, 'portable', only=[target])
    assert activation and launcher.is_file()
    original, attributes = launcher.read_bytes(), home_metadata.snapshot(launcher)
    previous = b'Previous literal launcher fixture; must never execute\n'
    try:
        launcher.write_bytes(previous)
        with contextlib.redirect_stdout(io.StringIO()):
            backup = manage.apply(home, 'portable', only=[target])
            assert backup and launcher.read_bytes() == original
            manage.rollback(home, backup)
        assert launcher.read_bytes() == previous
    finally:
        launcher.write_bytes(original)
    assert home_metadata.snapshot(launcher) == attributes
    with contextlib.redirect_stdout(io.StringIO()):
        manage.rollback(home, activation)
    assert not os.path.lexists(launcher)
    assert installer.install(files, prefix, metadata) == 'already verified'
    return dict(immutable_prefix_plan_no_writes=True, immutable_prefix_prepared_idempotently=True,
                portable_restore_required_explicit_coucou_opt_in=True,
                exact_target_home_activation_and_rollback=True, launcher_metadata_preserved=True,
                application_and_hook_executions=0, prefixes_retained_after_config_rollback=True)


def check(run_id, phase):
    guard(run_id, root_phase=phase in ('interrupt-root', 'resolver-root', 'bootstrap-runtime'))
    if phase == 'bootstrap-runtime':
        sys.path.insert(0, str(ROOT / 'automation/testing'))
        import vm_runtime
        return vm_runtime.install(run_id)
    if phase == 'resolver-root':
        result = resolver_property_check(run_id)
        result['timer_activation'] = timer_trigger_check(run_id)
        result['system_alias'] = system_alias_check(run_id)
        return result
    if phase in ('reboot', 'poweroff'):
        execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    sys.path.insert(0, str(ROOT / 'scripts'))
    import manage
    import system
    if phase == 'interrupt-root':
        # A deterministic process interruption in this identity-checked VM only.
        # Production managers gain no failure-injection switch or alternate root.
        import system_root
        env = system_root.Env()
        payload = system.transaction(['journald'], compile_selinux=False)
        assert [entry['path'] for entry in payload['files']] == [str(TARGET)] and not TARGET.exists()
        with system_root.locked(env):
            previous = system_root.last(env)
            assert previous is None or previous['status'] in system_root.FINAL
            problems, wanted = system_root.preflight(env, payload)
            assert not problems
            transaction = system_root.begin(env, payload, wanted)
            transaction.apply_files(wanted)
            assert transaction.j['status'] == 'files' and TARGET.exists()
            os._exit(99)
    home = Path.home()
    original = home / '.config/hypr/hyprland.lua'
    root_command = ['sudo', '-n', sys.executable, '-I', str(ROOT / 'scripts/system_root.py')]
    if phase == 'apply':
        if STATE.exists() or original.exists() or TARGET.exists():
            raise ValueError('A fresh test overlay is required; existing guest state is preserved')
        original.parent.mkdir(parents=True)
        original.write_text(ORIGINAL)
        with contextlib.redirect_stdout(io.StringIO()):
            manage.plan(home, 'portable')
            backup = manage.apply(home, 'portable')
            assert backup and manage.apply(home, 'portable') is None
            system.plan(['journald'])
        payload = system.transaction(['journald'], compile_selinux=False)
        if (payload['groups'] != ['journald'] or [f['path'] for f in payload['files']] != [str(TARGET)]
                or any(a.get('unit') not in (None, 'systemd-journald.service') for a in payload['actions'])):
            raise ValueError('VM exercise is limited to the declared journald group')
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json') as transaction:
            json.dump(payload, transaction)
            transaction.flush()
            execute([*root_command, 'apply', transaction.name])
        last = system.last_transaction()
        assert last and last['status'] == 'done' and last['files_changed'] == 1
        assert system.nothing_to_do(['journald'])
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.apply(['journald']) == 0
        assert system.last_transaction()['dir'] == last['dir']
        assert execute(['systemctl', 'is-active', 'systemd-journald.service']).strip() == 'active'
        vendor = json.loads(execute([str(home / '.local/bin/sysworkspace'), 'inspect',
            'service:system:systemd-journald.service', '--live', '--origins', '--json', '--check']))
        vendor_live = vendor['effective_systemd']
        assert vendor_live['vendor_origins']['complete']
        vendor_fragment = vendor_live['units'][0]['configuration']['fragment']
        assert vendor_fragment['rpm_origin']['status'] == 'associated'
        assert vendor_fragment['rpm_origin']['providers'][0]['package'] == 'systemd'
        assert not vendor_live['units'][0]['configuration']['content_verified']
        assert execute(['systemctl', 'is-active', 'systemd-journald.service']).strip() == 'active'
        execute(['matchpathcon', '-V', str(TARGET)])
        execute([str(home / '.local/bin/sysworkspace'), 'paths', '--domain', 'networking', '--json'])
        preview_target = home / '.local/bin/rede'
        preview_original = preview_target.read_bytes()
        preview_backups = set((home / '.local/state/hyprland-setup/backups').iterdir())
        try:
            preview_target.write_bytes(b'JSON command preview must preserve this fixture\n')
            preview = json.loads(execute([str(home / '.local/bin/sysworkspace'), 'apply', '--layer', 'home',
                '--home-target', '.local/bin/rede', '--json']))
            assert preview['execute'] is False and len(preview['commands']) == 1
            assert preview_target.read_bytes() == b'JSON command preview must preserve this fixture\n'
            assert set((home / '.local/state/hyprland-setup/backups').iterdir()) == preview_backups
        finally:
            preview_target.write_bytes(preview_original)
        provenance = json.loads(execute([str(home / '.local/bin/sysworkspace'), 'binary', 'python3', '--json']))
        assert any(c['provider'] and c['provider']['kind'] == 'rpm' for c in provenance['candidates'])
        python_check = python_provider_check(home)
        manual_check = manual_prefix_check(run_id, home)
        resolver_check = json.loads(execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, 'resolver-root']))
        kernel_check = json.loads(execute([str(home / '.local/bin/sysworkspace'), 'drift', '--system-group',
            'performance', '--component', 'check:sysctl:vm.swappiness', '--json']))
        assert kernel_check['summary']['unknown'] == 0 and kernel_check['summary']['persistent_drift'] == 0
        assert len(kernel_check['resources']) == 1 and type(kernel_check['resources'][0]['current']) is int
        assert kernel_check['resources'][0]['desired'] == 20
        assert not Path('/etc/sysctl.d/99-swappiness.conf').exists()
        assert not Path('/etc/sysctl.d/99-sys-config-performance.conf').exists()
        boot_report = json.loads(execute([str(home / '.local/bin/sysworkspace'), 'boot', '--json']))
        runtime = boot_report['sources']['runtime']
        assert runtime['available'] and runtime['exists'] and not boot_report['desired_state_declared']
        generated = json.loads(execute([str(home / '.local/bin/sysworkspace'), 'generated', '--json']))
        assert generated['scopes']['system']['enumeration_available']
        assert any(row['scope'] == 'system' and row['confirmed_generated'] and row['input']['kind'] == 'fstab'
                   for row in generated['units'])
        # journald.conf.d is daemon configuration, not a systemd unit drop-in.
        # Use an installed HOME fragment, without starting its application.
        inactive = ['systemctl', '--user', 'is-active', 'protonvpn-app.service']
        assert execute(inactive, expected=3).strip() == 'inactive'
        inspected = json.loads(execute([str(home / '.local/bin/sysworkspace'), 'inspect',
            'service:user:protonvpn-app.service', '--live', '--json']))
        configuration = inspected['effective_systemd']['units'][0]['configuration']
        assert configuration['complete'] and not configuration['content_verified']
        assert any(declared['resource'] == 'home:.config/systemd/user/protonvpn-app.service'
                   for declared in configuration['fragment']['declarations'])
        assert execute(inactive, expected=3).strip() == 'inactive'
        # A minimal guest need not have a user manager. Preserve partial metadata,
        # without starting a bus, executing a generator or publishing host policy.
        save(dict(run_id=run_id, phase='applied', home_backup=str(backup), system_backup=last['dir'], boot=boot_id(),
                  selected_boot_arguments=runtime['data']['selected_arguments']))
        # Trusted test code and inert synthetic Lua only; never launch a captured
        # compositor config. Run with the guest's actual filesystem/SELinux policy.
        execute([sys.executable, '-I', '-m', 'unittest', 'discover', '-s', str(ROOT / 'tests'),
                 '-p', 'test_dms_layout.py'])
        # Reviewed TOML fragments, synthetic private state and real HOME journals;
        # never start Atuin/OpenLogi or read an authenticated application profile.
        execute([sys.executable, '-I', '-m', 'unittest', 'discover', '-s', str(ROOT / 'tests'),
                 '-p', 'test_toml_fragment.py'])
        execute([sys.executable, '-I', '-m', 'unittest', 'discover', '-s', str(ROOT / 'tests'),
                 '-p', 'test_application_services.py'])
        execute([sys.executable, '-I', '-m', 'unittest', 'discover', '-s', str(ROOT / 'tests'),
                 '-p', 'test_perfil.py'])
        return dict(phase=phase, home_restored=True, idempotent=True, system_applied=True,
                    home_dms_layout_geometry_suite_passed=True,
                    home_toml_fragment_suite_passed=True,
                    application_service_handoff_suite_passed=True,
                    session_profile_failure_suite_passed=True,
                    loaded_vendor_rpm_association_verified=True,
                    resolver_property=resolver_check,
                    command_json_preview_no_writes=True,
                    manual_prefix=manual_check,
                    journal_done=True, journald_active=True, selinux_label_valid=True,
                    binary_rpm_provenance_verified=True,
                    numeric_sysctl_readonly_verified=True,
                    boot_metadata_readonly_verified=True,
                    boot_metadata_complete_in_supported_scope=boot_report['complete_in_supported_scope'],
                    generated_metadata_readonly_verified=True,
                    generated_metadata_complete_in_supported_scope=generated['complete_in_supported_scope'],
                    loaded_home_unit_configuration_target_verified=True,
                    inspected_application_remained_inactive=True,
                    **python_check,
                    kernel=platform.release(), selinux=execute(['getenforce']).strip())
    state = json.loads(STATE.read_text())
    assert state['run_id'] == run_id and state['boot'] != boot_id()
    if phase == 'rollback':
        assert state['phase'] == 'applied' and system.nothing_to_do(['journald'])
        with contextlib.redirect_stdout(io.StringIO()):
            assert manage.apply(home, 'portable') is None
        assert system.last_transaction()['dir'] == state['system_backup']
        execute([*root_command, 'rollback', state['system_backup']])
        with contextlib.redirect_stdout(io.StringIO()):
            manage.rollback(home, Path(state['home_backup']))
        assert original.read_text() == ORIGINAL and not TARGET.exists()
        assert not (home / '.local/bin/sysworkspace').exists()
        assert system.last_transaction()['status'] in ('undone', 'rolled_back')
        execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, 'interrupt-root'], expected=99)
        assert system.last_transaction()['status'] == 'files'
        state.update(phase='interrupted', boot=boot_id())
        save(state)
        return dict(phase=phase, survived_reboot=True, home_rollback=True, system_rollback=True,
                    controlled_process_interruption=True)
    assert phase == 'verify' and state['phase'] == 'interrupted'
    with contextlib.redirect_stdout(io.StringIO()):
        assert system.apply(['journald']) == 2  # unfinished journal blocks new work
    before = execute(['systemctl', 'show', 'systemd-journald.service', '--property=MainPID', '--value']).strip()
    execute([*root_command, 'recover'])
    after = execute(['systemctl', 'show', 'systemd-journald.service', '--property=MainPID', '--value']).strip()
    assert before != '0' and after != '0' and before != after, 'Recovered files must also refresh the service after a reboot'
    assert original.read_text() == ORIGINAL and not TARGET.exists()
    assert not (home / '.local/bin/sysworkspace').exists()
    assert system.last_transaction()['status'] == 'recovered'
    assert execute(['systemctl', 'is-active', 'systemd-journald.service']).strip() == 'active'
    boot_report = json.loads(execute([str(ROOT / 'sysworkspace'), 'boot', '--json']))
    runtime = boot_report['sources']['runtime']
    assert runtime['available'] and runtime['exists']
    assert runtime['data']['selected_arguments'] == state['selected_boot_arguments']
    return dict(phase=phase, rollback_survived_reboot=True, journald_active=True,
                boot_metadata_after_reboots_verified=True,
                interrupted_journal_recovered_after_reboot=True, new_work_blocked_until_recover=True,
                workstation_critical_policies_not_exercised=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=('apply', 'rollback', 'verify', 'reboot', 'poweroff', 'interrupt-root', 'resolver-root', 'bootstrap-runtime'))
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
