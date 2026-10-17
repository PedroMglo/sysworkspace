"""External-drive inventory and removal safety, without touching real devices."""
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
import subprocess
import tempfile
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

    def test_no_poweroff_after_busy_unmount(self):
        disks = [{'device': '/dev/sda', 'empty': False, 'volumes': [
            {'device': '/dev/sda1', 'mounts': ['/mnt/files']}]}]
        with patch.object(self.mod, 'inventory', return_value={'storage': disks}), \
                patch.object(self.mod, 'run', side_effect=subprocess.CalledProcessError(1, 'unmount')) as run:
            with self.assertRaises(subprocess.CalledProcessError):
                self.mod.act('remove', '/dev/sda')
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0][1], 'unmount')

    def test_internal_or_unplugged_device_cannot_be_operated(self):
        with patch.object(self.mod, 'inventory', return_value={'storage': []}), patch.object(self.mod, 'run') as run:
            with self.assertRaises(ValueError):
                self.mod.act('remove', '/dev/nvme0n1')
            run.assert_not_called()

    def test_usb_hubs_and_storage_not_duplicated_as_peripherals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, cls in [('1-1', '09'), ('1-2', '00'), ('1-3', '00')]:
                device = root / name
                device.mkdir()
                (device / 'bDeviceClass').write_text(cls)
                (device / 'product').write_text('Device')
            interface = root / '1-2/1-2:1.0'
            interface.mkdir()
            (interface / 'bInterfaceClass').write_text('08')
            self.assertEqual([d['port'] for d in self.mod.usb_devices(root)], ['1-3'])


if __name__ == '__main__':
    unittest.main()
