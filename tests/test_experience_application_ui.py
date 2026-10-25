"""Actual 80x24 UI/CLI decisions using an isolated application fixture."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation
import test_experience_applications as fixtures

try:
    import textual  # noqa: F401
except ImportError:
    textual = None


class ApplicationCliTests(unittest.TestCase):
    def setUp(self):
        self.case = fixtures.ApplicationTests('test_read_only_plan_is_exact_and_keeps_capture_observational')
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        for target, value in [('workstation_core.experience.cli.ReadService', self.case.service),
                              ('workstation_core.experience.applications.Applications', self.case.operations)]:
            mock = patch(target, return_value=value)
            mock.start()
            self.addCleanup(mock.stop)

    def query(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = workstation.main(['application', 'example', '--intent', 'permanent', '--group', 'apps',
                '--version-policy', 'exact', '--purpose', 'Aplicação pessoal', '--json', *args])
        self.assertEqual(code, 0)
        return json.loads(output.getvalue())

    def test_cli_review_then_explicit_adopt_then_exact_git_review(self):
        plan = self.query()
        self.assertFalse(plan['execute'])
        with self.assertRaisesRegex(ValueError, '--expected'):
            self.query('--adopt')
        result = self.query('--adopt', '--expected', plan['token'])
        self.assertEqual(result['status'], 'adopted')
        review = self.query('--version-review')
        self.assertEqual(review['paths'], ['manifests/packages.json'])
        with patch.object(self.case.operations, 'commit', return_value=dict(message='Pending', status='git-pending')) as commit:
            result = self.query('--commit', '--expected', review['token'], '--message', 'Reviewed')
        self.assertEqual(result['status'], 'git-pending')
        self.assertEqual(commit.call_args.args, ('example', review['token'], 'Reviewed', False))

    def test_help_never_observes_or_writes(self):
        with patch.object(self.case.operations, 'evaluate', side_effect=AssertionError('Help performed a probe')), \
                patch.object(self.case.operations, 'adopt', side_effect=AssertionError('Help wrote')), \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as error:
            workstation.main(['application', '--help'])
        self.assertEqual(error.exception.code, 0)


@unittest.skipIf(textual is None, 'Optional UI environment required')
class ApplicationUiTests(unittest.IsolatedAsyncioTestCase):
    async def wait_for(self, pilot, predicate):
        for _ in range(250):
            if predicate():
                return
            await pilot.pause(.02)
        self.fail('Application screen did not finish')

    async def test_adopt_return_and_search_by_purpose_in_the_same_session(self):
        from textual.widgets import Input, OptionList, Select
        from workstation_core.experience.application_screens import ApplicationScreen
        from workstation_core.experience.tui import HomeScreen, SearchScreen, WorkspaceApp
        case = fixtures.ApplicationTests('test_read_only_plan_is_exact_and_keeps_capture_observational')
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.use_live_catalog()
        app = WorkspaceApp(case.service)
        with patch('workstation_core.experience.application_screens.Applications', return_value=case.operations):
            async with app.run_test(size=(80, 24)) as pilot:
                await self.wait_for(pilot, lambda: not app.screen.query_one('#applications').disabled)
                app.screen.query_one('#applications').focus()
                await pilot.press('enter')
                self.assertIsInstance(app.screen, ApplicationScreen)
                await pilot.pause()
                screen = app.screen
                screen.query_one('#application-name', Input).value = 'example'
                screen.query_one('#application-intent', Select).value = 'permanent'
                screen.query_one('#application-purpose', Input).value = 'Leitura de documentos pessoais'
                screen.query_one('#evaluate-application').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: screen.plan is not None)
                screen.query_one('#adopt-application').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: not app.operation_running)
                self.assertFalse(case.service.cache_current)
                await pilot.press('escape')
                self.assertIsInstance(app.screen, HomeScreen)
                await self.wait_for(pilot, lambda: not app.screen.query_one('#search').disabled)
                app.screen.query_one('#search').focus()
                await pilot.press('enter')
                self.assertIsInstance(app.screen, SearchScreen)
                await self.wait_for(pilot, lambda: not app.screen.query_one('#query').disabled)
                screen = app.screen
                screen.query_one('#query', Input).value = 'documentos pessoais'
                await pilot.pause()
                options = screen.query_one('#results', OptionList)
                self.assertIn('package:example', [options.get_option_at_index(i).id for i in range(options.option_count)])
                builds = case.catalog_builds
                screen.query_one('#query', Input).value = 'example'
                await pilot.pause()
                self.assertEqual(case.catalog_builds, builds)
                self.assertEqual(builds, 2)

    async def test_intention_adoption_and_version_review_are_real_decisions(self):
        from textual.widgets import Input, Select
        from workstation_core.experience.application_screens import ApplicationScreen, ApplicationVersionScreen
        from workstation_core.experience.tui import WorkspaceApp
        case = fixtures.ApplicationTests('test_read_only_plan_is_exact_and_keeps_capture_observational')
        case.setUp()
        self.addCleanup(case.doCleanups)
        app = WorkspaceApp(case.service)
        with patch('workstation_core.experience.application_screens.Applications', return_value=case.operations):
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause(.2)
                app.push_screen(ApplicationScreen())
                await pilot.pause(.1)
                screen = app.screen
                screen.query_one('#application-name', Input).value = 'example'
                screen.query_one('#evaluate-application').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: screen.plan is not None)
                self.assertFalse(screen.plan['supported'])
                self.assertTrue(screen.query_one('#adopt-application').disabled)
                self.assertEqual(json.loads(case.path.read_text()), case.manifest)
                screen.query_one('#application-intent', Select).value = 'permanent'
                screen.query_one('#application-purpose', Input).value = 'Aplicação pessoal'
                screen.query_one('#application-policy', Select).value = 'exact'
                screen.query_one('#evaluate-application').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: screen.plan is not None)
                self.assertFalse(screen.query_one('#adopt-application').disabled)
                self.assertIn('0:1.2-3.fc44.x86_64', str(screen.query_one('#application-plan').content))
                # Changing a field invalidates the previous reviewed plan.
                screen.query_one('#application-purpose', Input).value = 'Another purpose'
                await pilot.pause(.35)
                self.assertIsNone(screen.plan)
                self.assertTrue(screen.query_one('#adopt-application').disabled)
                screen.query_one('#evaluate-application').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: screen.plan is not None)
                screen.query_one('#adopt-application').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: not app.operation_running)
                self.assertEqual(json.loads(case.path.read_text())['requirements']['example']['purpose'], 'Another purpose')
                self.assertIn('registo Git pendente', str(screen.query_one('#reading').content))
                screen.query_one('#application-version').focus()
                await pilot.press('enter')
                self.assertIsInstance(app.screen, ApplicationVersionScreen)
                await self.wait_for(pilot, lambda: app.screen.plan is not None)
                self.assertEqual(app.screen.plan['paths'], ['manifests/packages.json'])
                self.assertFalse(app.screen.ready)  # Fixture lacks native guard: never silently bypass.
                self.assertFalse(app.screen.query_one('#operations').display)
                await pilot.press('escape')
                self.assertIs(app.screen, screen)


if __name__ == '__main__':
    unittest.main()
