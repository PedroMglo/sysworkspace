"""Tuning proofs preserve literal source ownership and require real restart evidence."""
import base64
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import vm_ollama_tuning as tuning
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system


class OllamaTuningVMTests(unittest.TestCase):
    def test_expected_values_come_from_the_single_declared_dropin(self):
        payload, values = tuning.policy(system)
        self.assertEqual(set(values), tuning.KEYS)
        raw = base64.b64decode(payload['files'][0]['content_b64'])
        self.assertEqual(values, tuning.preferences(raw))
        edited = raw.replace(b'OLLAMA_KEEP_ALIVE=5m', b'OLLAMA_KEEP_ALIVE=7m')
        self.assertNotEqual(raw, edited)
        self.assertEqual(tuning.preferences(edited)['OLLAMA_KEEP_ALIVE'], '7m')

    def test_source_cannot_reset_duplicate_or_expand_other_service_environment(self):
        payload, _ = tuning.policy(system)
        raw = base64.b64decode(payload['files'][0]['content_b64'])
        for candidate in (raw + b'Environment=\n', raw + b'Environment="OLLAMA_HOST=0.0.0.0"\n',
                          raw + b'Environment="OLLAMA_KEEP_ALIVE=9m"\n',
                          raw + b'ExecStart=/usr/bin/other\n', raw.replace(b'5m', b'$PRIVATE'),
                          raw.replace(b'5m', b'%h'), raw.replace(b'5m', b'with space'),
                          raw.replace(b'OLLAMA_KEEP_ALIVE', b'UNREVIEWED'), b''):
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                tuning.preferences(candidate)

    def test_payload_refuses_other_targets_writers_or_actions(self):
        original, _ = tuning.policy(system)
        for kind in ('path', 'owner', 'mode', 'extra-file', 'activation', 'watch'):
            changed = copy.deepcopy(original)
            if kind == 'path':
                changed['files'][0]['path'] = '/etc/another-project.conf'
            elif kind == 'owner':
                changed['files'][0]['owner'] = 'ollama:ollama'
            elif kind == 'mode':
                changed['files'][0]['mode'] = '0666'
            elif kind == 'extra-file':
                changed['files'].append(dict(changed['files'][0]))
            elif kind == 'activation':
                changed['actions'].append(dict(kind='enable', unit='ollama.service'))
            else:
                changed['actions'][1]['watch'] = ['/etc/']
            with self.subTest(kind=kind), patch.object(system, 'transaction', return_value=changed), self.assertRaises(ValueError):
                tuning.policy(system)

    def test_only_selected_public_keys_are_exported_and_ambiguous_metadata_fails(self):
        self.assertEqual(tuning.selected_environment('HOME=/synthetic UNKNOWN=PRIVATE OLLAMA_KEEP_ALIVE=5m'),
                         {'OLLAMA_KEEP_ALIVE': '5m'})
        for text in ('OLLAMA_KEEP_ALIVE=5m OLLAMA_KEEP_ALIVE=7m', 'OLLAMA_KEEP_ALIVE', 'x' * 65537):
            with self.assertRaises(ValueError) as error:
                tuning.selected_environment(text)
            self.assertNotIn('PRIVATE', str(error.exception))

    def test_extra_entrypoint_guard_precedes_service_or_manager_actions(self):
        service = Mock()
        service.guest.guard.side_effect = ValueError('Not a disposable guest')
        operation = Mock()
        with self.assertRaises(ValueError):
            tuning.exercise(service, 'a' * 32, '0.24.0', operation, {}, {})
        service.start_private.assert_not_called()
        operation.assert_not_called()

    def test_native_operation_requires_changed_invocation_and_matching_environment_then_cleans(self):
        service = Mock()
        service.start_private.return_value = 12345
        service.private_pid.return_value = 12346
        operation = Mock(return_value=0)
        with patch.object(tuning, 'environment', side_effect=[{}, {'OLLAMA_KEEP_ALIVE': '5m'}]), \
                patch.object(tuning, 'invocation', side_effect=['a' * 32, 'b' * 32]):
            result = tuning.exercise(service, 'a' * 32, '0.24.0', operation, {}, {'OLLAMA_KEEP_ALIVE': '5m'})
        self.assertTrue(result['native_restart'])
        operation.assert_called_once_with()
        self.assertEqual([c.args[-1] for c in service.wait_api.call_args_list], [12345, 12346])
        service.stop_private.assert_called_once_with()

    def test_failed_operation_unchanged_invocation_or_environment_still_cleans(self):
        for status, invocations, environments in ((1, ['a' * 32], [{}, {}]),
                                                 (0, ['a' * 32, 'a' * 32], [{}, {}]),
                                                 (0, ['a' * 32, 'b' * 32], [{}, {}])):
            service = Mock()
            with patch.object(tuning, 'environment', side_effect=environments), \
                    patch.object(tuning, 'invocation', side_effect=invocations), self.assertRaises(ValueError):
                tuning.exercise(service, 'a' * 32, '0.24.0', Mock(return_value=status), {}, {'OLLAMA_KEEP_ALIVE': '5m'})
            service.stop_private.assert_called_once_with()

    def test_invocation_does_not_accept_missing_zero_or_freeform_identifiers(self):
        service = Mock(UNIT='ollama.service')
        for value in ('', '0' * 32, 'PRIVATE', 'a' * 31, 'a' * 33):
            service.guest.execute.return_value = value
            with self.subTest(value=value), self.assertRaises(ValueError) as error:
                tuning.invocation(service)
            self.assertNotIn('PRIVATE', str(error.exception))
        service.guest.execute.return_value = 'a' * 32 + '\n'
        self.assertEqual(tuning.invocation(service), 'a' * 32)

    def test_inactive_control_checks_apply_and_rollback_and_never_starts_the_unit(self):
        service = Mock(UNIT='ollama.service')
        service.guest.execute.return_value = 'inactive\n'
        root = Mock()
        root.apply.return_value = root.rollback.return_value = 0
        root.last.return_value = {'dir': '/synthetic/backup'}
        self.assertTrue(tuning.exercise_inactive(service, 'a' * 32, root, Mock(), {}))
        commands = [c.args[0] for c in service.guest.execute.call_args_list]
        self.assertEqual(commands.count(['systemctl', 'is-active', 'ollama.service']), 3)
        self.assertFalse(any('start' in c for c in commands))
        root.rollback.assert_called_once()
        service.stop_private.assert_called_once_with()
        for value in ('active', 'failed', 'unknown'):
            service.reset_mock()
            service.guest.execute.return_value = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                tuning.exercise_inactive(service, 'a' * 32, root, Mock(), {})
            service.stop_private.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
