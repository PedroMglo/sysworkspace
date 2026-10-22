"""The hardware policy exercise is opt-in and cannot mutate the workstation."""
import contextlib
import copy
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
import vm_peripherals
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import workstation as ws


class PeripheralVMTests(unittest.TestCase):
    def test_preview_does_not_export_launch_or_generate_credentials(self):
        with patch.object(vm, 'run', side_effect=AssertionError('No commands')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'peripheral-rules']), 0)
        plan = json.loads(output.getvalue())
        self.assertFalse(plan['execute'])
        self.assertEqual(plan['scenario'], 'peripheral-rules')
        self.assertIn('no device trigger', plan['scope'])

    def test_every_guest_phase_refuses_the_workstation_before_commands_or_state(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No commands')), patch.object(
                vm_guest, 'save', side_effect=AssertionError('No state')):
            for phase in ('apply', 'rollback', 'verify', 'reboot', 'poweroff',
                          'interrupt-root', 'sentinel-root', 'cleanup-root'):
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    vm_peripherals.check('a' * 32, phase)

    def test_payload_is_limited_to_reviewed_paths_metadata_and_no_udev_activation(self):
        payload = vm_peripherals.policy(system)
        self.assertEqual(tuple(f['path'] for f in payload['files']), vm_peripherals.TARGETS)
        self.assertEqual(payload['groups'], ['peripheral-rules'])
        for kind in ('file', 'action', 'owner', 'mode', 'order'):
            changed = copy.deepcopy(payload)
            if kind == 'file':
                changed['files'].append(dict(changed['files'][0], path='/etc/another-project.rules'))
            elif kind == 'action':
                changed['actions'].append(dict(kind='restart', unit='systemd-udevd.service'))
            elif kind == 'owner':
                changed['files'][0]['owner'] = 'another-user:input'
            elif kind == 'mode':
                changed['files'][0]['mode'] = '0o666'
            else:
                changed['files'].reverse()
            with self.subTest(kind=kind), patch.object(
                    system, 'transaction', return_value=changed), self.assertRaises(ValueError):
                vm_peripherals.policy(system)

    def test_central_cli_delegates_only_the_vm_scenario(self):
        with patch.object(ws.subprocess, 'run') as executed, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'peripheral-rules', '--json']), 0)
        executed.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'peripheral-rules'])
        for environment in ('container', 'dms-outputs'):
            with patch.object(ws.subprocess, 'run') as executed, self.assertRaises(ValueError):
                ws.main(['test', '--environment', environment, '--scenario', 'peripheral-rules', '--execute'])
            executed.assert_not_called()


if __name__ == '__main__':
    unittest.main()
