"""Actual UI decisions and native-auth failure presentation, on temporary HOME."""
import contextlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import test_experience_operations as fixtures
import test_experience_source_reviews as reviews
try:
    import textual  # noqa: F401
except ImportError:
    textual = None


@unittest.skipIf(textual is None, 'Optional UI environment required')
class VersionInteractionTests(unittest.IsolatedAsyncioTestCase):
    async def wait_for(self, pilot, predicate):
        for _ in range(500):
            if predicate():
                return
            await pilot.pause(.02)
        self.fail('UI operation did not finish')

    async def test_apply_then_signing_failure_keeps_machine_and_exact_recovery_visible(self):
        from workstation_core.experience.tui import WorkspaceApp
        from workstation_core.experience.operation_screens import HomePlanScreen
        from workstation_core.experience.version_screen import VersionReviewScreen
        fixture = fixtures.HomeExperienceTests('test_apply_checkout_is_explicitly_a_proposal_and_requires_fresh_state')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.source.write_text('{"theme": "edited"}\n')
        app = WorkspaceApp(fixture.service)
        with patch('workstation_core.experience.operation_screens.HomeOperations', return_value=fixture.operations), \
                patch('workstation_core.experience.version_screen.readiness', return_value=dict(ready=True)), \
                patch.object(app, 'suspend', side_effect=contextlib.nullcontext), \
                patch('workstation_core.experience.version_screen.commit', return_value=dict(status='git-pending', revision=None,
                    message='Máquina alterada; registo Git pendente. Assinatura não concluída.')) as native:
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause(.2)
                app.push_screen(HomePlanScreen(fixture.identifier, 'apply-checkout'))
                await self.wait_for(pilot, lambda: app.screen.plan is not None)
                app.screen.query_one('#execute').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: not app.operation_running)
                backup = app.screen.last_result['backup']
                app.screen.query_one('#version-review').focus()
                await pilot.press('enter')
                self.assertIsInstance(app.screen, VersionReviewScreen)
                await self.wait_for(pilot, lambda: app.screen.plan is not None)
                self.assertTrue(app.screen.machine_changed)
                self.assertEqual(app.screen.backup, backup)
                self.assertNotIn('private-fixture', str(app.screen.query_one('#version-diff').content))
                message = app.screen.query_one('#commit-message')
                message.focus()
                await pilot.press('R', 'e', 'v', 'i', 's', 't', 'o')
                self.assertFalse(app.screen.query_one('#commit').disabled)
                app.screen.query_one('#commit').focus()
                await pilot.press('enter')
                native.assert_called_once()
                self.assertEqual(native.call_args.args[1], fixture.identifier)
                self.assertEqual(native.call_args.args[3], 'Revisto')
                self.assertTrue(native.call_args.kwargs['machine_changed'])
                self.assertIn('Máquina alterada; registo Git pendente', str(app.screen.query_one('#reading').content))
                self.assertIn(backup, str(app.screen.query_one('#version-summary').content))
                self.assertTrue(app.screen.query_one('#commit').disabled)
                self.assertFalse(app.operation_running)
                self.assertEqual(json.loads(fixture.target.read_text())['theme'], 'edited')
                self.assertEqual(json.loads(fixture.target.read_text())['token'], 'private-fixture')
                self.assertEqual(fixture.personal.read_text(), 'personal\n')

    async def test_proof_preparation_is_explicit_and_combined_patch_is_reviewed_before_commit(self):
        from workstation_core.experience.tui import WorkspaceApp
        from workstation_core.experience.version_screen import VersionReviewScreen
        case = reviews.SourceReviewTests('test_proposal_and_explicit_preparation_keep_before_contract_and_unrelated_index')
        case.setUp()
        self.addCleanup(case.doCleanups)
        fixture = case.fixture
        before = case.proof.read_bytes()
        app = WorkspaceApp(fixture.service)
        with patch('workstation_core.experience.version_screen.readiness', return_value=dict(ready=True)):
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause(.2)
                app.push_screen(VersionReviewScreen(fixture.identifier))
                await self.wait_for(pilot, lambda: app.screen.plan is not None)
                self.assertEqual(case.proof.read_bytes(), before)
                self.assertEqual(app.screen.plan['metadata']['status'], 'pending')
                self.assertTrue(app.screen.query_one('#commit').disabled)
                app.screen.query_one('#prepare-metadata').focus()
                await pilot.press('enter')
                await self.wait_for(pilot, lambda: app.screen.plan is not None and app.screen.plan['metadata']['status'] == 'prepared')
                self.assertNotEqual(case.proof.read_bytes(), before)
                self.assertIn('tests/fixtures/reviewed-home-policy-changes.json', str(app.screen.query_one('#version-summary').content))
                self.assertIn('after_sha256', str(app.screen.query_one('#metadata-diff').content))
                app.screen.query_one('#commit-message').value = 'Rever preferência'
                await pilot.pause()
                self.assertFalse(app.screen.query_one('#commit').disabled)
