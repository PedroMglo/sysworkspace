"""Explicit native record disposition, concurrency and interrupted metadata writes."""
from contextlib import contextmanager
import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import packages
import system_root
import test_package_execution as fixtures
from workstation_core import package_closure as closure, package_history
from workstation_core.package_records import ACTIVE


class PackageClosureTests(unittest.TestCase):
    def setUp(self):
        self.case = fixtures.PackageExecutionTests('test_selected_installation_records_actual_outcome_and_idempotent_repeat')
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.case.native_code = 1
        self.outcome = self.case.execute()
        self.path = Path(self.outcome['journal'])
        self.root, self.owner, self.env = self.case.target, self.case.owner, self.case.env
        self.original = self.path.read_bytes()
        self.guards = 0

    def review(self):
        return closure.review(self.path, self.owner.uid, root=self.root, run=self.case.run_native)

    @contextmanager
    def native_guard(self, root, values):
        # The existing root lock must already exclude another system writer.
        with self.assertRaises(system_root.StepError), system_root.locked(self.env):
            pass
        self.guards += 1
        yield

    def close(self, plan=None, *, api=system_root, acknowledge=True, critical=False):
        plan = plan or self.review()
        return closure.close(api, self.env, self.owner, self.path, plan['token'], acknowledge, critical,
            run=self.case.run_native, native_locked=self.native_guard)

    def applied_gap(self):
        record = json.loads(self.original)
        record.update(status='applied', verified=True, native_returncode=0,
                      after=record['expected_after'], machine_changed=True)
        self.case.records = [*self.case.before, 'example-0:1-1.noarch']
        self.path.write_text(json.dumps(record))
        self.env.p(ACTIVE).write_text(json.dumps(dict(operation_id=record['operation_id'], status='running')))
        return self.path.read_bytes()

    def test_applied_gap_can_be_closed_from_history_without_private_preparation(self):
        before = self.applied_gap()
        shutil.rmtree(self.case.directory)
        row = package_history.operation(self.path, self.owner.uid, root=self.root)
        self.assertTrue(row['requires_review'])
        self.assertTrue(row['finalization_pending'])
        marker_before = self.env.p(ACTIVE).read_bytes()
        self.case.records.append('later-installation-0:1-1.noarch')
        changed = self.review()
        self.assertFalse(changed['supported'])
        with self.assertRaisesRegex(ValueError, 'mudou'):
            self.close(changed)
        self.assertEqual(self.env.p(ACTIVE).read_bytes(), marker_before)
        self.case.records.pop()
        plan = self.review()
        self.assertTrue(plan['supported'])
        self.assertEqual(plan['action'], 'finish-applied-record')
        calls = len(self.case.calls)
        self.close(plan)
        record = json.loads(self.path.read_text())
        self.assertEqual(record['status'], 'applied')
        self.assertTrue(record['verified'])
        self.assertEqual(json.loads(self.env.p(ACTIVE).read_text())['status'], 'applied')
        self.assertTrue(all(cmd[0] == '/usr/bin/rpm' for cmd in self.case.calls[calls:]))
        snapshot = self.path.parent / 'reviews' / (plan['token'] + '-before.json')
        self.assertEqual(json.loads(snapshot.read_text()), json.loads(before))
        self.assertFalse(package_history.operation(self.path, self.owner.uid, root=self.root)['requires_review'])
        self.assertEqual(self.close(plan)['status'], 'already-reviewed')
        system_root.package_guard(self.env)

    def test_applied_finalization_survives_marker_or_pointer_write_failure(self):
        for failure in ('marker', 'pointer'):
            with self.subTest(failure=failure):
                self.applied_gap()
                pending = self.path.parent / 'review-pending.json'
                pending.unlink(missing_ok=True)
                plan = self.review()
                original = system_root.write_json
                def fail(path, value, mode=0o644):
                    if ((failure == 'marker' and path == self.env.p(ACTIVE) and value.get('status') == 'applied')
                            or (failure == 'pointer' and path == pending and value.get('status') == 'complete')):
                        raise OSError('Fixture finalization failure')
                    return original(path, value, mode)
                with patch.object(system_root, 'write_json', side_effect=fail), self.assertRaises(OSError):
                    self.close(plan)
                retry = self.review()
                self.assertTrue(retry['supported'])
                self.assertEqual(self.close(retry)['status'], 'reviewed')
                self.assertEqual(json.loads(self.path.read_text())['status'], 'applied')
                self.assertTrue(json.loads(self.path.read_text())['verified'])
                system_root.package_guard(self.env)

    def test_manual_review_archives_metadata_without_replay_or_claiming_machine_recovery(self):
        plan = self.review()
        self.assertTrue(plan['supported'])
        self.assertTrue(plan['matches_before'])
        self.assertFalse(plan['matches_expected'])
        initial_calls = len(self.case.calls)
        result = self.close(plan)
        self.assertEqual(result['status'], 'reviewed')
        self.assertTrue(result['record_verified'])
        self.assertFalse(result['verified'])
        self.assertFalse(result['machine_changed'])
        self.assertFalse(result['automatic_rollback'])
        self.assertTrue(all(cmd[0] == '/usr/bin/rpm' for cmd in self.case.calls[initial_calls:]))
        record = json.loads(self.path.read_text())
        self.assertFalse(record['verified'])
        self.assertIsNone(record['machine_changed'])
        self.assertEqual(record['review']['original_status'], 'needs-review')
        self.assertEqual(self.guards, 1)
        for suffix in ('-before.json', '-rpm.json'):
            self.assertEqual(stat.S_IMODE((self.path.parent / 'reviews' / (plan['token'] + suffix)).stat().st_mode), 0o600)
        system_root.package_guard(self.env)
        other = dict(operation_id='f' * 32, status='needs-review')
        self.env.p(ACTIVE).write_text(json.dumps(other))
        self.case.records.append('later-installation-0:1-1.noarch')
        repeated = self.close(plan)
        self.assertEqual(repeated['status'], 'already-reviewed')
        self.assertFalse(repeated['operation_records_changed'])
        self.assertEqual(json.loads(self.env.p(ACTIVE).read_text()), other)
        self.assertEqual(self.guards, 1)

    def test_no_ack_and_concurrent_record_rpm_or_marker_change_refuse_the_old_plan(self):
        with self.assertRaisesRegex(ValueError, 'confirmação'):
            self.close(acknowledge=False)
        plan = self.review()
        for kind in ('record', 'rpm', 'marker'):
            with self.subTest(kind=kind):
                original_marker = self.env.p(ACTIVE).read_bytes()
                if kind == 'record':
                    record = json.loads(self.original)
                    record['process_id'] += 1
                    self.path.write_text(json.dumps(record))
                elif kind == 'rpm':
                    self.case.records.append('concurrent-install-0:1-1.noarch')
                else:
                    self.env.p(ACTIVE).write_text(json.dumps(dict(operation_id='f' * 32, status='needs-review')))
                with self.assertRaisesRegex(ValueError, 'mudou'):
                    self.close(plan)
                self.path.write_bytes(self.original)
                self.case.records = list(self.case.before)
                self.env.p(ACTIVE).write_bytes(original_marker)
        self.assertFalse((self.path.parent / 'reviews').exists())

    def test_busy_native_transaction_does_not_write_or_clear_anything(self):
        before = self.env.p(ACTIVE).read_bytes()
        @contextmanager
        def busy(*args):
            raise ValueError('Native lock busy')
            yield
        with patch.object(self, 'native_guard', busy), self.assertRaisesRegex(ValueError, 'busy'):
            self.close()
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertEqual(self.env.p(ACTIVE).read_bytes(), before)
        self.assertFalse((self.path.parent / 'reviews').exists())

    def test_critical_effects_need_their_own_acknowledgment(self):
        record = json.loads(self.path.read_text())
        record['critical'] = [dict(package='example', action='Install', domain='networking')]
        self.path.write_text(json.dumps(record))
        plan = self.review()
        with self.assertRaisesRegex(ValueError, 'críticos'):
            self.close(plan)
        result = self.close(plan, critical=True)
        self.assertEqual(result['status'], 'reviewed')
        receipt = json.loads((self.path.parent / 'reviews' / (plan['token'] + '.json')).read_text())
        self.assertTrue(receipt['critical_acknowledged'])

    def test_partial_journal_marker_or_receipt_finalization_can_be_reviewed_again(self):
        for failure in ('marker', 'pointer'):
            with self.subTest(failure=failure):
                if failure == 'pointer':
                    self.path.write_bytes(self.original)
                    self.env.p(ACTIVE).write_text(json.dumps(dict(operation_id=self.path.parent.name, status='needs-review')))
                    (self.path.parent / 'review-pending.json').unlink()
                plan = self.review()
                original_write = system_root.write_json
                def fail(path, value, mode=0o644):
                    if ((failure == 'marker' and path == self.env.p(ACTIVE) and value.get('status') == 'reviewed')
                            or (failure == 'pointer' and path.name == 'review-pending.json' and value.get('status') == 'complete')):
                        raise OSError('Fixture disk failure')
                    return original_write(path, value, mode)
                with patch.object(system_root, 'write_json', side_effect=fail), self.assertRaises(OSError):
                    self.close(plan)
                row = package_history.operation(self.path, self.owner.uid, root=self.root)
                self.assertTrue(row['requires_review'])
                self.assertEqual(row['review_state'], 'prepared')
                retry = self.review()
                self.assertTrue(retry['supported'])
                self.assertNotEqual(retry['token'], plan['token'])
                self.assertEqual(self.close(retry)['status'], 'reviewed')
                self.assertEqual(json.loads((self.path.parent / 'reviews' / (plan['token'] + '-before.json')).read_text())['status'], 'needs-review')
                self.assertFalse(package_history.operation(self.path, self.owner.uid, root=self.root)['requires_review'])

    def test_another_marker_or_absent_marker_is_preserved(self):
        active = self.env.p(ACTIVE)
        other = dict(operation_id='e' * 32, status='needs-review')
        active.write_text(json.dumps(other))
        plan = self.review()
        self.assertFalse(plan['affects_active_marker'])
        self.close(plan)
        self.assertEqual(json.loads(active.read_text()), other)
        with self.assertRaises(system_root.StepError):
            system_root.package_guard(self.env)
        self.path.write_bytes(self.original)
        active.unlink()
        (self.path.parent / 'review-pending.json').unlink()
        self.assertFalse(self.review()['affects_active_marker'])
        self.close()
        self.assertFalse(active.exists())

    def test_legacy_without_native_locator_is_not_silently_upgraded(self):
        record = json.loads(self.path.read_text())
        del record['native_locks']
        self.path.write_text(json.dumps(record))
        with self.assertRaisesRegex(ValueError, 'manual'):
            self.review()
        self.assertFalse((self.path.parent / 'reviews').exists())

    def test_missing_metadata_snapshot_cannot_be_claimed_verified_on_repeat(self):
        plan = self.review()
        self.close(plan)
        (self.path.parent / 'reviews' / (plan['token'] + '-before.json')).unlink()
        with self.assertRaises(FileNotFoundError):
            self.close(plan)
        self.assertEqual(self.case.records, self.case.before)


class NativeReviewBridgeTests(unittest.TestCase):
    def test_default_runner_is_resolved_at_call_time_for_authentication_isolation(self):
        data = dict(schema=1, status='reviewed', record_verified=True, verified=False)
        with patch('packages.subprocess.run', return_value=subprocess.CompletedProcess([], 0, json.dumps(data))) as run:
            self.assertEqual(packages.close_review('/selected/journal.json', 'a' * 64, True)['status'], 'reviewed')
            run.assert_called_once()

    def test_fixed_sudo_protocol_and_record_verification_not_runtime_claim(self):
        token = 'f' * 64
        data = dict(schema=1, status='reviewed', record_verified=True, verified=False)
        with patch('packages.subprocess.run', return_value=subprocess.CompletedProcess([], 0, json.dumps(data))) as run:
            self.assertEqual(packages.close_review('/selected/journal.json', token, True, True, run=run)['status'], 'reviewed')
        command = run.call_args.args[0]
        self.assertEqual(command[:4], ['/usr/bin/sudo', '/usr/bin/python3', '-I', str(packages.ROOT / 'scripts/system_root.py')])
        self.assertEqual(command[4:], ['package-review', '/selected/journal.json', '--expected', token, '--ack-critical', '--ack-review'])
        self.assertIsNone(run.call_args.kwargs['stderr'])
        for response in (dict(data, verified=True), dict(data, record_verified=False)):
            with patch('packages.subprocess.run', return_value=subprocess.CompletedProcess([], 0, json.dumps(response))) as run:
                self.assertEqual(packages.close_review('/selected/journal.json', token, True, run=run)['status'], 'outcome-unknown')
