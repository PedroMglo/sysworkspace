"""Docker validation stays in the sandbox, preserves candidates and reports failures."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import docker_config as dc
import workstation as ws


class DockerConfigTests(unittest.TestCase):
    def runner(self, directory, change=None):
        checks = iter((0, 1, 1, 1))
        compositions = 0

        def run(_, argv):
            nonlocal compositions
            self.assertEqual(argv[0], '/usr/bin/dockerd' if '--validate' in argv else '/usr/bin/nvidia-ctk')
            if '--validate' in argv:
                self.assertIn('--config-file=/work/candidate.json', argv)
                return next(checks, 0)
            self.assertEqual(argv[1:], ['runtime', 'configure', '--runtime=docker', '--config=/work/candidate.json'])
            path = directory / 'candidate.json'
            value = json.loads(path.read_text())
            value.setdefault('runtimes', {})['nvidia'] = dict(path='nvidia-container-runtime', runtimeArgs=[])
            compositions += 1
            if change:
                change(value, compositions)
            path.write_text(json.dumps(value, indent=2) + '\n')
            return 0
        return run

    def test_native_process_uses_shared_namespace_policy_and_does_not_export_diagnostics(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            process = subprocess.CompletedProcess([], 1, b'PRIVATE_VALUE', b'PRIVATE_VALUE')
            with patch.object(dc.subprocess, 'run', return_value=process) as invoked:
                self.assertEqual(dc.validate(directory), 1)
            argv = invoked.call_args.args[0]
            self.assertEqual(argv[:len(dc.sandbox(directory))], dc.sandbox(directory))
            self.assertIn('--clearenv', argv)
            self.assertIn('--unshare-all', argv)
            self.assertNotIn('--share-net', argv)
            self.assertEqual(argv[-3:], ['/usr/bin/dockerd', '--validate', '--config-file=/work/candidate.json'])
            self.assertEqual(invoked.call_args.kwargs['stdin'], subprocess.DEVNULL)
            self.assertEqual(invoked.call_args.kwargs['timeout'], 30)

    def test_json_and_file_boundaries_reject_ambiguous_private_or_nonregular_inputs(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'[]', b'PRIVATE_VALUE'):
            with self.subTest(raw=raw), self.assertRaises(ValueError) as raised:
                dc.document(raw)
            self.assertNotIn('PRIVATE_VALUE', str(raised.exception))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / 'candidate'
            target.write_bytes(b'{}')
            link = root / 'link'
            link.symlink_to(target)
            with self.assertRaises((OSError, ValueError)):
                dc.read(link)
            pipe = root / 'pipe'
            os.mkfifo(pipe)
            with self.assertRaises(ValueError):
                dc.read(pipe)
            target.write_bytes(b' ' * (dc.MAX_BYTES + 1))
            with self.assertRaises(ValueError):
                dc.read(target)

    def test_composition_is_idempotent_preserves_other_fields_and_leaves_the_source_unchanged(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'original.json'
            source.write_text('{"log-driver":"local","features":{"buildkit":true}}')
            before = source.read_bytes()
            directory = root / 'work'
            directory.mkdir()
            with patch.object(dc, 'tool_state', return_value={}), patch.object(dc, 'run', self.runner(directory)):
                report, result = dc.exercise(directory, source)
            self.assertTrue(report['passed'])
            self.assertTrue(report['nvidia_idempotent'])
            self.assertEqual(json.loads(result)['features'], {'buildkit': True})
            self.assertEqual(source.read_bytes(), before)
            self.assertEqual([x['accepted'] for x in report['checks']], [True, False, False, False])

    def test_composer_changes_to_other_settings_runtimes_or_second_result_fail(self):
        cases = (
            lambda value, n: value.update({'log-driver': 'none'}),
            lambda value, n: value['runtimes'].pop('fixture-foreign', None),
            lambda value, n: value['runtimes']['nvidia'].update(path='changed-' + str(n)),
        )
        for change in cases:
            with self.subTest(change=change), tempfile.TemporaryDirectory() as temp:
                directory = Path(temp)
                with patch.object(dc, 'tool_state', return_value={}), \
                        patch.object(dc, 'run', self.runner(directory, change)), self.assertRaises(ValueError):
                    dc.exercise(directory)

    def test_source_change_during_validation_is_not_reported_as_current_success(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'source.json'
            source.write_text('{}')
            directory = root / 'work'
            directory.mkdir()

            def change(value, count):
                source.write_text('{"edited":true}')

            with patch.object(dc, 'tool_state', return_value={}), \
                    patch.object(dc, 'run', self.runner(directory, change)), self.assertRaisesRegex(ValueError, 'Source candidate changed'):
                dc.exercise(directory, source)

    def test_failed_or_interrupted_attempt_invalidates_previous_success_without_error_values(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            local = root / 'local'
            local.mkdir()
            report = local / 'docker-config-report.json'
            report.write_text('{"passed":true}')
            for error in (ValueError('PRIVATE_VALUE'), KeyboardInterrupt()):
                with self.subTest(error=type(error).__name__), patch.object(dc, 'ROOT', root), \
                        patch.object(dc, 'exercise', side_effect=error):
                    with self.assertRaises(type(error)):
                        dc.main(['--run'])
                value = json.loads(report.read_text())
                self.assertFalse(value['passed'])
                self.assertFalse(value['composed_candidate_available'])
                self.assertNotIn('PRIVATE_VALUE', report.read_text())
                self.assertEqual(report.stat().st_mode & 0o777, 0o600)

    def test_generated_output_cannot_be_used_as_input_or_overwritten_before_rejection(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            local = root / 'local'
            local.mkdir()
            source = local / 'docker-config-composed.json'
            source.write_text('{"keep":true}')
            with patch.object(dc, 'ROOT', root), self.assertRaises(ValueError):
                dc.main(['--run', '--candidate', str(source)])
            self.assertEqual(source.read_text(), '{"keep":true}')
            self.assertFalse((local / 'docker-config-report.json').exists())

    def test_central_preview_does_not_read_candidate_or_execute_and_rejects_other_environments(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('preview only')):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(ws.main(['test', '--environment', 'docker-config', '--candidate', '/missing.json', '--json']), 0)
            value = json.loads(output.getvalue())
            self.assertFalse(value['execute'])
            self.assertIn('--candidate', value['command'])
            self.assertIn('-I', value['command'])
            with self.assertRaises(ValueError):
                ws.main(['test', '--environment', 'container', '--candidate', '/missing.json', '--json'])


if __name__ == '__main__':
    unittest.main()
