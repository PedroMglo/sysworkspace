"""Credential control-plane tests use synthetic metadata, never a physical key."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core.security_center.audit import Center, Reader
from workstation_core.security_center.cli import add_parsers, handle, save_private
from workstation_core.security_center.helpers import NAMES, inspect
from workstation_core.security_center.model import STAGES, credential, digest, public_projection
from workstation_core.security_center.planning import rotation_plan


class SecurityCenterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='sysworkspace-security-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / 'account'
        self.home.mkdir()
        self.calls = []
        def reader(program, *argv, **kwargs):
            self.calls.append((program, argv, kwargs))
            raise FileNotFoundError('fixture unavailable')
        self.center = Center(self.root, self.home, reader=reader)

    def record(self):
        return dict(id='personal-ssh', type='ssh-fido2', purpose='Personal SSH', owner='personal',
                    fingerprint=None, provider='OpenSSH / FIDO2', state='observed', reviewed_at=None,
                    rotation='loss-or-compromise', dependencies=[], destinations=['private-server'])

    def test_schema_refuses_secret_fields_and_publication_needs_exact_approval_and_scanner(self):
        row = self.record()
        self.assertEqual(credential(row)['id'], 'personal-ssh')
        with self.assertRaises(ValueError):
            credential(dict(row, password='fixture sentinel'))
        self.assertEqual(public_projection(row, {}), {})
        approval = {'purpose': digest(row['purpose'])}
        with self.assertRaises(ValueError):
            public_projection(row, approval)
        scanned = []
        self.assertEqual(public_projection(row, approval, scanner=lambda *v: scanned.append(v)),
                         {'purpose': 'Personal SSH'})
        self.assertEqual(len(scanned), 1)
        with self.assertRaises(ValueError):
            public_projection(dict(row, purpose='changed'), approval, scanner=lambda *v: None)

    def test_alternate_home_never_queries_live_hardware_agents_or_git(self):
        data = self.center.audit()
        self.assertTrue(data['read_only'])
        self.assertFalse(data['credentials_changed'])
        self.assertFalse(self.calls)
        for name in ('hardware', 'git-signing', 'ssh-agent', 'secret-service', 'agents'):
            self.assertEqual(data['sections'][name]['status'], 'not-checked')

    def test_home_environment_override_is_not_authority_for_native_probes(self):
        with patch.dict(os.environ, HOME=str(self.home)):
            center = Center(self.root, self.home, reader=self.center.reader)
            data = center.audit()
        self.assertFalse(center.native)
        self.assertFalse(self.calls)
        self.assertEqual(data['sections']['hardware']['status'], 'not-checked')

    def test_native_reader_rejects_mutating_commands_before_any_subprocess(self):
        cases = [('ykman', 'fido', 'reset'), ('ssh-keygen', '-K'),
                 ('ssh-keygen', '-t', 'ed25519-sk'), ('gpg', '--card-edit'),
                 ('git', 'config', '--global', 'commit.gpgsign', 'false'),
                 ('keepassxc-cli', 'db-edit'), ('sudo', '-n', 'true')]
        with patch('subprocess.run', side_effect=AssertionError('Must not execute')):
            for argv in cases:
                with self.subTest(argv=argv), self.assertRaises(ValueError):
                    Reader()(*argv)

    def test_native_fingerprint_input_cannot_be_a_private_key_or_include_comments(self):
        argv = ('-l', '-E', 'sha256', '-f', '/dev/stdin')
        self.assertFalse(Reader.allowed('ssh-keygen', argv, 'PRIVATE-KEY-SENTINEL'))
        self.assertFalse(Reader.allowed('ssh-keygen', argv, 'ssh-ed25519 AAAA PRIVATE-COMMENT'))
        self.assertTrue(Reader.allowed('ssh-keygen', argv, 'ssh-ed25519 AAAA\n'))

    def test_public_files_and_sk_algorithms_do_not_claim_private_material_or_physical_binding(self):
        from workstation_core.security_center.presentation import details_text
        rows = [dict(public_file='fixture.pub', type='ssh-ed25519', fingerprint='public-fingerprint',
                     reference_present=False, hardware_backed_algorithm=False),
                dict(public_file='hardware.pub', type='sk-ssh-ed25519@openssh.com', fingerprint='public-fingerprint',
                     reference_present=True, hardware_backed_algorithm=True),
                dict(public_file='card.pub', type='ssh-ed25519', fingerprint='public-fingerprint',
                     reference_present=True, hardware_backed_algorithm=False)]
        text = details_text({'sections': {'ssh-public-keys': dict(status='confirmed', summary='fixture', data={'keys': rows})}}, 'keys')
        self.assertIn('Só ficheiro público', text)
        self.assertIn('ligação à YubiKey física não é ensaiada', text)
        self.assertIn('não distingue software de OpenPGP/PIV', text)

    def test_helpers_are_only_parsed_and_literals_never_exported(self):
        folder = self.home / '.local/bin'
        folder.mkdir(parents=True)
        for name in NAMES:
            path = folder / name
            path.write_text("import subprocess\nfrom pathlib import Path\n"
                            "subprocess.run(['never-execute-this', 'PRIVATE-SENTINEL'])\n"
                            "Path('/private/VAULT-SENTINEL').write_text('TOKEN-SENTINEL')\n")
            path.chmod(0o700)
        with patch('subprocess.run', side_effect=AssertionError('No program may execute')):
            rows = inspect(self.home)
        text = json.dumps(rows)
        for secret in ('PRIVATE-SENTINEL', 'VAULT-SENTINEL', 'TOKEN-SENTINEL'):
            self.assertNotIn(secret, text)
        self.assertTrue(all(row['data']['executed'] is False for row in rows))
        self.assertTrue(all(row['data']['external_execution_possible'] for row in rows))
        self.assertEqual((folder / NAMES[0]).stat().st_mode & 0o777, 0o700)

    def test_helpers_refuse_symlinks_without_reading_their_targets(self):
        folder = self.home / '.local/bin'
        folder.mkdir(parents=True)
        target = self.root / 'private'
        target.write_text('DO-NOT-CAPTURE')
        (folder / NAMES[0]).symlink_to(target)
        rows = inspect(self.home)
        self.assertEqual(rows[0]['status'], 'unknown')
        self.assertNotIn('DO-NOT-CAPTURE', json.dumps(rows))

    def test_hardware_parses_usb_nfc_caps_without_serial_or_pin(self):
        self.center.reader = lambda *args: (0, 'Device type: YubiKey 5 NFC\nFirmware version: 5.7.4\n'
            'Serial number: PRIVATE-SERIAL\nFIDO2 Enabled Enabled\nPIV Enabled Enabled\n')
        value = self.center.hardware()
        self.assertTrue(value['data']['ed25519_resident_uv'])
        self.assertNotIn('PRIVATE-SERIAL', json.dumps(value))
        self.assertEqual(value['data']['pin_state'], 'not-checked')
        self.center.reader = lambda *args: (1, 'PRIVATE-PIN-ERROR')
        self.assertEqual(self.center.hardware()['status'], 'unknown')
        self.assertNotIn('PRIVATE-PIN-ERROR', json.dumps(self.center.hardware()))

    def test_fips_or_unknown_firmware_does_not_silently_choose_ed25519(self):
        self.center.reader = lambda *args: (0, 'Device type: YubiKey 5 FIPS\nFirmware version: 5.7.4\nFIDO2 Enabled\n')
        self.assertIsNone(self.center.hardware()['data']['ed25519_resident_uv'])

    def test_ecdsa_is_explicit_and_cannot_silently_reduce_resident_uv_requirements(self):
        path = self.home / 'new-reference'
        hardware = {'ed25519_resident_uv': False, 'ecdsa_resident_uv': True}
        default = rotation_plan('ssh-fido2', 'review', reference=path, hardware=hardware)
        self.assertEqual(default['commands'], [])
        chosen = rotation_plan('ssh-fido2', 'review', reference=path, hardware=hardware, algorithm='ecdsa-sk')
        self.assertIn('ecdsa-sk', chosen['commands'][0]['argv'])
        self.assertIn('resident', chosen['commands'][0]['argv'])
        self.assertIn('verify-required', chosen['commands'][0]['argv'])
        self.assertEqual(rotation_plan('ssh-fido2', 'review', reference=path,
            hardware={'ecdsa_resident_uv': False}, algorithm='ecdsa-sk')['commands'], [])
        self.assertFalse(path.exists())

    def test_ssh_inputs_do_not_evaluate_match_exec_includes_or_private_keys(self):
        folder = self.home / '.ssh'
        folder.mkdir()
        (folder / 'config').write_text('Host private-server\n IdentityFile ~/.ssh/private\n'
                                      'Match exec "touch SHOULD-NOT-EXIST"\nInclude private-config\n')
        (folder / 'private').write_text('PRIVATE-KEY-SENTINEL')
        value = self.center.ssh_configuration()
        self.assertTrue(value['data']['match_exec_present'])
        self.assertEqual(value['data']['includes_not_followed'], 1)
        self.assertFalse(self.calls)
        self.assertFalse((self.root / 'SHOULD-NOT-EXIST').exists())
        self.assertNotIn('PRIVATE-KEY-SENTINEL', json.dumps(value))

    def test_selected_agent_configuration_ignores_secret_values_and_never_executes(self):
        from workstation_core.security_center.configuration import selected
        folder = self.home / '.gnupg'
        folder.mkdir()
        (folder / 'gpg-agent.conf').write_text('enable-ssh-support\npinentry-program /usr/bin/fixture\n'
                                              'include PRIVATE-SENTINEL\n')
        (folder / 'gpg.conf').write_text('keyserver https://PRIVATE-SERVER\n')
        (folder / 'private-keys-v1.d').mkdir()
        (folder / 'private-keys-v1.d/NEVER-READ').write_text('PRIVATE-KEY-SENTINEL')
        with patch('subprocess.run', side_effect=AssertionError('No native agent')):
            value = selected(self.home)
        text = json.dumps(value)
        for private in ('PRIVATE-SENTINEL', 'PRIVATE-SERVER', 'PRIVATE-KEY-SENTINEL', 'NEVER-READ'):
            self.assertNotIn(private, text)
        self.assertIn('enable-ssh-support', text)
        self.assertIn('/usr/bin/fixture', text)

    def test_authselect_reports_selection_not_authentication_success(self):
        from workstation_core.security_center.configuration import authselect
        calls = []
        def reader(*argv):
            calls.append(argv)
            return (0, 'custom/fixture with-pam-u2f\n') if argv[1] == 'current' else (0, '')
        row = authselect(reader)
        self.assertEqual(row['data']['profile'], 'custom/fixture')
        self.assertEqual(row['data']['sudo_policy'], 'not-checked')
        self.assertEqual(row['data']['pam_login_test'], 'not-checked')
        self.assertEqual(calls, [('authselect', 'current', '--raw'), ('authselect', 'check')])

    def test_all_rotation_types_have_blocked_native_stages_and_no_universal_expiry(self):
        from workstation_core.security_center.model import TYPES
        for kind in TYPES:
            data = rotation_plan(kind, 'loss')
            self.assertEqual(tuple(row['stage'] for row in data['stages']), STAGES)
            self.assertFalse(data['execution_supported'])
            self.assertFalse(data['machine_changed'])
            self.assertTrue(all(row['status'] == 'blocked' for row in data['stages'][3:]))
            self.assertFalse(data['recovery']['automatic_rollback'])
            self.assertNotIn('expiry', data)

    def test_ssh_enrollment_is_only_preview_and_never_replaces_a_reference(self):
        path = self.home / 'new-reference'
        data = rotation_plan('ssh-fido2', 'review', reference=path, hardware={'ed25519_resident_uv': True})
        argv = data['commands'][0]['argv']
        self.assertIn('ed25519-sk', argv)
        self.assertIn('resident', argv)
        self.assertIn('verify-required', argv)
        self.assertFalse(path.exists())
        path.write_text('EXISTING-REFERENCE')
        data = rotation_plan('ssh-fido2', 'review', reference=path, hardware={'ed25519_resident_uv': True})
        self.assertEqual(data['commands'], [])
        self.assertEqual(path.read_text(), 'EXISTING-REFERENCE')

    def test_cli_has_no_execution_reset_pin_or_revocation_switch(self):
        parser = argparse.ArgumentParser()
        add_parsers(parser.add_subparsers(dest='command'))
        for flag in ('--execute', '--reset', '--pin', '--revoke'):
            with patch('sys.stderr'), self.assertRaises(SystemExit):
                parser.parse_args(['security', 'plan', flag])
        args = parser.parse_args(['security', 'helpers', '--target-home', str(self.home), '--json'])
        with patch('workstation_core.experience.runtime.require_normal_user'), patch('builtins.print') as output:
            handle(args, self.root)
        self.assertFalse(json.loads(output.call_args.args[0])['executed'])

    def test_private_reports_require_git_exclusion_and_never_overwrite(self):
        subprocess.run(['git', 'init', '--quiet', str(self.root)], check=True)
        with self.assertRaises(ValueError):
            save_private(self.root, {'private': True})
        (self.root / '.gitignore').write_text('local/\n')
        first = Path(save_private(self.root, {'private': True}))
        second = Path(save_private(self.root, {'private': False}))
        self.assertNotEqual(first, second)
        self.assertEqual(first.stat().st_mode & 0o777, 0o600)
        self.assertEqual(first.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual(json.loads(first.read_text()), {'private': True})

    def test_private_report_refuses_linked_local_and_report_directories(self):
        with tempfile.TemporaryDirectory(prefix='outside-report-fixture-') as temporary:
            outside = Path(temporary)
            sentinel = outside / 'preserved.txt'
            sentinel.write_text('preserved')
            for component in ('local', 'security'):
                with self.subTest(component=component):
                    root = self.root / (component + '-repository')
                    subprocess.run(['git', 'init', '--quiet', str(root)], check=True)
                    (root / '.gitignore').write_text('local/\n')
                    if component == 'security':
                        (root / 'local').mkdir(mode=0o700)
                    (root / 'local' if component == 'local' else root / 'local/security').symlink_to(
                        outside, target_is_directory=True)
                    with self.assertRaises(ValueError):
                        save_private(root, {'private': 'fixture report'})
                    self.assertEqual(list(outside.iterdir()), [sentinel])
                    self.assertEqual(sentinel.read_text(), 'preserved')

    def test_private_report_rejects_directory_replaced_before_open(self):
        subprocess.run(['git', 'init', '--quiet', str(self.root)], check=True)
        (self.root / '.gitignore').write_text('local/\n')
        with tempfile.TemporaryDirectory(prefix='outside-report-race-') as temporary:
            outside = Path(temporary)
            original = os.open
            swapped = False

            def replace(path, *args, **kwargs):
                nonlocal swapped
                if path == 'security' and not swapped:
                    swapped = True
                    (self.root / 'local/security').rename(self.root / 'local/preserved-security')
                    (self.root / 'local/security').symlink_to(outside, target_is_directory=True)
                return original(path, *args, **kwargs)

            with patch('workstation_core.security_center.cli.os.open', side_effect=replace):
                with self.assertRaises(ValueError):
                    save_private(self.root, {'private': 'fixture report'})
            self.assertTrue(swapped)
            self.assertFalse(list(outside.iterdir()))
            self.assertFalse(list((self.root / 'local/preserved-security').iterdir()))


if __name__ == '__main__':
    unittest.main()
