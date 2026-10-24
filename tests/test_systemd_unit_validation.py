"""Opt-in complete service validation and recovery use the existing root manager."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import system_root as sr
from workstation_core import catalog

TARGET = '/etc/systemd/system/ollama.service'


class Crash(BaseException):
    """Abrupt interruption bypasses ordinary exception recovery."""


class SystemdUnitValidationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.calls, self.candidates = [], []
        self.parser_result, self.parser_error = 0, None
        self.output = io.StringIO()
        self.env = sr.Env(self.root, run=self.run_command,
                          ids=lambda owner: (os.getuid(), os.getgid()), out=self.output)
        self.data = system.wanted(TARGET)

    def run_command(self, argv, cwd=None, timeout=None):
        self.calls.append(argv)
        if argv[0] == '/usr/bin/bwrap':
            self.assertEqual(timeout, 30)
            self.assertIn('--unshare-all', argv)
            self.assertIn('--clearenv', argv)
            self.assertIn('--cap-drop', argv)
            self.assertNotIn('--share-net', argv)
            self.assertNotIn('--bind', argv)
            mounts = [argv[i + 1:i + 3] for i, word in enumerate(argv) if word == '--ro-bind']
            self.assertEqual(mounts[0], ['/usr', '/usr'])
            self.assertEqual(len(mounts), 2)
            self.assertEqual(mounts[1][1], '/work')
            self.assertIn('/run', argv)
            self.assertIn('/usr/share', argv)
            self.assertEqual(argv[-6:], ['--', '/usr/bin/systemd-analyze', '--man=no', '--recursive-errors=no',
                                         'verify', '/work/ollama.service'])
            source = Path(mounts[1][0]) / 'ollama.service'
            self.assertEqual(stat.S_IMODE(source.stat().st_mode), 0o600)
            self.candidates.append((source, source.read_bytes()))
            if self.parser_error:
                raise self.parser_error
            return SimpleNamespace(returncode=self.parser_result, stdout='PRIVATE_UNIT_VALUE', stderr='PRIVATE_UNIT_VALUE')
        return SimpleNamespace(returncode=0, stdout='', stderr='')

    def payload(self):
        return system.transaction(['ollama-service'], compile_selinux=False)

    def existing(self):
        path = self.env.p(TARGET)
        path.parent.mkdir(parents=True)
        path.write_bytes(b'PRIVATE_UNIT_VALUE\n')
        path.chmod(0o600)
        return path

    def test_source_is_opt_in_one_file_without_package_account_or_activation_changes(self):
        entry, = system.files_for(['ollama-service'])
        self.assertFalse(system.MANIFEST['groups']['ollama-service']['default'])
        self.assertFalse(entry['capture'])
        self.assertEqual(entry['validation'], 'systemd-unit')
        with patch.object(system, 'unit_exists', return_value=False):
            self.assertEqual(system.selected(['ollama-service']), ['ollama-service'])
        self.assertEqual(self.payload()['actions'], [dict(kind='daemon-reload', group='*', watch=['/etc/systemd/'])])
        self.assertIn(b'ExecStart=/usr/local/bin/ollama serve', self.data)
        self.assertIn(b'User=ollama\nGroup=ollama\n', self.data)
        self.assertIn(b'Environment="PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin"', self.data)
        self.assertNotIn(b'OLLAMA_HOST', self.data)
        self.assertNotIn(b'EnvironmentFile=', self.data)

    def test_validation_uses_private_read_only_candidate_before_any_destination_or_backup(self):
        errors, desired = sr.preflight(self.env, self.payload())
        self.assertEqual(errors, [])
        self.assertEqual(desired[TARGET]['data'], self.data)
        self.assertEqual(self.candidates[0][1], self.data)
        self.assertFalse(self.candidates[0][0].parent.exists())
        self.assertFalse(self.env.p('/etc').exists())
        self.assertFalse(self.env.p(sr.BACKUPS).exists())

    def test_parser_rejection_missing_tool_and_timeout_block_before_writes(self):
        for result, error in [(1, None), (0, FileNotFoundError('PRIVATE_UNIT_VALUE')),
                              (0, sr.subprocess.TimeoutExpired('PRIVATE_UNIT_VALUE', 30))]:
            self.parser_result, self.parser_error = result, error
            with self.subTest(error=type(error).__name__, result=result), self.assertRaises(sr.StepError):
                sr.apply(self.env, self.payload())
            self.assertFalse(self.env.p('/etc').exists())
            self.assertFalse(self.env.p(sr.BACKUPS).exists())
            self.assertFalse(self.candidates[-1][0].parent.exists())
        self.assertNotIn('PRIVATE_UNIT_VALUE', self.output.getvalue())

    def test_invalid_paths_nul_or_oversize_never_invoke_native_parser(self):
        for target in ['/etc/systemd/system/app.service.d/part.conf', '/etc/systemd/user/app.service',
                       '/etc/systemd/system/../app.service', '/etc/elsewhere/app.service',
                       '/etc/systemd/system/-option.service', '/etc/systemd/system/app.socket']:
            with self.subTest(target=target):
                self.assertFalse(sr.verify_systemd_unit(self.env, target, self.data))
        for data in [b'x' * (128 * 1024 + 1), b'\0']:
            self.assertFalse(sr.verify_systemd_unit(self.env, TARGET, data))
        self.assertEqual(self.calls, [])

    def test_unknown_validator_or_wrong_target_fail_in_manifest_and_root_preflight(self):
        for value, target in [('shell', TARGET), (None, TARGET), ('systemd-unit', '/etc/fixture.conf')]:
            payload = self.payload()
            payload['files'][0].update(validation=value, path=target)
            with self.subTest(value=value, target=target):
                errors, desired = sr.preflight(self.env, payload)
                self.assertTrue(errors)
                self.assertFalse(desired)
                manifest = copy.deepcopy(system.MANIFEST)
                entry = next(e for e in manifest['files'] if e['path'] == TARGET)
                entry.update(validation=value, path=target)
                with patch.object(system, 'MANIFEST', manifest), \
                        patch.object(system, 'live', side_effect=AssertionError('No native read')), self.assertRaises(ValueError):
                    system.diff(['ollama-service'])
        self.assertFalse(self.candidates)

    def test_plan_uses_same_validator_and_dry_payload_explicitly_skips_preflight(self):
        with patch.object(system, 'diff', return_value=[]), patch.object(system, 'predict', return_value=[]), \
                patch.object(system, 'last_transaction', return_value=None), \
                patch.object(sr, 'verify_systemd_unit', return_value=False) as verify, \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(system.plan(['ollama-service']), 1)
        self.assertEqual(verify.call_args.args[1:], (TARGET, self.data))
        self.assertIn('sem ativação', output.getvalue())
        with patch.object(sr, 'verify_systemd_unit', side_effect=AssertionError('Preview only')), \
                patch.object(system.subprocess, 'run', side_effect=AssertionError('Preview only')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(system.apply(['ollama-service'], dry=True), 0)
        payload = json.loads(output.getvalue())
        self.assertFalse(payload['preflight_performed'])
        self.assertEqual(payload['files'][0]['validation'], 'systemd-unit')
        self.assertNotIn('content_b64', payload['files'][0])

    def test_capture_is_filtered_before_reading_even_privileged_source(self):
        with patch.object(system, 'live', side_effect=AssertionError('No native read')), \
                patch.object(system, 'read_privileged', return_value={}) as privileged, \
                contextlib.redirect_stdout(io.StringIO()) as output:
            system.capture(['ollama-service'], write=True)
        privileged.assert_called_once_with([])
        self.assertIn('capture=false', output.getvalue())

    def test_apply_idempotence_private_backup_and_rollback_without_starting_service(self):
        path = self.existing()
        self.assertEqual(sr.apply(self.env, self.payload()), 0)
        first = sr.last(self.env)
        backup = self.env.p(first['dir']) / 'files/etc/systemd/system/ollama.service'
        self.assertEqual(path.read_bytes(), self.data)
        self.assertEqual(backup.read_bytes(), b'PRIVATE_UNIT_VALUE\n')
        self.assertEqual(stat.S_IMODE(backup.stat().st_mode), 0o600)
        self.assertNotIn('PRIVATE_UNIT_VALUE', (self.env.p(first['dir']) / 'journal.json').read_text())
        self.assertEqual(sr.apply(self.env, self.payload()), 0)
        latest = json.loads((self.env.p(sr.last(self.env)['dir']) / 'journal.json').read_text())
        self.assertIsNone(latest['files'][0]['change'])
        self.assertEqual(sr.rollback(self.env, first['dir']), 0)
        self.assertEqual(path.read_bytes(), backup.read_bytes())
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertTrue(any(cmd == ['systemctl', 'daemon-reload'] for cmd in self.calls))
        self.assertFalse(any(cmd[0] == 'systemctl' and any(a in cmd for a in ['start', 'restart', 'enable', 'stop']) for cmd in self.calls))

    def test_interruption_recovers_and_later_edits_are_preserved(self):
        path = self.existing()
        with patch.object(sr.Transaction, 'apply_actions', side_effect=Crash), self.assertRaises(Crash):
            sr.apply(self.env, self.payload())
        self.assertEqual(path.read_bytes(), self.data)
        self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(path.read_bytes(), b'PRIVATE_UNIT_VALUE\n')
        self.assertEqual(sr.apply(self.env, self.payload()), 0)
        path.write_bytes(b'later external edit\n')
        self.assertEqual(sr.rollback(self.env), 0)
        self.assertEqual(path.read_bytes(), b'later external edit\n')
        journal = json.loads((self.env.p(sr.last(self.env)['dir']) / 'journal.json').read_text())
        self.assertEqual(journal['files'][0]['status'], 'kept')

    def test_catalog_maps_new_source_without_claiming_runtime_or_activation_adoption(self):
        real = catalog.read
        def file_only(root, name):
            data = real(root, name)
            if name == 'system':
                data['groups']['ollama-startup'].pop('enable')
            return data
        # Keep the base-fragment contract separate from the chosen startup group.
        with patch.object(catalog, 'read', side_effect=file_only):
            data = catalog.build()
        resource = catalog.resolve(data, 'system:' + TARGET)
        self.assertEqual(resource['manager'], 'system')
        self.assertTrue(resource['declarative'])
        self.assertEqual(resource['desired']['validation'], 'systemd-unit')
        self.assertIn(resource['id'], catalog.members(data, 'component:ollama'))
        unit = catalog.resolve(data, 'service:system:ollama.service')
        self.assertEqual(unit['responsibilities']['activation']['declared'], [])
        self.assertIn('recipe:domains/services/recipes/ollama-release.json', catalog.members(data, 'component:ollama'))

    def test_legacy_payload_without_validator_preserves_its_existing_contract(self):
        payload = self.payload()
        payload['files'][0].pop('validation')
        with patch.object(sr, 'verify_systemd_unit', side_effect=AssertionError('Legacy contract')):
            errors, desired = sr.preflight(self.env, payload)
        self.assertFalse(errors)
        self.assertEqual(desired[TARGET]['data'], self.data)


if __name__ == '__main__':
    unittest.main()
