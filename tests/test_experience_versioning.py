"""Focused Git review keeps unrelated work and does not stage or commit."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core.experience.versioning import prepare
from workstation_core.experience.native_versioning import failure_reason
import test_experience_operations as fixtures
from test_experience import git


class VersionReviewTests(unittest.TestCase):
    def test_native_failure_explanation_never_exports_authentication_or_source_output(self):
        private = 'private-output-fixture'
        code, message = failure_reason(('Conteúdo mudou entre revisão e hook; ' + private).encode(), False, False)
        self.assertEqual(code, 'review-invalidated')
        self.assertNotIn(private, message)
        code, message = failure_reason(private.encode(), True, False)
        self.assertEqual(code, 'signature-or-finalization')
        self.assertNotIn(private, message)

    def setUp(self):
        fixture = fixtures.HomeExperienceTests('test_apply_checkout_is_explicitly_a_proposal_and_requires_fresh_state')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture

    def prepare(self):
        fixture = self.fixture
        return prepare(fixture.service, fixture.identifier, scanner=fixture.operations.scanner)

    def test_capture_then_review_exact_source_preserves_index_and_separates_commit(self):
        fixture = self.fixture
        (fixture.root / 'unrelated').write_text('other session\n')
        git(fixture.root, 'add', '--', 'unrelated')
        fixture.execute(fixture.evaluate('adopt-local'))
        index = (fixture.root / '.git/index').read_bytes()
        result = self.prepare()
        self.assertEqual(result['paths'], [fixture.source_name])
        self.assertEqual(result['approved_revision'], fixture.revision)
        self.assertFalse(result['execute'])
        self.assertIn('manual', result['diff'])
        self.assertNotIn('private-fixture', result['diff'])
        self.assertEqual(result['unrelated_proposals'], 1)
        self.assertEqual((fixture.root / '.git/index').read_bytes(), index)
        self.assertEqual(git(fixture.root, 'rev-parse', 'HEAD').decode().strip(), fixture.revision)

    def test_same_status_flags_with_different_staged_blob_change_the_review_token(self):
        fixture = self.fixture
        fixture.source.write_text('{"theme": "staged-one"}\n')
        git(fixture.root, 'add', '--', fixture.source_name)
        fixture.source.write_text('{"theme": "proposal"}\n')
        first = self.prepare()
        fixture.source.write_text('{"theme": "staged-two"}\n')
        git(fixture.root, 'add', '--', fixture.source_name)
        fixture.source.write_text('{"theme": "proposal"}\n')
        second = self.prepare()
        self.assertEqual(first['selected_changes'], second['selected_changes'])
        self.assertNotEqual(first['index_entry'], second['index_entry'])
        self.assertNotEqual(first['token'], second['token'])
