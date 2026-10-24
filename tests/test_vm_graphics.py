"""Emulated greeter prerequisites must never share native graphics or input."""
import contextlib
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
import vm_graphics as fixture
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws


class GraphicsVMTests(unittest.TestCase):
    def test_graphics_only_adds_emulated_devices_and_keeps_headless_isolation(self):
        args = (vm.environment(), 'a' * 32, Path('/test/run'), Path('/base'), 43022, 'kvm')
        with patch.object(vm, 'run', side_effect=AssertionError('No commands')):
            plain = vm.qemu_command(*args)
            graphics = vm.qemu_command(*args, graphics=True)
        self.assertEqual(graphics[:-6], plain)
        self.assertEqual(graphics[-6:], ['-device', 'virtio-vga', '-device', 'virtio-keyboard-pci', '-device', 'virtio-mouse-pci'])
        self.assertEqual(graphics[graphics.index('-display') + 1], 'none')
        self.assertFalse(any(any(t in v for t in ('vfio', 'virgl', 'rendernode', 'vhost-user', 'input-linux', '/dev/dri', '/dev/input', 'gl=on')) for v in graphics))
        self.assertIn('restrict=on', graphics[graphics.index('-netdev') + 1])

    def test_truthy_graphics_options_are_refused(self):
        for value in (1, 'yes', [], None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                vm.qemu_command(vm.environment(), 'a' * 32, Path('/test'), Path('/base'), 43022, 'kvm', graphics=value)

    def test_preview_never_starts_or_exports(self):
        with patch.object(vm, 'run', side_effect=AssertionError('No commands')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'graphics-probe']), 0)
        data = json.loads(output.getvalue())
        self.assertFalse(data['execute'])
        self.assertEqual(data['boots'], 1)
        self.assertIn('emulated 2D', data['scope'])

    def test_all_phases_refuse_host_before_any_command(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No commands')):
            for phase in fixture.PHASES:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    fixture.check('a' * 32, phase)

    def test_non_enforcing_guest_refused_before_module_or_hardware_reads(self):
        with patch.object(vm_guest, 'guard'), patch.object(vm_guest, 'execute', return_value='Permissive\n') as execute, \
                patch.object(Path, 'glob', side_effect=AssertionError('No hardware reads')), self.assertRaises(ValueError):
            fixture.check('a' * 32, 'verify-root')
        self.assertEqual(execute.call_args_list, [unittest.mock.call(['getenforce'])])

    def test_cli_is_vm_only(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'graphics-probe', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'graphics-probe'])
        with patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
            ws.main(['test', '--environment', 'container', '--scenario', 'graphics-probe', '--execute'])
        execute.assert_not_called()

    def test_drm_can_reference_pci_parent_or_bound_virtio_child(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            card, pci = root / 'card0', root / 'pci'
            card.mkdir()
            pci.mkdir()
            child = pci / 'virtio0'
            child.mkdir()
            for name in ('virtio-pci', 'virtio_gpu'):
                (root / name).mkdir()
            for name, value in [('vendor', '0x1af4'), ('device', '0x1050'), ('class', '0x030000')]:
                (pci / name).write_text(value)
            (pci / 'driver').symlink_to(root / 'virtio-pci')
            (child / 'driver').symlink_to(root / 'virtio_gpu')
            (card / 'device').symlink_to(pci)
            fixture.verify_card(card)
            (card / 'device').unlink()
            (card / 'device').symlink_to(child)
            fixture.verify_card(card)

    def test_unbound_or_foreign_pci_display_is_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            card, pci = root / 'card0', root / 'pci'
            card.mkdir()
            pci.mkdir()
            (card / 'device').symlink_to(pci)
            for name, value in [('vendor', '0x1af4'), ('device', '0x1050'), ('class', '0x030000')]:
                (pci / name).write_text(value)
            (root / 'virtio-pci').mkdir()
            (pci / 'driver').symlink_to(root / 'virtio-pci')
            with self.assertRaises(ValueError):
                fixture.verify_card(card)  # PCI transport alone is not a GPU-driver binding.
            child = pci / 'virtio0'
            child.mkdir()
            (root / 'virtio_gpu').mkdir()
            (child / 'driver').symlink_to(root / 'virtio_gpu')
            for name, value in [('vendor', '0x10de'), ('device', '0x1041'), ('class', '0x020000')]:
                old = (pci / name).read_text()
                (pci / name).write_text(value)
                with self.subTest(name=name), self.assertRaises(ValueError):
                    fixture.verify_card(card)
                (pci / name).write_text(old)


if __name__ == '__main__':
    unittest.main()
