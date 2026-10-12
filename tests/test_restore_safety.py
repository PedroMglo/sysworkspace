import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import manage


class AdditionalRestoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / 'home'
        self.home.mkdir()
        self.output = contextlib.redirect_stdout(io.StringIO())
        self.output.__enter__()
        self.addCleanup(self.output.__exit__, None, None, None)

    def test_target_below_symlink_is_rejected_before_any_write(self):
        outside = self.root / 'outside'
        outside.mkdir()
        alias = self.root / 'alias'
        alias.symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'symlink ancestor'):
            manage.apply(alias / 'user', 'original')
        self.assertEqual(list(outside.iterdir()), [])

    def test_selected_json_settings_preserve_unmanaged_state_and_rollback(self):
        target = self.home / '.local/state/DankMaterialShell/session.json'
        target.parent.mkdir(parents=True)
        original = '{"launcherQueryHistory": ["personal"], "wallpaperPath": "old"}\n'
        target.write_text(original)
        backup = manage.apply(self.home, 'original')
        restored = json.loads(target.read_text())
        self.assertEqual(restored['launcherQueryHistory'], ['personal'])
        self.assertNotEqual(restored['wallpaperPath'], 'old')
        self.assertIsNone(manage.apply(self.home, 'original'))
        manage.rollback(self.home, backup)
        self.assertEqual(target.read_text(), original)

    def test_json_settings_with_other_formatting_are_not_a_change(self):
        target = self.home / '.local/state/DankMaterialShell/session.json'
        target.parent.mkdir(parents=True)
        manage.apply(self.home, 'original')
        data = json.loads(target.read_text())
        target.write_text(json.dumps(data, indent=4))  # sem newline final, como o DMS grava
        self.assertNotIn('.local/state/DankMaterialShell/session.json',
                         [item[0] for item in manage.plan(self.home, 'original')])

    def test_invalid_existing_json_is_not_overwritten(self):
        target = self.home / '.local/state/DankMaterialShell/session.json'
        target.parent.mkdir(parents=True)
        target.write_text('{broken')
        with self.assertRaises(ValueError):
            manage.apply(self.home, 'original')
        self.assertEqual(target.read_text(), '{broken')
        self.assertFalse((self.home / 'bin').exists())

    def test_corrupt_backup_aborts_entire_rollback(self):
        target = self.home / '.config/hypr/conf/input.lua'
        target.parent.mkdir(parents=True)
        target.write_text('original')
        backup = manage.apply(self.home, 'original')
        installed = target.read_bytes()
        (backup / 'files/.config/hypr/conf/input.lua').write_text('corrupted')
        with self.assertRaisesRegex(ValueError, 'Backup checksum mismatch'):
            manage.rollback(self.home, backup)
        self.assertEqual(target.read_bytes(), installed)
        self.assertTrue((self.home / '.local/bin/rede').exists())


if __name__ == '__main__':
    unittest.main()
