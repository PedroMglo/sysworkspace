"""Initramfs reconstruction stays guest-only and protects preimages/independent edits."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_guest as guest
import vm_initramfs as image
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws


class InitramfsVMTests(unittest.TestCase):
    def test_every_phase_refuses_the_host_before_tools_images_or_checkpoints(self):
        with patch.object(guest, 'ROOT', Path('/not-a-test-guest')), patch.object(
                guest, 'execute', side_effect=AssertionError('No host tool')), patch.object(
                guest, 'save', side_effect=AssertionError('No host checkpoint')), patch.object(
                image, 'image_state', side_effect=AssertionError('No host initramfs read')):
            for phase in image.PHASES:
                with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, 'only runs'):
                    image.check('a' * 32, phase)

    def test_generation_selects_a_private_candidate_and_one_concrete_kernel(self):
        run, kernel = 'a' * 32, 'fixture-1.x86_64'
        command = image.build_command(run, kernel)
        self.assertEqual(command[-2:], ['/boot/.sysworkspace-initramfs-' + run + '/candidate.img', kernel])
        self.assertEqual(command[:3], [image.DRACUT, '--hostonly', '--include'])
        self.assertEqual(command[4], image.HOOK_TARGET)
        for forbidden in ('--force', '--regenerate-all', '/boot/initramfs-' + kernel + '.img'):
            self.assertNotIn(forbidden, command)
        for invalid in ('ALL', 'DEFAULT', '../outside', '/boot/kernel', '-kernel', 'kernel\n', '', None, True):
            with self.subTest(kernel=invalid), self.assertRaises(ValueError):
                image.build_command(run, invalid)
        with self.assertRaises(ValueError):
            image.build_command('a;command', kernel)

    def test_selection_refuses_uki_multiple_initrd_and_expansion(self):
        for prefix in ('/', '/boot/', '/boot/boot/'):
            self.assertEqual(image.selected_initrd('initrd ' + prefix + 'initramfs-fixture.img\n', 'fixture'),
                             Path('/boot/initramfs-fixture.img'))
        for source in ('initrd /EFI/Linux/test.efi\n', 'initrd /microcode.img /initramfs-fixture.img\n',
                       'initrd $image\n', 'initrd /initramfs-other.img\n',
                       'initrd /initramfs-fixture.img\ninitrd /second.img\n', 'title no initrd\n'):
            with self.subTest(source=source), self.assertRaises(ValueError):
                image.selected_initrd(source, 'fixture')

    def test_zero_exit_without_hook_bytes_cannot_validate_a_candidate(self):
        for unexpected in ('', 'a different hook\n'):
            with self.subTest(output=unexpected), patch.object(guest, 'execute', return_value=unexpected) as execute:
                with self.assertRaisesRegex(ValueError, 'hook bytes'):
                    image.verify_candidate(Path('/unused-candidate'), 'synthetic-hook\n')
                execute.assert_called_once_with([image.LSINITRD, '-f', image.HOOK_TARGET, '/unused-candidate'])
        with patch.object(guest, 'execute', side_effect=['synthetic-hook\n', 'unrecognized modules']):
            with self.assertRaisesRegex(ValueError, 'module listing'):
                image.verify_candidate(Path('/unused-candidate'), 'synthetic-hook\n')

    def test_image_reader_refuses_aliases_special_files_and_oversized_images(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'image'
            source.write_bytes(b'synthetic initramfs')
            alias = root / 'alias'
            alias.symlink_to(source)
            fifo = root / 'fifo'
            os.mkfifo(fifo)
            for path in (alias, fifo):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    image.image_state(path)
            with patch.object(image, 'MAX_IMAGE', 4), self.assertRaises(ValueError):
                image.image_state(source)
            outside = root / 'outside'
            outside.mkdir()
            (outside / 'image').write_bytes(b'private target')
            parent = root / 'linked'
            parent.symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                image.image_state(parent / 'image')

    def prepare(self):
        paths = image.locations('a' * 32, 'fixture')
        paths['directory'].mkdir(mode=0o700)
        paths['target'].write_bytes(b'original synthetic initramfs')
        paths['target'].chmod(0o600)
        original = image.image_state(paths['target'])
        os.link(paths['target'], paths['original'])
        paths['candidate'].write_bytes(b'generated synthetic initramfs')
        paths['candidate'].chmod(0o600)
        generated = image.image_state(paths['candidate'])
        os.link(paths['candidate'], paths['seed'])
        os.replace(paths['candidate'], paths['target'])
        return paths, dict(run_id='a' * 32, kernel='fixture', original=original, generated=generated)

    def test_restore_recovers_the_original_inode_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(image, 'BOOT', Path(directory)):
            paths, state = self.prepare()
            self.assertTrue(image.restore_original(state))
            self.assertEqual(image.image_state(paths['target']), state['original'])
            self.assertEqual(paths['target'].stat().st_ino, paths['original'].stat().st_ino)
            self.assertFalse(image.restore_original(state))
            self.assertTrue(paths['seed'].exists())

    def test_runtime_device_number_changes_do_not_replace_persistent_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'synthetic.img'
            target.write_bytes(b'synthetic initramfs')
            expected = image.image_state(target)
            native_fstat, native_lstat = os.fstat, Path.lstat
            def reassigned(info):
                fields = ('st_ino', 'st_mode', 'st_uid', 'st_gid', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
                return SimpleNamespace(st_dev=info.st_dev + 1024, **{f:getattr(info,f) for f in fields})
            def changed_lstat(path, *args, **kwargs):
                info = native_lstat(path, *args, **kwargs)
                return reassigned(info) if path == target else info
            with patch.object(os, 'fstat', side_effect=lambda fd: reassigned(native_fstat(fd))), \
                    patch.object(Path, 'lstat', changed_lstat):
                self.assertEqual(image.image_state(target), expected)

    def test_metadata_content_and_identical_independent_replacements_are_preserved(self):
        for conflict in ('mode', 'content', 'identical-independent'):
            with self.subTest(conflict=conflict), tempfile.TemporaryDirectory() as directory, \
                    patch.object(image, 'BOOT', Path(directory)):
                paths, state = self.prepare()
                if conflict == 'mode':
                    paths['target'].chmod(0o640)
                elif conflict == 'content':
                    paths['target'].write_bytes(b'later independent bytes')
                else:
                    independent = paths['directory'] / 'independent.img'
                    shutil.copy2(paths['target'], independent)
                    os.replace(independent, paths['target'])
                    self.assertEqual(image.image_state(paths['target'])['sha256'], state['generated']['sha256'])
                before = image.image_state(paths['target'])
                with self.assertRaisesRegex(ValueError, 'conflict'):
                    image.restore_original(state)
                self.assertEqual(image.image_state(paths['target']), before)
                self.assertFalse(paths['restore'].exists())

    def test_a_modified_private_preimage_blocks_recovery(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(image, 'BOOT', Path(directory)):
            paths, state = self.prepare()
            paths['original'].write_bytes(b'modified private preimage')
            before = image.image_state(paths['target'])
            with self.assertRaisesRegex(ValueError, 'preimage changed'):
                image.restore_original(state)
            self.assertEqual(image.image_state(paths['target']), before)

    def test_preview_exports_nothing_and_names_all_four_boots(self):
        with patch.object(fedora_vm.vm, 'run', side_effect=AssertionError('No host tool')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No source export')), patch.object(
                fedora_vm.subprocess, 'Popen', side_effect=AssertionError('No VM')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'initramfs']), 0)
        plan = json.loads(output.getvalue())
        self.assertFalse(plan['execute'])
        self.assertEqual((plan['boots'], plan['power_cuts']), (4, 0))
        self.assertIn('native dracut', plan['scope'])

    def test_cli_keeps_initramfs_explicit_and_exclusive_to_the_vm(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'initramfs', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'initramfs'])
        with patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
            ws.main(['test', '--environment', 'container', '--scenario', 'initramfs', '--execute'])
        execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
