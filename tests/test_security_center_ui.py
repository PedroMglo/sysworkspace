"""Security navigation and non-executing plans at 80x24, without a real key."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import catalog
from workstation_core.experience.model import Context
from workstation_core.experience.read_service import ReadService

try:
    import textual  # noqa: F401
except ImportError:
    textual = None

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(textual is None, 'Requires the existing optional locked UI environment')
class SecurityInteractionTests(unittest.IsolatedAsyncioTestCase):
    async def test_alternate_home_registry_refresh_never_reads_real_account(self):
        from textual.widgets import Button, OptionList, Static
        from workstation_core.security_center.registry import Registry
        from workstation_core.experience.security_registry_screens import SecurityRegistryScreen
        from workstation_core.experience.tui import WorkspaceApp
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            service = ReadService(Context(ROOT, home), factory=lambda root: catalog.build(ROOT))
            app = WorkspaceApp(service)
            with patch.object(Registry, 'for_repository') as lookup, patch.object(Registry, 'read') as read:
                async with app.run_test(size=(80, 24)) as pilot:
                    await pilot.pause()
                    screen = SecurityRegistryScreen()
                    await app.push_screen(screen)
                    await pilot.pause()
                    screen.query_one('#identity-refresh', Button).focus()
                    await pilot.press('enter')
                    await pilot.pause()
                    screen.load()
                    await pilot.pause()
                    self.assertIn('HOME alternativo', str(screen.query_one('#reading', Static).content))
                    self.assertIsNone(screen.data)
                    self.assertIsNone(screen.operations)
                    self.assertIsNone(screen.registry)
                    self.assertTrue(screen.query_one('#identity-new', Button).disabled)
                    self.assertTrue(screen.query_one('#identity-history', Button).disabled)
                    self.assertTrue(screen.query_one('#identities', OptionList).disabled)
                    lookup.assert_not_called()
                    read.assert_not_called()
                    await pilot.press('escape')
            self.assertFalse(list(home.iterdir()))

    async def test_security_plan_help_back_and_absent_key_at_80x24(self):
        from textual.widgets import OptionList, Static
        from workstation_core.experience.security_screens import SecurityDetailScreen, SecurityPlanScreen, SecurityScreen
        from workstation_core.experience.tui import HelpScreen, HomeScreen, WorkspaceApp
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            service = ReadService(Context(ROOT, home), factory=lambda root: catalog.build(ROOT))
            app = WorkspaceApp(service)
            async with app.run_test(size=(80, 24)) as pilot:
                app.screen.query_one('#security').focus()
                await pilot.press('enter')
                self.assertIsInstance(app.screen, SecurityScreen)
                for _ in range(150):
                    if app.screen.result is not None:
                        break
                    await pilot.pause(.02)
                self.assertIsNotNone(app.screen.result)
                self.assertEqual(app.screen.result['sections']['hardware']['status'], 'not-checked')
                self.assertLess(app.screen.query_one('#back').region.bottom, 25)
                options = app.screen.query_one('#security-groups', OptionList)
                options.highlighted = 0
                options.focus()
                await pilot.press('enter')
                self.assertIsInstance(app.screen, SecurityDetailScreen)
                self.assertIn('por verificar', str(app.screen.query_one('#security-detail', Static).content))
                await pilot.press('escape')
                self.assertIsInstance(app.screen, SecurityScreen)
                app.screen.query_one('#security-plan').focus()
                await pilot.press('enter')
                self.assertIsInstance(app.screen, SecurityPlanScreen)
                app.screen.query_one('#security-prepare').focus()
                await pilot.press('enter')
                self.assertIn('nenhum estado real', str(app.screen.query_one('#reading', Static).content))
                self.assertIn('bloqueado', str(app.screen.query_one('#security-result', Static).content))
                await pilot.press('f1')
                self.assertIsInstance(app.screen, HelpScreen)
                await pilot.press('escape', 'escape')
                self.assertIsInstance(app.screen, SecurityScreen)
                await pilot.press('escape')
                self.assertIsInstance(app.screen, HomeScreen)
            self.assertFalse(list(home.iterdir()))

    async def test_private_registry_view_never_creates_an_authority_or_writes(self):
        from textual.widgets import Static
        from workstation_core.security_center.registry import Registry
        from workstation_core.experience.security_screens import SecurityRegistryScreen
        from workstation_core.experience.tui import WorkspaceApp
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            registry = Registry(home / 'private-registry')
            service = ReadService(Context(ROOT, home), factory=lambda root: catalog.build(ROOT))
            app = WorkspaceApp(service)
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause()
                await app.push_screen(SecurityRegistryScreen(registry))
                for _ in range(100):
                    if 'Nenhuma identidade revista' in str(app.screen.query_one('#security-registry', Static).content):
                        break
                    await pilot.pause(.02)
                self.assertIn('Nenhuma identidade revista', str(app.screen.query_one('#security-registry', Static).content))
                self.assertLess(app.screen.query_one('#back').region.bottom, 25)
                app.screen.query_one('#identity-refresh').focus()
                await pilot.press('enter')
                for _ in range(100):
                    if not app.screen.query_one('#identity-refresh').disabled:
                        break
                    await pilot.pause(.02)
                self.assertIsNotNone(app.screen.data)
                await pilot.pause()
                await pilot.press('escape')
            self.assertFalse(registry.directory.exists())
