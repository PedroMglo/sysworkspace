"""Complete private metadata journeys at 80x24, without real keys or secrets."""
from pathlib import Path
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import catalog
from workstation_core.experience.model import Context
from workstation_core.experience.read_service import ReadService
from workstation_core.security_center.metadata_operations import MetadataOperations
from workstation_core.security_center.registry import Registry

try:
    import textual  # noqa: F401
except ImportError:
    textual = None

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(textual is None, 'Requires existing optional locked Textual environment')
class SecurityMetadataInteractionTests(unittest.IsolatedAsyncioTestCase):
    async def wait_for(self, pilot, condition):
        for _ in range(180):
            if condition():
                return
            await pilot.pause(.02)
        self.fail('Metadata interaction did not finish within its fixture bound')

    def app(self, home):
        from workstation_core.experience.tui import WorkspaceApp
        return WorkspaceApp(ReadService(Context(ROOT, home), factory=lambda root: catalog.build(ROOT)))

    async def open_registry(self, app, pilot, store):
        from workstation_core.experience.security_registry_screens import SecurityRegistryScreen
        await pilot.pause()
        await app.push_screen(SecurityRegistryScreen(store, scanner=lambda *v: None))
        await self.wait_for(pilot, lambda: app.screen.data is not None)

    async def press(self, app, pilot, identifier):
        app.screen.query_one('#' + identifier).focus()
        await pilot.press('enter')

    async def confirm(self, app, pilot):
        from textual.widgets import Button, Checkbox
        await self.wait_for(pilot, lambda: app.screen.prepared is not None)
        self.assertTrue(app.screen.query_one('#metadata-record', Button).disabled)
        app.screen.query_one('#metadata-ack', Checkbox).focus()
        await pilot.press('space')
        self.assertFalse(app.screen.query_one('#metadata-record', Button).disabled)
        self.assertLess(app.screen.query_one('#back', Button).region.bottom, 25)
        await self.press(app, pilot, 'metadata-record')
        await self.wait_for(pilot, lambda: app.screen.completed)

    async def return_registry(self, app, pilot, revision):
        from workstation_core.experience.security_registry_screens import SecurityRegistryScreen
        await pilot.press('escape')
        await self.wait_for(pilot, lambda: isinstance(app.screen, SecurityRegistryScreen) and
                            app.screen.data is not None and app.screen.data['revision'] == revision)

    async def select(self, app, pilot, index):
        from textual.widgets import OptionList
        options = app.screen.query_one('#identities', OptionList)
        options.highlighted = index
        options.focus()
        await pilot.press('enter')

    async def new_identity(self, app, pilot):
        from textual.widgets import Input, TextArea
        await self.press(app, pilot, 'identity-new')
        for key, value in dict(id='fixture-ssh', purpose='SSH fixture', owner='personal', provider='unknown',
                               rotation='loss-or-compromise').items():
            app.screen.query_one('#identity-' + key, Input).value = value
        app.screen.query_one('#identity-destinations', TextArea).load_text('fixture-server')
        await self.press(app, pilot, 'identity-preview')
        await self.confirm(app, pilot)

    async def test_register_edit_and_recover_are_confirmed_and_preserve_personal_files(self):
        from textual.widgets import Input, OptionList, Static
        from workstation_core.experience.security_registry_screens import SecurityMetadataReview
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            personal = home / 'personal.txt'
            personal.write_text('preserved personal data')
            store = Registry(home / 'registry')
            app = self.app(home)
            async with app.run_test(size=(80, 24)) as pilot:
                await self.open_registry(app, pilot, store)
                self.assertFalse(store.directory.exists())
                await self.new_identity(app, pilot)
                self.assertEqual(store.read()['revision'], 1)
                await self.return_registry(app, pilot, 1)
                await self.select(app, pilot, 0)
                await self.press(app, pilot, 'identity-edit')
                app.screen.query_one('#identity-owner', Input).value = 'work'
                await self.press(app, pilot, 'identity-preview')
                self.assertIsInstance(app.screen, SecurityMetadataReview)
                await self.wait_for(pilot, lambda: app.screen.prepared is not None)
                self.assertIn('Anterior: personal', str(app.screen.query_one('#metadata-diff', Static).content))
                self.assertIn('Proposto: work', str(app.screen.query_one('#metadata-diff', Static).content))
                await self.confirm(app, pilot)
                await self.return_registry(app, pilot, 2)
                await self.press(app, pilot, 'identity-history')
                options = app.screen.query_one('#metadata-history', OptionList)
                await self.wait_for(pilot, lambda: not options.disabled)
                options.highlighted = 1
                options.focus()
                await pilot.press('enter')
                await self.confirm(app, pilot)
                await self.return_registry(app, pilot, 3)
                self.assertEqual(store.read()['state']['credentials']['fixture-ssh']['owner'], 'personal')
                self.assertFalse(app.operation_running)
            self.assertEqual(personal.read_text(), 'preserved personal data')
            self.assertEqual(store.directory.stat().st_mode & 0o777, 0o700)
            self.assertTrue(all(p.stat().st_mode & 0o777 == 0o600 for p in store.directory.iterdir()))

    async def test_search_uses_private_purpose_owner_and_destination_without_a_new_probe(self):
        from textual.widgets import Input, OptionList
        from test_security_metadata_operations import identity
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            store = Registry(home / 'registry')
            operations = MetadataOperations(store, scanner=lambda *v: None)
            for row in (identity(purpose='Servidor pessoal', destinations=['fixture-web']),
                        identity(id='other-fixture', purpose='Trabalho', owner='work')):
                operations.execute(operations.prepare(dict(action='identity', metadata=row), store.read()['digest']), True)
            app = self.app(home)
            async with app.run_test(size=(80, 24)) as pilot:
                await self.open_registry(app, pilot, store)
                before = store.read()
                app.screen.query_one('#identity-search', Input).value = 'pessoal fixture-web'
                await pilot.pause()
                options = app.screen.query_one('#identities', OptionList)
                self.assertEqual(options.option_count, 1)
                self.assertEqual(options.get_option_at_index(0).id, 'identity-fixture-ssh')
                self.assertEqual(store.read(), before)

    async def test_rotation_and_evidence_remain_declarations_without_native_execution(self):
        from textual.widgets import Input, Select
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            store = Registry(home / 'registry')
            app = self.app(home)
            async with app.run_test(size=(80, 24)) as pilot:
                await self.open_registry(app, pilot, store)
                await self.new_identity(app, pilot)
                await self.return_registry(app, pilot, 1)
                await self.select(app, pilot, 0)
                await self.press(app, pilot, 'identity-rotation')
                app.screen.query_one('#rotation-reason', Select).value = 'loss'
                await self.press(app, pilot, 'rotation-preview')
                await self.confirm(app, pilot)
                await self.return_registry(app, pilot, 2)
                await self.select(app, pilot, 1)
                app.screen.query_one('#evidence-destination', Select).value = 'fixture-server'
                app.screen.query_one('#evidence-result', Select).value = 'reported-success'
                app.screen.query_one('#evidence-reference', Input).value = 'local/security/proof-not-opened.json'
                app.screen.query_one('#evidence-sha256', Input).value = '0' * 64
                await self.press(app, pilot, 'evidence-preview')
                await self.confirm(app, pilot)
                await self.return_registry(app, pilot, 3)
            operation = next(iter(store.read()['state']['rotations'].values()))
            self.assertEqual(operation['plan']['reason'], 'loss')
            self.assertFalse(operation['execution_supported'])
            self.assertEqual(len(operation['events']), 1)
            self.assertFalse(operation['events'][0]['verified_by_sysworkspace'])
            self.assertFalse(operation['events'][0]['authorization_granted'])

    async def test_active_publication_cannot_be_cancelled_or_quit_as_a_read(self):
        from textual.widgets import Checkbox
        from workstation_core.experience.security_registry_screens import SecurityMetadataReview
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            store = Registry(home / 'registry')
            started, release = threading.Event(), threading.Event()
            operations = MetadataOperations(store, scanner=lambda *v: None)
            original = operations.execute
            def blocked(*args):
                started.set()
                if not release.wait(8):
                    raise RuntimeError('Fixture publication not released')
                return original(*args)
            operations.execute = blocked
            from test_security_metadata_operations import identity
            request = dict(action='identity', metadata=identity())
            app = self.app(home)
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause()
                screen = SecurityMetadataReview(operations, store.read(), request)
                await app.push_screen(screen)
                await self.wait_for(pilot, lambda: screen.prepared is not None)
                screen.query_one('#metadata-ack', Checkbox).focus()
                await pilot.press('space')
                await self.press(app, pilot, 'metadata-record')
                await self.wait_for(pilot, started.is_set)
                try:
                    await pilot.press('escape', 'ctrl+g', 'ctrl+q')
                    self.assertIs(app.screen, screen)
                    self.assertTrue(app.operation_running)
                finally:
                    release.set()
                await self.wait_for(pilot, lambda: screen.completed)
                self.assertEqual(store.read()['revision'], 1)

    async def test_scanner_failure_and_changed_base_do_not_offer_false_success(self):
        from textual.widgets import Button, Checkbox, Static
        from workstation_core.experience.security_registry_screens import SecurityMetadataReview
        from test_security_metadata_operations import identity
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            store = Registry(home / 'registry')
            operations = MetadataOperations(store, scanner=lambda *v: None)
            request = dict(action='identity', metadata=identity())
            app = self.app(home)
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause()
                screen = SecurityMetadataReview(operations, store.read(), request)
                await app.push_screen(screen)
                await self.wait_for(pilot, lambda: screen.prepared is not None)
                changed = operations.prepare(dict(action='identity', metadata=identity(owner='other-role')), None)
                operations.execute(changed, True)
                screen.query_one('#metadata-ack', Checkbox).focus()
                await pilot.press('space')
                await self.press(app, pilot, 'metadata-record')
                await self.wait_for(pilot, lambda: not screen.writing)
                self.assertIn('não confirmada', str(screen.query_one('#reading', Static).content))
                self.assertFalse(screen.completed)
                self.assertTrue(screen.query_one('#metadata-record', Button).disabled)
                self.assertEqual(store.read()['state']['credentials']['fixture-ssh']['owner'], 'other-role')
                await pilot.press('escape')
                def reject(*args):
                    raise ValueError('Synthetic scanner rejection; values omitted')
                operations = MetadataOperations(store, scanner=reject)
                screen = SecurityMetadataReview(operations, store.read(), request)
                await app.push_screen(screen)
                await self.wait_for(pilot, lambda: 'recusada' in str(screen.query_one('#reading', Static).content))
                self.assertIsNone(screen.prepared)
                self.assertEqual(store.read()['revision'], 1)
