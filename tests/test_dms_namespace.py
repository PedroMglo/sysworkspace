"""Canonical Dux deployment/capture/recovery in disposable HOME/repository only."""
import contextlib
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import manage
from workstation_core.sources import home_install_policy


class DuxNamespaceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.repo, self.home = self.base / 'repository', self.base / 'account'
        self.home.mkdir()
        original = json.loads(manage.MANIFEST.read_text())
        self.entries = [e for e in original['files']
                        if e['target'].startswith(('.config/dms/', '.local/state/dms/'))]
        self.assertEqual(len(self.entries), 24)
        for entry in self.entries:
            for relative in [entry['source'], *entry.get('profiles', {}).values()]:
                path = self.repo / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(manage.ROOT / relative, path)
        self.manifest = self.repo / 'manifests/files.json'
        self.manifest.parent.mkdir()
        self.manifest.write_text(json.dumps(dict(original, files=self.entries, symlinks=[])))
        self.enterContext(patch.object(manage, 'ROOT', self.repo))
        self.enterContext(patch.object(manage, 'MANIFEST', self.manifest))
        self.output = contextlib.redirect_stdout(io.StringIO())
        self.output.__enter__()
        self.addCleanup(self.output.__exit__, None, None, None)

    def entry(self, target):
        return next(e for e in self.entries if e['target'] == target)

    def test_canonical_apply_and_rollback_preserve_legacy_aliases_and_local_state(self):
        for relative in ('.config', '.local/state', '.cache'):
            directory = self.home / relative / 'dms'
            directory.mkdir(parents=True)
            (directory.parent / 'DankMaterialShell').symlink_to('dms', target_is_directory=True)
        private = self.home / '.config/dms/unmanaged.json'
        private.write_text('{"unmanaged":"synthetic"}')
        session = self.home / '.local/state/dms/session.json'
        original = '{"configVersion":8,"unmanaged":"synthetic","wallpaperPath":"old"}\n'
        session.write_text(original)
        marker = self.home / '.config/dms/.firstlaunch'
        marker.write_text('application-owned marker')
        marker.chmod(0o400)
        backup = manage.apply(self.home, 'portable')
        self.assertIsNone(manage.apply(self.home, 'portable'))
        self.assertEqual(json.loads(session.read_text())['configVersion'], 8)
        self.assertEqual(json.loads(session.read_text())['unmanaged'], 'synthetic')
        self.assertEqual(marker.read_text(), 'application-owned marker')
        self.assertEqual(marker.stat().st_mode & 0o777, 0o400)
        manage.rollback(self.home, backup)
        self.assertEqual(session.read_text(), original)
        self.assertEqual(private.read_text(), '{"unmanaged":"synthetic"}')
        self.assertFalse((self.home / '.config/dms/settings.json').exists())
        self.assertTrue(marker.exists())
        for relative in ('.config', '.local/state', '.cache'):
            self.assertEqual((self.home / relative / 'DankMaterialShell').readlink(), Path('dms'))

    def test_initial_json_versions_survive_capture_and_do_not_reconcile_live_versions(self):
        manage.apply(self.home, 'original')
        for target, key, seeded in [('.config/dms/settings.json', 'configVersion', 42),
                                    ('.local/state/dms/session.json', 'configVersion', 7),
                                    ('.config/dms/monitors.json', 'version', 1)]:
            path = self.home / target
            current = json.loads(path.read_text())
            self.assertEqual(current[key], seeded)
            current[key] = seeded + 1
            current['unmanaged'] = 'synthetic local state'
            path.write_text(json.dumps(current))
            self.assertIsNone(manage.apply(self.home, 'original', targets=[target]))
            manage.capture(self.home, write=True, targets=[target])
            source = json.loads((self.repo / self.entry(target)['source']).read_text())
            self.assertEqual(source[key], seeded)
            self.assertNotIn('unmanaged', source)
            self.assertEqual(json.loads(path.read_text())[key], seeded + 1)

    def test_missing_initial_source_metadata_blocks_plan_and_capture(self):
        target = '.config/dms/settings.json'
        manage.apply(self.home, 'original', targets=[target])
        source = self.repo / self.entry(target)['source']
        data = json.loads(source.read_text())
        data.pop('configVersion')
        source.write_text(json.dumps(data))
        before = (self.home / target).read_bytes()
        with self.assertRaisesRegex(ValueError, 'initial JSON metadata'):
            manage.plan(self.home, 'original', targets=[target])
        with self.assertRaisesRegex(ValueError, 'initial JSON metadata'):
            manage.capture(self.home, write=True, targets=[target])
        self.assertEqual((self.home / target).read_bytes(), before)
        self.assertNotIn('configVersion', json.loads(source.read_text()))

    def test_legacy_target_journal_is_not_redirected_by_the_canonical_manifest(self):
        old_target = '.config/DankMaterialShell/settings.json'
        old = self.home / old_target
        old.parent.mkdir(parents=True)
        original = '{"unmanaged":"legacy synthetic state"}\n'
        old.write_text(original)
        legacy_source = self.repo / 'domains/desktop/home/legacy-settings.json'
        legacy_source.write_text('{"theme":"legacy-desired"}')
        legacy = self.base / 'legacy-manifest.json'
        legacy.write_text(json.dumps({'files': [dict(target=old_target, source=str(legacy_source.relative_to(self.repo)),
            mode='0o644', capture=False, json_keys=['theme'])], 'symlinks': []}))
        with patch.object(manage, 'MANIFEST', legacy):
            backup = manage.apply(self.home, 'original')
        held = old.parent.with_name('legacy-held')
        old.parent.rename(held)
        canonical = self.home / '.config/dms'
        canonical.mkdir()
        modern = canonical / 'settings.json'
        modern.write_text('{"unmanaged":"canonical synthetic state"}')
        old.parent.symlink_to('dms', target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'symlink'):
            manage.rollback(self.home, backup, force=True)
        self.assertEqual(modern.read_text(), '{"unmanaged":"canonical synthetic state"}')
        old.parent.unlink()
        held.rename(old.parent)
        manage.rollback(self.home, backup)
        self.assertEqual(old.read_text(), original)
        self.assertEqual(modern.read_text(), '{"unmanaged":"canonical synthetic state"}')

    def test_initial_metadata_requires_a_distinct_explicit_json_contract(self):
        base = dict(target='settings.json', source='domains/desktop/home/settings.json',
                    mode='0o644', capture=True, json_keys=['theme'])
        for initial in ('configVersion', [], [None], ['a/b'], ['theme'], ['configVersion', 'configVersion']):
            with self.subTest(initial=initial), self.assertRaises(ValueError):
                home_install_policy(dict(base, json_initial_keys=initial))
        for field in ('link', 'ini_keys', 'dms_window_rules', 'dms_layout_state', 'repository_template'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                home_install_policy(dict(base, json_initial_keys=['configVersion'], **{field: True}))
        self.assertEqual(home_install_policy(dict(base, json_initial_keys=['configVersion'])), 'replace')
