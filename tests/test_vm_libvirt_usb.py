"""Privileged rule rehearsal refuses the host, other actions and NSS collisions."""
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
import vm_libvirt_usb as fixture
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import workstation as ws


class LibvirtUSBVMTests(unittest.TestCase):
    def test_preview_never_exports_starts_or_reads_group_metadata(self):
        with patch.object(vm, 'run', side_effect=AssertionError('No commands')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), patch.object(
                fixture.grp, 'getgrnam', side_effect=AssertionError('No NSS')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', fixture.GROUP]), 0)
        report = json.loads(output.getvalue())
        self.assertFalse(report['execute'])
        self.assertEqual(report['boots'], 3)
        self.assertIn('no udev trigger/control', report['scope'])

    def test_all_entrypoints_refuse_host_before_commands_paths_or_nss(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No command')), patch.object(
                fixture.grp, 'getgrnam', side_effect=AssertionError('No NSS')):
            for phase in fixture.PHASES:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    fixture.check('a' * 32, phase)

    def test_non_enforcing_guest_refused_before_nss_or_source_policy(self):
        with patch.object(vm_guest, 'guard'), patch.object(vm_guest, 'execute', return_value='Permissive\n'), \
                patch.object(fixture, 'group_preflight', side_effect=AssertionError('No NSS')), \
                patch.object(fixture, 'policy', side_effect=AssertionError('No payload')):
            for phase in [p for p in fixture.PHASES if p.endswith('-root')]:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    fixture.check('a' * 32, phase)

    def test_policy_cannot_expand_file_owner_mode_or_actions(self):
        original = fixture.policy(system)
        for kind in ('group', 'path', 'owner', 'mode', 'file', 'action'):
            changed = copy.deepcopy(original)
            if kind == 'group':
                changed['groups'].append('peripheral-rules')
            elif kind == 'file':
                changed['files'].append(dict(changed['files'][0]))
            elif kind == 'action':
                changed['actions'].append(dict(kind='restart', unit='systemd-udevd.service'))
            else:
                changed['files'][0][kind] = {'path': '/etc/another.rules', 'owner': 'libvirt:libvirt', 'mode': '0666'}[kind]
            with self.subTest(kind=kind), patch.object(system, 'transaction', return_value=changed), self.assertRaises(ValueError):
                fixture.policy(system)

    def test_group_preflight_rejects_name_or_numeric_collision(self):
        with patch.object(fixture.grp, 'getgrnam', return_value=object()), self.assertRaises(ValueError):
            fixture.group_preflight()
        with patch.object(fixture.grp, 'getgrnam', side_effect=KeyError), patch.object(
                fixture.grp, 'getgrgid', return_value=object()), self.assertRaises(ValueError):
            fixture.group_preflight()
        with patch.object(fixture.grp, 'getgrnam', side_effect=KeyError), patch.object(
                fixture.grp, 'getgrgid', side_effect=KeyError):
            fixture.group_preflight()

    def test_cleanup_identity_requires_empty_exact_group_and_gid(self):
        for gid, members, name in ((999, [], 'libvirt'), (fixture.GID, ['other'], 'libvirt'),
                                   (fixture.GID, [], 'other')):
            with patch.object(fixture.grp, 'getgrnam', return_value=SimpleNamespace(gr_gid=gid, gr_mem=members)), \
                    patch.object(fixture.grp, 'getgrgid', return_value=SimpleNamespace(gr_name=name)), self.assertRaises(ValueError):
                fixture.owned_group()
        with patch.object(fixture.grp, 'getgrnam', return_value=SimpleNamespace(gr_gid=fixture.GID, gr_mem=[])), \
                patch.object(fixture.grp, 'getgrgid', return_value=SimpleNamespace(gr_name=fixture.NSS_GROUP)):
            fixture.owned_group()

    def test_cli_rejects_the_scenario_in_other_environments(self):
        with patch.object(ws.subprocess, 'run') as executed, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', fixture.GROUP, '--json']), 0)
        executed.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', fixture.GROUP])
        for environment in ('container', 'docker-config', 'dms-outputs'):
            with patch.object(ws.subprocess, 'run') as executed, self.assertRaises(ValueError):
                ws.main(['test', '--environment', environment, '--scenario', fixture.GROUP, '--execute'])
            executed.assert_not_called()


if __name__ == '__main__':
    unittest.main()
