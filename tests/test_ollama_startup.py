"""Explicit startup intent reuses system transactions without starting host workloads."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import system
import vm_ollama_startup as fixture
import workstation as ws
from workstation_core import catalog, coverage

RUN = '0123456789abcdef0123456789abcdef'
UNIT = 'service:system:ollama.service'


class OllamaStartupTests(unittest.TestCase):
    def test_enablement_has_one_opt_in_system_owner_and_keeps_runtime_and_models_separate(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline declarations only')):
            data = catalog.build()
        group = catalog.resolve(data, 'system-group:ollama-startup')
        unit = catalog.resolve(data, UNIT)
        self.assertFalse(group['desired']['default'])
        self.assertEqual(group['desired']['requires_unit'], 'ollama.service')
        self.assertEqual(group['desired']['enable'], ['ollama.service'])
        self.assertTrue(unit['declarative'])
        self.assertEqual((unit['manager'], unit['desired'], unit['group']), ('system', 'enable', 'ollama-startup'))
        contract = unit['responsibilities']
        self.assertTrue(contract['declaration_review']['complete_in_scope'])
        self.assertEqual(contract['declaration_review']['activation']['kind'], 'declared-policy')
        self.assertEqual(contract['runtime']['observed'], 'unknown')
        self.assertEqual(contract['installation_origin']['status'], 'unknown')
        self.assertNotIn('origin_owner', unit)
        self.assertEqual(catalog.resolve(data, 'system:/etc/systemd/system/ollama.service')['desired']['group'], 'ollama-service')
        self.assertEqual(catalog.resolve(data, 'system:/etc/systemd/system/ollama.service.d/override.conf')['desired']['group'], 'ollama')
        self.assertNotIn('component:ai-local-stack', catalog.members(data, UNIT))

    def test_withdrawing_enable_intent_reopens_review_without_changing_source_or_external_authority(self):
        real = catalog.read
        def without_intent(root, name):
            data = real(root, name)
            if name == 'system':
                data['groups']['ollama-startup'].pop('enable')
            return data
        with patch.object(catalog, 'read', side_effect=without_intent), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline declarations only')):
            data = catalog.build()
            pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        unit = catalog.resolve(data, UNIT)
        self.assertIn(UNIT, pending)
        self.assertNotIn('desired', unit)
        self.assertEqual(unit['responsibilities']['declaration_review']['missing'], ['activation-authority'])
        self.assertEqual(unit['responsibilities']['activation']['declared'], [])
        self.assertEqual(unit['responsibilities']['deployment_origin']['candidates'][0]['manager'], 'system')

    def test_payload_has_no_files_and_never_start_restart_or_install_actions(self):
        with patch.object(system, 'compile_te', side_effect=AssertionError('No compiler')):
            payload = fixture.policy(system)
        self.assertEqual(payload['files'], [])
        self.assertEqual(payload['actions'][-1], dict(kind='enable', group='ollama-startup', unit='ollama.service'))
        original = system.transaction
        for change in ('start', 'files', 'unit', 'groups'):
            changed = copy.deepcopy(payload)
            if change == 'start':
                changed['actions'].append(dict(kind='restart', group='ollama-startup', unit='ollama.service'))
            elif change == 'files':
                changed['files'] = [{'path': '/etc/private'}]
            elif change == 'unit':
                changed['actions'][-1]['unit'] = 'other.service'
            else:
                changed['groups'] = ['ollama']
            with self.subTest(change=change), patch.object(system, 'transaction', return_value=changed), \
                    self.assertRaises(ValueError):
                fixture.policy(system)
        self.assertIs(system.transaction, original)

    def test_every_guest_phase_refuses_the_host_before_paths_or_commands(self):
        with patch.object(fixture.guest, 'guard', side_effect=ValueError('Not the guest')), \
                patch.object(fixture.guest, 'execute', side_effect=AssertionError('No service command')), \
                patch.object(fixture.vm, 'safe', side_effect=AssertionError('No fixture paths')), \
                patch.object(fixture, 'policy', side_effect=AssertionError('No payload')):
            for phase in fixture.PHASES:
                with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, 'Not the guest'):
                    fixture.check(RUN, phase)

    def test_permissive_guest_refuses_before_fixture_or_payload_access(self):
        with patch.object(fixture.guest, 'guard'), patch.object(fixture.guest, 'execute', return_value='Permissive'), \
                patch.object(fixture.vm, 'safe', side_effect=AssertionError('No fixture paths')), \
                patch.object(fixture, 'policy', side_effect=AssertionError('No payload')):
            for phase in ('apply-root', 'rollback-root', 'verify-root', 'interrupt-root'):
                with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, 'Enforcing'):
                    fixture.check(RUN, phase)

    def test_vm_preview_has_no_export_launch_credentials_or_candidate_and_cli_delegates(self):
        with patch.object(fedora_vm, 'export_index', side_effect=AssertionError('No export')), \
                patch.object(fedora_vm.subprocess, 'Popen', side_effect=AssertionError('No launch')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'ollama-startup']), 0)
        self.assertIn('owned sleep consumer', output.getvalue())
        self.assertIn('no real Ollama runtime', output.getvalue())
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Preview only')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'ollama-startup', '--json']), 0)
        command = json.loads(output.getvalue())['command']
        self.assertEqual(command[-2:], ['--scenario', 'ollama-startup'])
        self.assertNotIn('--candidate', command)


if __name__ == '__main__':
    unittest.main()
