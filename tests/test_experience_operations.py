"""Real manager + temporary HOME/Git: approved data, capture, conflict, rollback."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import manage
from workstation_core.experience.model import Context
from workstation_core.experience.read_service import ReadService
from workstation_core.experience.operations import HomeOperations, scan_projection
from workstation_core.content_policy import content_issues
from test_experience import synthetic_repository, git


class HomeExperienceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.root, self.home = base / 'repo', base / 'home'
        self.root.mkdir()
        self.home.mkdir()
        self.source_name = 'domains/desktop/home/preferences.json'
        self.source = self.root / self.source_name
        self.source.parent.mkdir(parents=True)
        self.source.write_text('{"theme": "approved"}\n')
        self.target_name = '.config/example/preferences.json'
        self.target = self.home / self.target_name
        self.target.parent.mkdir(parents=True)
        self.target.write_text('{"theme": "manual", "token": "private-fixture", "recent": ["personal"]}\n')
        self.personal = self.home / 'personal'
        self.personal.write_text('personal\n')
        self.entry = dict(target=self.target_name, source=self.source_name, json_keys=['theme'], mode='0o600', capture=True)
        manifest = self.root / 'manifests/files.json'
        manifest.parent.mkdir()
        manifest.write_text(json.dumps(dict(files=[self.entry], symlinks=[])))
        self.revision = synthetic_repository(self.root, [self.source_name, 'manifests/files.json'])
        self.identifier = 'home:' + self.target_name
        self.data = dict(resources=[dict(id=self.identifier, name='Preferences', purpose='Example', domain='desktop',
                         kind='home', manager='manage', classification='MANAGED', target=self.target_name,
                         source=self.source_name, desired=self.entry)], relations=[])
        self.service = ReadService(Context(self.root, self.home), factory=lambda root: self.data)
        def fixture_scan(name, text):
            if content_issues(name, text.encode()):
                raise ValueError('Fixture content policy refused')
        self.operations = HomeOperations(self.service, scanner=fixture_scan)
        for name, value in (('ROOT', self.root), ('MANIFEST', manifest)):
            handle = patch.object(manage, name, value)
            handle.start()
            self.addCleanup(handle.stop)

    def evaluate(self, action='restore-approved', reference='HEAD'):
        return self.operations.evaluate(self.identifier, action, reference).public

    def execute(self, plan, **kwargs):
        return self.operations.execute(self.identifier, plan['operation'], plan['token'],
                                       plan['approved_revision'] if plan['operation'] == 'restore-approved' else 'HEAD', **kwargs)

    def test_restore_uses_identified_commit_and_preserves_dirty_checkout_private_fields_and_personal_file(self):
        self.source.write_text('{"theme": "unapproved"}\n')
        plan = self.evaluate()
        self.assertTrue(plan['evaluated'])
        self.assertEqual(plan['source_state'], 'approved-reference')
        self.assertEqual(plan['approved_revision'], self.revision)
        self.assertNotIn('private-fixture', json.dumps(plan))
        self.assertIn('approved', plan['diff'])
        self.assertNotIn('unapproved', plan['diff'])
        result = self.execute(plan)
        data = json.loads(self.target.read_text())
        self.assertEqual(data['theme'], 'approved')
        self.assertEqual(data['token'], 'private-fixture')
        self.assertEqual(self.source.read_text(), '{"theme": "unapproved"}\n')
        self.assertEqual(self.personal.read_text(), 'personal\n')
        self.assertTrue(result['verified'])
        self.assertTrue(Path(result['backup']).is_dir())
        again = self.evaluate()
        self.assertFalse(again['changed'])
        second = self.execute(again)
        self.assertEqual(second['status'], 'unchanged')
        self.assertIsNone(second['backup'])
        manage.rollback(self.home, Path(result['backup']))
        self.assertEqual(json.loads(self.target.read_text())['theme'], 'manual')

    def test_capture_exact_supported_keys_preserves_unrelated_index_and_reports_pending_version(self):
        (self.root / 'unrelated').write_text('other session\n')
        git(self.root, 'add', '--', 'unrelated')
        index = (self.root / '.git/index').read_bytes()
        before = self.target.read_bytes()
        plan = self.evaluate('adopt-local')
        self.assertNotIn('private-fixture', plan['diff'])
        self.assertNotIn('personal', plan['diff'])
        result = self.execute(plan)
        self.assertEqual(json.loads(self.source.read_text()), {'theme': 'manual'})
        self.assertEqual((self.root / '.git/index').read_bytes(), index)
        self.assertEqual(self.target.read_bytes(), before)
        self.assertFalse(result['machine_changed'])
        self.assertTrue(result['repository_changed'])
        self.assertEqual(result['versioning'], 'pending-review')
        self.assertEqual(git(self.root, 'rev-parse', 'HEAD').decode().strip(), self.revision)

    def test_apply_checkout_is_explicitly_a_proposal_and_requires_fresh_state(self):
        self.source.write_text('{"theme": "proposal"}\n')
        plan = self.evaluate('apply-checkout')
        self.assertEqual(plan['source_state'], 'checkout-proposal')
        result = self.execute(plan)
        self.assertEqual(json.loads(self.target.read_text())['theme'], 'proposal')
        self.assertEqual(result['versioning'], 'pending-review')

    def test_source_target_inode_and_metadata_changes_each_invalidate_plan(self):
        for change in ('source', 'target', 'inode', 'mode'):
            with self.subTest(change=change):
                self.source.write_text('{"theme": "approved"}\n')
                self.target.write_text('{"theme": "manual"}\n')
                self.target.chmod(0o600)
                plan = self.evaluate('apply-checkout')
                if change == 'source':
                    self.source.write_text('{"theme": "other"}\n')
                elif change == 'target':
                    self.target.write_text('{"theme": "another edit"}\n')
                elif change == 'inode':
                    other = self.target.with_name('replacement')
                    other.write_bytes(self.target.read_bytes())
                    other.chmod(0o600)
                    other.replace(self.target)
                else:
                    self.target.chmod(0o640)
                before = self.target.read_bytes()
                with self.assertRaisesRegex(ValueError, 'invalidado'):
                    self.execute(plan)
                self.assertEqual(self.target.read_bytes(), before)
                self.assertFalse((self.home / '.local/state/hyprland-setup/backups').exists())

    def test_dirty_or_staged_source_cannot_be_overwritten_by_adoption(self):
        self.source.write_text('{"theme": "other proposal"}\n')
        with self.assertRaisesRegex(ValueError, 'propostas locais'):
            self.evaluate('adopt-local')
        git(self.root, 'add', '--', self.source_name)
        self.source.write_text('{"theme": "approved"}\n')
        with self.assertRaisesRegex(ValueError, 'staged'):
            self.evaluate('adopt-local')

    def test_edit_during_capture_staging_is_preserved_and_invalidates_publication(self):
        plan = self.evaluate('adopt-local')
        original = manage.atomic_file
        def concurrent(path, *args, **kwargs):
            if path == self.source:
                self.target.write_text('{"theme": "concurrent"}\n')
            return original(path, *args, **kwargs)
        with patch.object(manage, 'atomic_file', side_effect=concurrent):
            with self.assertRaisesRegex(ValueError, 'invalidado'):
                self.execute(plan)
        self.assertEqual(json.loads(self.source.read_text())['theme'], 'approved')
        self.assertEqual(json.loads(self.target.read_text())['theme'], 'concurrent')

    def test_invalid_source_never_applies_or_executes_and_index_is_untouched(self):
        self.source.write_text('{invalid json')
        before = self.target.read_bytes()
        index = (self.root / '.git/index').read_bytes()
        with self.assertRaises(ValueError):
            self.evaluate('apply-checkout')
        self.assertEqual(self.target.read_bytes(), before)
        self.assertEqual((self.root / '.git/index').read_bytes(), index)

    def test_write_policy_is_refreshed_before_execution_not_taken_from_search_cache(self):
        plan = self.evaluate('apply-checkout')
        replacement = dict(self.data['resources'][0], guided_write_hold=dict(reason='new policy', procedure='review.md'))
        self.service.factory = lambda root: dict(resources=[replacement], relations=[])
        before = self.target.read_bytes()
        with self.assertRaisesRegex(ValueError, 'new policy'):
            self.execute(plan)
        self.assertEqual(self.target.read_bytes(), before)

    def test_capture_portable_profile_updates_its_authoritative_source_only(self):
        relative = 'domains/desktop/profiles/portable/home/preferences.json'
        portable = self.root / relative
        portable.parent.mkdir(parents=True)
        portable.write_text('{"theme": "portable"}\n')
        manifest_path = self.root / 'manifests/files.json'
        manifest = json.loads(manifest_path.read_text())
        manifest['files'][0]['profiles'] = dict(portable=relative)
        manifest_path.write_text(json.dumps(manifest))
        original = self.source.read_bytes()
        manage.capture(self.home, True, [self.target_name], profile='portable', output=lambda *args, **kwargs: None)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(json.loads(portable.read_text()), {'theme': 'manual'})

    def test_oversized_native_file_is_refused_before_manager_reads_and_large_diff_not_truncated(self):
        with self.target.open('wb') as stream:
            stream.truncate(2 * 1024 * 1024 + 1)
        with patch.object(manage, 'items', side_effect=AssertionError('Read oversized target')):
            with self.assertRaisesRegex(ValueError, '2 MiB'):
                self.evaluate('apply-checkout')
        self.target.write_text('{"theme": "manual"}\n')
        self.source.write_text(json.dumps(dict(theme='a' * 90000)))
        with self.assertRaisesRegex(ValueError, 'Patch demasiado grande'):
            self.evaluate('apply-checkout')

    def test_terminal_control_bytes_require_manual_review_before_secret_scanner(self):
        with patch('security_setup.checked_binary', side_effect=AssertionError('Control bytes reached scanner')):
            with self.assertRaisesRegex(ValueError, 'controlos de terminal'):
                scan_projection(self.source_name, 'prefix\x1b[31mhidden\x1b[0m')

    def test_unknown_target_external_link_and_critical_confirmation_fail_closed(self):
        with self.assertRaisesRegex(ValueError, 'exato'):
            self.operations.evaluate('preferencs', 'apply-checkout')
        outside = self.home / 'outside'
        outside.write_text('outside\n')
        self.target.unlink()
        self.target.symlink_to(outside)
        with self.assertRaises(ValueError):
            self.evaluate()
        self.assertEqual(outside.read_text(), 'outside\n')
        self.target.unlink()
        self.target.write_text('{"theme": "manual"}\n')
        self.data['resources'][0]['domain'] = 'security'
        plan = self.evaluate()
        with self.assertRaisesRegex(ValueError, 'confirmação específica'):
            self.execute(plan)
        self.assertEqual(json.loads(self.target.read_text())['theme'], 'manual')

    def test_missing_scanner_or_secret_never_becomes_ready_plan(self):
        operations = HomeOperations(self.service)
        with patch('security_setup.checked_binary', side_effect=ValueError('scanner unavailable')):
            with self.assertRaisesRegex(ValueError, 'scanner unavailable'):
                operations.evaluate(self.identifier, 'restore-approved')
        private = '-----BEGIN ' + 'OPENSSH PRIVATE KEY-----\nsynthetic\n'
        with self.assertRaisesRegex(ValueError, 'proibido'):
            scan_projection(self.source_name, private)

    def test_pinned_scanner_integration_when_available(self):
        import security_setup
        try:
            security_setup.checked_binary('gitleaks')
        except ValueError:
            self.skipTest('Pinned native scanner not installed; UI CI installs it explicitly')
        plan = HomeOperations(self.service).evaluate(self.identifier, 'restore-approved').public
        self.assertTrue(plan['evaluated'])
