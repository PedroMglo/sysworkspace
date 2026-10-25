"""Recovery selects one recorded transaction and revalidates before writing."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import manage
from workstation_core import home_transactions as tx
from workstation_core.experience.recovery import HomeRecovery
import test_experience_operations as fixtures


class RecoveryExperienceTests(unittest.TestCase):
    def setUp(self):
        fixture = fixtures.HomeExperienceTests('test_apply_checkout_is_explicitly_a_proposal_and_requires_fresh_state')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        self.recovery = HomeRecovery(fixture.service)

    def apply(self):
        fixture = self.fixture
        return fixture.execute(fixture.evaluate())

    def test_selected_transaction_has_conflict_preflight_coverage_and_preserves_others(self):
        first = self.apply()
        self.fixture.source.write_text('{"theme": "second"}\n')
        second = self.fixture.execute(self.fixture.evaluate('apply-checkout'))
        with self.assertRaisesRegex(ValueError, 'Changed after installation'):
            self.recovery.evaluate(first['backup'], 'rollback')
        plan = self.recovery.evaluate(second['backup'], 'rollback')
        self.assertEqual(plan['targets'], [self.fixture.target_name])
        self.assertEqual(plan['coverage'], 'owner-selinux-acl-user-xattrs')
        self.assertFalse(plan['critical'])
        self.assertNotIn('private-fixture', str(plan))
        result = self.recovery.execute(second['backup'], 'rollback', plan['token'])
        self.assertTrue(result['verified'])
        self.assertEqual(tx.load(self.fixture.home, Path(first['backup']))['status'], 'applied')
        self.assertEqual(tx.load(self.fixture.home, Path(second['backup']))['status'], 'rolled-back')
        self.assertIn('approved', self.fixture.target.read_text())
        self.assertEqual(self.fixture.personal.read_text(), 'personal\n')

    def test_changes_after_preview_invalidate_recovery_and_are_preserved(self):
        result = self.apply()
        plan = self.recovery.evaluate(result['backup'], 'rollback')
        self.fixture.target.write_text('{"theme": "concurrent"}\n')
        with self.assertRaises(ValueError):
            self.recovery.execute(result['backup'], 'rollback', plan['token'])
        self.assertIn('concurrent', self.fixture.target.read_text())
        self.assertEqual(tx.load(self.fixture.home, Path(result['backup']))['status'], 'applied')

    def test_empty_latest_alias_and_external_backup_are_not_silently_selected(self):
        self.apply()
        for backup in ('', 'latest', str(self.fixture.home / 'outside')):
            with self.subTest(backup=backup), self.assertRaises(ValueError):
                self.recovery.evaluate(backup, 'rollback')

    def test_interruption_keeps_journal_visible_and_recovers_only_selected_operation(self):
        class Interrupted(BaseException):
            pass
        original = tx.save
        def stop_after_publication(api, backup, data):
            original(api, backup, data)
            if data['status'] == 'writing' and any(row['phase'] == 'done' for row in data['records']):
                raise Interrupted
        with patch.object(tx, 'save', side_effect=stop_after_publication):
            with self.assertRaises(Interrupted):
                self.apply()
        history = tx.history(self.fixture.home)
        self.assertEqual(len(history), 1)
        self.assertTrue(history[0]['incomplete'])
        backup = history[0]['backup']
        plan = self.recovery.evaluate(backup, 'recover')
        result = self.recovery.execute(backup, 'recover', plan['token'])
        self.assertEqual(result['status'], 'recovered')
        self.assertIn('manual', self.fixture.target.read_text())
        self.assertFalse(tx.history(self.fixture.home)[0]['incomplete'])
        # Re-selecting the completed operation for recover is a no-op, never rollback latest.
        again = self.recovery.evaluate(backup, 'recover')
        self.assertFalse(again['changed'])
        self.assertFalse(self.recovery.execute(backup, 'recover', again['token'])['machine_changed'])

    def test_read_only_preflight_does_not_acquire_lock_or_rewrite_journal(self):
        result = self.apply()
        backup = Path(result['backup'])
        before = (backup / 'transaction.json').read_bytes()
        with patch.object(tx, 'locked', side_effect=AssertionError('Read acquired writer lock')):
            plan = self.recovery.evaluate(str(backup), 'rollback')
        self.assertTrue(plan['evaluated'])
        self.assertEqual((backup / 'transaction.json').read_bytes(), before)

    def test_under_lock_precondition_runs_before_rollback_journal_write(self):
        result = self.apply()
        backup = Path(result['backup'])
        before = (backup / 'transaction.json').read_bytes()
        def changed():
            raise ValueError('invalidated under lock')
        with self.assertRaisesRegex(ValueError, 'invalidated under lock'):
            tx.rollback(manage, self.fixture.home, backup, precondition=changed)
        self.assertEqual((backup / 'transaction.json').read_bytes(), before)
