"""Forced power loss is restricted to the disposable VM child and guarded guest."""
import contextlib
import io
import json
from pathlib import Path
import signal
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_guest
import vm_home_recovery
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws


class HomeRecoveryVMTests(unittest.TestCase):
    def test_every_guest_phase_refuses_the_host_before_mutation_or_commands(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-a-disposable-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No host command')), patch.object(
                vm_home_recovery, 'manager', side_effect=AssertionError('No host fixture')):
            for phase in ('apply', 'rollback', 'verify', 'crash-apply', 'crash-rollback', 'reboot', 'poweroff'):
                with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, 'only runs'):
                    vm_home_recovery.check('a' * 32, phase)

    def test_default_preview_names_the_two_power_cuts_without_starting_or_exporting_anything(self):
        with patch.object(fedora_vm.vm, 'run', side_effect=AssertionError('Preview only')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), patch.object(
                fedora_vm.subprocess, 'Popen', side_effect=AssertionError('No VM')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'home-recovery']), 0)
        data = json.loads(output.getvalue())
        self.assertFalse(data['execute'])
        self.assertEqual(data['power_cuts'], 2)
        self.assertIn('Synthetic HOME', data['scope'])

    def test_power_cut_requires_live_verified_identity_before_signalling(self):
        child = Mock(pid=12345)
        child.poll.return_value = None
        with patch.object(fedora_vm.vm, 'process_stamp', return_value=None), self.assertRaises(ValueError):
            fedora_vm.hard_power_cut(child, 'a' * 32, '123')
        child.kill.assert_not_called()
        child.wait.assert_not_called()
        child.returncode = -signal.SIGKILL
        with patch.object(fedora_vm.vm, 'process_stamp', return_value='123') as checked:
            fedora_vm.hard_power_cut(child, 'a' * 32, '123')
        checked.assert_called_once_with(child.pid, 'a' * 32, '123')
        child.kill.assert_called_once()
        child.wait.assert_called_once_with(timeout=20)

    def test_central_cli_exposes_power_cut_scenario_only_for_vm(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'home-recovery', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'home-recovery'])
        for environment in ('container', 'dms-outputs'):
            with patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
                ws.main(['test', '--environment', environment, '--scenario', 'home-recovery', '--execute'])
            execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
