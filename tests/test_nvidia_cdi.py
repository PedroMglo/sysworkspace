import importlib.machinery
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader('nvidia_cdi', str(ROOT / 'domains/hardware/files/usr/local/libexec/nvidia-cdi-present'))
spec = importlib.util.spec_from_loader(loader.name, loader)
guard = importlib.util.module_from_spec(spec)
loader.exec_module(guard)


class NvidiaCDITests(unittest.TestCase):
    def test_absent_gpu_amd_and_nvidia_audio_do_not_run_cdi(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name, vendor, kind in [('amd', '0x1002', '0x030000'), ('audio', '0x10de', '0x040300')]:
                device = root / name
                device.mkdir()
                (device / 'vendor').write_text(vendor + '\n')
                (device / 'class').write_text(kind + '\n')
            self.assertFalse(guard.present(root, root / 'dxg'))
            gpu = root / 'gpu'
            gpu.mkdir()
            (gpu / 'vendor').write_text('0x10de\n')
            (gpu / 'class').write_text('0x030200\n')
            self.assertTrue(guard.present(root, root / 'dxg'))

    def test_wsl_and_disappearing_pci_device(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'removed').mkdir()
            self.assertFalse(guard.present(root, root / 'dxg'))
            (root / 'dxg').touch()
            self.assertTrue(guard.present(root / 'no-pci', root / 'dxg'))

    def test_unreadable_pci_is_not_reported_as_absent_hardware(self):
        with self.assertRaises(OSError):
            guard.present(Path('/nonexistent-sysworkspace-review-pci'), Path('/nonexistent-dxg'))
