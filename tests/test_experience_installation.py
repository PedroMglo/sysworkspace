"""Intent → exact candidate → evaluated preparation through CLI and actual UI."""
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
from workstation_core.experience.installation import Installation, plan_text

try:
    import textual  # noqa: F401
except ImportError:
    textual = None


class FixturePreparation:
    def __init__(self):
        self.calls = []
        self.candidate = 'example-0:1.2-3.fc44.x86_64'

    def candidates(self, package, repository, *, download_metadata=False):
        self.calls.append(('candidates', package, repository, download_metadata))
        return dict(status='queried', candidates=[dict(package=package, repository=repository,
            candidate=self.candidate, evra='0:1.2-3.fc44.x86_64', architecture='x86_64')])

    def repositories(self):
        self.calls.append(('repositories',))
        return dict(status='queried', repositories=[dict(id='updates', name='Fedora updates [literal]', enabled=True)])

    def save_context(self, directory, context):
        self.context = context

    def prepare(self, request, *, download=False):
        request.validate()
        self.calls.append(('prepare', request.data(), download))
        return dict(status='prepared', captured_at='2026-10-25T00:00:00+00:00', request=request.data(),
            preparation_directory='/fixture/private-plan', inspection=dict(download_bytes=16384, artifacts=[{}, {}],
                rows=[dict(name=request.package, nevra=self.candidate, action='Install', repository=request.repository, reason='User'),
                      dict(name='dependency', nevra='dependency-0:1-1.noarch', action='Install', repository='fedora', reason='Dependency')]),
            exclusions=['Sem remoções', 'Sem repositórios/chaves'], recovery='Histórico DNF; sem rollback universal.')


class InstallationTests(unittest.TestCase):
    def setUp(self):
        self.case = fixtures.ApplicationTests('test_read_only_plan_is_exact_and_keeps_capture_observational')
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.preparation = FixturePreparation()
        self.operations = Installation(self.case.service, preparation=self.preparation)

    def test_plan_validates_permanent_requirement_but_never_promotes_or_stages_it(self):
        content, index = self.case.path.read_bytes(), (self.case.root / '.git/index').read_bytes()
        result = self.operations.prepare('example', 'updates', self.preparation.candidate, 'permanent',
            group='apps', policy='exact', purpose='Aplicação pessoal', download=True)
        self.assertEqual(result['status'], 'prepared')
        self.assertTrue(result['execution_supported'])
        self.assertTrue(result['execution_requires_review'])
        self.assertFalse(result['machine_changed'])
        self.assertEqual(self.case.path.read_bytes(), content)
        self.assertEqual((self.case.root / '.git/index').read_bytes(), index)
        text = plan_text(result)
        self.assertIn('dependency-0:1-1.noarch', text)
        self.assertIn('nenhum requisito foi publicado', text)
        self.assertTrue(self.preparation.calls[0][-1])

    def test_project_and_manual_ownership_are_not_queried_or_installed(self):
        result = self.operations.prepare('example', 'updates', self.preparation.candidate, 'project')
        self.assertFalse(result['supported'])
        self.assertEqual(self.preparation.calls, [])
        self.assertFalse(self.operations.candidates('example', 'updates', 'project')['supported'])
        with self.assertRaisesRegex(ValueError, 'gestão manual'):
            self.operations.candidates('private-workload', 'updates', 'experimental')
        self.assertEqual(self.preparation.calls, [])

    def test_permanent_preparation_does_not_download_before_manifest_conciliation(self):
        self.case.path.write_bytes(self.case.path.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, 'propostas'):
            self.operations.prepare('example', 'updates', self.preparation.candidate, 'permanent', purpose='Purpose')
        self.assertEqual(self.preparation.calls, [])

    def test_cli_equivalent_keeps_download_opt_in_and_help_side_effect_free(self):
        with patch('workstation_core.experience.cli.ReadService', return_value=self.case.service), \
                patch('workstation_core.experience.installation.Installation', return_value=self.operations):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = workstation.main(['application-candidates', 'example', '--repository', 'updates', '--intent', 'experimental', '--json'])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(output.getvalue())['status'], 'queried')
            self.assertFalse(self.preparation.calls[-1][-1])
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as error:
                workstation.main(['application-plan', '--help'])
            self.assertEqual(error.exception.code, 0)
            self.assertEqual(len(self.preparation.calls), 1)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                workstation.main(['application-plan', 'example', '--repository', 'updates', '--candidate', self.preparation.candidate,
                    '--intent', 'experimental', '--download', '--json'])
            self.assertEqual(json.loads(output.getvalue())['status'], 'prepared')
            self.assertTrue(self.preparation.calls[-1][-1])

    def test_execution_review_is_read_only_and_apply_requires_exact_token_with_truthful_exit(self):
        body = dict(ready=False, platform_compatible=True, rpm_unchanged=True, offline=dict(status='download-complete'),
                    critical=[], token='a' * 64)
        failure = dict(schema=1, status='needs-review', verified=False, machine_changed=None, message='Rever DNF; sem rollback presumido.')
        with patch('workstation_core.experience.cli.ReadService', return_value=self.case.service), \
                patch('workstation_core.experience.installation.Installation', return_value=self.operations), \
                patch.object(self.operations, 'review_execution', return_value=body), \
                patch.object(self.operations, 'execute', return_value=failure) as execute:
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = workstation.main(['installation-review', '/selected/plan', '--json'])
            self.assertEqual(code, 0)
            self.assertFalse(json.loads(output.getvalue())['ready'])
            execute.assert_not_called()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                workstation.main(['installation-apply', '/selected/plan', '--json'])
            self.assertEqual(error.exception.code, 2)
            execute.assert_not_called()
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = workstation.main(['installation-apply', '/selected/plan', '--expected', body['token'], '--json'])
            self.assertEqual(code, 2)
            self.assertIsNone(json.loads(output.getvalue())['machine_changed'])
            execute.assert_called_once_with(Path('/selected/plan'), body['token'], False)


@unittest.skipIf(textual is None, 'Optional Textual environment required')
class InstallationUiTests(unittest.IsolatedAsyncioTestCase):
    async def wait_for(self, pilot, predicate):
        for _ in range(250):
            if predicate():
                return
            await pilot.pause(.02)
        self.fail('Installation UI did not finish')

    async def test_versions_need_explicit_selection_then_dependency_plan_and_back(self):
        from textual.widgets import Checkbox, Input, OptionList
        from workstation_core.experience.installation_screens import InstallationScreen
        from workstation_core.experience.tui import WorkspaceApp
        case = fixtures.ApplicationTests('test_read_only_plan_is_exact_and_keeps_capture_observational')
        case.setUp()
        self.addCleanup(case.doCleanups)
        preparation = FixturePreparation()
        operations = Installation(case.service, preparation=preparation)
        app = WorkspaceApp(case.service)
        original = case.path.read_bytes()
        with patch('workstation_core.experience.installation_screens.Installation', return_value=operations):
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause(.2)
                app.push_screen(InstallationScreen('example'))
                await pilot.pause(.1)
                screen = app.screen
                screen.query_one('#install-repositories').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: len(screen.repositories) == 1)
                providers = screen.query_one('#install-providers', OptionList)
                providers.highlighted = 0
                providers.focus()
                await pilot.press('enter')
                self.assertEqual(screen.query_one('#install-repository', Input).value, 'updates')
                screen.query_one('#install-download', Checkbox).value = True
                screen.query_one('#install-query').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: len(screen.candidates) == 1)
                self.assertTrue(screen.query_one('#install-prepare').disabled)
                listing = screen.query_one('#install-candidates', OptionList)
                listing.highlighted = 0
                listing.focus()
                await pilot.press('enter')
                self.assertFalse(screen.query_one('#install-prepare').disabled)
                screen.query_one('#install-prepare').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: screen.plan is not None)
                self.assertIn('dependency-0:1-1.noarch', str(screen.query_one('#install-plan').content))
                self.assertIn('nenhum requisito foi publicado', str(screen.query_one('#install-plan').content))
                self.assertTrue(screen.plan['execution_requires_review'])
                self.assertEqual(preparation.calls[-1][1]['candidate'], preparation.candidate)
                self.assertEqual(case.path.read_bytes(), original)
                screen.query_one('#install-repository', Input).value = 'other'
                await pilot.pause(.05)
                self.assertIsNone(screen.plan)
                self.assertIsNone(screen.selected)
                self.assertTrue(screen.query_one('#install-prepare').disabled)
                await pilot.press('escape')
                self.assertEqual(len(app.screen_stack), 1)

    async def test_install_then_adopt_preserves_intent_and_reports_signature_pending(self):
        from textual.widgets import Input, Select
        from workstation_core.experience.installation_screens import InstallationScreen
        from workstation_core.experience.application_screens import ApplicationScreen, ApplicationVersionScreen
        from workstation_core.experience.tui import WorkspaceApp
        from workstation_core.experience.applications import Applications
        case = fixtures.ApplicationTests('test_read_only_plan_is_exact_and_keeps_capture_observational')
        case.setUp()
        self.addCleanup(case.doCleanups)
        preparation = FixturePreparation()
        operations = Installation(case.service, preparation=preparation)
        journal = '/var/lib/fedora-hyprland/package-operations/' + 'a' * 32 + '/journal.json'
        applications = Applications(case.service, observer=case.observer, scanner=case.operations.scanner, after_installation=journal)
        request = ('example', 'permanent', 'apps', 'exact', 'Aplicação pessoal')
        prepared = operations.prepare(request[0], 'updates', preparation.candidate, request[1], group=request[2],
            policy=request[3], purpose=request[4], download=True)
        review = dict(ready=True, platform_compatible=True, rpm_unchanged=True, critical=[],
            offline=dict(pending=False, status='absent'), token='a' * 64, captured_at='2026-10-25T00:00:00+00:00')
        outcome = dict(schema=1, status='applied', intent='permanent', package='example', verified=True,
            machine_changed=True, journal=journal, message='Instalação verificada; Git pendente.', recovery='Histórico DNF; sem rollback universal.')
        proof = dict(record=dict(package='example', candidate=preparation.candidate, token='b' * 64), context=preparation.context)
        app = WorkspaceApp(case.service)
        with patch('workstation_core.experience.installation_screens.Installation', return_value=operations), \
                patch.object(operations, 'review_execution', return_value=review), \
                patch.object(operations, 'execute', return_value=outcome) as execute, \
                patch.object(operations, 'adoption_context', return_value=dict(proof, journal=journal)), \
                patch('workstation_core.experience.application_screens.Applications', return_value=applications), \
                patch('workstation_core.experience.applications.completed_installation', return_value=proof), \
                patch('workstation_core.experience.version_screen.readiness', return_value=dict(ready=True)), \
                patch('workstation_core.experience.native_versioning.commit_plan', return_value=dict(status='git-pending', revision=None,
                    machine_changed=True, message='Máquina alterada; registo Git pendente. Assinatura não concluída.')) as commit, \
                patch.object(app, 'suspend', side_effect=contextlib.nullcontext):
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause(.2)
                app.push_screen(InstallationScreen())
                await pilot.pause(.1)
                screen = app.screen
                screen.loaded_plan(prepared)
                screen.query_one('#install-review').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: screen.execution is not None)
                self.assertFalse(screen.query_one('#install-execute').disabled)
                screen.query_one('#install-execute').focus()
                await pilot.press('enter')
                execute.assert_called_once_with('/fixture/private-plan', review['token'], False)
                self.assertIn('Git pendente', str(screen.query_one('#install-outcome').content))
                self.assertTrue(screen.query_one('#install-execute').disabled)
                screen.query_one('#install-adopt').focus()
                await pilot.press('enter')
                self.assertIsInstance(app.screen, ApplicationScreen)
                screen = app.screen
                self.assertEqual(screen.query_one('#application-name', Input).value, 'example')
                self.assertEqual(screen.query_one('#application-policy', Select).value, 'exact')
                self.assertEqual(screen.query_one('#application-purpose', Input).value, request[4])
                screen.query_one('#evaluate-application').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: screen.plan is not None)
                screen.query_one('#adopt-application').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: not app.operation_running)
                self.assertEqual(json.loads(case.path.read_text())['requirements']['example']['evra'], case.observation['version'])
                screen.query_one('#application-version').focus()
                await pilot.press('enter')
                self.assertIsInstance(app.screen, ApplicationVersionScreen)
                await self.wait_for(pilot, lambda: app.screen.plan is not None)
                self.assertTrue(app.screen.machine_changed)
                app.screen.query_one('#commit-message', Input).value = 'Declare installed application'
                await pilot.pause(.1)
                self.assertFalse(app.screen.query_one('#commit').disabled)
                app.screen.query_one('#commit').focus()
                await pilot.press('enter')
                commit.assert_called_once()
                self.assertTrue(commit.call_args.kwargs['machine_changed'])
                self.assertIn('Máquina alterada; registo Git pendente', str(app.screen.query_one('#reading').content))


if __name__ == '__main__':
    unittest.main()
