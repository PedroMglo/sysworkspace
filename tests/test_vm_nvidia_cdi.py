"""CDI rehearsal stays in an Enforcing disposable guest with synthetic consumers."""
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
import vm_nvidia_cdi as fixture
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import workstation as ws


class NvidiaCDIVMTests(unittest.TestCase):
    def test_preview_never_exports_or_runs_commands(self):
        with patch.object(vm, 'run', side_effect=AssertionError('No commands')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', fixture.GROUP]), 0)
        data = json.loads(output.getvalue())
        self.assertFalse(data['execute'])
        self.assertEqual(data['boots'], 3)
        self.assertIn('no vendor toolkit', data['scope'])

    def test_all_phases_refuse_host_before_paths_or_commands(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No commands')), patch.object(
                vm, 'write_private', side_effect=AssertionError('No writes')):
            for phase in fixture.PHASES:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    fixture.check('a' * 32, phase)

    def test_non_enforcing_guest_refused_before_fixture_or_payload(self):
        with patch.object(vm_guest, 'guard'), patch.object(vm_guest, 'execute', return_value='Permissive\n'), \
                patch.object(fixture, 'policy', side_effect=AssertionError('No payload')), \
                patch.object(vm, 'write_private', side_effect=AssertionError('No writes')):
            for phase in [p for p in fixture.PHASES if p.endswith('-root')]:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    fixture.check('a' * 32, phase)

    def test_policy_refuses_extra_targets_privileges_or_actions(self):
        original = fixture.policy(system)
        for kind in ('group', 'file', 'path', 'owner', 'mode', 'action', 'watch', 'order'):
            changed = copy.deepcopy(original)
            if kind == 'group':
                changed['groups'].append('power')
            elif kind == 'file':
                changed['files'].append(dict(changed['files'][0]))
            elif kind in ('path', 'owner', 'mode'):
                changed['files'][0][kind] = {'path': '/etc/another.conf', 'owner': 'nobody:nobody', 'mode': '04755'}[kind]
            elif kind == 'action':
                changed['actions'].append(dict(kind='enable', unit='another.service'))
            elif kind == 'watch':
                changed['actions'][1]['watch'].append('/')
            else:
                changed['actions'].reverse()
            with self.subTest(kind=kind), patch.object(system, 'transaction', return_value=changed), self.assertRaises(ValueError):
                fixture.policy(system)

    def test_condition_chain_cannot_drop_base_or_prepend_helper(self):
        base, helper = '/usr/bin/test -f synthetic-allow', str(fixture.HELPER)
        for installed, value in ((True, base), (True, helper), (True, helper + ';' + base),
                                 (False, helper + ';' + base), (False, '')):
            with self.subTest(installed=installed, value=value), patch.object(
                    fixture, 'unit_property', return_value=value), self.assertRaises(ValueError):
                fixture.condition_check(installed)
        for installed, value in ((False, base), (True, base + ';' + helper)):
            with patch.object(fixture, 'unit_property', return_value=value):
                fixture.condition_check(installed)

    def test_synthetic_units_do_not_execute_vendor_or_enable_themselves(self):
        for text in (fixture.SERVICE_TEXT, fixture.WATCH_TEXT):
            for forbidden in ('nvidia-smi', 'nvidia-ctk', 'modprobe', '[Install]', 'WantedBy='):
                self.assertNotIn(forbidden, text)
        self.assertIn('PrivateDevices=yes', fixture.SERVICE_TEXT)
        self.assertIn(f'BindReadOnlyPaths={fixture.PCI}:/sys/bus/pci/devices', fixture.SERVICE_TEXT)
        self.assertIn('ExecStart=/usr/bin/touch ' + str(fixture.MARKER), fixture.SERVICE_TEXT)

    def test_cli_rejects_scenario_outside_vm(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', fixture.GROUP, '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', fixture.GROUP])
        for environment in ('container', 'docker-config', 'dms-outputs'):
            with patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
                ws.main(['test', '--environment', environment, '--scenario', fixture.GROUP, '--execute'])
            execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
