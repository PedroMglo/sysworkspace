"""Whole network rehearsal: bounded sources, guest-only changes and reused pins."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_common as vm
import vm_guest
import vm_network as fixture
import vm_network_packages as packages
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import workstation as ws

ROOT = Path(__file__).resolve().parents[1]


class NetworkVMTests(unittest.TestCase):
    def test_preview_never_exports_downloads_or_runs_commands(self):
        with patch.object(vm, 'run', side_effect=AssertionError('No commands')), patch.object(
                packages, 'prepare', side_effect=AssertionError('No downloads')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', fixture.GROUP]), 0)
        data = json.loads(output.getvalue())
        self.assertFalse(data['execute'])
        self.assertEqual(data['boots'], 3)
        self.assertEqual(len(data['scenario_package_artifacts']), 13)
        self.assertIn('explicit consumer-stop', data['scope'])

    def test_every_entrypoint_refuses_host_before_paths_commands_or_packages(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No commands')), patch.object(
                packages, 'install', side_effect=AssertionError('No packages')), patch.object(
                vm, 'write_private', side_effect=AssertionError('No writes')):
            for phase in fixture.PHASES:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    fixture.check('a' * 32, phase)

    def test_non_enforcing_guest_refused_before_payload_or_packages(self):
        with patch.object(vm_guest, 'guard'), patch.object(vm_guest, 'execute', return_value='Permissive\n'), \
                patch.object(fixture, 'policy', side_effect=AssertionError('No payload')), \
                patch.object(packages, 'install', side_effect=AssertionError('No package transaction')):
            for phase in [p for p in fixture.PHASES if p.endswith('-root')]:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    fixture.check('a' * 32, phase)

    def test_payload_refuses_resource_privilege_or_action_expansion(self):
        original = fixture.policy(system)
        for kind in ('group', 'duplicate', 'path', 'owner', 'mode', 'action', 'order'):
            changed = copy.deepcopy(original)
            if kind == 'group':
                changed['groups'].append('session')
            elif kind == 'duplicate':
                changed['files'].append(dict(changed['files'][0]))
            elif kind in ('path', 'owner', 'mode'):
                changed['files'][0][kind] = {'path': '/etc/another.conf', 'owner': 'nobody:nobody', 'mode': '04755'}[kind]
            elif kind == 'action':
                changed['actions'].append(dict(kind='disable', unit='NetworkManager.service'))
            else:
                changed['actions'].reverse()
            with self.subTest(kind=kind), patch.object(system, 'transaction', return_value=changed), self.assertRaises(ValueError):
                fixture.policy(system)

    def test_existing_signed_prerequisite_records_are_reused_exactly(self):
        rows = {v['name']: v for v in packages.packages(ROOT)}
        self.assertEqual(len(rows), 13)
        for value in packages.firewall.packages(ROOT):
            self.assertEqual(rows[value['name']], value)
        for value in packages.power.packages(ROOT):
            if value['name'] in packages.POWER_SHARED:
                self.assertEqual(rows[value['name']], value)

    def test_unpinned_own_artifact_is_refused_without_download(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / 'automation/testing'
            target.mkdir(parents=True)
            for name in ('network', 'firewall', 'power'):
                (target / (name + '-packages.json')).write_bytes((ROOT / 'automation/testing' / (name + '-packages.json')).read_bytes())
            original = json.loads((target / 'network-packages.json').read_text())
            for key, value in [('url', 'https://example.org/unsigned.rpm'), ('size', 0), ('sha256', '0' * 63),
                               ('filename', '../escape.rpm'), ('evra', '0:1.fc45.x86_64')]:
                changed = copy.deepcopy(original)
                changed['packages'][0][key] = value
                (target / 'network-packages.json').write_text(json.dumps(changed))
                with self.subTest(key=key), patch.object(vm, 'fetch', side_effect=AssertionError('No download')), self.assertRaises(ValueError):
                    packages.packages(root)

    def test_package_install_and_recovery_refuse_host_before_metadata(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                packages, 'packages', side_effect=AssertionError('No metadata')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No commands')):
            for operation in (packages.install, packages.rollback):
                with self.subTest(operation=operation.__name__), self.assertRaises(ValueError):
                    operation('a' * 32)

    def test_cockpit_conditional_policy_cannot_use_a_different_release(self):
        data = json.loads((ROOT / 'automation/testing/network-packages.json').read_text())
        policy = data['packages'][1]
        policy.update(evra='0:999-1.fc44.x86_64', filename='cockpit-ws-selinux-999-1.fc44.x86_64.rpm',
                      url='https://dl.fedoraproject.org/pub/fedora/linux/releases/44/Everything/x86_64/os/Packages/c/cockpit-ws-selinux-999-1.fc44.x86_64.rpm')
        with patch.object(Path, 'read_text', return_value=json.dumps(data)), self.assertRaisesRegex(ValueError, 'versions must match'):
            packages.packages(ROOT)

    def test_generated_output_cleanup_refuses_unexpected_entry_before_deletion(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            for name in fixture.MAP_FILES | {'unrelated-private-output'}:
                (output / name).write_text('preserve')
            before = {p.name for p in output.iterdir()}
            with patch.object(fixture, 'NETMAP', output), self.assertRaises(AssertionError):
                fixture.remove_netmap_outputs()
            self.assertEqual({p.name for p in output.iterdir()}, before)

    def test_cli_scenario_is_vm_only(self):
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
