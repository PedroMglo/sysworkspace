"""One opt-in host permission source; no device, mount or guest operations."""
import contextlib
import grp
import importlib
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
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
system = importlib.import_module('system')
sr = importlib.import_module('system_root')
catalog = importlib.import_module('workstation_core.catalog')
coverage = importlib.import_module('workstation_core.coverage')

TARGET = '/etc/udev/rules.d/99-sandisk-extreme-libvirt.rules'
GROUP = 'libvirt-usb-access'


class Crash(BaseException):
    """Model process loss after publication, before ordinary exception handling."""


class LibvirtUSBTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.calls, self.validated = [], []
        self.validation_rc = 0
        self.env = sr.Env(self.root, run=self.run_command,
                          ids=lambda _owner: (os.getuid(), os.getgid()), out=io.StringIO())
        self.payload = system.transaction([GROUP], compile_selinux=False)
        self.data = system.wanted(TARGET)

    def run_command(self, command, cwd=None, timeout=None):
        self.calls.append(command)
        self.assertTrue(command[0] in ('sh', 'udevadm', 'restorecon'), command)
        if command[0] == 'udevadm':
            self.assertEqual(command[1:-1], ['verify', '--resolve-names=early', '--no-summary', '--'])
            self.assertEqual(timeout, 20)
            candidate = Path(command[-1])
            self.assertEqual(candidate.name, Path(TARGET).name)
            self.assertEqual(stat.S_IMODE(candidate.stat().st_mode), 0o600)
            self.validated.append(candidate.read_bytes())
            return SimpleNamespace(returncode=self.validation_rc, stdout='', stderr='PRIVATE_RULE')
        return SimpleNamespace(returncode=0, stdout='', stderr='')

    def existing(self):
        target = self.env.p(TARGET)
        target.parent.mkdir(parents=True)
        target.write_bytes(b'# previous local policy\n')
        target.chmod(0o600)
        return target

    def test_opt_in_catalog_paths_use_one_writer_and_no_device_actions(self):
        self.assertFalse(system.MANIFEST['groups'][GROUP]['default'])
        with patch.object(system, 'unit_exists', return_value=True):
            self.assertNotIn(GROUP, system.selected(None))
        entry, = system.files_for([GROUP])
        self.assertFalse(entry['capture'])
        self.assertEqual(entry['owner'], 'root:root')
        self.assertEqual(self.payload['actions'], [dict(kind='daemon-reload', group='*', watch=['/etc/systemd/'])])
        data = catalog.build(ROOT)
        mapping = coverage.paths(ROOT, data, resource=GROUP)
        row, = mapping['resources']
        self.assertEqual(row['source'], 'domains/containers/files' + TARGET)
        self.assertEqual(row['target'], TARGET)
        self.assertEqual(row['manager'], 'system')
        self.assertFalse(mapping['reconstruction_sources'])
        self.assertFalse(mapping['external_locations'])
        self.assertEqual(catalog.resolve(data, 'system:' + TARGET)['classification'], 'MANAGED')
        self.assertIn('component:' + GROUP, catalog.members(data, 'component:libvirt-host'))
        self.assertNotIn('component:optional-ssd', catalog.members(data, 'component:' + GROUP))
        with patch.object(system, 'live', side_effect=AssertionError('capture must not read target')), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(system.capture([GROUP], write=True), None)

    def test_rejected_parser_blocks_before_target_and_backup_without_rule_output(self):
        self.validation_rc = 1
        with self.assertRaises(sr.StepError):
            sr.apply(self.env, self.payload)
        self.assertFalse(self.env.p('/etc').exists())
        self.assertFalse(self.env.p('/var/backups').exists())
        self.assertEqual(self.validated, [self.data])
        self.assertNotIn('PRIVATE_RULE', self.env.out.getvalue())

    def test_isolated_apply_idempotence_and_exact_transaction_rollback(self):
        target = self.existing()
        self.assertEqual(sr.apply(self.env, self.payload), 0)
        first = sr.last(self.env)
        backup = self.env.p(first['dir']) / ('files' + TARGET)
        self.assertEqual(backup.read_bytes(), b'# previous local policy\n')
        self.assertEqual(stat.S_IMODE(backup.stat().st_mode), 0o600)
        self.assertEqual(target.read_bytes(), self.data)
        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o644)
        self.assertEqual(sr.apply(self.env, self.payload), 0)
        last = sr.last(self.env)
        journal = json.loads((self.env.p(last['dir']) / 'journal.json').read_text())
        self.assertIsNone(journal['files'][0]['change'])
        self.assertEqual(sr.rollback(self.env, first['dir']), 0)
        self.assertEqual(target.read_bytes(), b'# previous local policy\n')
        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
        self.assertFalse(any(cmd[0] in ('systemctl', 'mount', 'virsh') for cmd in self.calls))

    def test_interruption_recovers_and_later_policy_is_preserved(self):
        target = self.existing()
        with patch.object(sr.Transaction, 'apply_actions', side_effect=Crash), self.assertRaises(Crash):
            sr.apply(self.env, self.payload)
        self.assertEqual(target.read_bytes(), self.data)
        self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(target.read_bytes(), b'# previous local policy\n')
        self.assertEqual(sr.apply(self.env, self.payload), 0)
        target.write_bytes(b'# independently reviewed replacement\n')
        self.assertEqual(sr.rollback(self.env), 0)
        self.assertEqual(target.read_bytes(), b'# independently reviewed replacement\n')
        journal = json.loads((self.env.p(sr.last(self.env)['dir']) / 'journal.json').read_text())
        self.assertEqual(journal['files'][0]['status'], 'kept')

    @unittest.skipUnless(shutil.which('udevadm'), 'native parser unavailable')
    def test_native_parser_checks_selected_rule_without_device_or_guest_access(self):
        try:
            grp.getgrnam('libvirt')
            group_exists = True
        except KeyError:
            group_exists = False
        self.assertEqual(sr.verify_udev_rule(sr.Env(self.root), TARGET, self.data), group_exists)
        self.assertFalse(self.env.p('/etc').exists())


if __name__ == '__main__':
    unittest.main()
