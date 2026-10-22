"""Use the native rule parser before any privileged destination is changed."""
import base64
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system_root as sr
import system

TARGET = '/etc/udev/rules.d/80-fixture.rules'


def file_entry(path, data):
    return dict(path=path, group='test', mode='0o644', owner='root:root',
                sha256=hashlib.sha256(data).hexdigest(), content_b64=base64.b64encode(data).decode())


class UdevPreflightTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.calls, self.staged = [], []
        self.verify_rc, self.missing, self.disappeared, self.timeout = 0, False, False, False
        self.output = io.StringIO()
        self.env = sr.Env(self.root, run=self.run_command,
                          ids=lambda owner: (os.getuid(), os.getgid()), out=self.output)

    def run_command(self, command, cwd=None, timeout=None):
        self.calls.append(command)
        result = SimpleNamespace(returncode=0, stdout='', stderr='')
        if command == ['sh', '-c', 'command -v udevadm'] and self.missing:
            result.returncode = 1
        if command[:2] == ['udevadm', 'verify']:
            self.assertEqual(timeout, 20)
            if self.timeout:
                raise sr.subprocess.TimeoutExpired(command, timeout)
            if self.disappeared:
                raise FileNotFoundError('udevadm')
            source = Path(command[-1])
            self.assertEqual(source.name, Path(TARGET).name)
            self.assertEqual(stat.S_IMODE(source.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(source.parent.stat().st_mode), 0o700)
            self.staged.append((source, source.read_bytes()))
            result.returncode = self.verify_rc
            result.stderr = 'PRIVATE_RULE_VALUE'
        return result

    def payload(self, data=b'SUBSYSTEM=="input", TAG+="uaccess"\n'):
        return dict(version=2, user='fixture', groups=['test'],
                    files=[file_entry('/etc/app/first.conf', b'first'), file_entry(TARGET, data)], actions=[])

    def test_valid_staged_bytes_are_verified_without_destinations_journals_or_device_commands(self):
        payload = self.payload()
        errors, desired = sr.preflight(self.env, payload)
        self.assertEqual(errors, [])
        self.assertIn(TARGET, desired)
        self.assertEqual(self.staged[0][1], base64.b64decode(payload['files'][1]['content_b64']))
        self.assertFalse(self.staged[0][0].exists())
        self.assertFalse((self.root / 'etc').exists())
        self.assertFalse((self.root / 'var').exists())
        command, = [c for c in self.calls if c[0] == 'udevadm']
        self.assertEqual(command[1:-1], ['verify', '--resolve-names=early', '--no-summary', '--'])

    def test_rejected_rules_block_every_target_before_backup_and_do_not_echo_contents(self):
        self.verify_rc = 1
        with self.assertRaises(sr.StepError):
            sr.apply(self.env, self.payload(b'PRIVATE_RULE_VALUE'))
        self.assertFalse((self.root / 'etc').exists())
        self.assertFalse((self.root / 'var/backups').exists())
        self.assertIn('udevadm verify', self.output.getvalue())
        self.assertNotIn('PRIVATE_RULE_VALUE', self.output.getvalue())

    def test_missing_validator_blocks_before_staging_or_mutation(self):
        self.missing = True
        with self.assertRaises(sr.StepError):
            sr.apply(self.env, self.payload())
        self.assertFalse(self.staged)
        self.assertIn('comando em falta: udevadm', self.output.getvalue())
        self.assertFalse((self.root / 'etc').exists())

    def test_validator_disappearing_after_lookup_fails_closed(self):
        self.disappeared = True
        errors, _ = sr.preflight(self.env, self.payload())
        self.assertTrue(any('udevadm verify' in error for error in errors))
        self.assertFalse((self.root / 'etc').exists())

    def test_validator_timeout_blocks_before_managed_targets(self):
        self.timeout = True
        with self.assertRaises(sr.StepError):
            sr.apply(self.env, self.payload())
        self.assertFalse((self.root / 'etc').exists())
        self.assertIn('udevadm verify', self.output.getvalue())

    def test_plan_reports_validation_failure_and_uses_the_same_bounded_checker(self):
        groups = ['peripheral-rules']
        with mock.patch.object(system, 'diff', return_value=[]), mock.patch.object(
                system, 'predict', return_value=[]), mock.patch.object(system, 'last_transaction', return_value=None), mock.patch.object(
                sr, 'verify_udev_rule', return_value=False) as validate, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(system.plan(groups), 1)
        self.assertEqual(validate.call_count, len(system.files_for(groups)))
        self.assertIn('FAIL', output.getvalue())
        for call in validate.call_args_list:
            self.assertEqual(call.args[2], system.wanted(call.args[1]))

    def test_payload_dry_run_explicitly_does_not_claim_preflight(self):
        with mock.patch.object(sr, 'verify_udev_rule', side_effect=AssertionError('No validation in metadata-only dry run')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(system.apply(['peripheral-rules'], dry=True), 0)
        payload = json.loads(output.getvalue())
        self.assertFalse(payload['preflight_performed'])
        self.assertTrue(all('content_b64' not in entry for entry in payload['files']))

    def test_other_directories_and_non_rule_suffixes_do_not_acquire_udev_validation(self):
        files = [file_entry(path, b'not a udev rule') for path in (
            '/etc/NetworkManager/fixture.rules', '/etc/udev/rules.d/80-fixture.rules.bak')]
        payload = dict(version=2, user='fixture', groups=['test'], files=files, actions=[])
        errors, _ = sr.preflight(self.env, payload)
        self.assertEqual(errors, [])
        self.assertFalse(any('udevadm' in ' '.join(c) for c in self.calls))

    @unittest.skipUnless(shutil.which('udevadm'), 'native udevadm unavailable')
    def test_native_parser_rejects_bad_rules_without_executing_run(self):
        marker = self.root / 'must-not-execute'
        native = sr.Env(self.root)
        data = ('SUBSYSTEM=="input", PROGRAM=="/usr/bin/touch ' + str(marker)
                + '", IMPORT{program}="/usr/bin/touch ' + str(marker)
                + '", RUN+="/usr/bin/touch ' + str(marker) + '"\n').encode()
        self.assertTrue(sr.verify_udev_rule(native, TARGET, data))
        self.assertFalse(marker.exists())
        self.assertFalse(sr.verify_udev_rule(native, TARGET, b'NOT_A_UDEV_KEY="invalid"\n'))
        self.assertFalse(marker.exists())


if __name__ == '__main__':
    unittest.main()
