"""Noninteractive equivalents retain opt-in writes and correct operation context."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation
from workstation_core.experience import versioning
import test_experience_source_reviews as reviews


class VersionCliTests(unittest.TestCase):
    def setUp(self):
        self.case = reviews.SourceReviewTests('test_proposal_and_explicit_preparation_keep_before_contract_and_unrelated_index')
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.fixture = self.case.fixture
        for owner, name, value in ((workstation, 'ROOT', self.fixture.root),
                (versioning, 'scan_projections', lambda rows: None)):
            mock = patch.object(owner, name, value)
            mock.start()
            self.addCleanup(mock.stop)
        mock = patch('workstation_core.experience.cli.ReadService', return_value=self.fixture.service)
        mock.start()
        self.addCleanup(mock.stop)

    def query(self, *flags):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = workstation.main(['version-review', self.fixture.identifier, '--target-home', str(self.fixture.home), '--json', *flags])
        self.assertEqual(code, 0)
        return json.loads(output.getvalue())

    def test_query_only_keeps_both_sources_and_index_unchanged(self):
        index = (self.fixture.root / '.git/index').read_bytes()
        proof = self.case.proof.read_bytes()
        with patch('workstation_core.experience.native_versioning.commit', side_effect=AssertionError('Query committed')):
            data = self.query()
        self.assertFalse(data['execute'])
        self.assertEqual(data['metadata']['status'], 'pending')
        self.assertFalse(data['execution_controls']['ready'])
        self.assertEqual(self.case.proof.read_bytes(), proof)
        self.assertEqual((self.fixture.root / '.git/index').read_bytes(), index)

    def test_explicit_metadata_preparation_returns_json_and_no_staging(self):
        plan = self.query()
        index = (self.fixture.root / '.git/index').read_bytes()
        result = self.query('--prepare-metadata', '--expected', plan['token'])
        self.assertEqual(result['status'], 'prepared')
        self.assertFalse(result['machine_changed'])
        self.assertEqual((self.fixture.root / '.git/index').read_bytes(), index)
        self.assertEqual(self.query()['metadata']['status'], 'prepared')

    def test_after_backup_uses_exact_applied_journal_context_for_pending_signature(self):
        result = self.fixture.execute(self.fixture.evaluate('apply-checkout'))
        pending = dict(schema=1, status='git-pending', machine_changed=True, message='Máquina alterada; registo Git pendente.')
        with patch('workstation_core.experience.native_versioning.commit', return_value=pending) as commit:
            output = self.query('--commit', '--expected', 'reviewed-token', '--message', 'Preferência revista',
                                '--after-backup', result['backup'])
        self.assertEqual(output['status'], 'git-pending')
        self.assertTrue(commit.call_args.kwargs['machine_changed'])
        with patch('workstation_core.experience.native_versioning.commit', side_effect=AssertionError('Wrong backup committed')):
            with self.assertRaisesRegex(ValueError, 'backup exato'):
                self.query('--commit', '--expected', 'reviewed-token', '--message', 'Preferência revista',
                           '--after-backup', str(self.fixture.home / 'unknown'))

    def test_commit_requires_explicit_review_token_and_no_help_side_effects(self):
        with patch('workstation_core.experience.native_versioning.commit', side_effect=AssertionError('Unreviewed commit')):
            with self.assertRaisesRegex(ValueError, '--expected'):
                self.query('--commit', '--message', 'Missing review')
        with patch('workstation_core.experience.native_versioning.commit') as commit, \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as error:
            workstation.main(['version-review', '--help'])
        self.assertEqual(error.exception.code, 0)
        commit.assert_not_called()
