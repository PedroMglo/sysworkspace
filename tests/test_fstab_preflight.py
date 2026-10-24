"""Candidate fstab validation uses libmount before any managed target is written."""
import base64
import contextlib
import hashlib
import io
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


class FstabPreflightTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.calls, self.staged = [], []
        self.result, self.missing, self.failure = 0, False, None
        self.output = io.StringIO()
        self.env = sr.Env(self.root, run=self.run_command, ids=lambda owner: (os.getuid(), os.getgid()), out=self.output)

    def run_command(self, argv, cwd=None, timeout=None):
        self.calls.append(argv)
        result = SimpleNamespace(returncode=0, stdout='', stderr='PRIVATE_STORAGE_ID')
        if argv == ['sh', '-c', 'command -v findmnt'] and self.missing:
            result.returncode = 1
        if argv[0] == 'findmnt':
            self.assertEqual(argv[1:3], ['--verify', '--tab-file'])
            self.assertEqual(timeout, 20)
            if self.failure:
                raise self.failure
            source = Path(argv[3])
            self.assertEqual(stat.S_IMODE(source.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(source.parent.stat().st_mode), 0o700)
            self.staged.append((source, source.read_bytes()))
            result.returncode = self.result
        return result

    def payload(self, target='/etc/fstab'):
        files = []
        for path in ['/etc/fixture-first.conf', target]:
            data = b'PRIVATE_STORAGE_ID\n'
            files.append(dict(path=path, group='fixture', mode='0o644', owner='root:root',
                sha256=hashlib.sha256(data).hexdigest(), content_b64=base64.b64encode(data).decode()))
        return dict(version=2, user='fixture', groups=['fixture'], files=files, actions=[])

    def test_private_candidate_is_checked_without_mounts_writes_or_journals(self):
        errors, desired = sr.preflight(self.env, self.payload())
        self.assertFalse(errors)
        self.assertEqual(self.staged[0][1], desired['/etc/fstab']['data'])
        self.assertFalse(self.staged[0][0].exists())
        self.assertFalse((self.root / 'etc').exists())
        self.assertFalse((self.root / 'var').exists())
        self.assertFalse(any(argv[0] in {'mount', 'umount', 'systemctl'} for argv in self.calls))

    def test_rejection_blocks_all_targets_without_echoing_parser_private_output(self):
        self.result = 1
        with self.assertRaises(sr.StepError):
            sr.apply(self.env, self.payload())
        self.assertFalse((self.root / 'etc').exists())
        self.assertFalse((self.root / 'var/backups').exists())
        self.assertIn('findmnt --verify', self.output.getvalue())
        self.assertNotIn('PRIVATE_STORAGE_ID', self.output.getvalue())

    def test_missing_findmnt_fails_closed_before_staging(self):
        self.missing = True
        with self.assertRaises(sr.StepError):
            sr.apply(self.env, self.payload())
        self.assertFalse(self.staged)
        self.assertIn('comando em falta: findmnt', self.output.getvalue())
        self.assertFalse((self.root / 'etc').exists())

    def test_timeout_or_disappearance_fails_closed_and_removes_temporary_files(self):
        for error in (FileNotFoundError('findmnt'), sr.subprocess.TimeoutExpired(['findmnt'], 20)):
            self.failure = error
            with self.subTest(error=type(error).__name__), self.assertRaises(sr.StepError):
                sr.apply(self.env, self.payload())
        self.assertFalse((self.root / 'etc').exists())

    def test_oversize_candidate_is_rejected_without_starting_a_parser(self):
        self.assertFalse(sr.verify_fstab(self.env, b'x' * (1024 * 1024 + 1)))
        self.assertFalse(self.calls)

    def test_other_targets_do_not_acquire_a_fstab_validator_or_read_native_fstab(self):
        errors, _ = sr.preflight(self.env, self.payload('/etc/fstab.fixture'))
        self.assertFalse(errors)
        self.assertFalse(any('findmnt' in ' '.join(argv) for argv in self.calls))

    def test_plan_uses_the_same_checker_and_reports_failure_without_mounting(self):
        entry = self.payload()['files'][1]
        with patch.object(system, 'MANIFEST', dict(system.MANIFEST, groups={'fixture': {}})), \
                patch.object(system, 'diff', return_value=[]), patch.object(system, 'predict', return_value=[]), \
                patch.object(system, 'last_transaction', return_value=None), patch.object(system, 'files_for', return_value=[entry]), \
                patch.object(system, 'wanted', return_value=b'fixture'), patch.object(sr, 'verify_fstab', return_value=False) as verify, \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(system.plan(['fixture']), 1)
        self.assertEqual(verify.call_args.args[1], b'fixture')
        self.assertIn('FAIL', output.getvalue())
        self.assertIn('sem montagem/reload', output.getvalue())


if __name__ == '__main__':
    unittest.main()
