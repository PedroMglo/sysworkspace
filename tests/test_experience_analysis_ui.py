"""Journey F: real navigation and HOME correction with injected host observations."""
import json
import os
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import test_experience_analysis as fixtures
from test_experience import git

try:
    import textual  # noqa: F401
except ImportError:
    textual = None


@unittest.skipIf(textual is None, 'Requires optional locked UI environment')
class GuidedAnalysisInteractionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.fixture = fixtures.AnalysisTests('test_home_difference_has_decision_evidence_owner_and_exact_correction')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.home_case = self.fixture.case
        from workstation_core.experience.tui import WorkspaceApp
        self.app = WorkspaceApp(self.fixture.service)

    async def wait_for(self, pilot, predicate):
        for _ in range(150):
            if predicate():
                return
            await pilot.pause(.02)
        self.fail('UI operation did not finish')

    async def open_domain(self, pilot, domain='quick'):
        from textual.widgets import OptionList
        from workstation_core.experience.tui import AnalysisScreen
        await self.wait_for(pilot, lambda: not self.app.screen.query_one('#analyze').disabled)
        self.app.screen.query_one('#analyze').focus()
        await pilot.press('enter')
        self.assertIsInstance(self.app.screen, AnalysisScreen)
        self.assertFalse(self.fixture.observations.calls)  # Choosing is not collecting.
        options = self.app.screen.query_one('#analysis-domains', OptionList)
        ids = [options.get_option_at_index(i).id for i in range(options.option_count)]
        options.highlighted = ids.index(domain)
        options.focus()
        await pilot.press('enter')

    async def test_choose_domain_evidence_restore_and_refresh_preserves_personal_and_index_at_80x24(self):
        from textual.widgets import Collapsible, OptionList
        from workstation_core.experience.analysis_screens import AnalysisFindingScreen, AnalysisResultsScreen
        from workstation_core.experience.operation_screens import HomePlanScreen
        from workstation_core.experience.tui import FindingScreen
        case = self.home_case
        (case.root / 'unrelated').write_text('another session\n')
        git(case.root, 'add', '--', 'unrelated')
        index = (case.root / '.git/index').read_bytes()
        with patch.dict(os.environ, NO_COLOR='1'), \
                patch('workstation_core.experience.operation_screens.HomeOperations', return_value=case.operations):
            async with self.app.run_test(size=(80, 24)) as pilot:
                await self.open_domain(pilot)
                await self.wait_for(pilot, lambda: not self.app.screen.collecting)
                results = self.app.screen
                self.assertIsInstance(results, AnalysisResultsScreen)
                options = results.query_one('#analysis-groups', OptionList)
                self.assertGreater(options.size.height, 0)
                self.assertLess(results.query_one('#back').region.bottom, 25)
                self.assertEqual(results.result['counts']['problem'], 0)
                options.focus()
                await pilot.press('enter')
                self.assertIsInstance(self.app.screen, AnalysisFindingScreen)
                self.app.screen.query_one(Collapsible).collapsed = False
                self.assertIn('approved-reference', str(self.app.screen.query_one('#finding-evidence').content))
                self.app.screen.query_one('#finding-action-0').focus()
                await pilot.press('enter')
                self.assertIsInstance(self.app.screen, FindingScreen)
                self.app.screen.query_one('#restore').focus()
                await pilot.press('enter')
                self.assertIsInstance(self.app.screen, HomePlanScreen)
                await self.wait_for(pilot, lambda: self.app.screen.plan is not None)
                self.assertEqual(self.app.screen.plan['approved_revision'], git(case.root, 'rev-parse', 'HEAD').decode().strip())
                self.app.screen.query_one('#execute').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: not self.app.operation_running)
                self.assertTrue(self.app.screen.last_result['verified'])
                self.assertTrue(Path(self.app.screen.last_result['backup']).is_dir())
                self.assertEqual(json.loads(case.target.read_text())['theme'], 'approved')
                self.assertEqual(json.loads(case.target.read_text())['token'], 'private-fixture')
                self.assertEqual(case.personal.read_text(), 'personal\n')
                self.assertEqual((case.root / '.git/index').read_bytes(), index)
                await pilot.press('escape', 'escape', 'escape')
                self.assertIs(self.app.screen, results)
                self.assertTrue(results.result['stale'])
                results.query_one('#refresh').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: not results.collecting)
                self.assertFalse(results.result['findings'])
                self.assertFalse(results.result['stale'])
                await pilot.press('escape', 'escape')
                self.assertIn('cache em memória', str(self.app.screen.query_one('#observation').content))

    async def test_recovered_session_crash_is_visible_with_read_only_procedure_and_back(self):
        from textual.widgets import OptionList
        from workstation_core.experience.analysis_screens import AnalysisFindingScreen, ProcedureScreen
        path = self.fixture.root / 'docs/reviews/2026-10-25-dock-session-vpn.md'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('# Fixture: evento histórico\nNão reiniciar automaticamente.\n')
        before = self.home_case.target.read_bytes()

        def events(domain):
            return dict(events=[dict(kind='compositor-crash', at='2026-10-25T17:57:41+00:00')]
                        if domain == 'desktop' else [], truncated=False, scope='Fixture journal window')

        with patch.object(self.fixture.observations, 'events', side_effect=events):
            async with self.app.run_test(size=(80, 24)) as pilot:
                await self.open_domain(pilot)
                await self.wait_for(pilot, lambda: not self.app.screen.collecting)
                results = self.app.screen
                self.assertEqual(results.result['counts']['problem'], 1)
                options = results.query_one('#analysis-groups', OptionList)
                options.highlighted = 0
                options.focus()
                await pilot.press('enter')
                self.assertIsInstance(self.app.screen, AnalysisFindingScreen)
                self.assertIn('pode já ter recuperado', str(self.app.screen.query_one('#analysis-decision').content))
                self.assertTrue(all(a['kind'] == 'procedure' for a in self.app.screen.finding['actions']))
                self.app.screen.query_one('#finding-action-0').focus()
                await pilot.press('enter')
                self.assertIsInstance(self.app.screen, ProcedureScreen)
                await self.wait_for(pilot, lambda: 'evento histórico' in str(self.app.screen.query_one('#procedure-text').content))
                await pilot.press('escape', 'escape')
                self.assertIs(self.app.screen, results)
                self.assertEqual(self.home_case.target.read_bytes(), before)

    async def test_slow_collection_help_cancel_resize_no_late_result_or_extra_probe_on_filter(self):
        from textual.widgets import Select
        from workstation_core.experience.analysis_screens import AnalysisResultsScreen
        from workstation_core.experience.tui import HelpScreen
        observations = self.fixture.observations
        observations.slow = True
        async with self.app.run_test(size=(80, 24)) as pilot:
            try:
                await self.open_domain(pilot, 'storage')
                results = self.app.screen
                await self.wait_for(pilot, observations.started.is_set)
                started = time.monotonic()
                await pilot.press('f1')
                self.assertIsInstance(self.app.screen, HelpScreen)
                self.assertLess(time.monotonic() - started, 1)
                await pilot.resize_terminal(100, 30)
                await pilot.press('escape', 'ctrl+g')
                self.assertIsInstance(self.app.screen, AnalysisResultsScreen)
                self.assertTrue(results.stop_read.is_set())
                self.assertIn('cancelada', str(results.query_one('#reading').content))
                calls = observations.calls.copy()
                results.query_one('#analysis-filter', Select).value = 'unknown'
                await pilot.pause(.05)
                self.assertEqual(observations.calls, calls)
                observations.release.set()
                await pilot.pause(.1)
                self.assertIn('cancelada', str(results.query_one('#reading').content))
                self.assertIsNone(self.fixture.analysis.summary())
                await pilot.press('escape', 'escape')
                self.assertFalse(self.app.operation_running)
            finally:
                observations.release.set()

    async def test_component_return_shows_new_dated_evidence_and_staleness_without_recollecting(self):
        from workstation_core.experience.tui import ComponentScreen, HelpScreen
        async with self.app.run_test(size=(80, 24)) as pilot:
            await self.wait_for(pilot, lambda: not self.app.screen.query_one('#analyze').disabled)
            self.app.push_screen(ComponentScreen('component:example'))
            component = self.app.screen
            await self.wait_for(pilot, lambda: component.component_loaded)
            self.assertIn('Não verificado', str(component.query_one('#component-summary').content))
            component.query_one('#analyze-component').focus()
            await pilot.press('enter')
            await self.wait_for(pilot, lambda: not self.app.screen.collecting)
            calls = self.fixture.observations.calls.copy()
            await pilot.press('escape')
            await self.wait_for(pilot, lambda: 'Última análise' in str(component.query_one('#component-summary').content))
            self.assertEqual(self.fixture.observations.calls, calls)
            self.fixture.service.invalidate_observations()
            self.app.push_screen(HelpScreen())
            await pilot.press('escape')
            await self.wait_for(pilot, lambda: 'desatualizada' in str(component.query_one('#component-summary').content))
            self.assertEqual(self.fixture.observations.calls, calls)

    async def test_home_and_domain_cache_remain_separate_and_stale_after_supported_write(self):
        from workstation_core.experience.tui import ChangesScreen
        async with self.app.run_test(size=(80, 24)) as pilot:
            await self.open_domain(pilot)
            await self.wait_for(pilot, lambda: not self.app.screen.collecting)
            await pilot.press('escape', 'escape')
            self.app.screen.query_one('#changes').focus()
            await pilot.press('enter')
            self.assertIsInstance(self.app.screen, ChangesScreen)
            await self.wait_for(pilot, lambda: self.app.screen.last_reading is not None)
            self.home_case.execute(self.home_case.evaluate('restore-approved'))
            calls = self.fixture.observations.calls.copy()
            await pilot.press('escape')
            text = str(self.app.screen.query_one('#observation').content)
            self.assertIn('Análise', text)
            self.assertIn('Última leitura HOME em memória', text)
            self.assertGreaterEqual(text.count('desatualizada'), 2)
            self.assertEqual(self.fixture.observations.calls, calls)
