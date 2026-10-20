from repo_sources import source as repo_source
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import manage


class RestoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name) / 'home'
        self.home.mkdir()
        self.silent = contextlib.redirect_stdout(io.StringIO())
        self.silent.__enter__()
        self.addCleanup(self.silent.__exit__, None, None, None)

    def test_full_install_is_idempotent_and_rollback_restores_original(self):
        config = self.home / '.config/hypr/hyprland.lua'
        config.parent.mkdir(parents=True)
        config.write_text('existing user config\n')
        config.chmod(0o600)
        unrelated = self.home / '.config/keep-me'
        unrelated.write_text('GNOME/unrelated app stays unchanged')
        backup = manage.apply(self.home, 'original')
        self.assertIsNotNone(backup)
        self.assertIn('require("conf.monitors")', config.read_text())
        qt = (self.home / '.config/qt6ct/qt6ct.conf').read_text()
        self.assertIn(str(self.home), qt)
        self.assertNotIn('@HOME@', qt)
        self.assertIsNone(manage.apply(self.home, 'original'))
        manage.rollback(self.home, backup)
        self.assertEqual(config.read_text(), 'existing user config\n')
        self.assertEqual(config.stat().st_mode & 0o777, 0o600)
        self.assertTrue(unrelated.exists())
        self.assertFalse((self.home / '.local/bin/rede').exists())

    def test_rollback_refuses_to_lose_later_edits(self):
        backup = manage.apply(self.home, 'original')
        config = self.home / '.config/hypr/conf/input.lua'
        config.write_text('new user change')
        with self.assertRaisesRegex(ValueError, 'Changed after installation'):
            manage.rollback(self.home, backup)
        self.assertEqual(config.read_text(), 'new user change')

    def test_selective_apply_is_idempotent_and_rollback_preserves_other_files(self):
        target = '.local/bin/ia-barra'
        config = self.home / target
        config.parent.mkdir(parents=True)
        config.write_text('previous helper\n')
        config.chmod(0o700)
        # Unselected configuration is neither parsed nor modified.
        settings = self.home / '.config/DankMaterialShell/settings.json'
        settings.parent.mkdir(parents=True)
        settings.write_text('unrelated incomplete edit')
        self.assertEqual([i[0] for i in manage.plan(self.home, 'original', [target])], [target])
        backup = manage.apply(self.home, 'original', [target])
        self.assertIn('def inventory', config.read_text())
        self.assertIsNone(manage.apply(self.home, 'original', [target]))
        records = json.loads((backup / 'transaction.json').read_text())['records']
        self.assertEqual([r['target'] for r in records], [target])
        manage.rollback(self.home, backup)
        self.assertEqual(config.read_text(), 'previous helper\n')
        self.assertEqual(config.stat().st_mode & 0o777, 0o700)
        self.assertEqual(settings.read_text(), 'unrelated incomplete edit')
        self.assertFalse((self.home / '.local/bin/desktop-doctor').exists())

    def test_selective_apply_rejects_unknown_or_empty_selection_before_writes(self):
        for selected in ([], ['.local/bin/ia-barra', '.local/bin/typo'], ['../outside']):
            with self.subTest(selected=selected), self.assertRaisesRegex(ValueError, 'exact manifest targets'):
                manage.apply(self.home, 'original', selected)
            self.assertEqual(list(self.home.iterdir()), [])

    def test_dms_restore_preserves_unmanaged_keys_and_rollback(self):
        target = '.config/DankMaterialShell/settings.json'
        path = self.home / target
        path.parent.mkdir(parents=True)
        original = {'screenPreferences': {'test-output': {'visible': False}},
                    'futurePrivateState': {'account': 'local-only'}, 'barConfigs': []}
        raw = json.dumps(original)
        path.write_text(raw)
        backup = manage.apply(self.home, 'original', [target])
        result = json.loads(path.read_text())
        self.assertTrue(result['barConfigs'])
        self.assertEqual(result['screenPreferences'], original['screenPreferences'])
        self.assertEqual(result['futurePrivateState'], original['futurePrivateState'])
        entry = next(e for e in json.loads(manage.MANIFEST.read_text())['files'] if e['target'] == target)
        self.assertNotIn('screenPreferences', entry['json_keys'])
        self.assertNotIn('futurePrivateState', entry['json_keys'])
        self.assertIsNone(manage.apply(self.home, 'original', [target]))
        manage.rollback(self.home, backup)
        self.assertEqual(path.read_text(), raw)

    def test_symlink_parent_is_never_followed(self):
        outside = Path(self.temp.name) / 'outside'
        outside.mkdir()
        (self.home / '.config').symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'symlink parent'):
            manage.apply(self.home, 'original')
        self.assertEqual(list(outside.iterdir()), [])

    def test_existing_symlink_restored_without_modifying_its_target(self):
        config = self.home / '.config/hypr/conf/input.lua'
        config.parent.mkdir(parents=True)
        outside = Path(self.temp.name) / 'outside.lua'
        outside.write_text('external original')
        config.symlink_to(outside)
        backup = manage.apply(self.home, 'original')
        self.assertEqual(outside.read_text(), 'external original')
        manage.rollback(self.home, backup)
        self.assertTrue(config.is_symlink())
        self.assertEqual(config.resolve(), outside)

    def test_portable_profile_does_not_disable_unknown_displays(self):
        manage.apply(self.home, 'portable')
        hypr = self.home / '.config/hypr'
        for path in [*hypr.rglob('*.lua'), self.home / '.config/DankMaterialShell/monitors.json']:
            text = path.read_text()
            self.assertNotIn('AOC AG456UCZD', text, path)
            self.assertNotIn('2880x1800', text, path)
            self.assertNotIn('elan9008', text, path)
        self.assertIn('mode = "preferred"', (hypr / 'conf/ecras.lua').read_text())
        original = (repo_source('.config/hypr/conf/ecras.lua')).read_text()
        self.assertIn('AOC AG456UCZD', original)
        self.assertNotIn('serial:', (self.home / '.config/openlogi/config.toml').read_text())
        session = json.loads((self.home / '.local/state/DankMaterialShell/session.json').read_text())
        self.assertNotIn('vpnLastConnected', session)
        self.assertNotIn('launcherQueryHistory', session)

    def test_path_traversal_rejected(self):
        with self.assertRaises(ValueError):
            manage.safe_path(self.home, '../outside')
        with self.assertRaises(ValueError):
            manage.safe_path(self.home, '/etc/passwd')

    def test_partial_failure_reverts_written_targets(self):
        original = manage.atomic_link
        calls = 0

        def fail_second(path, target):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError('simulated disk failure')
            return original(path, target)

        with patch.object(manage, 'atomic_link', side_effect=fail_second):
            with self.assertRaisesRegex(OSError, 'simulated disk failure'):
                manage.apply(self.home, 'original')
        self.assertFalse((self.home / '.config/hypr/hyprland.lua').exists())
        self.assertFalse((self.home / '.local/bin/rede').exists())


if __name__ == '__main__':
    unittest.main()
