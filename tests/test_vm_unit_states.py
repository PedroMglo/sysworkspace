"""The native unit-state regression must stay isolated and opt-in."""
import contextlib
import io
import json
from pathlib import Path
import sys
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_common as vm
import vm_guest
import vm_unit_states as fixture
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws


class UnitStateVMTests(unittest.TestCase):
    def test_preview_has_no_launch_export_or_service_command(self):
        with patch.object(vm, 'run', side_effect=AssertionError('No commands')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'unit-states']), 0)
        data = json.loads(output.getvalue())
        self.assertFalse(data['execute'])
        self.assertEqual(data['boots'], 3)

    def test_all_phases_refuse_host_before_commands_or_mutation(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No command')), patch.object(
                vm, 'write_private', side_effect=AssertionError('No write')):
            for phase in fixture.PHASES:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    fixture.check('a' * 32, phase)

    def test_guest_requires_enforcing_before_any_fixture_write(self):
        with patch.object(vm_guest, 'guard'), patch.object(vm_guest, 'execute', return_value='Permissive\n'), \
                patch.object(vm, 'write_private', side_effect=AssertionError('No write')), self.assertRaises(ValueError):
            fixture.check('a' * 32, 'apply-root')

    def test_observed_state_without_matching_link_scope_is_rejected(self):
        with patch.object(vm_guest, 'execute', side_effect=['enabled-runtime', 'active']), patch.object(
                fixture.os.path, 'lexists', return_value=False), patch.object(Path, 'is_symlink', return_value=False), self.assertRaises(ValueError):
            fixture.expected('runtime', True)

    def test_cli_is_vm_only(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'unit-states', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'unit-states'])
        for environment in ('container', 'docker-config'):
            with patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
                ws.main(['test', '--environment', environment, '--scenario', 'unit-states', '--execute'])
            execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
