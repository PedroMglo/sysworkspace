"""Missing private preparation leads to a new explicit intent, never inferred recovery."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation
import test_experience_applications as applications
import test_package_history as history
from test_experience import git
from workstation_core import package_history
from workstation_core.experience.applications import Applications

try:
    import textual  # noqa: F401
except ImportError:
    textual = None


def fixture(test):
    case = applications.ApplicationTests('test_read_only_plan_is_exact_and_keeps_capture_observational')
    case.setUp()
    test.addCleanup(case.doCleanups)
    native = history.PackageHistoryTests('test_order_exact_selection_and_only_public_metadata_are_read')
    native.setUp()
    test.addCleanup(native.doCleanups)
    case.service.package_operation = lambda path: package_history.operation(path, native.uid, root=native.root)
    operations = Applications(case.service, observer=case.observer, scanner=case.operations.scanner,
                              related_operation=native.older)
    return case, native, operations


class ApplicationContinuationTests(unittest.TestCase):
    def test_fresh_decision_uses_current_rpm_and_preserves_index_without_reading_archived_intent(self):
        case, native, operations = fixture(self)
        (case.root / 'unrelated').write_text('another session\n')
        git(case.root, 'add', '--', 'unrelated')
        before = (case.root / '.git/index').read_bytes()
        with patch('workstation_core.experience.applications.completed_installation', side_effect=AssertionError('Private intent read')):
            plan = operations.evaluate(*case.request)
            self.assertEqual(plan['intention_basis'], 'new-explicit-decision')
            self.assertEqual(plan['related_operation']['candidate'], 'example-0:1-1.noarch')
            self.assertEqual(plan['requirement']['evra'], case.observation['version'])
            result = operations.adopt(*case.request, plan['token'])
        self.assertEqual(result['related_operation']['journal'], str(native.older))
        self.assertEqual(json.loads(case.path.read_text())['requirements']['example']['evra'], case.observation['version'])
        self.assertEqual((case.root / '.git/index').read_bytes(), before)
        self.assertNotIn('must-not', json.dumps(plan))
        self.assertFalse(result['machine_changed'])  # This adoption itself never installs.
        review = operations.version_review('example')
        with patch('workstation_core.experience.native_versioning.commit_plan', return_value=dict(status='git-pending')) as commit:
            operations.commit('example', review['token'], 'Fresh intention')
        self.assertTrue(commit.call_args.kwargs['machine_changed'])  # Prior selected operation remains visible.

    def test_record_change_invalidates_token_and_unknown_or_other_package_record_is_not_an_applied_proof(self):
        case, native, operations = fixture(self)
        plan = operations.evaluate(*case.request)
        record = json.loads(native.older.read_text())
        record['updated'] = '2026-10-25T18:00:00+00:00'
        native.older.write_text(json.dumps(record))
        with self.assertRaisesRegex(ValueError, 'mudou'):
            operations.adopt(*case.request, plan['token'])
        self.assertEqual(json.loads(case.path.read_text()), case.manifest)
        with self.assertRaisesRegex(ValueError, 'deste pacote'):
            operations.evaluate('another', *case.request[1:])
        operations.related_operation = native.newer
        with self.assertRaisesRegex(ValueError, 'operações incertas'):
            operations.evaluate(*case.request)
        with self.assertRaises(ValueError):
            Applications(case.service, after_installation=native.older, related_operation=native.older)

    def test_cli_has_same_explicit_relation_and_mutually_exclusive_original_intention(self):
        case, native, operations = fixture(self)
        output = io.StringIO()
        with patch('workstation_core.experience.cli.ReadService', return_value=case.service), \
                patch('workstation_core.experience.applications.Applications', return_value=operations) as factory, \
                contextlib.redirect_stdout(output):
            code = workstation.main(['application', 'example', '--intent', 'permanent', '--purpose', 'Nova intenção',
                                      '--related-operation', str(native.older), '--json'])
        self.assertEqual(code, 0)
        self.assertEqual(factory.call_args.kwargs, dict(related_operation=native.older))
        self.assertEqual(json.loads(output.getvalue())['related_operation']['journal'], str(native.older))
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stopped:
            workstation.main(['application', 'example', '--intent', 'permanent', '--related-operation', str(native.older),
                              '--after-installation', str(native.older)])
        self.assertEqual(stopped.exception.code, 2)


@unittest.skipIf(textual is None, 'Requires optional UI environment')
class ApplicationContinuationUiTests(unittest.IsolatedAsyncioTestCase):
    async def wait_for(self, pilot, condition):
        for _ in range(150):
            if condition():
                return
            await pilot.pause(.02)
        self.fail('Application continuation did not finish')

    async def test_missing_original_intent_then_new_decision_patch_and_signature_failure_at_80x24(self):
        from textual.widgets import Input, Select
        from workstation_core.experience.application_screens import ApplicationScreen, ApplicationVersionScreen
        from workstation_core.experience.package_screens import PackageOperationScreen
        from workstation_core.experience.tui import WorkspaceApp
        case, native, operations = fixture(self)
        app = WorkspaceApp(case.service)
        with patch('workstation_core.experience.application_screens.Applications', return_value=operations), \
                patch('workstation_core.experience.installation.Installation.adoption_context', side_effect=FileNotFoundError), \
                patch('workstation_core.experience.version_screen.readiness', return_value=dict(ready=True)), \
                patch('workstation_core.experience.native_versioning.commit_plan', return_value=dict(status='git-pending',
                    revision=None, machine_changed=True, message='Máquina alterada; registo Git pendente. Assinatura não concluída.')) as commit, \
                patch.object(app, 'suspend', side_effect=contextlib.nullcontext):
            async with app.run_test(size=(80, 24)) as pilot:
                await self.wait_for(pilot, lambda: not app.screen.query_one('#operations').disabled)
                app.push_screen(PackageOperationScreen(native.older))
                await self.wait_for(pilot, lambda: app.screen.operation is not None)
                app.screen.query_one('#continue-adoption').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: 'nova decisão' in str(app.screen.query_one('#reading').content))
                app.screen.query_one('#new-adoption').focus()
                await pilot.press('enter')
                self.assertIsInstance(app.screen, ApplicationScreen)
                screen = app.screen
                self.assertEqual(screen.query_one('#application-name', Input).value, 'example')
                self.assertEqual(screen.query_one('#application-purpose', Input).value, '')
                self.assertEqual(screen.query_one('#application-intent', Select).value, 'experimental')
                screen.query_one('#application-intent', Select).value = 'permanent'
                screen.query_one('#application-purpose', Input).value = 'Nova finalidade'
                screen.query_one('#evaluate-application').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: screen.plan is not None)
                self.assertEqual(screen.plan['requirement']['purpose'], 'Nova finalidade')
                screen.query_one('#adopt-application').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: not app.operation_running)
                self.assertIn('nova decisão', str(screen.query_one('#reading').content))
                screen.query_one('#application-version').focus()
                await pilot.press('enter')
                self.assertIsInstance(app.screen, ApplicationVersionScreen)
                await self.wait_for(pilot, lambda: app.screen.plan is not None)
                app.screen.query_one('#commit-message', Input).value = 'Nova intenção da aplicação'
                await pilot.pause(.05)
                app.screen.query_one('#commit').focus()
                await pilot.press('enter')
                commit.assert_called_once()
                self.assertTrue(commit.call_args.kwargs['machine_changed'])
                self.assertIn('Máquina alterada; registo Git pendente', str(app.screen.query_one('#reading').content))
