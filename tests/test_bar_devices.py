"""External-drive identity and usage, without touching real devices."""
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load():
    loader = SourceFileLoader('bar_devices', str(ROOT / 'home/.local/bin/dispositivos-barra'))
    mod = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod


class DeviceTests(unittest.TestCase):
    def setUp(self):
        self.mod = load()

    def test_fixed_usb_ssd_and_unknown_partition_are_visible(self):
        nodes = [{'path': '/dev/sda', 'type': 'disk', 'tran': 'usb', 'rm': False,
                  'size': 2000000000000, 'model': 'Example SSD', 'children': [
                      {'path': '/dev/sda1', 'type': 'part', 'size': 1900, 'fstype': 'ext4',
                       'label': 'Files', 'mountpoints': ['/mnt/files', '/mnt/files', '/home/user/data']},
                      {'path': '/dev/sda2', 'type': 'part', 'size': 100}]}]
        disk = self.mod.storage(nodes)[0]
        self.assertEqual(disk['name'], 'Example SSD')
        self.assertEqual(disk['volumes'][0]['mounts'], ['/mnt/files', '/home/user/data'])
        self.assertEqual(disk['volumes'][1]['state'], 'Sem sistema de ficheiros reconhecido')

    def test_internal_disk_excluded_empty_reader_identified(self):
        nodes = [{'path': '/dev/nvme0n1', 'type': 'disk', 'tran': 'nvme', 'size': 100},
                 {'path': '/dev/sdb', 'type': 'disk', 'tran': 'usb', 'size': 0}]
        disks = self.mod.storage(nodes)
        self.assertEqual([d['device'] for d in disks], ['/dev/sdb'])
        self.assertTrue(disks[0]['empty'])

    def test_free_space_uses_available_blocks_and_excludes_reserved_space(self):
        stat = SimpleNamespace(f_blocks=1000, f_bfree=400, f_bavail=350, f_frsize=4096)
        with patch.object(self.mod.os, 'statvfs', return_value=stat):
            value = self.mod.usage(['/mnt/example'])
        self.assertEqual(value['used'], 600 * 4096)
        self.assertEqual(value['free'], 350 * 4096)
        self.assertEqual(value['total'], 1000 * 4096)
        self.assertAlmostEqual(value['percent'], 100 * 600 / 950)

    def test_unmounted_or_inaccessible_volume_has_unknown_usage(self):
        self.assertIsNone(self.mod.usage([]))
        with patch.object(self.mod.os, 'statvfs', side_effect=OSError):
            self.assertIsNone(self.mod.usage(['/removed']))

    def test_generic_disk_identity_comes_from_physical_usb_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            usb = root / 'usb'
            usb.mkdir()
            (usb / 'idVendor').write_text('1234')
            (usb / 'idProduct').write_text('5678')
            block = usb / 'block'
            block.mkdir()
            sysfs = root / 'sysfs'
            sysfs.mkdir()
            (sysfs / 'sda').symlink_to(block)
            ids = root / 'usb.ids'
            ids.write_text('1234  Example vendor\n\t5678  USB pen\n9999  Next vendor\n')
            self.assertEqual(self.mod.usb_name('/dev/sda', sysfs, ids), 'Example vendor USB pen')


if __name__ == '__main__':
    unittest.main()
