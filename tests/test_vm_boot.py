"""Boot mutation is opt-in, guest guarded and limited to a synthetic argument."""
import contextlib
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
import vm_boot as boot
import vm_guest as guest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import boot_policy


class BootVMTests(unittest.TestCase):
    def test_every_phase_refuses_the_host_before_tools_backups_or_boot_reads(self):
        with patch.object(guest, 'ROOT', Path('/not-a-test-guest')), patch.object(
                guest, 'execute', side_effect=AssertionError('No host command')), patch.object(
                guest, 'save', side_effect=AssertionError('No host checkpoint')), patch.object(
                boot, 'entries', side_effect=AssertionError('No host boot read')):
            for phase in ('apply', 'rollback', 'recover', 'verify', 'reboot', 'poweroff',
                          'apply-root', 'rollback-root', 'recover-root', 'verify-root', 'interrupt-root'):
                with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, 'only runs'):
                    boot.check('a' * 32, phase)

    def test_native_command_never_selects_all_kernels_or_accepts_unreviewed_arguments(self):
        index, run = 0, 'a' * 32
        self.assertEqual(boot.command(index, run), [boot.GRUBBY, '--update-kernel=0',
            '--args=sysworkspace.test=' + run, '--no-etc-grub-update'])
        self.assertEqual(boot.command(index, run, remove=True)[2], '--remove-args=sysworkspace.test')
        self.assertEqual(boot.command(index, run, foreign=True)[2], '--args=sysworkspace.foreign=' + run)
        for invalid in ('ALL', 'DEFAULT', '/dev/sda', '', '0,1', -1, 128, True, None):
            with self.subTest(index=invalid), self.assertRaises(ValueError):
                boot.command(invalid, run)
        with self.assertRaises(ValueError):
            boot.command(index, 'a;unreviewed-command')

    def test_default_entry_parser_requires_one_bounded_concrete_kernel_and_id(self):
        source = 'index=0\nkernel="/boot/vmlinuz-fixture"\nid="fixture-1"\nargs="private values are not parsed"\n'
        self.assertEqual(boot.identity(source), dict(index=0,kernel='/boot/vmlinuz-fixture', id='fixture-1', display_location='filesystem-absolute'))
        relative = boot.identity(source.replace('/boot/vmlinuz-fixture', '/vmlinuz-fixture'))
        self.assertEqual(relative['kernel'], '/boot/vmlinuz-fixture')
        self.assertEqual(relative['display_location'], 'boot-relative')
        duplicated = boot.identity(source.replace('/boot/vmlinuz-fixture', '/boot/boot/vmlinuz-fixture'))
        self.assertEqual(duplicated['kernel'], '/boot/vmlinuz-fixture')
        self.assertEqual(duplicated['display_location'], 'duplicated-boot-prefix')
        with self.assertRaises(ValueError):
            boot.kernel_path('/boot/boot/boot/vmlinuz-fixture')
        for invalid in (source + 'id="second"\n', source.replace('fixture-1', '../escape'),
                        source.replace('/boot/vmlinuz-fixture', 'ALL'), source.replace('index=0', 'index=128'),
                        source.replace('index=0', 'index=0,1'), 'id="fixture"\n'):
            with self.subTest(source=invalid), self.assertRaises(ValueError):
                boot.identity(invalid)

    def test_literal_options_and_non_option_fields_are_separate_without_shell_evaluation(self):
        source = 'title Fixture\nlinux /vmlinuz-fixture\noptions root=LABEL=fixture ro quiet\ninitrd /fixture.img\n'
        self.assertEqual(boot.options(source), ['root=LABEL=fixture', 'ro', 'quiet'])
        self.assertEqual(boot.footprint(source), boot.footprint(source.replace('ro quiet', 'ro quiet sysworkspace.test=fixture')))
        for invalid in (source + 'options duplicate\n', source.replace('root=LABEL=fixture', '$kernelopts'),
                        source.replace('root=LABEL=fixture', '`unreviewed-command`'), 'title Missing options\n'):
            with self.assertRaises(ValueError):
                boot.options(invalid)

    def test_boot_source_reader_refuses_symlinks_and_special_files_without_reading_targets(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            private = root / 'private'
            private.write_text('must not be followed')
            path = root / 'entry.conf'
            path.symlink_to(private)
            with self.assertRaises((ValueError, OSError)):
                boot.snapshot(path, boot_policy)
            path.unlink()
            os.mkfifo(path)
            with self.assertRaises(ValueError):
                boot.snapshot(path, boot_policy)

    def test_preview_names_four_boots_without_creating_a_vm_or_credentials(self):
        with patch.object(fedora_vm.vm, 'run', side_effect=AssertionError('Preview only')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), patch.object(
                fedora_vm.subprocess, 'Popen', side_effect=AssertionError('No VM')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'boot-arguments']), 0)
        plan = json.loads(output.getvalue())
        self.assertFalse(plan['execute'])
        self.assertEqual(plan['boots'], 4)
        self.assertEqual(plan['power_cuts'], 0)
        self.assertIn('synthetic argument', plan['scope'])
        self.assertEqual(fedora_vm.SCENARIO_PHASES['boot-arguments'], ('apply', 'rollback', 'recover', 'verify'))

    def test_central_cli_delegates_only_the_explicit_vm_scenario(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'boot-arguments', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'boot-arguments'])
        with patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
            ws.main(['test', '--environment', 'container', '--scenario', 'boot-arguments', '--execute'])
        execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
