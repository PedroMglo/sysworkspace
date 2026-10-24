"""The real session bootstrap remains opt-in, isolated and distinct from login."""
import contextlib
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
import vm_session as fixture
import vm_session_packages as artifacts
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws


class SessionBootstrapVMTests(unittest.TestCase):
    def test_preview_does_not_export_fetch_or_create_processes(self):
        with patch.object(vm, 'run', side_effect=AssertionError('No commands')), patch.object(
                artifacts, 'prepare', side_effect=AssertionError('No prepare')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'session-bootstrap']), 0)
        data = json.loads(output.getvalue())
        self.assertFalse(data['execute'])
        self.assertEqual(data['boots'], 2)
        self.assertEqual(len(data['scenario_package_artifacts']), 375)
        self.assertIn('no host change', data['scope'])

    def test_all_phases_refuse_host_before_any_command_or_mutation(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No commands')), patch.object(
                vm, 'write_private', side_effect=AssertionError('No writes')):
            for phase in fixture.PHASES:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    fixture.check('a' * 32, phase)

    def test_long_phase_delegate_cannot_bypass_host_guard(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                fixture.subprocess, 'run', side_effect=AssertionError('No processes')), self.assertRaises(ValueError):
            fixture.delegate('a' * 32, 'apply-root')

    def test_compositor_version_refuses_host_before_account_reads_or_execution(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                fixture.pwd, 'getpwnam', side_effect=AssertionError('No account lookup')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No process')), self.assertRaises(ValueError):
            fixture.compositor_version('a' * 32)

    def test_non_enforcing_guest_refused_before_package_or_graphics_proof(self):
        with patch.object(vm_guest, 'guard'), patch.object(vm_guest, 'execute', return_value='Permissive\n'), \
                patch.object(fixture.graphics, 'check', side_effect=AssertionError('No graphics')), \
                patch.object(fixture.bootstrap, 'install', side_effect=AssertionError('No packages')), self.assertRaises(ValueError):
            fixture.check('a' * 32, 'apply-root')

    def test_cli_is_vm_only_and_stays_a_command_preview(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'session-bootstrap', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'session-bootstrap'])
        with patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
            ws.main(['test', '--environment', 'container', '--scenario', 'session-bootstrap', '--execute'])
        execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
