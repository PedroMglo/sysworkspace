"""Never authenticate on the host; native-session controls must fail closed."""
from pathlib import Path
import contextlib
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import vm_guest as guest
import vm_ssh_password as ssh

RUN = 'a' * 32


class SSHPasswordTests(unittest.TestCase):
    def test_host_guard_is_before_identity_pam_secret_or_process(self):
        with patch.object(ssh, 'identity', side_effect=AssertionError('Host NSS')), patch.object(
                ssh, 'pam_contract', side_effect=AssertionError('Host PAM')), patch.object(
                ssh.secrets, 'token_urlsafe', side_effect=AssertionError('Host password')), patch.object(
                ssh.subprocess, 'run', side_effect=AssertionError('Host process')), patch.object(
                ssh.subprocess, 'Popen', side_effect=AssertionError('Host server')):
            for action in (lambda: ssh.exercise(RUN), lambda: ssh.client(RUN, {}, accepted=True)):
                with self.assertRaisesRegex(ValueError, 'only runs'):
                    action()

    def test_invalid_run_identity_cannot_select_arbitrary_fixture_files(self):
        for value in ('../outside', 'ALL', '', 'b' * 31, 'b' * 33, 'G' * 32):
            with self.subTest(value=value), self.assertRaises(ValueError):
                ssh.locations(value)

    def test_pam_path_requires_authentication_account_and_session_not_just_auth(self):
        text = 'auth substack password-auth\naccount include password-auth\nsession include password-auth\n'
        ssh.pam_contract(text)
        for invalid in (text.replace('session include password-auth', ''),
                        text.replace('account include password-auth', 'account include system-auth'),
                        text.replace('auth substack password-auth', '# auth substack password-auth')):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                ssh.pam_contract(invalid)

    def invoke(self, result, *, accepted):
        paths = ssh.locations(RUN)
        with patch.object(guest, 'guard'), patch.object(ssh.subprocess, 'run', return_value=result) as child:
            ssh.client(RUN, paths, accepted=accepted)
        return child.call_args

    def test_success_requires_exact_synthetic_uid_and_no_password_or_agent_channel(self):
        call = self.invoke(SimpleNamespace(returncode=0, stdout=(str(ssh.UID) + '\n').encode()), accepted=True)
        argv, options = call.args[0], call.kwargs
        self.assertEqual(argv[:5], ['ip', 'netns', 'exec', ssh.locations(RUN)['namespace'], '/usr/bin/ssh'])
        self.assertIn('-oStrictHostKeyChecking=yes', argv)
        self.assertIn('-oIdentityAgent=none', argv)
        self.assertIn('-oPubkeyAuthentication=no', argv)
        self.assertEqual(options['stdin'], subprocess.DEVNULL)
        self.assertEqual(options['stderr'], subprocess.PIPE)
        self.assertNotIn('input', options)
        self.assertEqual(options['env']['SSH_ASKPASS_REQUIRE'], 'force')
        self.assertNotIn('password', options['env'])

    def test_wrong_password_acceptance_or_arbitrary_failure_is_never_a_pass(self):
        denied = (ssh.USER + '@127.0.0.1: Permission denied (password).\n').encode()
        self.invoke(SimpleNamespace(returncode=255, stdout=b'', stderr=denied), accepted=False)
        for result in (SimpleNamespace(returncode=0, stdout=(str(ssh.UID) + '\n').encode()),
                       SimpleNamespace(returncode=1, stdout=b''), SimpleNamespace(returncode=255, stdout=b'private output'),
                       SimpleNamespace(returncode=255, stdout=b'', stderr=b'Connection refused'),
                       SimpleNamespace(returncode=255, stdout=b'', stderr=b'Host key verification failed')):
            with self.subTest(result=result.returncode), self.assertRaisesRegex(ValueError, 'did not reject'):
                self.invoke(result, accepted=False)

    def test_root_or_unexpected_session_output_does_not_count_as_authentication_proof(self):
        for raw in (b'0\n', b'', b'private output', (str(ssh.UID) + '\nextra').encode()):
            with self.subTest(raw=raw), self.assertRaises(ValueError) as error:
                self.invoke(SimpleNamespace(returncode=0, stdout=raw), accepted=True)
            self.assertNotIn('private output', str(error.exception))

    def test_timeout_does_not_export_command_output_or_credentials(self):
        failure = subprocess.TimeoutExpired(['fixture'], 30, output='private password', stderr='private error')
        with patch.object(guest, 'guard'), patch.object(ssh.subprocess, 'run', side_effect=failure), \
                self.assertRaisesRegex(ValueError, 'timed out') as error:
            ssh.client(RUN, ssh.locations(RUN), accepted=True)
        self.assertNotIn('private', str(error.exception))
        self.assertIsNone(error.exception.__cause__)

    def test_password_key_and_identity_cleanup_after_success_and_client_failure(self):
        secret = 'synthetic-memory-only-test-input'
        for fail in (False, True):
            with self.subTest(fail=fail), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                paths = {n:root / n for n in ('password', 'askpass', 'known', 'log', 'key', 'public', 'config')}
                paths.update(directory=root / 'private', namespace='sysworkspace-test-only')
                for name in ('password', 'askpass', 'known', 'log'):
                    paths[name] = paths['directory'] / name
                source = root / 'pam'
                source.write_text('auth substack password-auth\naccount include password-auth\nsession include password-auth\n')
                backend = root / 'crypto'
                backend.write_text('public synthetic crypto backend')
                state, commands = {'identity':None}, []
                owned = (ssh.USER, ssh.UID, ssh.GID, '', str(root / 'absent-home'), ssh.SHELL)
                calls = []

                def execute(argv):
                    commands.append(argv)
                    if argv[0] == '/usr/sbin/useradd':
                        state['identity'] = owned
                    elif argv[0] == '/usr/sbin/userdel':
                        state['identity'] = None
                    elif argv[0] == 'ssh-keygen':
                        paths['key'].write_text('synthetic fixture key')
                        paths['public'].write_text('ssh-ed25519 synthetic-public sysworkspace-disposable\n')
                    elif argv[:2] == ['/usr/sbin/sshd', '-T']:
                        return '\n'.join(['usepam yes', 'authenticationmethods password', 'passwordauthentication yes',
                            'pubkeyauthentication no', 'kbdinteractiveauthentication no', 'allowusers ' + ssh.USER,
                            'permitrootlogin no', 'pidfile none', 'forcecommand /usr/bin/id -u'])
                    return ''

                def client(run_id, selected, *, accepted):
                    calls.append(accepted)
                    self.assertEqual(selected['directory'].stat().st_mode & 0o777, 0o700)
                    self.assertEqual(selected['password'].stat().st_mode & 0o777, 0o600)
                    self.assertEqual(selected['password'].read_text(), secret + ('\n' if accepted else '-wrong\n'))
                    self.assertNotIn(secret, selected['askpass'].read_text())
                    if fail:
                        raise ValueError('Synthetic client failure')

                with contextlib.ExitStack() as stack:
                    for owner, name, options in [
                        (guest, 'guard', {}), (guest, 'execute', {'side_effect':execute}),
                        (ssh, 'locations', {'return_value':paths}), (ssh, 'identity', {'side_effect':lambda:state['identity']}),
                        (ssh, 'HOME', {'new':root / 'absent-home'}), (ssh, 'MAIL', {'new':root / 'absent-mail'}),
                        (ssh, 'PAM', {'new':source}), (ssh, 'CRYPTO', {'new':str(backend)}),
                        (ssh.pwd, 'getpwuid', {'side_effect':KeyError}),
                        (ssh.grp, 'getgrgid', {'return_value':SimpleNamespace(gr_name='nobody')}),
                        (ssh.secrets, 'token_urlsafe', {'return_value':secret}),
                        (ssh.pam, 'table_hashes', {'return_value':{'table':'baseline'}}), (ssh.pam, '_invoke', {}),
                        (ssh, 'client', {'side_effect':client}),
                        (ssh.subprocess, 'Popen', {}),
                        (ssh.subprocess, 'run', {'return_value':SimpleNamespace(returncode=0)})]:
                        stub = stack.enter_context(patch.object(owner, name, **options))
                        if owner is ssh.subprocess and name == 'Popen':
                            stub.return_value.poll.return_value = None
                    if fail:
                        with self.assertRaisesRegex(ValueError, 'Synthetic client failure'):
                            ssh.exercise(RUN)
                    else:
                        self.assertTrue(ssh.exercise(RUN)['generated_password_and_key_removed'])
                self.assertIsNone(state['identity'])
                self.assertIn(['/usr/sbin/userdel', ssh.USER], commands)
                self.assertFalse(any('--remove' in row or '--force' in row for row in commands))
                for name in ('password', 'askpass', 'known', 'key', 'public', 'config'):
                    self.assertFalse(paths[name].exists(), name)
                self.assertEqual(calls, [True] if fail else [True, False])
                self.assertEqual(paths['directory'].exists(), fail)

    def test_unreviewed_crypto_alias_is_refused_without_reading_target_or_creating_identity(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'pam'
            source.write_text('auth include password-auth\naccount include password-auth\nsession include password-auth\n')
            backend = root / 'crypto'
            backend.symlink_to(root / 'private-not-read')
            with patch.object(guest, 'guard'), patch.object(ssh, 'PAM', source), patch.object(ssh, 'CRYPTO', str(backend)), \
                    patch.object(ssh, 'identity', side_effect=AssertionError('No identity operation')), \
                    patch.object(ssh.secrets, 'token_urlsafe', side_effect=AssertionError('No password')), \
                    patch.object(guest, 'execute', side_effect=AssertionError('No process')):
                with self.assertRaisesRegex(ValueError, 'crypto-policy alias'):
                    ssh.exercise(RUN)


if __name__ == '__main__':
    unittest.main()
