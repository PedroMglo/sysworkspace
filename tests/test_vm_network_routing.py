"""Routing tests are opt-in and refuse the host before commands or fixtures."""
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
import vm_guest
import vm_network_routing as routing
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws

ROOT = Path(__file__).resolve().parents[1]


class RoutingVMTests(unittest.TestCase):
    def test_every_entry_phase_refuses_the_host_before_any_command_or_privileged_child(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-a-test-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No host command')), patch.object(
                routing, 'policy', side_effect=AssertionError('No host fixture')), patch.object(
                routing.subprocess, 'Popen', side_effect=AssertionError('No host child')):
            for phase in ('verify', 'verify-root', 'poweroff'):
                with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, 'only runs'):
                    routing.check('a' * 32, phase)

    def test_preview_is_one_boot_and_does_not_export_or_start_a_vm(self):
        with patch.object(fedora_vm.vm, 'run', side_effect=AssertionError('Preview only')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), patch.object(
                fedora_vm.subprocess, 'Popen', side_effect=AssertionError('No VM')):
            for scenario, boots in (('network-routing', 1), ('journald', 3), ('home-recovery', 3)):
                with self.subTest(scenario=scenario), contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(fedora_vm.main(['--scenario', scenario]), 0)
                report = json.loads(output.getvalue())
                self.assertFalse(report['execute'])
                self.assertEqual(report['boots'], boots)
                self.assertEqual(report['power_cuts'], 2 if scenario == 'home-recovery' else 0)
        self.assertIn('dummy-only', fedora_vm.SCENARIOS['network-routing'][1])

    def test_policy_derives_the_existing_helper_and_verifier_without_host_reads(self):
        from workstation_core import audit
        with patch.object(audit, 'command', side_effect=AssertionError('Offline policy')):
            _, resource, source = routing.policy(ROOT)
        self.assertEqual(resource['id'], 'check:routing')
        self.assertEqual(source, ROOT / 'domains/networking/files/usr/local/sbin/proton-tailscale-routing')
        self.assertEqual(resource['configuration'], 'system:/usr/local/sbin/proton-tailscale-routing')

    def test_policy_rejects_missing_duplicate_or_changed_deployment_metadata(self):
        manifest = json.loads((ROOT / 'manifests/system.json').read_text())
        entry = next(row for row in manifest['files'] if row['path'] == '/usr/local/sbin/proton-tailscale-routing')
        cases = [[], [entry, entry], [dict(entry, mode='0o644')],
                 [dict(entry, owner='nobody:nobody')], [dict(entry, group='other')]]
        for files in cases:
            with self.subTest(files=files), patch.object(routing.json, 'loads', return_value=dict(files=copy.deepcopy(files))), \
                    self.assertRaisesRegex(ValueError, 'only the reviewed helper'):
                routing.policy(ROOT)

    def test_central_cli_delegates_only_to_the_disposable_vm(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'network-routing', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'network-routing'])
        for environment in ('container', 'dms-outputs'):
            with patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
                ws.main(['test', '--environment', environment, '--scenario', 'network-routing', '--execute'])
            execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
