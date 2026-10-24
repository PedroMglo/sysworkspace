"""Repository reconstruction is opt-in and refuses the real workstation first."""
import base64
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_common as vm
import vm_guest
import vm_repositories as scenario
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import packages
import workstation as ws
from workstation_core import repository_bootstrap as bootstrap


class RepositoryVMTests(unittest.TestCase):
    def test_chatgpt_variant_is_exactly_two_opt_in_files_and_cli_preview_is_vm_only(self):
        with patch.object(vm, 'run', side_effect=AssertionError('No commands')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'chatgpt-repository']), 0)
        plan = json.loads(output.getvalue())
        self.assertEqual(plan['boots'], 3)
        self.assertFalse(plan['execute'])
        with patch.object(packages.subprocess, 'run', side_effect=AssertionError('Offline only')):
            payload = scenario.policy(packages, bootstrap, 'chatgpt')
        self.assertEqual({f['path'] for f in payload['files']},
                         {'/etc/yum.repos.d/chatgpt.repo',
                          '/etc/pki/rpm-gpg/RPM-GPG-KEY-chatgpt-3BFA0E4AE8B8CC16A2D9BA684A3B4A566C4660E4.asc'})
        self.assertEqual(payload['actions'], [])
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'chatgpt-repository', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'chatgpt-repository'])

    def test_chatgpt_variant_refuses_host_and_accidental_default_selection_before_any_write(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), \
                patch.object(vm_guest, 'execute', side_effect=AssertionError('No commands')), \
                patch.object(scenario, 'policy', side_effect=AssertionError('No payload')):
            for phase in scenario.PHASES:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    scenario.check('a' * 32, phase, 'chatgpt')
        manifest = copy.deepcopy(packages.load())
        manifest['grupos']['chatgpt']['omissao'] = True
        with patch.object(packages, 'load', return_value=manifest), self.assertRaises(ValueError):
            scenario.policy(packages, bootstrap, 'chatgpt')

    def test_preview_never_exports_launches_or_generates_credentials(self):
        with patch.object(vm, 'run', side_effect=AssertionError('No commands')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', scenario.SCENARIO]), 0)
        data = json.loads(output.getvalue())
        self.assertFalse(data['execute'])
        self.assertEqual(data['scenario'], scenario.SCENARIO)
        self.assertEqual(data['boots'], 3)
        self.assertEqual(data['power_cuts'], 0)
        self.assertIn('no DNF', data['scope'])

    def test_all_guest_phases_refuse_host_before_commands_policy_or_state(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No commands')), patch.object(
                vm_guest, 'save', side_effect=AssertionError('No state')), patch.object(
                scenario, 'policy', side_effect=AssertionError('No payload')):
            for phase in scenario.PHASES:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    scenario.check('a' * 32, phase)

    def test_real_manifest_policy_is_offline_bounded_file_only_and_does_not_adopt_packages(self):
        manifest = packages.load()
        before = json.dumps(manifest, sort_keys=True)
        with patch.object(packages.subprocess, 'run', side_effect=AssertionError('No process')):
            data = scenario.policy(packages, bootstrap)
        self.assertEqual(data['groups'], [scenario.SCENARIO])
        self.assertEqual(data['actions'], [])
        self.assertTrue(1 <= len(data['files']) <= 32)
        self.assertEqual(len({f['path'] for f in data['files']}), len(data['files']))
        self.assertIn('/etc/yum.repos.d/protonvpn-stable.repo', [f['path'] for f in data['files']])
        self.assertTrue(any(f['path'].startswith('/etc/pki/rpm-gpg/') for f in data['files']))
        self.assertEqual(json.dumps(manifest, sort_keys=True), before)

    def test_changed_payload_cannot_escape_paths_modes_ownership_or_file_only_scope(self):
        original = scenario.policy(packages, bootstrap)
        for kind in ('path', 'mode', 'owner', 'policy', 'version', 'groups', 'actions', 'link'):
            changed = copy.deepcopy(original)
            if kind == 'path':
                changed['files'][0]['path'] = '/etc/sudoers'
            elif kind == 'mode':
                changed['files'][0]['mode'] = '0o666'
            elif kind == 'owner':
                changed['files'][0]['owner'] = 'fedora:fedora'
            elif kind == 'policy':
                changed['files'][0]['install_policy'] = 'replace'
            elif kind == 'version':
                changed['version'] = 2
            elif kind == 'groups':
                changed['groups'] = ['network']
            elif kind == 'link':
                changed['files'][0]['existing_key_link'] = 'UNREVIEWED'
            else:
                changed['actions'] = [dict(kind='restart', unit='NetworkManager.service')]
            with self.subTest(kind=kind), patch.object(bootstrap, 'transaction', return_value=changed), self.assertRaises(ValueError):
                scenario.policy(packages, bootstrap)

    def test_source_mapping_does_not_accept_another_domains_file(self):
        command = ['sudo', 'install', '-m', '0644', str(packages.ROOT / 'domains/system/home/.local/bin/desktop-doctor'),
                   '/etc/yum.repos.d/example.repo']
        with patch.object(packages, 'plan', return_value=([command], [])), self.assertRaises(ValueError):
            scenario.policy(packages, bootstrap)

    def test_interruption_fixture_is_closed_disabled_and_has_no_root_actions(self):
        data = scenario.fixture(bootstrap)
        self.assertEqual(tuple(f['path'] for f in data['files']), scenario.FIXTURE_PATHS)
        self.assertEqual(data['actions'], [])
        self.assertEqual(data['version'], 3)
        for row in data['files']:
            content = base64.b64decode(row['content_b64'])
            self.assertIn(b'\nenabled=0\n', content)
            self.assertIn(b'https://example.invalid/disabled', content)
            self.assertEqual(hashlib.sha256(content).hexdigest(), row['sha256'])
            self.assertEqual(row['install_policy'], 'create-or-verify')
            self.assertEqual(row['owner'], 'root:root')

    def test_alias_fixture_uses_reviewed_key_bytes_with_fixed_public_siblings(self):
        payload = scenario.policy(packages, bootstrap)
        original = copy.deepcopy(payload)
        key = scenario.alias_fixture(payload)
        self.assertEqual(payload, original)
        self.assertEqual(key['actions'], [])
        self.assertEqual(len(key['files']), 1)
        file = key['files'][0]
        self.assertEqual(file['path'], str(scenario.KEY_ALIAS))
        self.assertEqual(file['existing_key_link'], scenario.KEY_CANONICAL.name)
        source = next(f for f in payload['files'] if f['path'].startswith('/etc/pki/rpm-gpg/'))
        self.assertEqual(file['content_b64'], source['content_b64'])
        self.assertEqual(file['sha256'], source['sha256'])

    def test_central_cli_delegates_only_to_vm_and_json_remains_preview(self):
        with patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', scenario.SCENARIO, '--json']), 0)
        run.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', scenario.SCENARIO])
        for environment in ('container', 'dms-outputs', 'docker-config'):
            with patch.object(ws.subprocess, 'run') as run, self.assertRaises(ValueError):
                ws.main(['test', '--environment', environment, '--scenario', scenario.SCENARIO, '--execute'])
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
