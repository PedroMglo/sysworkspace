import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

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

    def test_pulse_authentication_targets_are_refused_before_reading_or_capturing(self):
        source = self.root / 'public-looking.txt'
        source.write_text('reviewed public source\n')
        native_open = Path.open
        native_os_open = os.open
        for name in ('.config/pulse/cookie', '.pulse/cookie', '.pulse-cookie'):
            target = self.home / name
            target.parent.mkdir(parents=True, exist_ok=True)
            synthetic = bytes(range(256))
            target.write_bytes(synthetic)
            manifest = self.root / 'files.json'
            manifest.write_text(json.dumps(dict(files=[dict(target=name, source=source.name,
                capture=True, mode='0o600')], symlinks=[])))
            def no_cookie_open(path, *args, **kwargs):
                if path == target:
                    raise AssertionError('Authentication cookie must not be opened')
                return native_open(path, *args, **kwargs)
            def no_cookie_os_open(path, *args, **kwargs):
                if Path(os.fsdecode(path)) == target:
                    raise AssertionError('Authentication cookie must not be opened')
                return native_os_open(path, *args, **kwargs)
            with patch.object(manage, 'ROOT', self.root), patch.object(manage, 'MANIFEST', manifest), \
                    patch.object(Path, 'open', no_cookie_open), patch.object(os, 'open', no_cookie_os_open):
                for operation in (lambda: manage.plan(self.home, 'portable'),
                                  lambda: manage.apply(self.home, 'portable'),
                                  lambda: manage.capture(self.home, write=False),
                                  lambda: manage.capture(self.home, write=True)):
                    with self.subTest(target=name, operation=operation), \
                            self.assertRaisesRegex(ValueError, 'authentication cookie'):
                        operation()
            self.assertEqual(source.read_text(), 'reviewed public source\n')
            self.assertEqual(target.read_bytes(), synthetic)

    def test_cookie_symlink_targets_are_not_deployment_resources(self):
        manifest = dict(files=[], symlinks=[dict(target='.config/pulse/cookie', link='private-cookie')])
        with self.assertRaisesRegex(ValueError, 'authentication cookie'):
            manage.selected_entries(manifest)

    def test_target_below_symlink_is_rejected_before_any_write(self):
        outside = self.root / 'outside'
        outside.mkdir()
        alias = self.root / 'alias'
        alias.symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'symlink ancestor'):
            manage.apply(alias / 'user', 'original')
        self.assertEqual(list(outside.iterdir()), [])

    def test_dux_legacy_namespace_alias_does_not_adopt_or_modify_canonical_state(self):
        # An application migration can leave exactly these in-account links.
        # They do not authorize the legacy manifest to manage their new targets.
        for prefix, filename in (('.config', 'settings.json'), ('.local/state', 'session.json')):
            with self.subTest(prefix=prefix):
                canonical = self.home / prefix / 'dms'
                canonical.mkdir(parents=True)
                target = canonical / filename
                original = b'{"unmanaged": "synthetic application state"}\n'
                target.write_bytes(original)
                legacy = canonical.parent / 'DankMaterialShell'
                legacy.symlink_to('dms', target_is_directory=True)
                # A legacy checkout/journal keeps its literal old targets. The
                # canonical manifest does not authorize redirecting those paths.
                entry = next(e for e in json.loads(manage.MANIFEST.read_text())['files']
                             if e['target'] == f'{prefix}/dms/{filename}')
                old_target = f'{prefix}/DankMaterialShell/{filename}'
                manifest = self.root / 'legacy-manifest.json'
                manifest.write_text(json.dumps({'files': [dict(entry, target=old_target)], 'symlinks': []}))
                with patch.object(manage, 'MANIFEST', manifest), self.assertRaisesRegex(ValueError, 'symlink'):
                    manage.apply(self.home, 'original', targets=[old_target])
                self.assertTrue(legacy.is_symlink())
                self.assertEqual(target.read_bytes(), original)
                self.assertEqual(list(canonical.iterdir()), [target])

    def test_explicit_external_app_preservation_never_follows_the_parent(self):
        outside = self.root / 'external-editor'
        (outside / 'User').mkdir(parents=True)
        settings = outside / 'User/settings.json'
        settings.write_text('{"account": "private-state"}')
        (self.home / '.config').mkdir()
        (self.home / '.config/Code').symlink_to(outside, target_is_directory=True)
        backup = manage.apply(self.home, 'original')
        self.assertEqual(settings.read_text(), '{"account": "private-state"}')
        current = next(item[2] for item in manage.items(self.home, 'original')
                       if item[0] == '.config/Code/User/settings.json')
        self.assertEqual(current, {'type': 'external'})
        manage.rollback(self.home, backup)
        self.assertTrue((self.home / '.config/Code').is_symlink())
        self.assertEqual(settings.read_text(), '{"account": "private-state"}')

    def test_selected_json_settings_preserve_unmanaged_state_and_rollback(self):
        target = self.home / '.local/state/dms/session.json'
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
        target = self.home / '.local/state/dms/session.json'
        target.parent.mkdir(parents=True)
        manage.apply(self.home, 'original')
        data = json.loads(target.read_text())
        target.write_text(json.dumps(data, indent=4))  # sem newline final, como o DMS grava
        self.assertNotIn('.local/state/dms/session.json',
                         [item[0] for item in manage.plan(self.home, 'original')])

    def test_invalid_existing_json_is_not_overwritten(self):
        target = self.home / '.local/state/dms/session.json'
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

    def test_selected_ini_keys_preserve_kde_state_and_rollback(self):
        target = self.home / '.config/kdeglobals'
        target.parent.mkdir(parents=True)
        original = ('[General]\nTerminalApplication=konsole\nfixed=Mono,10\n\n'
                    '[Colors:View]\nBackgroundNormal=1,2,3\n\n[KFileDialog Settings]\nShow hidden files=true\n')
        target.write_text(original)
        target.chmod(0o600)
        backup = manage.apply(self.home, 'original')
        merged = target.read_text()
        entries = manage.ini_entries(merged)
        self.assertEqual(entries[('General', 'TerminalApplication')], 'abrir-terminal')
        self.assertEqual(entries[('General', 'fixed')], 'Mono,10')
        self.assertEqual(entries[('Colors:View', 'BackgroundNormal')], '1,2,3')
        self.assertEqual(entries[('KFileDialog Settings', 'Show hidden files')], 'true')
        self.assertEqual(entries[('UiSettings', 'ColorScheme')], 'DankMatugen')
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)
        self.assertIsNone(manage.apply(self.home, 'original'))
        manage.rollback(self.home, backup)
        self.assertEqual(target.read_text(), original)

    def test_ini_rewritten_by_the_application_is_not_a_change(self):
        target = self.home / '.config/dolphinrc'
        manage.apply(self.home, 'original')
        # O Dolphin grava outra ordem, junta estado de janela e apaga comentários.
        entries = manage.ini_entries(target.read_text())
        groups = {}
        for (group, key), value in sorted(entries.items(), reverse=True):
            groups.setdefault(group, []).append(f'{key}={value}')
        groups.setdefault('MainWindow', []).append('State=AAAA')
        target.write_text('\n\n'.join(f'[{g}]\n' + '\n'.join(lines) for g, lines in groups.items()) + '\n')
        self.assertNotIn('.config/dolphinrc', [item[0] for item in manage.plan(self.home, 'original')])

    def test_ini_merge_places_keys_inside_their_group(self):
        current = '[A]\nx=1\n\n[B]\ny=2\ny=3\n'
        merged = manage.ini_merge(current, '# comentário\n[A]\nz=9\n[B]\ny=5\n[C]\nw=0\n')
        self.assertEqual(merged, '[A]\nx=1\nz=9\n\n[B]\ny=5\n\n[C]\nw=0\n')
        with self.assertRaisesRegex(ValueError, 'outside a group'):
            manage.ini_entries('solta=1\n')

    def test_ini_capture_keeps_comments_and_drops_keys_reset_to_default(self):
        settings = '# Só estas chaves.\n[General]\nA=1\nB=2\n'
        live = '[Window]\nW=9\n\n[General]\nA=7\n'
        self.assertEqual(manage.ini_capture(live, settings), '# Só estas chaves.\n[General]\nA=7\n')


if __name__ == '__main__':
    unittest.main()
