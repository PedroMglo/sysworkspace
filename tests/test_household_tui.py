"""Real Textual household navigation, with all machine observations replaced."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
try:
    import textual  # noqa: F401
except ImportError:
    textual = None

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(textual is None, 'Requires locked optional UI environment')
class HouseholdUITests(unittest.IsolatedAsyncioTestCase):
    async def test_passive_screen_and_architecture_navigation(self):
        from workstation_core.experience.model import Context
        from workstation_core.experience.read_service import ReadService
        from workstation_core.experience.tui import HouseholdScreen, WorkspaceApp
        observation = dict(routes_available=True, lan=dict(available=True, gateway_observed=True, ipv6_link_local=True, ipv6_global=True),
                           discovery=dict(available=True, cached_records=1), inventory=dict(available=True, registered=[], observed=[]),
                           conflicts=[], limitations=['synthetic observation'])
        with tempfile.TemporaryDirectory() as temp, \
                patch('workstation_core.household.observe', return_value=observation) as observe, \
                patch('workstation_core.household.active_checks') as active, \
                patch('workstation_core.household.runtime_networks') as runtime:
            app = WorkspaceApp(ReadService(Context(ROOT, Path(temp))))
            async with app.run_test(size=(80, 24)) as pilot:
                for _ in range(100):
                    if not app.screen.query_one('#household').disabled:
                        break
                    await pilot.pause(.02)
                button = app.screen.query_one('#household')
                button.scroll_visible(animate=False)
                await pilot.pause(.1)
                button.focus()
                await pilot.press('enter')
                for _ in range(100):
                    if isinstance(app.screen, HouseholdScreen) and observe.called:
                        break
                    await pilot.pause(.02)
                self.assertIsInstance(app.screen, HouseholdScreen)
                self.assertTrue(observe.called)
                app.screen.query_one('#household-plan').focus()
                await pilot.press('enter')
                for _ in range(100):
                    if 'Nenhuma política aplicada' in str(app.screen.query_one('#reading').content):
                        break
                    await pilot.pause(.02)
                self.assertIn('Nenhuma política aplicada', str(app.screen.query_one('#reading').content))
                await pilot.press('escape')
            active.assert_not_called()
            runtime.assert_not_called()
