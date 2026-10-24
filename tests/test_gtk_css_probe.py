"""A missing GTK import is distinct from an unavailable or malformed native probe."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import gtk_css_probe as probe


class GtkCssProbeTests(unittest.TestCase):
    def test_unknown_library_version_is_rejected_before_process_launch(self):
        with patch.object(probe.subprocess, 'run', side_effect=AssertionError('No process')):
            with self.assertRaises(ValueError):
                probe.check(Path('/fixture'), 'unknown')

    def test_dependency_or_response_failure_is_never_evidence_of_missing_import(self):
        cases = [(1, ''), (1, 'not JSON'), (0, json.dumps(dict(gtk_version='4.0', errors=True, warnings=0))),
                 (1, json.dumps(dict(gtk_version='4.0', errors=0, warnings=0)))]
        with tempfile.TemporaryDirectory() as temporary:
            for code, output in cases:
                result = probe.subprocess.CompletedProcess([], code, output, 'private diagnostic')
                with self.subTest(code=code, output=output), patch.object(probe.subprocess, 'run', return_value=result):
                    with self.assertRaisesRegex(ValueError, 'unavailable or unsupported'):
                        probe.check(Path(temporary), '4.0', expect_invalid=True)

    def test_valid_and_invalid_loads_use_the_native_parser_only_in_the_fixed_sandbox(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            for invalid in (False, True):
                result = probe.subprocess.CompletedProcess([], int(invalid),
                    json.dumps(dict(gtk_version='4.0', errors=int(invalid), warnings=2)), '')
                with patch.object(probe.subprocess, 'run', return_value=result) as run:
                    report = probe.check(directory, '4.0', expect_invalid=invalid)
                command = run.call_args.args[0]
                self.assertIn('--unshare-all', command)
                self.assertIn('--clearenv', command)
                self.assertIn('/usr/bin/python3', command)
                self.assertIn('-I', command)
                self.assertEqual(command[-1], '/work/account/.config/gtk-4.0/gtk.css')
                self.assertEqual(report['expected_invalid'], invalid)
                self.assertEqual(report['warnings'], 2)
                with patch.object(probe.subprocess, 'run', return_value=result):
                    with self.assertRaisesRegex(ValueError, 'expectation'):
                        probe.check(directory, '4.0', expect_invalid=not invalid)


if __name__ == '__main__':
    unittest.main()
