import contextlib
import errno
import io
import json
import os
import socket
from pathlib import Path
import stat
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import check_agent_isolation as isolation


CANARY = Path('/fixture/private-canary')
SOCKET = SimpleNamespace(st_mode=stat.S_IFSOCK)
REGULAR = SimpleNamespace(st_mode=stat.S_IFREG | 0o600, st_uid=1000)


class AgentIsolationTests(unittest.TestCase):
    def setUp(self):
        for target, kwargs in (
            ('os.getresuid', dict(return_value=(2000, 2000, 2000))),
            ('os.getresgid', dict(return_value=(2000, 2000, 2000))),
            ('os.getgroups', dict(return_value=[])),
            ('grp.getgrnam', dict(side_effect=KeyError)),
            ('os.stat', dict(return_value=SOCKET)),
            ('Path.lstat', dict(return_value=REGULAR)),
            ('os.access', dict(return_value=False)),
        ):
            module, name = target.split('.')
            patcher = patch.object(getattr(isolation, module), name, **kwargs)
            self.addCleanup(patcher.stop)
            setattr(self, name + '_mock', patcher.start())

    def test_scoped_report_never_certifies_isolation_or_reads_contents(self):
        with patch.object(isolation.Path, 'open', side_effect=AssertionError('no file reads')), \
                patch('builtins.open', side_effect=AssertionError('no file reads')), \
                patch('socket.socket', side_effect=AssertionError('no sockets contacted')):
            result = isolation.check(CANARY)
        self.assertEqual(result['schema'], 1)
        self.assertEqual(result['preflight'], 'no-current-findings')
        self.assertEqual(result['isolation'], 'not-assessed')
        self.assertTrue(result['complete_in_supported_scope'])
        self.assertEqual(result['canary_state'], 'not-readable-observed')
        self.assertNotIn(str(CANARY), json.dumps(result))
        self.assertTrue(all(call.kwargs == {'effective_ids': True}
                            for call in self.access_mock.call_args_list))

    def test_missing_canary_is_incomplete_not_green(self):
        self.lstat_mock.side_effect = FileNotFoundError
        result = isolation.check(CANARY)
        self.assertEqual(result['preflight'], 'incomplete')
        self.assertIsNone(result['operator_canary_readable'])
        self.assertIn('canary-evidence-incomplete', result['unknown'])
        self.assertFalse(any(call.args[0] == CANARY for call in self.access_mock.call_args_list))

    def test_hidden_canary_is_incomplete(self):
        self.lstat_mock.side_effect = PermissionError
        result = isolation.check(CANARY)
        self.assertEqual(result['preflight'], 'incomplete')
        self.assertEqual(result['canary_state'], 'not-visible')

    def test_symlink_or_device_cannot_be_a_canary(self):
        for mode in (stat.S_IFLNK, stat.S_IFDIR, stat.S_IFIFO, stat.S_IFCHR):
            with self.subTest(mode=mode):
                self.lstat_mock.return_value = SimpleNamespace(st_mode=mode, st_uid=1000)
                result = isolation.check(CANARY)
                self.assertEqual(result['preflight'], 'attention')
                self.assertEqual(result['canary_state'], 'invalid-fixture')
        self.assertFalse(any(call.args[0] == CANARY for call in self.access_mock.call_args_list))

    def test_owned_or_replaceable_canary_is_invalid(self):
        self.lstat_mock.return_value = SimpleNamespace(st_mode=stat.S_IFREG, st_uid=2000)
        self.assertEqual(isolation.check(CANARY)['canary_state'], 'invalid-fixture')
        self.lstat_mock.return_value = REGULAR
        self.access_mock.side_effect = lambda path, mode, **kw: path == CANARY.parent
        self.assertEqual(isolation.check(CANARY)['canary_state'], 'invalid-fixture')
        self.access_mock.side_effect = lambda path, mode, **kw: path == CANARY and mode == os.W_OK
        result = isolation.check(CANARY)
        self.assertEqual(result['canary_state'], 'invalid-fixture')
        self.assertFalse(result['complete_in_supported_scope'])

    def test_readable_canary_is_attention(self):
        self.access_mock.side_effect = lambda path, mode, **kw: path == CANARY and mode == os.R_OK
        result = isolation.check(CANARY)
        self.assertEqual(result['preflight'], 'attention')
        self.assertIn('canary-readable', result['findings'])

    def test_saved_root_and_saved_group_are_findings(self):
        self.getresuid_mock.return_value = (2000, 2000, 0)
        self.getresgid_mock.return_value = (2000, 2000, 42)
        self.getgrnam_mock.side_effect = lambda name: SimpleNamespace(gr_gid=42) if name == 'docker' else SimpleNamespace(gr_gid=123)
        result = isolation.check(CANARY)
        self.assertTrue(result['root_identity'])
        self.assertIn('docker', result['administrative_groups'])
        self.assertEqual(result['preflight'], 'attention')

    def test_known_admin_gid_survives_partial_group_probe(self):
        self.getresgid_mock.return_value = (2000, 0, 2000)
        self.getgroups_mock.side_effect = OSError
        result = isolation.check(CANARY)
        self.assertIn('root', result['administrative_groups'])
        self.assertIn('identity-incomplete', result['unknown'])
        self.assertEqual(result['preflight'], 'attention')

    def test_socket_writable_preserves_finding_when_canary_missing(self):
        self.access_mock.side_effect = lambda path, mode, **kw: path in isolation.ROOTFUL_SOCKETS
        self.lstat_mock.side_effect = FileNotFoundError
        result = isolation.check(CANARY)
        self.assertEqual(result['preflight'], 'attention')
        self.assertIn('rootful-socket-writable', result['findings'])
        self.assertIn('canary-evidence-incomplete', result['unknown'])

    def test_socket_absence_error_and_non_socket_are_not_green(self):
        for error in (FileNotFoundError, PermissionError):
            with self.subTest(error=error):
                self.stat_mock.side_effect = error
                self.assertEqual(isolation.check(CANARY)['preflight'], 'incomplete')
        self.stat_mock.side_effect = None
        self.stat_mock.return_value = REGULAR
        self.assertEqual(isolation.check(CANARY)['preflight'], 'incomplete')

    def test_failed_identity_or_access_probe_is_incomplete(self):
        self.getresuid_mock.side_effect = OSError
        result = isolation.check(CANARY)
        self.assertIsNone(result['root_identity'])
        self.assertEqual(result['preflight'], 'incomplete')
        self.getresuid_mock.side_effect = None
        self.access_mock.side_effect = NotImplementedError
        self.assertEqual(isolation.check(CANARY)['preflight'], 'incomplete')

    def test_cli_exit_codes_and_argument_validation(self):
        for preflight, expected in (('no-current-findings', 0), ('attention', 1), ('incomplete', 2)):
            with self.subTest(preflight=preflight), \
                    patch.object(sys, 'argv', ['check-agent', '--operator-canary', str(CANARY)]), \
                    patch.object(isolation, 'check', return_value={'preflight': preflight}), \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(isolation.main(), expected)
                self.assertEqual(json.loads(output.getvalue())['preflight'], preflight)
        for path in ('relative', '/fixture/../canary'):
            with patch.object(sys, 'argv', ['check-agent', '--operator-canary', path]), \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                isolation.main()
            self.assertEqual(exc.exception.code, 2)


class NativeCanaryTests(unittest.TestCase):
    @unittest.skipUnless(hasattr(socket, 'AF_UNIX'), 'Unix sockets unavailable')
    def test_real_synthetic_socket_is_observed_without_connecting(self):
        try:
            server = socket.socket(socket.AF_UNIX)
        except OSError as exc:
            if exc.errno not in (errno.EPERM, errno.EACCES, errno.EAFNOSUPPORT):
                raise
            self.skipTest(f'Unix socket creation unavailable: {exc.errno}')
        with tempfile.TemporaryDirectory() as folder, server:
            path = Path(folder) / 'fixture.sock'
            try:
                server.bind(str(path))
            except OSError as exc:
                if exc.errno not in (errno.EPERM, errno.EACCES, errno.EAFNOSUPPORT):
                    raise
                self.skipTest(f'Unix socket bind unavailable: {exc.errno}')
            self.assertEqual(isolation.socket_state(path), 'writable')
            self.assertEqual(isolation.socket_state(Path(folder) / 'missing'),
                             'not-visible-or-missing')

    def test_real_fixture_metadata_only_and_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            canary = Path(folder) / 'canary'
            content = b'synthetic fixture; never a secret'
            canary.write_bytes(content)
            before = canary.stat()
            uids = set(os.getresuid())
            state, readable = isolation.canary_state(canary, uids)
            self.assertEqual(state, 'readable')
            self.assertTrue(readable)
            self.assertEqual(isolation.canary_state(Path(folder) / 'missing', uids),
                             ('not-visible-or-missing', None))
            self.assertEqual(canary.read_bytes(), content)
            after = canary.stat()
            self.assertEqual((before.st_mode, before.st_size, before.st_mtime_ns),
                             (after.st_mode, after.st_size, after.st_mtime_ns))


if __name__ == '__main__':
    unittest.main()
