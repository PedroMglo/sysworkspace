"""Actual keyboard and screen interaction; run with the optional locked UI env."""
import os
import contextlib
import fcntl
from pathlib import Path
import select
import struct
import subprocess
import sys
import tempfile
import termios
import threading
import time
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


@unittest.skipIf(textual is None or os.geteuid() == 0, 'Requires optional UI environment and a normal user for the real launcher')
class TerminalEntryPointTests(unittest.TestCase):
    def test_system_python_no_args_opens_ui_in_real_pty_from_another_directory(self):
        with tempfile.TemporaryDirectory() as home:
            master, slave = os.openpty()
            self.addCleanup(os.close, master)
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 24, 80, 0, 0))
            env = dict(os.environ, HOME=home, TERM='xterm-256color', NO_COLOR='1')
            process = subprocess.Popen(['/usr/bin/python3', '-I', str(ROOT / 'sysworkspace')], cwd='/tmp',
                                       stdin=slave, stdout=slave, stderr=slave, env=env, start_new_session=True)
            os.close(slave)
            output = bytearray()
            try:
                deadline = time.monotonic() + 8
                while time.monotonic() < deadline and process.poll() is None:
                    if select.select([master], [], [], .2)[0]:
                        try:
                            output.extend(os.read(master, 65536))
                        except OSError:
                            break
                    if b'Pesquisar' in output:
                        break
                self.assertIn(b'Pesquisar', output)
                self.assertNotIn(b'the following arguments are required', output)
                os.write(master, b'\x11')
                self.assertEqual(process.wait(timeout=5), 0)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)


@unittest.skipIf(textual is None, 'Optional UI env: sysworkspace ui --setup; .venv/ui/bin/python -m unittest discover -s tests -p test_experience_tui.py')
class TerminalInteractionTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = catalog.build(ROOT)

    async def asyncSetUp(self):
        from workstation_core.experience.tui import WorkspaceApp
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.service = ReadService(Context(ROOT, Path(self.temp.name)), factory=lambda root: self.data)
        self.app = WorkspaceApp(self.service)

    async def ready(self, pilot, selector='#search'):
        for _ in range(100):
            if not self.app.screen.query_one(selector).disabled:
                return
            await pilot.pause(.02)
        self.fail('UI load did not finish')

    async def test_vpn_search_tailscale_routing_proton_sources_and_back_at_80x24(self):
        from textual.widgets import Collapsible, Input, OptionList
        from workstation_core.experience.tui import ComponentScreen, HomeScreen, SearchScreen
        async with self.app.run_test(size=(80, 24)) as pilot:
            await self.ready(pilot)
            await pilot.press('enter')  # focused search button
            await pilot.press('V', 'P', 'N')
            self.assertIsInstance(self.app.screen, SearchScreen)
            options = self.app.screen.query_one('#results', OptionList)
            ids = [options.get_option_at_index(i).id for i in range(options.option_count)]
            self.assertIn('component:tailscale', ids)
            options.highlighted = ids.index('component:tailscale')
            await pilot.press('tab', 'enter')
            await pilot.pause(.15)
            self.assertIsInstance(self.app.screen, ComponentScreen)
            self.assertEqual(self.app.screen.resource, 'component:tailscale')
            self.app.screen.query_one('#sources', Collapsible).collapsed = False
            await pilot.pause()
            self.assertIn('proton-tailscale-routing', str(self.app.screen.query_one('#source-detail').content))
            self.app.screen.query_one('#relations', Collapsible).collapsed = False
            related = self.app.screen.query_one('#related', OptionList)
            ids = self.app.screen.related_ids
            related.highlighted = ids.index('component:routing')
            related.focus()
            await pilot.press('enter')
            await pilot.pause(.15)
            self.assertEqual(self.app.screen.resource, 'component:routing')
            self.assertIn('component:protonvpn', self.app.screen.related_ids)
            await pilot.press('escape', 'escape')
            self.assertIsInstance(self.app.screen, SearchScreen)
            self.assertEqual(self.app.screen.query_one('#query', Input).value, 'VPN')
            await pilot.press('escape', 'escape')
            self.assertIsInstance(self.app.screen, HomeScreen)
            self.assertEqual(len(self.app.screen_stack), 1)
            self.assertLess(self.app.metrics['last_search_seconds'], .15)

    async def test_help_resize_no_color_and_copy_literal_data(self):
        from workstation_core.experience.tui import HelpScreen, WorkspaceApp
        with patch.dict(os.environ, {'NO_COLOR': '1'}):
            app = WorkspaceApp(self.service)
        async with app.run_test(size=(80, 24)) as pilot:
            for _ in range(80):
                if not app.screen.query_one('#search').disabled:
                    break
                await pilot.pause(.02)
            self.assertTrue(app.no_color)
            await pilot.press('f1')
            self.assertIsInstance(app.screen, HelpScreen)
            await pilot.resize_terminal(60, 18)
            await pilot.press('escape')
            await pilot.resize_terminal(100, 32)
            await pilot.click('#search')
            await pilot.press('t', 'a', 'i', 'l', 's', 'c', 'a', 'l', 'e', 'enter')
            await pilot.pause(.15)
            with patch.object(app, 'copy_to_clipboard') as copy:
                await pilot.click('#copy')
                self.assertIn('Tailscale', copy.call_args.args[0])
                self.assertNotIn('\x1b', copy.call_args.args[0])

    async def test_slow_collection_can_show_help_cancel_and_ignore_late_result(self):
        from workstation_core.experience.tui import HelpScreen
        started, release = threading.Event(), threading.Event()
        def slow_factory(root):
            started.set()
            release.wait(3)
            return self.data
        self.service.factory = slow_factory
        async with self.app.run_test(size=(80, 24)) as pilot:
            try:
                for _ in range(30):
                    if started.is_set():
                        break
                    await pilot.pause(.01)
                self.assertTrue(started.is_set())
                await pilot.press('f1')
                self.assertIsInstance(self.app.screen, HelpScreen)
                await pilot.press('escape', 'ctrl+g')
                self.assertIn('cancelada', str(self.app.screen.query_one('#reading').content))
            finally:
                release.set()
            await pilot.pause(.2)
            self.assertIn('cancelada', str(self.app.screen.query_one('#reading').content))

    async def test_failed_read_is_visible_and_navigation_survives(self):
        from workstation_core.experience.tui import OperationsScreen
        with patch.object(self.service, 'factory', side_effect=PermissionError('private error')):
            async with self.app.run_test(size=(80, 24)) as pilot:
                await pilot.pause(.2)
                text = str(self.app.screen.query_one('#reading').content)
                self.assertIn('indisponível', text)
                self.assertNotIn('private error', text)
                await pilot.press('f1', 'escape')
                self.assertEqual(len(self.app.screen_stack), 1)
                self.assertFalse(self.app.screen.query_one('#operations').disabled)
                self.app.screen.query_one('#operations').focus()
                await pilot.press('enter')
                self.assertIsInstance(self.app.screen, OperationsScreen)

    async def test_classified_change_and_keep_local_never_writes_or_hides_difference(self):
        from workstation_core.experience.tui import ChangesScreen, FindingScreen
        self.service.initialize()
        target = self.service.context.home / '.config/kitty/kitty.conf'
        target.parent.mkdir(parents=True)
        target.write_text('personal setting\n')
        async with self.app.run_test(size=(80, 24)) as pilot:
            await self.ready(pilot)
            self.app.push_screen(ChangesScreen('home:.config/kitty/kitty.conf'))
            await pilot.pause(.2)
            self.assertEqual(self.app.screen.findings[0]['category'], 'difference')
            await pilot.press('enter')
            self.assertIsInstance(self.app.screen, FindingScreen)
            keep = self.app.screen.query_one('#keep')
            keep.focus()
            await pilot.press('enter')
            self.assertIsInstance(self.app.screen, ChangesScreen)
            self.assertEqual(len(self.app.screen.findings), 1)
            self.assertEqual(target.read_text(), 'personal setting\n')

    async def test_review_capture_and_restore_through_real_manager_on_temporary_home(self):
        from test_experience_operations import HomeExperienceTests
        from workstation_core.experience.operation_screens import HomePlanScreen
        from workstation_core.experience.tui import WorkspaceApp
        fixture = HomeExperienceTests('test_apply_checkout_is_explicitly_a_proposal_and_requires_fresh_state')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        app = WorkspaceApp(fixture.service)
        with patch('workstation_core.experience.operation_screens.HomeOperations', return_value=fixture.operations):
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause(.2)
                app.push_screen(HomePlanScreen(fixture.identifier, 'adopt-local'))
                for _ in range(100):
                    if app.screen.plan is not None:
                        break
                    await pilot.pause(.02)
                self.assertIn('manual', app.screen.plan['diff'])
                self.assertNotIn('private-fixture', app.screen.plan['diff'])
                app.screen.query_one('#execute').focus()
                await pilot.press('enter')
                for _ in range(100):
                    if not app.operation_running:
                        break
                    await pilot.pause(.02)
                self.assertIn('pendente', str(app.screen.query_one('#plan-summary').content))
                self.assertIn('manual', fixture.source.read_text())
                await pilot.press('escape')
                app.push_screen(HomePlanScreen(fixture.identifier, 'restore-approved'))
                for _ in range(100):
                    if app.screen.plan is not None:
                        break
                    await pilot.pause(.02)
                self.assertEqual(app.screen.plan['approved_revision'], fixture.revision)
                app.screen.query_one('#execute').focus()
                await pilot.press('enter')
                for _ in range(100):
                    if not app.operation_running:
                        break
                    await pilot.pause(.02)
                import json
                self.assertEqual(json.loads(fixture.target.read_text())['theme'], 'approved')
                self.assertEqual(json.loads(fixture.target.read_text())['token'], 'private-fixture')
                self.assertEqual(json.loads(fixture.source.read_text())['theme'], 'manual')
                self.assertEqual(fixture.personal.read_text(), 'personal\n')

    async def test_active_transaction_cannot_be_cancelled_as_read_or_quit(self):
        from test_experience_operations import HomeExperienceTests
        from workstation_core.experience.operation_screens import HomePlanScreen
        from workstation_core.experience.tui import WorkspaceApp
        fixture = HomeExperienceTests('test_apply_checkout_is_explicitly_a_proposal_and_requires_fresh_state')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        app = WorkspaceApp(fixture.service)
        started, release = threading.Event(), threading.Event()
        original = fixture.operations.execute
        def slow(*args, **kwargs):
            started.set()
            release.wait(3)
            return original(*args, **kwargs)
        with patch('workstation_core.experience.operation_screens.HomeOperations', return_value=fixture.operations), \
                patch.object(fixture.operations, 'execute', side_effect=slow):
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause(.15)
                app.push_screen(HomePlanScreen(fixture.identifier, 'restore-approved'))
                for _ in range(100):
                    if app.screen.plan is not None:
                        break
                    await pilot.pause(.02)
                app.screen.query_one('#execute').focus()
                await pilot.press('enter')
                try:
                    self.assertTrue(started.is_set())
                    await pilot.press('ctrl+g', 'escape', 'ctrl+q')
                    self.assertIsInstance(app.screen, HomePlanScreen)
                    self.assertTrue(app.operation_running)
                    self.assertNotIn('cancelada', str(app.screen.query_one('#reading').content))
                finally:
                    release.set()
                for _ in range(100):
                    if not app.operation_running:
                        break
                    await pilot.pause(.02)
                self.assertFalse(app.operation_running)

    async def test_choose_recorded_operation_inspect_plan_and_rollback(self):
        from test_experience_operations import HomeExperienceTests
        from workstation_core.experience.operation_screens import RecoveryPlanScreen
        from workstation_core.experience.tui import WorkspaceApp, OperationsScreen, OperationScreen
        fixture = HomeExperienceTests('test_apply_checkout_is_explicitly_a_proposal_and_requires_fresh_state')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        result = fixture.execute(fixture.evaluate())
        app = WorkspaceApp(fixture.service)
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause(.2)
            app.push_screen(OperationsScreen())
            await pilot.pause(.2)
            self.assertEqual(app.screen.operations[0]['backup'], result['backup'])
            self.assertTrue(app.screen.operations[0]['updated'])
            self.assertEqual(app.screen.operations[0]['targets'], [fixture.target_name])
            await pilot.press('enter')
            self.assertIsInstance(app.screen, OperationScreen)
            app.screen.query_one('#rollback-selected').focus()
            await pilot.press('enter')
            for _ in range(100):
                if app.screen.plan is not None:
                    break
                await pilot.pause(.02)
            self.assertIsInstance(app.screen, RecoveryPlanScreen)
            self.assertEqual(app.screen.plan['backup'], result['backup'])
            self.assertEqual(app.screen.plan['targets'], [fixture.target_name])
            app.screen.query_one('#execute').focus()
            await pilot.press('enter')
            for _ in range(100):
                if not app.operation_running:
                    break
                await pilot.pause(.02)
            self.assertIn('verificada', str(app.screen.query_one('#plan-summary').content))
            self.assertIn('manual', fixture.target.read_text())

    async def test_edit_authoritative_source_then_review_apply_and_verify(self):
        from test_experience_operations import HomeExperienceTests
        from workstation_core.experience.tui import WorkspaceApp
        from workstation_core.experience.source_screens import SourceActionsScreen
        fixture = HomeExperienceTests('test_apply_checkout_is_explicitly_a_proposal_and_requires_fresh_state')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        app = WorkspaceApp(fixture.service)
        source = dict(resource=fixture.identifier, source=fixture.source_name, absolute_source=str(fixture.source),
                      native_target=str(fixture.target), target=fixture.target_name, manager='manage')
        def editor(service, identifier):
            self.assertEqual(identifier, fixture.identifier)
            fixture.source.write_text('{"theme": "edited"}\n')
            return dict(returncode=0)
        with patch('workstation_core.experience.source_screens.execute_editor', side_effect=editor), \
                patch('workstation_core.experience.operation_screens.HomeOperations', return_value=fixture.operations), \
                patch.object(app, 'suspend', side_effect=contextlib.nullcontext):
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause(.15)
                app.push_screen(SourceActionsScreen(source))
                await pilot.pause()
                app.screen.query_one('#edit-source').focus()
                await pilot.press('enter')
                self.assertIn('edited', fixture.source.read_text())
                self.assertIn('manual', fixture.target.read_text())
                app.screen.query_one('#evaluate-source').focus()
                await pilot.press('enter')
                for _ in range(100):
                    if app.screen.plan is not None:
                        break
                    await pilot.pause(.02)
                self.assertEqual(app.screen.plan['source_state'], 'checkout-proposal')
                self.assertNotIn('private-fixture', app.screen.plan['diff'])
                app.screen.query_one('#execute').focus()
                await pilot.press('enter')
                for _ in range(100):
                    if not app.operation_running:
                        break
                    await pilot.pause(.02)
                self.assertIn('edited', fixture.target.read_text())
                self.assertIn('private-fixture', fixture.target.read_text())
                self.assertIn('Máquina alterada; registo Git pendente', str(app.screen.query_one('#plan-summary').content))

    async def test_review_larger_than_default_text_limit_is_fully_accessible(self):
        from test_experience_operations import HomeExperienceTests
        from workstation_core.experience.tui import WorkspaceApp
        from workstation_core.experience.operation_screens import HomePlanScreen
        fixture = HomeExperienceTests('test_apply_checkout_is_explicitly_a_proposal_and_requires_fresh_state')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.source.write_text('{"theme": "' + 'x' * 20000 + 'END_OF_REVIEW"}\n')
        app = WorkspaceApp(fixture.service)
        with patch('workstation_core.experience.operation_screens.HomeOperations', return_value=fixture.operations):
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause(.15)
                app.push_screen(HomePlanScreen(fixture.identifier, 'apply-checkout'))
                for _ in range(100):
                    if app.screen.plan is not None:
                        break
                    await pilot.pause(.02)
                content = str(app.screen.query_one('#plan-detail').content)
                self.assertIn('END_OF_REVIEW', content)
                self.assertNotIn('[texto truncado]', content)
