"""External-drive identity and usage, without touching real devices."""
from repo_sources import source as repo_source
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
import json
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load():
    loader = SourceFileLoader('bar_devices', str(repo_source('.local/bin/dispositivos-barra')))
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

    @staticmethod
    def disk(mounted=True, sequence='42', fs='ext4'):
        return {'device': '/dev/sda', 'diskseq': sequence, 'volumes': [
            {'device': '/dev/sda1', 'parents': ['/dev/sda'], 'fs': fs,
             'mounts': ['/home/user/project', '/mnt/ssd'] if mounted else []}]}

    def test_open_uses_filesystem_root_instead_of_bind_subdirectory(self):
        mounts = {'filesystems': [{'target': '/home/user/project', 'fsroot': '/project'},
                                  {'target': '/mnt/ssd', 'fsroot': '/'}]}
        result = subprocess.CompletedProcess([], 0, json.dumps(mounts), '')
        with patch.object(self.mod, 'inventory', return_value={'storage': [self.disk()]}), \
                patch.object(self.mod, 'run', return_value=result), patch.object(self.mod, 'launch') as launch:
            self.mod.act('open', '/dev/sda1', '42')
        launch.assert_called_once_with(['dolphin', '/mnt/ssd'])

    def test_recycled_device_name_is_rejected_before_any_action(self):
        with patch.object(self.mod, 'inventory', return_value={'storage': [self.disk(sequence='43')]}), \
                patch.object(self.mod, 'run') as run, patch.object(self.mod, 'launch') as launch:
            with self.assertRaises(ValueError):
                self.mod.act('open', '/dev/sda1', '42')
            run.assert_not_called()
            launch.assert_not_called()

    def test_unplugged_device_is_rejected(self):
        with patch.object(self.mod, 'inventory', return_value={'storage': []}), \
                patch.object(self.mod, 'launch') as launch:
            with self.assertRaises(ValueError):
                self.mod.act('inspect', '/dev/sda1', '42')
            launch.assert_not_called()

    def test_mount_opens_only_after_success_and_revalidation(self):
        before = {'storage': [self.disk(mounted=False)]}
        after = {'storage': [self.disk()]}
        with patch.object(self.mod, 'inventory', side_effect=[before, after]), \
                patch.object(self.mod, 'run') as run, patch.object(self.mod, 'mount_location', return_value='/mnt/ssd'), \
                patch.object(self.mod, 'launch') as launch:
            self.mod.act('mount-open', '/dev/sda1', '42')
        run.assert_called_once_with(['udiskie-mount', '--recursive', '/dev/sda1'], timeout=120)
        launch.assert_called_once_with(['dolphin', '/mnt/ssd'])

    def test_mount_failure_does_not_open_file_manager(self):
        with patch.object(self.mod, 'inventory', return_value={'storage': [self.disk(mounted=False)]}), \
                patch.object(self.mod, 'run', side_effect=subprocess.CalledProcessError(1, 'mount')), \
                patch.object(self.mod, 'launch') as launch:
            with self.assertRaises(subprocess.CalledProcessError):
                self.mod.act('mount-open', '/dev/sda1', '42')
            launch.assert_not_called()

    def test_unlock_opens_the_mounted_cleartext_child(self):
        before = {'storage': [self.disk(mounted=False, fs='crypto_LUKS')]}
        after = {'storage': [self.disk(mounted=False, fs='crypto_LUKS')]}
        after['storage'][0]['volumes'].append({'device': '/dev/mapper/unlocked', 'fs': 'ext4',
                                             'parents': ['/dev/sda', '/dev/sda1'], 'mounts': ['/mnt/unlocked']})
        with patch.object(self.mod, 'inventory', side_effect=[before, after]), \
                patch.object(self.mod, 'run'), patch.object(self.mod, 'mount_location', return_value='/mnt/unlocked') as location, \
                patch.object(self.mod, 'launch') as launch:
            self.mod.act('mount-open', '/dev/sda1', '42')
        self.assertEqual(location.call_args.args[0]['device'], '/dev/mapper/unlocked')
        launch.assert_called_once_with(['dolphin', '/mnt/unlocked'])

    def test_unknown_filesystem_cannot_be_mounted(self):
        with patch.object(self.mod, 'inventory', return_value={'storage': [self.disk(mounted=False, fs='')]}), \
                patch.object(self.mod, 'run') as run:
            with self.assertRaises(ValueError):
                self.mod.act('mount-open', '/dev/sda1', '42')
            run.assert_not_called()

    def test_busy_volume_prevents_power_off(self):
        with patch.object(self.mod, 'inventory', return_value={'storage': [self.disk()]}), \
                patch.object(self.mod, 'run', side_effect=subprocess.CalledProcessError(1, 'unmount')) as run:
            with self.assertRaises(subprocess.CalledProcessError):
                self.mod.act('remove', '/dev/sda1', '42')
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0], ['udisksctl', 'unmount', '--block-device', '/dev/sda1'])


if __name__ == '__main__':
    unittest.main()
