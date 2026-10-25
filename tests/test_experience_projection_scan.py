"""Batching reduces scanner starts, preserving policy and file boundaries."""
from pathlib import Path
import stat
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import security_setup
from workstation_core.experience.operations import scan_projections


class ProjectionScanTests(unittest.TestCase):
    def test_one_scanner_gets_separate_private_neutral_files_and_no_original_paths(self):
        observed = []
        def scanner(argv, **kwargs):
            self.assertEqual(argv[1], 'dir')
            folder = Path(argv[2])
            self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700)
            files = sorted(folder.iterdir())
            self.assertEqual([p.name for p in files], ['input-00.txt', 'input-01.txt'])
            self.assertTrue(all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in files))
            observed.extend(p.read_text() for p in files)
            return subprocess.CompletedProcess(argv, 0)
        with patch.object(security_setup, 'checked_binary', return_value='/fixture/scanner'), \
                patch('subprocess.run', side_effect=scanner) as run:
            scan_projections([('domains/desktop/first', 'first\n'), ('domains/desktop/second', 'second\n'),
                              ('domains/desktop/first', 'first\n')])
        self.assertEqual(observed, ['first\n', 'second\n'])
        self.assertEqual(run.call_count, 1)

    def test_policy_is_checked_for_every_original_name_before_any_files_are_exported(self):
        with patch('tempfile.TemporaryDirectory', side_effect=AssertionError('Private projection exported')):
            with self.assertRaisesRegex(ValueError, 'proibido'):
                scan_projections([('safe', 'first'), ('.ssh/private', 'second')])

    def test_pinned_scanner_detects_synthetic_secret_in_second_fragment(self):
        try:
            security_setup.checked_binary('gitleaks')
        except ValueError:
            self.skipTest('Pinned scanner not installed; terminal CI supplies it')
        synthetic = 'ghp_' + ''.join(chr(65 + (i * 7) % 26) for i in range(36))
        with self.assertRaisesRegex(ValueError, 'segredos recusou'):
            scan_projections([('source-one', 'ordinary preference\n'), ('source-two', 'credential=' + synthetic + '\n')])
