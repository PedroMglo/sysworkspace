"""SSH generator proofs must preserve host boundaries and omit private inputs."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_guest
import vm_ssh_generator as fixture
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws


class SshGeneratorVmTests(unittest.TestCase):
    def test_plan_is_one_guarded_boot_and_cli_does_not_run_it_during_preview(self):
        with patch.object(fedora_vm.vm, 'run', side_effect=AssertionError('No native process')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'ssh-generator']), 0)
        plan = json.loads(output.getvalue())
        self.assertFalse(plan['execute'])
        self.assertEqual(plan['boots'], 1)
        self.assertEqual([p['name'] for p in plan['scenario_package_artifacts']], ['bubblewrap'])
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'ssh-generator', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'ssh-generator'])

    def test_every_phase_refuses_host_before_file_access_or_generator_execution(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-the-disposable-guest')), \
                patch.object(vm_guest, 'execute', side_effect=AssertionError('No process')), \
                patch.object(fixture, 'public_file', side_effect=AssertionError('No read')), \
                patch.object(fixture, 'generate', side_effect=AssertionError('No generator')):
            for phase in fixture.PHASES:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    fixture.check('a' * 32, phase)
        with patch.object(vm_guest, 'guard'), patch.object(vm_guest, 'execute', return_value='Permissive\n'), \
                patch.object(fixture, 'rpm_digest', side_effect=AssertionError('No RPM read')), self.assertRaises(ValueError):
            fixture.check('a' * 32, 'verify-root')

    def test_closed_socket_reader_rejects_private_or_ambiguous_endpoints_without_echo(self):
        public = b'[Unit]\nDescription=fixture\n[Socket]\nListenStream=/run/ssh-unix-local/socket\nAccept=yes\n'
        self.assertEqual(fixture.socket_input(public), fixture.LOCAL)
        for value in (public.replace(b'/run/ssh-unix-local/socket', b'PRIVATE_ENDPOINT'),
                      public.replace(b'Accept=yes', b'Accept=no'), public + b'ListenStream=/private\n',
                      public + b'\0', b'x' * (64 * 1024 + 1), b'\xff', b'[Socket]\n'):
            with self.subTest(size=len(value)), self.assertRaises(ValueError) as error:
                fixture.socket_input(value)
            self.assertNotIn('PRIVATE_ENDPOINT', str(error.exception))

    def test_sandbox_has_private_credentials_only_and_never_binds_manager_home_or_network(self):
        def run(argv, **kwargs):
            self.assertEqual(argv[0], '/usr/bin/bwrap')
            self.assertIn('--unshare-all', argv)
            self.assertIn('--clearenv', argv)
            self.assertIn('--cap-drop', argv)
            self.assertNotIn('--share-net', argv)
            self.assertEqual(kwargs['timeout'], 20)
            self.assertEqual(kwargs['stdin'], subprocess.DEVNULL)
            writable = [argv[i + 1:i + 3] for i, word in enumerate(argv) if word == '--bind']
            readonly = [argv[i + 1:i + 3] for i, word in enumerate(argv) if word == '--ro-bind']
            self.assertEqual([value[1] for value in writable], ['/output'])
            self.assertEqual([value[1] for value in readonly], ['/usr', '/credentials'])
            self.private = Path(writable[0][0]).parent
            credential = Path(readonly[1][0]) / 'ssh.listen'
            self.assertEqual(credential.read_text(), fixture.EXTRA + '\n')
            return SimpleNamespace(returncode=0, stdout=b'', stderr=b'')
        with patch.object(fixture.subprocess, 'run', side_effect=run):
            result = fixture.generate('systemd.ssh_auto=0', fixture.EXTRA)
        self.assertFalse(result['fixture_sockets_activated'])
        self.assertEqual(result['sockets'], {})
        self.assertFalse(self.private.exists())

    def test_timeout_and_rejection_clean_temporary_inputs_without_raw_output(self):
        for error, result in [(subprocess.TimeoutExpired('PRIVATE_VALUE', 20), None),
                              (None, SimpleNamespace(returncode=1, stdout=b'PRIVATE_VALUE', stderr=b'PRIVATE_VALUE'))]:
            with self.subTest(error=type(error).__name__), patch.object(fixture.subprocess, 'run', side_effect=error,
                    return_value=result), self.assertRaises(ValueError) as raised:
                fixture.generate('systemd.ssh_auto=0')
            self.assertNotIn('PRIVATE_VALUE', str(raised.exception))

    def test_selected_rpm_digest_mismatch_does_not_become_provenance_or_signature_success(self):
        with patch.object(fixture, 'public_file', return_value=b'public'), \
                patch.object(vm_guest, 'execute', return_value=fixture.PROGRAM + '\t' + '0' * 64 + '\n'), \
                self.assertRaises(ValueError):
            fixture.rpm_digest(fixture.PROGRAM, 'systemd')


if __name__ == '__main__':
    unittest.main()
