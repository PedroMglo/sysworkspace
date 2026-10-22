"""The storage exercise cannot access workstation disks, fstab or project data."""
import base64
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_guest
import vm_storage
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws


class StorageVMTests(unittest.TestCase):
    def test_all_phases_refuse_the_host_before_commands_state_or_filesystem_access(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-a-test-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No host command')), patch.object(
                vm_guest, 'save', side_effect=AssertionError('No host state')), patch.object(
                vm_storage, 'payload', side_effect=AssertionError('No native fstab')):
            for phase in ('apply', 'rollback', 'verify', 'reboot', 'poweroff',
                          'apply-root', 'rollback-root', 'verify-root', 'interrupt-root'):
                with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, 'only runs'):
                    vm_storage.check('a' * 32, phase)

    def test_preview_is_opt_in_and_does_not_export_or_launch(self):
        with patch.object(fedora_vm.vm, 'run', side_effect=AssertionError('Preview only')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), patch.object(
                fedora_vm.subprocess, 'Popen', side_effect=AssertionError('No VM')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'storage-mounts']), 0)
        report = json.loads(output.getvalue())
        self.assertFalse(report['execute'])
        self.assertEqual(report['boots'], 3)
        self.assertEqual(report['power_cuts'], 0)
        self.assertIn('Synthetic Btrfs image inside the guest only', report['scope'])

    def test_fixture_preserves_original_bytes_and_limits_the_payload_to_guest_fstab(self):
        original = b'# Existing guest configuration stays intact\n'
        transaction = vm_storage.payload(original, 0o640)
        entry, = transaction['files']
        content = base64.b64decode(entry['content_b64'])
        self.assertEqual(content, original + vm_storage.ENTRY)
        self.assertEqual(entry['sha256'], hashlib.sha256(content).hexdigest())
        self.assertEqual(entry['path'], '/etc/fstab')
        self.assertEqual(entry['mode'], '0o640')
        self.assertEqual(transaction['actions'], [dict(kind='daemon-reload', group='storage-fixture', watch=['/etc/fstab'])])
        self.assertIn(b'loop,nofail,nodev,nosuid,noexec', content)
        self.assertNotIn(b'/dev/', content)

    def test_cli_delegates_only_to_the_vm_and_never_starts_it_in_preview(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'storage-mounts', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'storage-mounts'])
        for environment in ('container', 'dms-outputs'):
            with patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
                ws.main(['test', '--environment', environment, '--scenario', 'storage-mounts', '--execute'])
            execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
