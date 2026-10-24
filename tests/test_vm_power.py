"""Power proof uses native policy/service tooling and refuses host execution."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import Mock, patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_common as vm
import vm_firewall_packages
import vm_guest
import vm_power as fixture
import vm_power_packages as packages
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import workstation as ws

ROOT = Path(__file__).resolve().parents[1]


class PowerVMTests(unittest.TestCase):
    def test_preview_never_compiles_fetches_exports_or_launches(self):
        with patch.object(vm, 'run', side_effect=AssertionError('No commands')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), patch.object(
                system, 'compile_te', side_effect=AssertionError('No compilation')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'power']), 0)
        preview = json.loads(output.getvalue())
        self.assertFalse(preview['execute'])
        self.assertEqual(preview['boots'], 4)
        self.assertEqual(len(preview['scenario_package_artifacts']), 12)

    def test_all_guest_phases_refuse_host_before_compilation_or_packages(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No commands')), patch.object(
                system, 'compile_te', side_effect=AssertionError('No compilation')), patch.object(
                packages, 'install', side_effect=AssertionError('No packages')):
            for phase in fixture.PHASES:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    fixture.check('a' * 32, phase)

    def test_root_phases_require_enforcing_before_inspection_or_compilation(self):
        with patch.object(vm_guest, 'guard'), patch.object(vm_guest, 'execute', return_value='Permissive\n'), \
                patch.object(fixture, 'policy', side_effect=AssertionError('No payload')):
            for phase in [p for p in fixture.PHASES if p.endswith('-root')]:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    fixture.check('a' * 32, phase)

    def test_closed_policy_rejects_extra_files_modules_units_and_ownership_before_compiling(self):
        original = fixture.policy(system)
        for kind in ('file', 'owner', 'mode', 'module', 'unit', 'action'):
            changed = copy.deepcopy(original)
            if kind == 'file':
                changed['files'].append(dict(changed['files'][0], path='/etc/another.conf'))
            elif kind in ('owner', 'mode'):
                changed['files'][0][kind] = 'other:other' if kind == 'owner' else '0666'
            elif kind == 'module':
                changed['actions'][1]['te'] = 'private/unreviewed.te'
            elif kind == 'unit':
                changed['actions'][2]['unit'] = 'another.service'
            else:
                changed['actions'].append(dict(kind='restart', group='power', unit='systemd-logind.service'))
            with self.subTest(kind=kind), patch.object(system, 'transaction', return_value=changed), patch.object(
                    system, 'compile_te', side_effect=AssertionError('No compilation')), self.assertRaises(ValueError):
                fixture.policy(system, compile_selinux=True)
        with patch.object(system, 'compile_te', return_value='cHVibGlj') as compiler:
            result = fixture.policy(system, compile_selinux=True)
        compiler.assert_called_once_with(fixture.TE)
        self.assertEqual(result['actions'][1]['pp_b64'], 'cHVibGlj')

    def test_native_checksum_requires_one_module_at_the_owned_priority(self):
        env = Mock()
        for text in ('300 local-powerprofiles pp\n', '400 local-powerprofiles pp sha256:' + 'a' * 64,
                     '300 local-powerprofiles pp sha256:' + 'a' * 64 + '\n300 local-powerprofiles pp sha256:' + 'b' * 64):
            env.check.return_value.stdout = text
            with self.subTest(text=text), self.assertRaises(ValueError):
                fixture.module_state(env)
        env.check.return_value.stdout = '100 another pp sha256:' + 'b' * 64
        self.assertIsNone(fixture.module_state(env))
        env.check.return_value.stdout = '300 local-powerprofiles pp sha256:' + 'a' * 64
        self.assertEqual(fixture.module_state(env), 'a' * 64)

    def test_real_service_states_reject_wrong_enablement_or_runtime(self):
        for enabled, active, values in ((True, True, ['enabled', 'active']), (False, False, ['disabled', 'inactive'])):
            with patch.object(vm_guest, 'execute', side_effect=values) as execute:
                fixture.service_state(enabled, active)
            self.assertEqual(execute.call_args_list[0].kwargs['expected'], 0 if enabled else 1)
            self.assertEqual(execute.call_args_list[1].kwargs['expected'], 0 if active else 3)
        for values in (['enabled-runtime'], ['enabled', 'failed']):
            with patch.object(vm_guest, 'execute', side_effect=values), self.assertRaises(ValueError):
                fixture.service_state(True, True)

    def test_older_policy_changes_only_its_allow_rule_preserving_the_require_block(self):
        compiler = Mock()
        compiler.compile_te.return_value = 'cHVibGlj'
        with tempfile.TemporaryDirectory() as temporary, patch.object(vm_guest, 'ROOT', ROOT), patch.object(
                fixture, 'OLD', Path(temporary) / 'old'), patch.object(fixture, 'module_state', return_value='a' * 64):
            self.assertEqual(fixture.older_module(compiler, Mock()), 'a' * 64)
            raw = (fixture.OLD / (fixture.NAME + '.te')).read_bytes()
            self.assertIn(b'class file { read open getattr };', raw)
            self.assertIn(b'allow powerprofiles_t passwd_file_t:file { getattr };', raw)
            self.assertIn(b'module local-powerprofiles 0.9;', raw)
            self.assertNotIn(b'allow powerprofiles_t passwd_file_t:file { read open getattr };', raw)

    def test_bundle_reuses_shared_pin_and_refuses_other_release_or_artifacts(self):
        values = packages.packages(ROOT)
        self.assertEqual(tuple(v['name'] for v in values), packages.NAMES)
        shared = next(v for v in vm_firewall_packages.packages(ROOT) if v['name'] == 'python3-gobject-base')
        self.assertEqual(next(v for v in values if v['name'] == shared['name']), shared)
        data = json.loads((ROOT / 'automation/testing/power-packages.json').read_text())
        for field, value in (('url', 'https://other.invalid/tool.rpm'), ('evra', '0:1-1.fc45.x86_64'), ('size', True)):
            edited = copy.deepcopy(data)
            edited['packages'][0][field] = value
            with patch.object(packages.json, 'loads', return_value=edited), self.assertRaises(ValueError):
                packages.packages(ROOT)

    def test_cli_delegation_is_vm_only(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'power', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'power'])
        for environment in ('container', 'docker-config'):
            with patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
                ws.main(['test', '--environment', environment, '--scenario', 'power', '--execute'])
            execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
