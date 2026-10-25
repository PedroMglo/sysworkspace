"""Real record review decisions through CLI/TUI, with isolated metadata writes."""
from contextlib import nullcontext, redirect_stdout
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation
import test_package_closure as fixtures
from workstation_core import package_closure, package_history
from workstation_core.experience.model import Context, timestamp
from workstation_core.experience.package_reviews import PackageReviews
from workstation_core.experience.read_service import ReadService

try:
    import textual  # noqa: F401
except ImportError:
    textual = None


def fixture(test):
    case = fixtures.PackageClosureTests('test_manual_review_archives_metadata_without_replay_or_claiming_machine_recovery')
    case.setUp()
    test.addCleanup(case.doCleanups)
    service = ReadService(Context(case.case.root, case.case.home), factory=lambda root: dict(resources=[], relations=[]))
    operations = PackageReviews(service,
        reviewer=lambda journal, uid: package_closure.review(journal, uid, root=case.root, run=case.case.run_native),
        executor=lambda journal, token, ack, critical: case.close(dict(token=token), acknowledge=ack, critical=critical))
    service.package_operations = lambda: dict(package_history.history(case.owner.uid, root=case.root), captured_at=timestamp())
    service.package_operation = lambda path: dict(package_history.operation(path, case.owner.uid, root=case.root), captured_at=timestamp())
    return case, service, operations


class PackageReviewCliTests(unittest.TestCase):
    def setUp(self):
        self.case, self.service, self.operations = fixture(self)
        self.service.factory = lambda root: self.fail('Native record review rebuilt the catalog')
        for target, value in [('workstation_core.experience.cli.ReadService', self.service),
                              ('workstation_core.experience.package_reviews.PackageReviews', self.operations)]:
            handle = patch(target, return_value=value)
            handle.start()
            self.addCleanup(handle.stop)

    def command(self, *args):
        with redirect_stdout(io.StringIO()) as output:
            code = workstation.main(['package-review', str(self.case.path), '--json', *args])
        return code, json.loads(output.getvalue())

    def test_read_then_confirmed_execution_never_calls_authentication(self):
        with patch('packages.close_review', side_effect=AssertionError('Real authentication forbidden')):
            code, plan = self.command()
            self.assertEqual(code, 0)
            self.assertFalse(plan['execute'])
            self.assertEqual(self.case.path.read_bytes(), self.case.original)
            with self.assertRaisesRegex(ValueError, '--expected'):
                self.command('--execute')
            with self.assertRaisesRegex(ValueError, 'manual'):
                self.command('--execute', '--expected', plan['token'])
            code, result = self.command('--execute', '--expected', plan['token'], '--ack-review')
        self.assertEqual(code, 0)
        self.assertTrue(result['record_verified'])
        self.assertFalse(result['verified'])
        self.assertEqual(result['status'], 'reviewed')
        self.assertEqual(self.case.case.records, self.case.case.before)

    def test_unknown_or_legacy_record_is_not_reported_as_completed(self):
        record = json.loads(self.case.path.read_text())
        del record['native_locks']
        self.case.path.write_text(json.dumps(record))
        code, data = self.command()
        self.assertEqual(code, 2)
        self.assertFalse(data['evaluated'])
        self.assertFalse(data['supported'])
        self.assertIn('manual', data['reason'])

    def test_help_does_not_probe_or_authenticate(self):
        with patch.object(self.operations, 'evaluate', side_effect=AssertionError('Help probed')), \
                redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as stopped:
            workstation.main(['package-review', '--help'])
        self.assertEqual(stopped.exception.code, 0)


@unittest.skipIf(textual is None, 'Requires optional UI environment')
class PackageReviewUiTests(unittest.IsolatedAsyncioTestCase):
    async def wait_for(self, pilot, condition):
        for _ in range(200):
            if condition():
                return
            await pilot.pause(.02)
        self.fail('Native review UI did not finish')

    async def test_history_selected_review_confirmation_and_refreshed_result_at_80x24(self):
        from textual.widgets import Checkbox
        from workstation_core.experience.package_screens import PackageHistoryScreen, PackageOperationScreen
        from workstation_core.experience.package_review_screen import PackageReviewScreen
        from workstation_core.experience.tui import WorkspaceApp
        case, service, operations = fixture(self)
        app = WorkspaceApp(service)
        with patch('workstation_core.experience.package_review_screen.PackageReviews', return_value=operations), \
                patch.object(app, 'suspend', side_effect=nullcontext), \
                patch('packages.close_review', side_effect=AssertionError('Real authentication forbidden')):
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause(.2)
                app.push_screen(PackageHistoryScreen())
                await self.wait_for(pilot, lambda: bool(app.screen.operations))
                await pilot.press('enter')
                self.assertIsInstance(app.screen, PackageOperationScreen)
                await self.wait_for(pilot, lambda: app.screen.operation is not None)
                app.screen.query_one('#review-record').focus()
                await pilot.press('enter')
                self.assertIsInstance(app.screen, PackageReviewScreen)
                await self.wait_for(pilot, lambda: app.screen.plan is not None)
                screen = app.screen
                self.assertTrue(screen.query_one('#close-review').disabled)
                screen.query_one('#ack-review', Checkbox).focus()
                await pilot.press('space')
                self.assertFalse(screen.query_one('#close-review').disabled)
                screen.query_one('#close-review').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: not app.operation_running)
                self.assertIn('não foi certificado', str(screen.query_one('#reading').content))
                self.assertEqual(json.loads(case.path.read_text())['status'], 'reviewed')
                self.assertFalse(json.loads(case.path.read_text())['verified'])
                await pilot.press('escape')
                await self.wait_for(pilot, lambda: app.screen.operation is not None)
                self.assertEqual(app.screen.operation['status'], 'reviewed')
                self.assertTrue(app.screen.query_one('#review-record').disabled)
                await pilot.press('escape')
                await self.wait_for(pilot, lambda: bool(app.screen.operations) and app.screen.operations[0]['status'] == 'reviewed')
                self.assertFalse(app.screen.operations[0]['requires_review'])

    async def test_critical_ack_and_concurrent_change_require_new_review(self):
        from textual.widgets import Checkbox
        from workstation_core.experience.package_review_screen import PackageReviewScreen
        from workstation_core.experience.tui import WorkspaceApp
        case, service, operations = fixture(self)
        record = json.loads(case.path.read_text())
        record['critical'] = [dict(package='example', action='Install', domain='networking')]
        case.path.write_text(json.dumps(record))
        app = WorkspaceApp(service)
        with patch('workstation_core.experience.package_review_screen.PackageReviews', return_value=operations), \
                patch.object(app, 'suspend', side_effect=nullcontext), \
                patch('packages.close_review', side_effect=AssertionError('Real authentication forbidden')):
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause(.2)
                app.push_screen(PackageReviewScreen(str(case.path)))
                await self.wait_for(pilot, lambda: app.screen.plan is not None)
                screen = app.screen
                screen.query_one('#ack-review', Checkbox).value = True
                await pilot.pause()
                self.assertTrue(screen.query_one('#close-review').disabled)
                screen.query_one('#ack-critical', Checkbox).value = True
                await pilot.pause()
                self.assertFalse(screen.query_one('#close-review').disabled)
                case.case.records.append('concurrent-0:1-1.noarch')
                screen.query_one('#close-review').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: not app.operation_running)
                self.assertIn('mudou', str(screen.query_one('#reading').content))
                self.assertEqual(json.loads(case.path.read_text())['status'], 'needs-review')
                self.assertFalse((case.path.parent / 'reviews').exists())
