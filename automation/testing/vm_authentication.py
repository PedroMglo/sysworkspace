"""Native PAM/SSH command sessions and recovery; synthetic guest, no token/console login."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_guest as guest
import vm_auth_packages as prerequisites
import vm_pam_behavior as pam
import vm_ssh_password as ssh_password

SCENARIO = 'authentication'
PROFILE = 'vfoc-yubikey'
FEATURES = ('with-silent-lastlog', 'with-mdns4', 'with-fingerprint',
            'with-pam-u2f-2fa', 'without-pam-u2f-nouserok')
TARGETS = ('/etc/authselect/custom/vfoc-yubikey/password-auth', '/etc/pam.d/sudo-yubikey',
           '/etc/pam.d/sudo-password', '/etc/sudoers.d/90-yubikey-auth')
PAM_FILES = ('system-auth', 'password-auth', 'fingerprint-auth', 'smartcard-auth', 'postlogin')
GENERATED = ('/etc/authselect/authselect.conf', '/etc/authselect/nsswitch.conf', '/etc/nsswitch.conf',
             *('/etc/authselect/' + name for name in PAM_FILES),
             *('/etc/pam.d/' + name for name in PAM_FILES))


def policy(system):
    """Pin this experiment to the four opt-in files, without activation actions."""
    payload = system.transaction(['yubikey'], compile_selinux=False)
    if (system.MANIFEST['groups']['yubikey']['default'] is not False
            or payload['groups'] != ['yubikey']
            or tuple(row['path'] for row in payload['files']) != TARGETS
            or payload['actions'] != [dict(kind='daemon-reload', group='*', watch=['/etc/systemd/'])]
            or any(row['owner'] != 'root:root' or int(row['mode'], 8) !=
                   (0o440 if row['path'].startswith('/etc/sudoers.d/') else 0o644)
                   for row in payload['files'])):
        raise ValueError('Authentication VM payload exceeds the reviewed files, modes or actions')
    return payload


def render_contract(password, system):
    """Check emitted controls only; never interpret PAM or attempt authentication."""
    def rows(text):
        return [line.split() for line in text.splitlines()
                if line.strip() and not line.lstrip().startswith('#')]
    p, s = rows(password), rows(system)
    if (any('{' in token or '}' in token for row in p + s for token in row)
            or [row for row in p if len(row) > 2 and row[2] == 'pam_u2f.so'] !=
               [['auth', 'sufficient', 'pam_u2f.so', 'cue']]
            or not any(row[:3] == ['auth', 'sufficient', 'pam_unix.so'] for row in p)
            or not any(row[:3] == ['auth', 'required', 'pam_u2f.so'] and 'nouserok' not in row for row in s)):
        raise ValueError('Generated PAM controls differ from the reviewed fixture')


def states(helper, env, paths):
    return {path: helper.file_state(env, path) for path in paths}


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))  # Before any policy read or command.
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if phase in ('apply', 'rollback', 'verify'):
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I',
                                        str(Path(__file__)), run_id, phase + '-root']))
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import system
    import system_root as helper
    payload = policy(system)
    env = helper.Env(out=io.StringIO())
    assert guest.execute(['getenforce']).strip() == 'Enforcing'
    selection = ['authselect', 'select', 'custom/' + PROFILE, *FEATURES]
    source = Path('/etc/authselect/custom') / PROFILE
    if phase == 'apply-root':
        if guest.STATE.exists() or os.path.lexists(source) or any(os.path.lexists(p) for p in TARGETS[1:]):
            raise ValueError('A fresh authentication overlay is required')
        guest.execute(['authselect', 'check'])
        original_profile = guest.execute(['authselect', 'current', '--raw']).strip()
        if not original_profile or original_profile.startswith('custom/'):
            raise ValueError('The test requires a valid vendor/default guest profile')
        baseline = states(helper, env, GENERATED)
        vendor = states(helper, env, ['/usr/share/authselect/default/local/' + name for name in PAM_FILES])
        if any(row['type'] != 'file' for row in vendor.values()):
            raise ValueError('Expected default local PAM templates are unavailable')
        assert not os.path.lexists('/etc/u2f_mappings'), 'No real enrollment is accepted by this fixture'
        package_bootstrap = prerequisites.install(run_id)
        assert prerequisites.install(run_id)['changed'] is False, 'PAM package bootstrap must be idempotent'
        module = prerequisites.module_check(run_id)
        assert states(helper, env, GENERATED) == baseline, 'RPM prerequisites must not activate a PAM profile'
        assert guest.execute(['authselect', 'current', '--raw']).strip() == original_profile
        native_backup = 'sysworkspace-' + run_id
        state = dict(run_id=run_id, scenario=SCENARIO, phase='prepared', boot=guest.boot_id(),
                     original_profile=original_profile, baseline=baseline, vendor=vendor,
                     authselect_backup=native_backup)
        guest.save(state)
        # PAM templates are copies because password-auth is deliberately replaced.
        # Metadata links remain owned by authselect; no captured directory is used.
        guest.execute(['authselect', 'create-profile', PROFILE, '--base-on=local',
                       '--base-on-default', '--symlink-meta'])
        state['profile_before_apply'] = states(helper, env, TARGETS)
        assert state['profile_before_apply'][TARGETS[0]]['type'] == 'file'
        guest.save(state)
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.plan(['yubikey']) == 0
        assert helper.apply(env, payload) == 0
        journal = helper.last(env)
        assert journal['status'] == 'done' and journal['files_changed'] == 4 and journal['actions_done'] == []
        state['file_backup'] = journal['dir']
        guest.save(state)
        password = guest.execute(['authselect', 'test', 'custom/' + PROFILE, '--password-auth', *FEATURES])
        system_pam = guest.execute(['authselect', 'test', 'custom/' + PROFILE, '--system-auth', *FEATURES])
        render_contract(password, system_pam)
        assert states(helper, env, GENERATED) == baseline, 'Preview must not activate the profile'
        guest.execute([*selection, '--backup=' + native_backup])
        guest.execute(['authselect', 'check'])
        guest.execute(['visudo', '-c'])
        assert guest.execute(['authselect', 'current', '--raw']).strip() == ' '.join(selection[2:])
        assert states(helper, env, vendor) == vendor, 'Vendor PAM templates must remain unchanged'
        for path in TARGETS:
            assert Path(path).read_bytes() == system.wanted(path)
            guest.execute(['matchpathcon', '-V', path])
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.apply(['yubikey']) == 0
        assert helper.last(env)['dir'] == journal['dir'], 'Idempotence must not create another transaction'
        active = states(helper, env, GENERATED)
        pam_behavior = pam.exercise(run_id)
        ssh_behavior = ssh_password.exercise(run_id)
        assert states(helper, env, GENERATED) == active, 'PAM calls must preserve generated files'
        state.update(phase='applied', active=active)
        guest.save(state)
        return dict(phase='apply', files_applied=4, native_profile_preview=True,
                    preview_did_not_activate=True, native_profile_selected=True,
                    native_sudo_syntax_valid=True, selinux_labels_valid=True,
                    vendor_templates_preserved=True, idempotent=True,
                    pam_u2f_module_available=True, prerequisite_packages=package_bootstrap,
                    prerequisite_bootstrap_idempotent=True, module_check=module,
                    synthetic_pam_behavior=pam_behavior,
                    synthetic_ssh_password_session=ssh_behavior,
                    yubikey_enrollment_or_authentication_proven=False, password_login_proven=False,
                    authselect_version=guest.execute(['rpm', '-q', 'authselect']).strip())
    state = json.loads(guest.STATE.read_text())
    assert state['run_id'] == run_id and state['scenario'] == SCENARIO
    if phase == 'interrupt-root':
        assert state['phase'] == 'prepared-interruption'
        with helper.locked(env):
            errors, desired = helper.preflight(env, payload)
            assert not errors
            transaction = helper.begin(env, payload, desired)
            save = transaction.save
            def interrupt(status=None):
                save(status)
                if [row['path'] for row in transaction.j['files'] if row['status'] == 'done'] == [TARGETS[0]]:
                    print(json.dumps(dict(written=1, pending=3, profile_activation_attempted=False)), flush=True)
                    os._exit(99)
            transaction.save = interrupt
            transaction.apply_files(desired)
        raise ValueError('Controlled file interruption did not occur')
    assert state['boot'] != guest.boot_id()
    if phase == 'rollback-root':
        assert state['phase'] == 'applied'
        prerequisites.module_check(run_id)
        guest.execute(['authselect', 'check'])
        assert states(helper, env, GENERATED) == state['active']
        pam_behavior = pam.exercise(run_id)
        ssh_behavior = ssh_password.exercise(run_id)
        assert states(helper, env, GENERATED) == state['active'], 'PAM calls must preserve generated files'
        # Restore the generator's selection/output BEFORE undoing its template.
        guest.execute(['authselect', 'backup-restore', state['authselect_backup']])
        guest.execute(['authselect', 'check'])
        assert guest.execute(['authselect', 'current', '--raw']).strip() == state['original_profile']
        assert states(helper, env, GENERATED) == state['baseline']
        assert helper.rollback(env, state['file_backup']) == 0
        assert states(helper, env, TARGETS) == state['profile_before_apply']
        guest.execute(['matchpathcon', '-V', TARGETS[0]])
        for path, row in state['baseline'].items():
            if row['type'] == 'file':
                guest.execute(['matchpathcon', '-V', path])
        guest.execute(['visudo', '-c'])
        state.update(phase='prepared-interruption', boot=guest.boot_id())
        guest.save(state)
        result = json.loads(guest.execute([sys.executable, '-I', str(Path(__file__)),
                                          run_id, 'interrupt-root'], expected=99))
        assert result == dict(written=1, pending=3, profile_activation_attempted=False)
        assert helper.last(env)['status'] == 'files'
        assert states(helper, env, GENERATED) == state['baseline']
        return dict(phase='rollback', applied_profile_survived_reboot=True,
                    native_authselect_backup_restored=True, original_selection_and_outputs_restored=True,
                    file_transaction_rolled_back=True, sudo_syntax_valid=True,
                    interruption_before_profile_activation=True, pam_prerequisites_survived_reboot=True,
                    synthetic_pam_behavior_after_reboot=pam_behavior,
                    synthetic_ssh_password_session_after_reboot=ssh_behavior)
    assert phase == 'verify-root' and state['phase'] == 'prepared-interruption'
    assert helper.last(env)['status'] == 'files'
    with contextlib.redirect_stdout(io.StringIO()):
        assert system.apply(['yubikey']) == 2
    assert helper.recover(env) == 0
    assert helper.last(env)['status'] == 'recovered'
    assert states(helper, env, TARGETS) == state['profile_before_apply']
    assert states(helper, env, GENERATED) == state['baseline']
    assert states(helper, env, state['vendor']) == state['vendor']
    assert not os.path.lexists('/etc/u2f_mappings')
    guest.execute(['matchpathcon', '-V', TARGETS[0]])
    guest.execute(['authselect', 'check'])
    guest.execute(['visudo', '-c'])
    prerequisites.module_check(run_id)
    package_recovery = prerequisites.rollback(run_id)
    assert prerequisites.rollback(run_id)['original_package_inventory_restored']
    assert states(helper, env, GENERATED) == state['baseline']
    guest.execute(['authselect', 'check'])
    return dict(phase='verify', native_file_recovery_after_reboot=True,
                pending_work_blocked_new_application=True, original_profile_remains_valid=True,
                original_selection_and_outputs_restored=True, vendor_templates_preserved=True,
                no_enrollment_or_host_identity_used=True, synthetic_fixture_identity_removed=pam.identity() is None,
                restored_default_labels_valid=True, selinux='Enforcing',
                package_recovery=package_recovery, package_recovery_idempotent=True,
                full_authentication_reconstruction_proven=False, host_authentication_changed=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=('apply', 'rollback', 'verify', 'reboot', 'poweroff',
                                        'apply-root', 'rollback-root', 'verify-root', 'interrupt-root'))
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
