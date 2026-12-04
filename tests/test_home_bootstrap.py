"""Application-owned outputs are seeded once, without losing regeneration or recovery."""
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
import workstation as ws
from workstation_core import drift
from workstation_core.sources import home_install_policy


class AtuinCapturePolicyTests(unittest.TestCase):
    def test_invalid_atuin_toml_capture_fails_without_source_or_native_writes(self):
        entry = next(e for e in json.loads(manage.MANIFEST.read_text())['files']
                     if e['target'] == '.config/atuin/config.toml')
        source = manage.ROOT / entry['source']
        before = source.read_bytes()
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary) / 'account'
            target = home / entry['target']
            target.parent.mkdir(parents=True)
            target.write_text('Private application configuration fixture; never read\n')
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, 'invalid TOML'):
                manage.capture(home, write=True, targets=[entry['target']])
            self.assertEqual(target.read_text(), 'Private application configuration fixture; never read\n')
        self.assertEqual(source.read_bytes(), before)


class HomeBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        temp = self.stack.enter_context(tempfile.TemporaryDirectory())
        self.root, self.home = Path(temp) / 'repository', Path(temp) / 'account'
        self.home.mkdir()
        self.seed = '.config/output.lua'
        self.entry = dict(target=self.seed, source='domains/desktop/seeds/output.lua',
                          mode='0o640', capture=False, install_policy='create-only',
                          application_writer='Fixture application')
        self.entries = [
            dict(target='.config/before', source='domains/desktop/home/before', mode='0o644', capture=True),
            self.entry,
            dict(target='.config/after', source='domains/desktop/home/after', mode='0o644', capture=True)]
        for entry in self.entries:
            source = self.root / entry['source']
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text('reviewed ' + entry['target'] + '\n')
        self.manifest = self.root / 'manifests/files.json'
        self.manifest.parent.mkdir()
        self.manifest.write_text(json.dumps(dict(schema=1, files=self.entries, symlinks=[])))
        self.stack.enter_context(patch.object(manage, 'ROOT', self.root))
        self.stack.enter_context(patch.object(manage, 'MANIFEST', self.manifest))
        self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.stack.enter_context(contextlib.redirect_stderr(io.StringIO()))

    def target(self):
        return self.home / self.seed

    def test_initial_creation_idempotence_and_legacy_shaped_journal_rollback(self):
        original_entries = list(self.home.iterdir())
        self.assertEqual([i[0] for i in manage.plan(self.home, 'portable', [self.seed])], [self.seed])
        self.assertEqual(list(self.home.iterdir()), original_entries)
        backup = manage.apply(self.home, 'portable', [self.seed])
        self.assertEqual(self.target().read_text(), 'reviewed ' + self.seed + '\n')
        self.assertEqual(self.target().stat().st_mode & 0o777, 0o640)
        self.assertIsNone(manage.apply(self.home, 'portable', [self.seed]))
        record = json.loads((backup / 'transaction.json').read_text())['records'][0]
        self.assertEqual(record['before'], dict(type='absent'))
        self.assertEqual(record['after'], manage.state(self.target()))
        self.assertNotIn('seed', record['after'])
        self.assertNotIn('install_policy', record['after'])
        manage.rollback(self.home, backup)
        self.assertFalse(self.target().exists())

    def test_existing_generated_content_mode_and_sources_are_preserved_without_capture(self):
        self.target().parent.mkdir(parents=True)
        self.target().write_text('application preference/output\n')
        self.target().chmod(0o600)
        source = self.root / self.entry['source']
        initial = source.read_bytes()
        self.assertIsNone(manage.apply(self.home, 'original', [self.seed]))
        source.write_text('new fallback seed\n')
        self.assertEqual(manage.plan(self.home, 'original', [self.seed]), [])
        read_text = Path.read_text
        def no_output_read(path, *args, **kwargs):
            if path == self.target():
                raise AssertionError('Output must not be captured')
            return read_text(path, *args, **kwargs)
        with patch.object(Path, 'read_text', no_output_read):
            manage.capture(self.home, write=True, targets=[self.seed])
        self.assertNotEqual(source.read_bytes(), initial)
        self.assertEqual(source.read_text(), 'new fallback seed\n')
        self.assertEqual(self.target().read_text(), 'application preference/output\n')
        self.assertEqual(self.target().stat().st_mode & 0o777, 0o600)
        row = ws.collect_managed(self.home, 'original', [self.seed])[0]
        self.assertEqual(row['status'], 'ok')
        self.assertEqual(row['desired']['install_policy'], 'create-only')
        self.assertNotIn('sha256', row['desired'])
        self.assertNotEqual(row['current']['sha256'], row['desired']['seed']['sha256'])

    def test_links_and_special_files_never_get_replaced_or_followed(self):
        self.target().parent.mkdir(parents=True)
        outside = self.home.parent / 'outside'
        outside.write_text('external data')
        for kind in ('link', 'dangling-link', 'directory', 'fifo'):
            with self.subTest(kind=kind):
                if kind.endswith('link'):
                    self.target().symlink_to(outside if kind == 'link' else outside.with_name('absent'))
                elif kind == 'directory':
                    self.target().mkdir()
                else:
                    os.mkfifo(self.target())
                with self.assertRaises(ValueError):
                    manage.apply(self.home, 'original')
                self.assertFalse((self.home / '.config/before').exists())
                self.assertEqual(outside.read_text(), 'external data')
                if kind == 'directory':
                    self.target().rmdir()
                else:
                    self.target().unlink()

    def test_atomic_creation_preserves_a_racing_application_file_and_reverts_earlier_writes(self):
        original = manage.os.link
        def race(source, target, **kwargs):
            if target == self.target():
                target.write_text('racing application\n')
            return original(source, target, **kwargs)
        with patch.object(manage.os, 'link', side_effect=race), self.assertRaises(FileExistsError):
            manage.apply(self.home, 'original')
        self.assertEqual(self.target().read_text(), 'racing application\n')
        self.assertFalse((self.home / '.config/before').exists())
        self.assertFalse((self.home / '.config/after').exists())
        self.assertEqual(list(self.target().parent.glob('.output.lua.*')), [])

    def test_regeneration_blocks_whole_rollback_until_explicit_review(self):
        backup = manage.apply(self.home, 'original')
        self.target().write_text('regenerated\n')
        with self.assertRaisesRegex(ValueError, 'Changed after installation'):
            manage.rollback(self.home, backup)
        self.assertTrue((self.home / '.config/before').exists())
        self.assertEqual(self.target().read_text(), 'regenerated\n')
        manage.rollback(self.home, backup, force=True)
        self.assertFalse(self.target().exists())
        self.assertFalse((self.home / '.config/before').exists())

    def test_failed_apply_preserves_regeneration_and_leaves_completed_writes_recoverable(self):
        original = manage.atomic_file
        def fail(path, data, mode, **kwargs):
            if path == self.home / '.config/after':
                self.target().write_text('regenerated during apply\n')
                raise OSError('simulated disk failure')
            return original(path, data, mode, **kwargs)
        with patch.object(manage, 'atomic_file', side_effect=fail), self.assertRaisesRegex(OSError, 'disk failure'):
            manage.apply(self.home, 'original')
        backup, = (self.home / '.local/state/hyprland-setup/backups').iterdir()
        meta = json.loads((backup / 'transaction.json').read_text())
        self.assertEqual(meta['status'], 'recovery-required')
        self.assertTrue(meta['apply_failed'])
        self.assertIn('Changed after installation', meta['restoration_error'])
        self.assertEqual([r['target'] for r in meta['records'] if r['phase'] == 'done'], ['.config/before', self.seed])
        self.assertEqual(meta['records'][-1]['phase'], 'pending')
        self.assertEqual(self.target().read_text(), 'regenerated during apply\n')
        self.assertTrue((self.home / '.config/before').exists())
        self.assertFalse((self.home / '.config/after').exists())
        with self.assertRaisesRegex(ValueError, 'Changed after installation'):
            manage.rollback(self.home, backup)
        manage.rollback(self.home, backup, force=True)
        self.assertFalse(self.target().exists())

    def test_invalid_or_mixed_policies_are_rejected_before_any_write(self):
        variants = [dict(install_policy='typo'), dict(capture=True), dict(json_keys=[]),
                    dict(ini_keys=True), dict(link='/external'), dict(preserve_external=True),
                    dict(repository_template=True), dict(application_writer=''),
                    dict(application_writer=None), dict(install_policy='replace')]
        for changes in variants:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                home_install_policy(dict(self.entry, **changes))
        for entry in (dict(target='legacy'), dict(install_policy='replace')):
            self.assertEqual(home_install_policy(entry), 'replace')

    def test_drift_checks_bootstrap_presence_without_treating_generation_as_persistent_drift(self):
        target = '.config/hypr/dms/cursor.lua'
        for current, status, expected in [(dict(type='file', sha256='new-output', mode=0o600), 'ok', 'ok'),
                                          (dict(type='absent'), 'missing', 'drift')]:
            row = dict(target=target, current=current, desired=dict(type='file', install_policy='create-only',
                       seed=dict(type='file', sha256='seed', mode=0o644)), status=status)
            with patch.object(ws, 'collect_managed', return_value=[row]), patch.object(
                    ws, 'collect_rpm', side_effect=AssertionError('No package query')):
                result = drift.collect(ws, self.home, 'portable', component='home:' + target)
            resource, = result['resources']
            self.assertEqual(resource['status'], expected)
            self.assertEqual(resource['comparison_scope'], 'bootstrap-file')
            self.assertIn('application', resource['reason'])


if __name__ == '__main__':
    unittest.main()


class OptInIntegrationTests(unittest.TestCase):
    def test_whole_home_never_creates_absent_opt_in_targets_but_manages_present_ones(self):
        with tempfile.TemporaryDirectory() as temp:
            root, home = Path(temp) / 'repository', Path(temp) / 'account'
            home.mkdir()
            entries = [dict(target='.config/base', source='domains/desktop/home/base', mode='0o644', capture=True),
                       dict(target='.local/bin/tool', source='domains/desktop/home/tool', mode='0o755',
                            capture=False, opt_in='tool')]
            for entry in entries:
                (root / entry['source']).parent.mkdir(parents=True, exist_ok=True)
                (root / entry['source']).write_text('reviewed\n')
            (root / 'manifests').mkdir()
            (root / 'manifests/files.json').write_text(json.dumps(dict(schema=1, files=entries, symlinks=[])))
            output = io.StringIO()
            with patch.object(manage, 'ROOT', root), patch.object(manage, 'MANIFEST', root / 'manifests/files.json'), \
                    contextlib.redirect_stdout(output):
                self.assertEqual([item[0] for item in manage.items(home, 'original')], ['.config/base'])
                manage.plan(home, 'original')
                self.assertIn('OPT-IN .local/bin/tool (tool; absent, not created', output.getvalue())
                self.assertEqual([item[0] for item in manage.items(home, 'original', ['.local/bin/tool'])],
                                 ['.local/bin/tool'])
                (home / '.local/bin').mkdir(parents=True)
                (home / '.local/bin/tool').write_text('installed\n')
                self.assertEqual([item[0] for item in manage.items(home, 'original')], ['.config/base', '.local/bin/tool'])
            bad = dict(entries[1], opt_in='Bad Name')
            with self.assertRaisesRegex(ValueError, 'opt-in'):
                manage.selected_entries(dict(files=[bad], symlinks=[]))
