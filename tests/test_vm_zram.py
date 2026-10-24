"""Guest identity and closed package/input boundaries precede native Zram work."""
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
import rebuild_check
import vm_guest
import vm_zram as fixture
import vm_zram_packages as packages
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import workstation as ws


class ZramVmTests(unittest.TestCase):
    def test_plan_pins_two_signed_guest_prerequisites_and_five_boots_without_execution(self):
        with patch.object(fedora_vm.vm, 'run', side_effect=AssertionError('No process')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'zram']), 0)
        value = json.loads(output.getvalue())
        self.assertFalse(value['execute'])
        self.assertEqual(value['boots'], 5)
        self.assertEqual({p['name'] for p in value['scenario_package_artifacts']},
                         {'zram-generator', 'zram-generator-defaults'})

    def test_cli_delegates_only_to_vm_without_running_during_preview(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'zram', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'zram'])
        for environment in ('container', 'dms-outputs', 'docker-config'):
            with self.subTest(environment=environment), patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
                ws.main(['test', '--environment', environment, '--scenario', 'zram', '--execute'])
            execute.assert_not_called()

    def test_container_constructs_every_group_separately_including_deferred_input(self):
        with patch.object(system.subprocess, 'run', side_effect=AssertionError('No native process')):
            payloads = rebuild_check.system_payloads()
        self.assertEqual({tx['groups'][0] for tx in payloads}, set(system.MANIFEST['groups']))
        self.assertTrue(all(len(tx['groups']) == 1 for tx in payloads))
        self.assertEqual({f['path'] for tx in payloads for f in tx['files']},
                         {f['path'] for f in system.MANIFEST['files']})
        self.assertEqual(next(tx['actions'] for tx in payloads if tx['groups'] == ['zram']), [])

    def test_every_phase_refuses_host_before_packages_sysfs_or_source_access(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), \
                patch.object(vm_guest, 'execute', side_effect=AssertionError('No process')), \
                patch.object(fixture, 'swap_state', side_effect=AssertionError('No sysfs')), \
                patch.object(packages, 'install', side_effect=AssertionError('No packages')):
            for phase in fixture.PHASES:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    fixture.check('a' * 32, phase)

    def test_root_phases_require_enforcing_and_reject_extra_or_active_payloads(self):
        with patch.object(vm_guest, 'guard'), patch.object(vm_guest, 'execute', return_value='Permissive\n'), \
                patch.object(fixture, 'policy', side_effect=AssertionError('No policy')):
            for phase in (p for p in fixture.PHASES if p.endswith('-root')):
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    fixture.check('a' * 32, phase)
        original = fixture.policy(system)
        for kind in ('extra-file', 'actions', 'groups', 'mode', 'owner', 'validation', 'path'):
            value = copy.deepcopy(original)
            if kind == 'extra-file':
                value['files'].append(dict(value['files'][0]))
            elif kind == 'actions':
                value['actions'] = [{'kind': 'daemon-reload'}]
            elif kind == 'groups':
                value['groups'].append('network')
            else:
                value['files'][0][kind] = 'other'
            with self.subTest(kind=kind), patch.object(system, 'transaction', return_value=value), self.assertRaises(ValueError):
                fixture.policy(system)

    def test_package_manifest_rejects_unpinned_sources_names_size_and_schema(self):
        path = system.ROOT / 'automation/testing/zram-packages.json'
        original = json.loads(path.read_text())
        for key, changed in [('url', 'https://example.invalid/other.rpm'), ('size', True),
                             ('sha256', 'g' * 64), ('name', 'other')]:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                target = root / path.relative_to(system.ROOT)
                target.parent.mkdir(parents=True)
                value = copy.deepcopy(original)
                value['packages'][0][key] = changed
                target.write_text(json.dumps(value))
                with self.subTest(key=key), self.assertRaises(ValueError):
                    packages.packages(root)


if __name__ == '__main__':
    unittest.main()
