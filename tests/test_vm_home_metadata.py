"""SELinux failure tests can mutate only the identity-checked disposable guest."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_guest
import vm_home_metadata
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import queries


class HomeMetadataVMTests(unittest.TestCase):
    def test_every_phase_refuses_native_commands_and_fixture_creation(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-a-disposable-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No native command')), patch.object(
                vm_home_metadata, 'manager', side_effect=AssertionError('No native fixture')):
            for phase in ('apply', 'rollback', 'verify', 'crash-apply', 'crash-rollback', 'reboot', 'poweroff'):
                with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, 'only runs'):
                    vm_home_metadata.check('a' * 32, phase)

    def test_preview_declares_two_power_cuts_without_starting_or_exporting(self):
        with patch.object(fedora_vm.vm, 'run', side_effect=AssertionError('Preview')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'home-metadata']), 0)
        result = json.loads(output.getvalue())
        self.assertFalse(result['execute'])
        self.assertEqual(result['boots'], 3)
        self.assertEqual(result['power_cuts'], 2)
        self.assertIn('SELinux enforcing', result['scope'])

    def test_cli_choices_and_controller_scenarios_cannot_silently_diverge(self):
        self.assertEqual(set(queries.TEST_SCENARIOS['vm']), set(fedora_vm.SCENARIOS))

    def test_central_cli_limits_metadata_scenario_to_vm(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'home-metadata', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'home-metadata'])
        for environment in ('container', 'dms-outputs'):
            with patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
                ws.main(['test', '--environment', environment, '--scenario', 'home-metadata', '--execute'])
            execute.assert_not_called()

    def test_fedora_binding_is_a_deliberate_default_profile_dependency(self):
        manifest = json.loads((ws.ROOT / 'manifests/packages.json').read_text())
        self.assertIn('python3-libselinux', manifest['grupos']['desktop-base']['pacotes'])
        observed = next(row for row in manifest['installed'] if row['name'] == 'python3-libselinux')
        self.assertEqual(observed['group'], 'desktop-base')


if __name__ == '__main__':
    unittest.main()
