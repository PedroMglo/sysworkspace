"""Opt-in daemon source, private preflight and legacy transaction recovery."""
import base64
import contextlib
import hashlib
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

TARGET = '/etc/docker/daemon.json'


class Crash(BaseException):
    """Abrupt interruption bypasses the ordinary exception rollback."""


class DockerDaemonTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.calls, self.staged = [], []
        self.result, self.failure = 0, None
        self.output = io.StringIO()
        self.env = sr.Env(self.root, run=self.run_command,
                          ids=lambda owner: (os.getuid(), os.getgid()), out=self.output)
        self.data = system.wanted(TARGET)

    def run_command(self, argv, cwd=None, timeout=None):
        self.calls.append(argv)
        if argv[0] == '/usr/bin/bwrap':
            self.assertEqual(timeout, 30)
            self.assertEqual(argv[-4:], ['--', '/usr/bin/dockerd', '--validate', '--config-file=/work/daemon.json'])
            self.assertIn('--unshare-all', argv)
            self.assertIn('--clearenv', argv)
            self.assertNotIn('--bind', argv)
            self.assertNotIn('--share-net', argv)
            mounts = [argv[i + 1:i + 3] for i, word in enumerate(argv) if word == '--ro-bind']
            self.assertEqual(mounts[0], ['/usr', '/usr'])
            self.assertEqual(len(mounts), 2)
            self.assertEqual(mounts[1][1], '/work')
            source = Path(mounts[1][0]) / 'daemon.json'
            self.assertEqual(stat.S_IMODE(source.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(source.parent.stat().st_mode), 0o700)
            self.staged.append((source, source.read_bytes()))
            if self.failure:
                raise self.failure
            return SimpleNamespace(returncode=self.result, stdout='PRIVATE_PROXY', stderr='PRIVATE_PROXY')
        self.assertTrue(argv[:2] == ['sh', '-c'] or argv[0] == 'restorecon', argv)
        return SimpleNamespace(returncode=0, stdout='', stderr='')

    def payload(self, data=None, target=TARGET):
        data = self.data if data is None else data
        return dict(version=2, user='fixture', groups=['docker-daemon'], files=[dict(
            path=target, group='docker-daemon', mode='0o644', owner='root:root',
            sha256=hashlib.sha256(data).hexdigest(), content_b64=base64.b64encode(data).decode())],
            actions=system.actions_for(['docker-daemon'], compile_selinux=False))

    def journal(self):
        last = sr.last(self.env)
        return last, json.loads((self.env.p(last['dir']) / 'journal.json').read_text())

    def existing(self):
        path = self.env.p(TARGET)
        path.parent.mkdir(parents=True)
        path.write_bytes(b'{"labels":["PRIVATE_PROXY"]}\n')
        path.chmod(0o600)
        return path

    def test_source_is_explicit_full_file_without_activation_or_a_second_writer(self):
        self.assertFalse(system.MANIFEST['groups']['docker-daemon']['default'])
        entry, = system.files_for(['docker-daemon'])
        self.assertFalse(entry['capture'])
        self.assertEqual(entry['source'], 'domains/containers/files/etc/docker/daemon.json')
        self.assertEqual(entry['owner'], 'root:root')
        document = json.loads(self.data)
        self.assertEqual(set(document), {'log-driver', 'log-opts', 'features', 'runtimes'})
        self.assertEqual(document['log-opts'], {'max-size': '50m', 'max-file': '3'})
        self.assertNotIn('default-runtime', document)
        with patch.object(system, 'unit_exists', return_value=True):
            self.assertNotIn('docker-daemon', system.selected(None))
        self.assertEqual(self.payload()['actions'],
                         [dict(kind='daemon-reload', group='*', watch=['/etc/systemd/'])])

    def test_preflight_has_only_private_read_only_candidate_and_no_target_writes(self):
        errors, desired = sr.preflight(self.env, self.payload())
        self.assertFalse(errors)
        self.assertEqual(self.staged[0][1], desired[TARGET]['data'])
        self.assertFalse(self.staged[0][0].exists())
        self.assertFalse(self.env.p('/etc').exists())
        self.assertFalse(self.env.p('/var').exists())

    def test_parser_failure_unavailability_and_timeout_block_before_backups(self):
        cases = [(1, None), (0, FileNotFoundError('PRIVATE_PROXY')),
                 (0, sr.subprocess.TimeoutExpired(['PRIVATE_PROXY'], 30))]
        for result, failure in cases:
            self.result, self.failure = result, failure
            with self.subTest(failure=type(failure).__name__, result=result), self.assertRaises(sr.StepError):
                sr.apply(self.env, self.payload())
            self.assertFalse(self.env.p('/etc').exists())
            self.assertFalse(self.env.p('/var/backups').exists())
            self.assertFalse(self.staged[-1][0].exists())
        self.assertIn('dockerd --validate/Bubblewrap', self.output.getvalue())
        self.assertNotIn('PRIVATE_PROXY', self.output.getvalue())

    def test_ambiguous_non_object_non_finite_and_oversize_inputs_never_start_parser(self):
        for data in (b'{"x":1,"x":2}', b'{"x":{"y":1,"y":2}}', b'{"x":NaN}',
                     b'{"x":Infinity}', b'[]', b'null', b'\xff', b'x' * (128 * 1024 + 1)):
            with self.subTest(data=data[:24]):
                self.assertFalse(sr.verify_docker_config(self.env, data))
        self.assertFalse(self.calls)

    def test_other_targets_do_not_acquire_a_docker_validator(self):
        errors, _ = sr.preflight(self.env, self.payload(target='/etc/docker/daemon.json.fixture'))
        self.assertFalse(errors)
        self.assertFalse(self.staged)

    def test_plan_validates_same_bytes_and_dry_preview_explicitly_skips_preflight(self):
        entry, = system.files_for(['docker-daemon'])
        with patch.object(system, 'diff', return_value=[]), patch.object(system, 'predict', return_value=[]), \
                patch.object(system, 'last_transaction', return_value=None), \
                patch.object(sr, 'verify_docker_config', return_value=False) as verify, \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(system.plan(['docker-daemon']), 1)
            self.assertEqual(verify.call_args.args[1], self.data)
            self.assertIn('FAIL', output.getvalue())
            self.assertIn('sem daemon/API', output.getvalue())
            self.assertEqual(entry['path'], TARGET)
        with patch.object(sr, 'verify_docker_config', side_effect=AssertionError('preview only')), \
                patch.object(system.subprocess, 'run', side_effect=AssertionError('preview only')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(system.apply(['docker-daemon'], dry=True), 0)
        payload = json.loads(output.getvalue())
        self.assertFalse(payload['preflight_performed'])
        self.assertNotIn('content_b64', payload['files'][0])

    def test_capture_policy_filters_before_any_live_or_privileged_read(self):
        blocked, = system.files_for(['docker-daemon'])
        normal = dict(path='/etc/fixture.conf', group='fixture', mode='0o644')
        destination = self.root / 'source.conf'
        destination.write_bytes(b'old')
        with patch.object(system, 'files_for', return_value=[blocked, normal]), \
                patch.object(system, 'live', return_value=PermissionError) as live, \
                patch.object(system, 'read_privileged', return_value={normal['path']: b'reviewed'}) as privileged, \
                patch.object(system, 'compare_file', return_value=('UPDATE', normal, b'reviewed')) as compare, \
                patch.object(system, 'repo_file', return_value=destination), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            system.capture(['docker-daemon', 'fixture'], write=True)
        self.assertEqual([call.args[0] for call in live.call_args_list], [normal['path']])
        privileged.assert_called_once_with([normal['path']])
        self.assertEqual(compare.call_args.args[0], normal)
        self.assertEqual(destination.read_bytes(), b'reviewed')
        self.assertIn('capture=false', output.getvalue())

    def test_invalid_capture_policy_fails_before_reads(self):
        for value in ('false', None, 0):
            with patch.object(system, 'files_for', return_value=[dict(path=TARGET, capture=value)]), \
                    patch.object(system, 'live', side_effect=AssertionError('no read')), \
                    self.subTest(value=value), self.assertRaises(ValueError):
                system.capture(['fixture'], write=True)

    def test_isolated_apply_idempotence_backup_and_rollback_preserve_old_bytes_and_mode(self):
        path = self.existing()
        self.assertEqual(sr.apply(self.env, self.payload()), 0)
        first, journal = self.journal()
        self.assertEqual(path.read_bytes(), self.data)
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o644)
        backup = self.env.p(first['dir']) / 'files/etc/docker/daemon.json'
        self.assertEqual(backup.read_bytes(), b'{"labels":["PRIVATE_PROXY"]}\n')
        self.assertEqual(stat.S_IMODE(backup.stat().st_mode), 0o600)
        self.assertNotIn('PRIVATE_PROXY', json.dumps(journal))
        self.assertNotIn('content_b64', json.dumps(journal))
        self.assertEqual(sr.apply(self.env, self.payload()), 0)
        self.assertIsNone(self.journal()[1]['files'][0]['change'])
        self.assertEqual(sr.rollback(self.env, first['dir']), 0)
        self.assertEqual(path.read_bytes(), backup.read_bytes())
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertFalse(any(cmd[0] in ('systemctl', 'docker', 'nvidia-ctk') for cmd in self.calls))

    def test_interruption_recovers_with_legacy_journal_without_runtime_actions(self):
        path = self.existing()
        with patch.object(sr.Transaction, 'apply_actions', side_effect=Crash), self.assertRaises(Crash):
            sr.apply(self.env, self.payload())
        self.assertIn(sr.last(self.env)['status'], system.INTERRUPTED)
        self.assertEqual(path.read_bytes(), self.data)
        self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(sr.last(self.env)['status'], 'recovered')
        self.assertEqual(path.read_bytes(), b'{"labels":["PRIVATE_PROXY"]}\n')
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_rollback_preserves_foreign_edit_and_reports_kept(self):
        path = self.existing()
        self.assertEqual(sr.apply(self.env, self.payload()), 0)
        path.write_bytes(b'{"labels":["new-private-preference"]}\n')
        self.assertEqual(sr.rollback(self.env), 0)
        self.assertIn(b'new-private-preference', path.read_bytes())
        self.assertEqual(self.journal()[1]['files'][0]['status'], 'kept')


if __name__ == '__main__':
    unittest.main()
