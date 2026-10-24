"""UEFI repair fixtures must reject host execution and preserve independent edits."""
import contextlib
import copy
import errno
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_bootloader as boot
import vm_bootloader_packages as packages
import vm_firmware as firmware
import vm_guest as guest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws


class BootloaderTests(unittest.TestCase):
    def fixture(self, root):
        targets = tuple(str(root / ('boot-' + str(i))) for i in range(5))
        backup = root / 'preimages'
        backup.mkdir(mode=0o700)
        original, repaired = {}, {}
        for index, path in enumerate(targets):
            target = Path(path)
            raw = b'original ' + str(index).encode()
            (backup / str(index)).write_bytes(raw)
            (backup / str(index)).chmod(0o600)
            target.write_bytes(raw)
            target.chmod(0o600)
            original[path] = boot.read_file(target)[1]
            target.write_bytes(b'repaired ' + str(index).encode())
            target.chmod(0o640)
            repaired[path] = boot.read_file(target)[1]
        return targets, backup, dict(original=original, repaired=repaired)

    def test_all_phases_refuse_native_host_before_any_file_package_or_efi_access(self):
        with patch.object(guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                guest, 'execute', side_effect=AssertionError('Host command')), patch.object(
                boot, 'snapshot', side_effect=AssertionError('Host file')), patch.object(
                boot.vm_uefi, 'observe', side_effect=AssertionError('Host EFI')):
            for phase in boot.PHASES:
                with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, 'only runs'):
                    boot.check('a' * 32, phase)

    def test_rollback_restores_all_bytes_modes_and_xattrs_in_temporary_directories(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            targets, backup, state = self.fixture(root)
            # A public synthetic xattr is part of the original metadata, not a filename test.
            os.setxattr(targets[0], 'user.sysworkspace-fixture', b'original attribute')
            state['original'][targets[0]]['xattrs']['user.sysworkspace-fixture'] = b'original attribute'.hex()
            state['repaired'][targets[0]] = boot.read_file(Path(targets[0]))[1]
            with patch.object(boot, 'TARGETS', targets), patch.object(boot, 'BACKUP', backup):
                boot.restore(state)
                self.assertEqual(boot.snapshot(), state['original'])
            self.assertEqual(os.getxattr(targets[0], 'user.sysworkspace-fixture'), b'original attribute')

    def test_edit_of_last_target_prevents_every_restore_without_partial_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            targets, backup, state = self.fixture(Path(temporary))
            Path(targets[-1]).write_bytes(b'independent edit')
            before = {p: Path(p).read_bytes() for p in targets}
            with patch.object(boot, 'TARGETS', targets), patch.object(boot, 'BACKUP', backup), self.assertRaisesRegex(
                    ValueError, 'conflict'):
                boot.restore(state)
            self.assertEqual({p: Path(p).read_bytes() for p in targets}, before)

    def test_equal_read_only_effective_xattr_does_not_need_a_metadata_write(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(os, 'listxattr', return_value=['security.selinux']), \
                patch.object(os, 'getxattr', return_value=b'system_u:object_r:dosfs_t:s0'), \
                patch.object(os, 'setxattr', side_effect=AssertionError('Read-only effective attribute')):
            targets, backup, state = self.fixture(Path(temporary))
            with patch.object(boot, 'TARGETS', targets), patch.object(boot, 'BACKUP', backup):
                boot.restore(state)
                self.assertEqual(boot.snapshot(), state['original'])

    def test_different_unsupported_attribute_is_not_silently_ignored(self):
        def attribute(descriptor, name):
            path = Path(os.readlink('/proc/self/fd/' + str(descriptor)))
            return b'wrong label' if path.name.startswith('.sysworkspace-restore-') else b'original label'

        with tempfile.TemporaryDirectory() as temporary, patch.object(os, 'listxattr', return_value=['security.selinux']), \
                patch.object(os, 'getxattr', side_effect=attribute), \
                patch.object(os, 'setxattr', side_effect=OSError(errno.EOPNOTSUPP, 'Read-only attribute')):
            targets, backup, state = self.fixture(Path(temporary))
            with patch.object(boot, 'TARGETS', targets), patch.object(boot, 'BACKUP', backup), \
                    patch.object(os, 'replace', side_effect=AssertionError('Do not publish wrong metadata')):
                with self.assertRaises(OSError) as error:
                    boot.restore(state)
                self.assertEqual(error.exception.errno, errno.EOPNOTSUPP)
                self.assertEqual(boot.snapshot(), state['repaired'])

    def test_altered_last_preimage_prevents_every_restore(self):
        with tempfile.TemporaryDirectory() as temporary:
            targets, backup, state = self.fixture(Path(temporary))
            (backup / '4').write_bytes(b'changed backup')
            before = {p: Path(p).read_bytes() for p in targets}
            with patch.object(boot, 'TARGETS', targets), patch.object(boot, 'BACKUP', backup), self.assertRaisesRegex(
                    ValueError, 'preimage changed'):
                boot.restore(state)
            self.assertEqual({p: Path(p).read_bytes() for p in targets}, before)

    def test_links_and_oversized_or_writable_inputs_are_never_read_as_boot_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'private'
            source.write_bytes(b'not an approved boot input')
            link = root / 'boot-link'
            link.symlink_to(source)
            with self.assertRaises(ValueError):
                boot.read_file(link)
            with patch.object(boot, 'MAX_FILE', 2), self.assertRaises(ValueError):
                boot.read_file(source)
            source.chmod(0o666)
            with self.assertRaises(ValueError):
                boot.read_file(source)

    def test_signature_failure_is_before_any_fixture_removal_or_dnf(self):
        value = packages.packages()[0]
        with patch.object(packages, 'packages', return_value=[value]), \
                patch.object(boot.runtime, 'verified_bytes', return_value=b'synthetic RPM'), \
                patch.object(boot.runtime, 'signature', side_effect=ValueError('bad signature')), \
                patch.object(boot, 'unchanged', side_effect=AssertionError('No later stage')), \
                patch.object(guest, 'execute', side_effect=AssertionError('No DNF')), \
                patch.object(Path, 'unlink', side_effect=AssertionError('No fixture removal')):
            with self.assertRaisesRegex(ValueError, 'bad signature'):
                boot.repair('b' * 32, {})

    def test_vendor_digest_parser_requires_sha256_and_unique_complete_members(self):
        payload = next(iter(boot.PAYLOADS.values()))
        digest = hashlib.sha256(b'signed payload').hexdigest()
        self.assertEqual(boot.payload_hashes('8\n' + payload + '\t' + digest + '\n'), {payload:digest})
        for invalid in ('1\n', '8\nmalformed\n', '8\n' + payload + '\t\n',
                        '8\n' + (payload + '\t' + digest + '\n') * 2):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                boot.payload_hashes(invalid)

    def test_package_pins_reject_redirected_urls_versions_and_boolean_sizes(self):
        value = packages.packages()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = root / 'automation/testing/bootloader-packages.json'
            manifest.parent.mkdir(parents=True)
            for mutation in (dict(url='https://unreviewed.example/artifact.rpm'), dict(evra='0:new-version.x86_64'),
                             dict(filename='../other.rpm'), dict(size=True), dict(sha256='unverified')):
                changed = copy.deepcopy(value)
                changed[0].update(mutation)
                manifest.write_text(json.dumps(dict(schema=1, packages=changed)))
                with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                    packages.packages(root)

    def test_preview_has_four_boots_and_no_firmware_copy_download_or_guest_execution(self):
        with patch.object(firmware, 'prepare', side_effect=AssertionError('No firmware copy')), patch.object(
                packages, 'prepare', side_effect=AssertionError('No download')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), patch.object(
                fedora_vm.subprocess, 'Popen', side_effect=AssertionError('No QEMU')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'bootloader-recovery']), 0)
        plan = json.loads(output.getvalue())
        self.assertEqual((plan['execute'], plan['boots'], plan['power_cuts']), (False, 4, 0))
        self.assertEqual(len(plan['scenario_package_artifacts']), 3)
        self.assertIsNotNone(plan['firmware_inputs'])

    def test_cli_only_allows_explicit_vm_scenario(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'bootloader-recovery', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'bootloader-recovery'])
        with patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
            ws.main(['test', '--environment', 'container', '--scenario', 'bootloader-recovery', '--execute'])
        execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
