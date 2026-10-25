"""CLI and 80x24 operation selection without privileged authentication."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation
import test_package_history as fixtures
from workstation_core import package_history
from workstation_core.experience.model import Context, timestamp
from workstation_core.experience.read_service import ReadService

try:
    import textual  # noqa: F401
except ImportError:
    textual = None


def fixture(test):
    case = fixtures.PackageHistoryTests('test_order_exact_selection_and_only_public_metadata_are_read')
    case.setUp()
    test.addCleanup(case.doCleanups)
    service = ReadService(Context(Path(__file__).resolve().parents[1], case.root),
        factory=lambda root: dict(resources=[], relations=[]))
    service.package_operations = lambda: dict(package_history.history(case.uid, root=case.root), captured_at=timestamp())
    service.package_operation = lambda path: dict(package_history.operation(path, case.uid, root=case.root), captured_at=timestamp())
    return case, service


class PackageHistoryCliTests(unittest.TestCase):
    def test_history_and_exact_selection_use_the_same_read_projection_without_ui(self):
        case, service = fixture(self)
        service.factory = lambda root: self.fail('Native history rebuilt the catalog')
        with patch('workstation_core.experience.cli.ReadService', return_value=service), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(workstation.main(['package-history', '--json']), 0)
        data = json.loads(output.getvalue())
        self.assertEqual(data['operations'][0]['journal'], str(case.newer))
        with patch('workstation_core.experience.cli.ReadService', return_value=service), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(workstation.main(['package-operation', str(case.older)]), 0)
        self.assertIn(str(case.older), output.getvalue())
        self.assertIn('scriptlets', output.getvalue())
        self.assertNotIn('must-not', output.getvalue())
        self.assertNotIn(str(case.newer), output.getvalue())

    def test_help_does_not_read_journals_or_request_authentication(self):
        with patch.object(ReadService, 'package_operations', side_effect=AssertionError('Help read history')), \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as stopped:
            workstation.main(['package-history', '--help'])
        self.assertEqual(stopped.exception.code, 0)


@unittest.skipIf(textual is None, 'Requires optional UI environment')
class PackageHistoryUiTests(unittest.IsolatedAsyncioTestCase):
    async def wait_for(self, pilot, condition):
        for _ in range(150):
            if condition():
                return
            await pilot.pause(.02)
        self.fail('Native operation screen did not finish')

    async def test_applied_journal_with_pending_marker_routes_to_review_before_adoption(self):
        from workstation_core.experience.package_screens import PackageOperationScreen
        from workstation_core.experience.package_review_screen import PackageReviewScreen
        from workstation_core.experience.tui import WorkspaceApp
        case, service = fixture(self)
        marker = case.root / package_history.ACTIVE.lstrip('/')
        marker.write_text(json.dumps(dict(operation_id=case.older.parent.name, status='running')))
        app = WorkspaceApp(service)
        with patch('packages.native_operation', side_effect=AssertionError('History requested authentication')):
            async with app.run_test(size=(80, 24)) as pilot:
                app.push_screen(PackageOperationScreen(str(case.older)))
                await self.wait_for(pilot, lambda: app.screen.operation is not None)
                self.assertTrue(app.screen.operation['finalization_pending'])
                self.assertIn('finalização', str(app.screen.query_one('#reading').content))
                self.assertFalse(app.screen.query_one('#review-record').disabled)
                self.assertTrue(app.screen.query_one('#continue-adoption').disabled)
                self.assertTrue(app.screen.query_one('#new-adoption').disabled)
                app.screen.query_one('#review-record').focus()
                await pilot.press('enter')
                self.assertIsInstance(app.screen, PackageReviewScreen)

    async def test_choose_older_applied_operation_and_newer_unknown_without_home_rollback(self):
        from textual.widgets import OptionList
        from workstation_core.experience.package_screens import PackageHistoryScreen, PackageOperationScreen
        from workstation_core.experience.tui import OperationsScreen, WorkspaceApp
        case, service = fixture(self)
        app = WorkspaceApp(service)
        async with app.run_test(size=(80, 24)) as pilot:
            await self.wait_for(pilot, lambda: not app.screen.query_one('#operations').disabled)
            app.screen.query_one('#operations').focus()
            await pilot.press('enter')
            self.assertIsInstance(app.screen, OperationsScreen)
            app.screen.query_one('#rpm-history').focus()
            await pilot.press('enter')
            self.assertIsInstance(app.screen, PackageHistoryScreen)
            await self.wait_for(pilot, lambda: len(app.screen.operations) == 2)
            options = app.screen.query_one('#package-operations', OptionList)
            options.focus()
            await pilot.press('down', 'enter')
            self.assertIsInstance(app.screen, PackageOperationScreen)
            await self.wait_for(pilot, lambda: app.screen.operation is not None)
            self.assertEqual(app.screen.operation['journal'], str(case.older))
            self.assertFalse(app.screen.query('#rollback-selected'))
            self.assertFalse(app.screen.query_one('#continue-adoption').disabled)
            app.screen.query_one('#continue-adoption').focus()
            await pilot.press('enter')
            await self.wait_for(pilot, lambda: 'intenção privada original' in str(app.screen.query_one('#reading').content))
            await pilot.press('escape')
            options = app.screen.query_one('#package-operations', OptionList)
            options.focus()
            await pilot.press('up', 'enter')
            await self.wait_for(pilot, lambda: app.screen.operation is not None)
            self.assertEqual(app.screen.operation['journal'], str(case.newer))
            self.assertTrue(app.screen.query_one('#continue-adoption').disabled)
            self.assertIn('não auditados', str(app.screen.query_one('#package-operation-detail').content))
