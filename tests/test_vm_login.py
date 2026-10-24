"""Session lifecycle requires real consumers and refuses the workstation."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_common as vm
import vm_guest
import vm_login as fixture
import vm_session_packages as artifacts
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import workstation as ws


class LoginVMTests(unittest.TestCase):
    def test_payload_is_exact_and_cannot_stop_the_existing_gdm_session(self):
        payload = fixture.policy(system)
        self.assertEqual(len(payload['files']), 6)
        bad = copy.deepcopy(payload)
        bad['actions'][1]['now'] = True
        with patch.object(system, 'transaction', return_value=bad), self.assertRaises(ValueError):
            fixture.policy(system)
        bad = copy.deepcopy(payload)
        bad['files'][0]['path'] = '/etc/pam.d/sshd'
        with patch.object(system, 'transaction', return_value=bad), self.assertRaises(ValueError):
            fixture.policy(system)

    def test_all_phases_refuse_host_before_any_command_or_mutation(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No commands')), patch.object(
                vm, 'write_private', side_effect=AssertionError('No writes')):
            for phase in fixture.PHASES:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    fixture.check('a' * 32, phase)

    def test_helpers_refuse_host_before_proc_nss_default_target_or_commands(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                fixture.pwd, 'getpwnam', side_effect=AssertionError('No NSS')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No commands')), patch.object(
                fixture.subprocess, 'run', side_effect=AssertionError('No processes')):
            for operation in (fixture.frontend, fixture.restore_gdm):
                with self.subTest(operation=operation.__name__), self.assertRaises(ValueError):
                    operation('a' * 32)
            with self.assertRaises(ValueError):
                fixture.restore_default('a' * 32, {}, None, None)
            with self.assertRaises(ValueError):
                fixture.delegate('a' * 32, 'apply-root')

    def test_native_surface_requires_an_active_monitor_and_owned_live_client(self):
        monitors = [dict(name='Virtual-1', width=1024, height=768, disabled=False)]
        surface = dict(pid=123, w=1024, h=768, alpha=1.0)
        layers = {'Virtual-1': {'levels': {'2': [surface]}}}
        self.assertEqual(fixture.surface_count(monitors, layers, {123}), 1)
        for changed in (dict(surface, pid=999), dict(surface, pid=True), dict(surface, w=0),
                        dict(surface, alpha=0), dict(surface, h=True)):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                fixture.surface_count(monitors, {'Virtual-1': {'levels': {'2': [changed]}}}, {123})
        with self.assertRaises(ValueError):
            fixture.surface_count([dict(monitors[0], disabled=True)], layers, {123})
        with self.assertRaises(ValueError):
            fixture.surface_count(monitors, layers, set())

    def test_dms_exec_handoff_does_not_require_a_resident_go_launcher(self):
        monitors = [dict(name='Virtual-1', width=1024, height=768)]
        layers = {'Virtual-1': {'levels': {'2': [dict(pid=22, w=1024, h=768, alpha=1.0)]}}}
        runtime = SimpleNamespace(lstat=lambda: SimpleNamespace(st_mode=0o40700, st_uid=981))
        account = SimpleNamespace(pw_uid=981, pw_dir='/var/lib/greeter')
        def execute(argv):
            if argv[0] == 'systemctl':
                return {'--property=ActiveState': 'active', '--property=SubState': 'running', '--property=MainPID': '10'}[argv[2]]
            if argv[0] == 'ps':
                return '20\n21\n22\n'
            values = {'instances': [dict(pid=21, instance='fixture_1')], 'configerrors': [''],
                      'monitors': monitors, 'layers': layers}
            return json.dumps(values[argv[-1]])
        with patch.object(vm_guest, 'guard'), patch.object(fixture.pwd, 'getpwnam', return_value=account), \
                patch.object(vm, 'safe', return_value=runtime), patch.object(vm_guest, 'execute', side_effect=execute), \
                patch.object(fixture.os, 'readlink', side_effect=lambda p: {
                    '20': '/usr/bin/start-hyprland', '21': '/usr/bin/Hyprland', '22': '/usr/bin/quickshell'}[p.parent.name]), \
                patch.object(fixture.time, 'sleep', side_effect=AssertionError('No retry should be necessary')):
            result = fixture.frontend('a' * 32)
        self.assertEqual(result['native_quickshell_visible_surfaces'], 1)
        self.assertFalse(result['visual_appearance_or_authentication_tested'])

    def test_empty_native_error_serialization_cannot_hide_a_real_message(self):
        self.assertEqual(fixture.config_errors(['']), [])
        self.assertEqual(fixture.config_errors([]), [])
        self.assertEqual(fixture.config_errors(['', 'invalid property']), ['invalid property'])
        self.assertEqual(fixture.config_errors([' ']), [' '])
        for value in ('', {}, [None], [True]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                fixture.config_errors(value)

    def test_preview_does_not_fetch_export_or_execute(self):
        with patch.object(vm, 'run', side_effect=AssertionError('No commands')), patch.object(
                artifacts, 'prepare', side_effect=AssertionError('No prepare')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'session']), 0)
        data = json.loads(output.getvalue())
        self.assertEqual(data['boots'], 3)
        self.assertFalse(data['execute'])
        self.assertEqual(len(data['scenario_package_artifacts']), 375)

    def test_non_enforcing_guest_refused_before_policy_or_packages(self):
        with patch.object(vm_guest, 'guard'), patch.object(vm_guest, 'execute', return_value='Permissive\n'), \
                patch.object(fixture, 'policy', side_effect=AssertionError('No payload')), \
                patch.object(fixture.bootstrap, 'install', side_effect=AssertionError('No packages')), self.assertRaises(ValueError):
            fixture.check('a' * 32, 'apply-root')

    def test_cli_is_vm_only_and_preserves_preview(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'session', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'session'])
        with patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
            ws.main(['test', '--environment', 'container', '--scenario', 'session', '--execute'])
        execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
