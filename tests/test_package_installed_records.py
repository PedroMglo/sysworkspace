"""Opaque unrelated RPM versions remain fingerprints, never selectable identities."""
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core.package_execution import expected_records
from workstation_core.package_transactions import identity, rpm_records


class InstalledRecordsTests(unittest.TestCase):
    def query(self, data):
        def run(argv, **kwargs):
            self.assertEqual(argv[0], '/usr/bin/rpm')
            self.assertIn('--noplugins', argv)
            self.assertEqual(kwargs['stdin'], subprocess.DEVNULL)
            return subprocess.CompletedProcess(argv, 0, stdout=data, stderr=b'')
        return rpm_records(run=run)

    def test_unrelated_noncanonical_version_and_public_key_preserved_without_weakening_selection(self):
        opaque = 'unrelated\t0:1.2-preview.1-1.x86_64'
        public = 'gpg-pubkey\t0:deadbeef-12345678.(none)'
        before = self.query(('example\t0:1-1.noarch\n' + opaque + '\n' + public + '\n').encode())
        self.assertEqual(set(before), {'example-0:1-1.noarch', opaque, public})
        rows = [dict(action='Replaced', nevra='example-0:1-1.noarch', path=None),
                dict(action='Upgrade', nevra='example-0:2-1.noarch', path='example.rpm')]
        self.assertEqual(set(expected_records(before, rows)), {'example-0:2-1.noarch', opaque, public})
        with self.assertRaises(ValueError):
            identity('unrelated-0:1.2-preview.1-1.x86_64')

    def test_control_paths_duplicate_and_empty_records_do_not_become_fingerprints(self):
        for raw in (b'', b'bad\t0:1-1.noarch\nbad\t0:1-1.noarch\n',
                    b'bad\t0:1-preview-1./path\n', b'bad\t0:1-preview-1.x86_64\x1b\n',
                    b'bad\t0:1-preview-1.x86_64\textra\n'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                self.query(raw)
