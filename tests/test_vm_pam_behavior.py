"""Never invoke host PAM: guard, sensitive stdin and guest-fixture cleanup contracts."""
import contextlib
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import vm_guest as guest
import vm_pam_behavior as pam

RUN_ID = '4' * 32


@contextlib.contextmanager
def fixture():
    state = dict(identity=None, hashes={'table': 'initial'}, failure=None, changed_identity=False)
    commands, sensitive = [], []
    password = 'synthetic-input-for-mocked-child'
    owned = (pam.USER, pam.UID, pam.GID, '', str(pam.HOME), pam.SHELL)

    def execute(argv):
        commands.append(argv)
        if argv[0] == '/usr/sbin/useradd':
            state['identity'] = owned
        elif argv == ['/usr/sbin/userdel', pam.USER]:
            state['identity'] = None
        else:
            raise AssertionError('Unexpected identity command')
        return ''

    def run(argv, **kwargs):
        sensitive.append((argv, kwargs))
        assert kwargs['stdout'] == kwargs['stderr'] == subprocess.DEVNULL
        assert kwargs['timeout'] == 30 and 'shell' not in kwargs
        assert password not in repr(argv) and 'stdin' not in kwargs
        if argv[0] == '/usr/sbin/chpasswd':
            assert kwargs['input'] == pam.USER + ':' + password + '\n'
            return SimpleNamespace(returncode=0)
        assert argv[:1] == ['/usr/bin/pamtester'] and argv[2] == pam.USER
        assert argv[3] == 'authenticate'
        if state['changed_identity']:
            state['identity'] = (*owned[:4], '/foreign-home', pam.SHELL)
        if isinstance(state['failure'], Exception):
            raise state['failure']
        if state['failure'] == 'baseline':
            state['hashes'] = {'table': 'independent edit'}
        accepted = argv[1] in ('sudo-password', 'password-auth', 'system-auth') and kwargs['input'] == password + '\n'
        return SimpleNamespace(returncode=17 if state['failure'] == 'result' else 0 if accepted else 1)

    with patch.object(guest, 'guard') as guard, patch.object(guest, 'execute', side_effect=execute), \
            patch.object(pam, 'identity', side_effect=lambda: state['identity']), \
            patch.object(pam, 'table_hashes', side_effect=lambda: state['hashes'].copy()), \
            patch.object(pam.pwd, 'getpwuid', side_effect=KeyError), \
            patch.object(pam.grp, 'getgrgid', return_value=SimpleNamespace(gr_name='nobody')), \
            patch.object(pam.os.path, 'lexists', return_value=False), \
            patch.object(pam.secrets, 'token_urlsafe', return_value=password), \
            patch.object(pam.subprocess, 'run', side_effect=run):
        yield state, commands, sensitive, guard, password


class PAMBehaviorTests(unittest.TestCase):
    def test_guard_precedes_nss_files_secrets_and_every_child_entrypoint(self):
        with patch.object(pam, 'identity', side_effect=AssertionError('No NSS')), \
                patch.object(pam, 'table_hashes', side_effect=AssertionError('No table')), \
                patch.object(pam.secrets, 'token_urlsafe', side_effect=AssertionError('No secret')), \
                patch.object(pam.subprocess, 'run', side_effect=AssertionError('No process')):
            for action in (lambda: pam.exercise(RUN_ID),
                           lambda: pam.authenticate(RUN_ID, 'sudo-password', '', accepted=True),
                           lambda: pam._invoke(RUN_ID, ['/usr/bin/pamtester'], '')):
                with self.assertRaisesRegex(ValueError, 'only runs'):
                    action()

    def test_real_service_requests_use_stdin_only_and_remove_only_fixture_identity(self):
        with fixture() as (state, commands, calls, guard, _):
            result = pam.exercise(RUN_ID)
            self.assertTrue(result['pam_authenticate_invoked'])
            self.assertTrue(result['password_auth_password_fallback_accepted'])
            self.assertTrue(result['sudo_yubikey_without_enrollment_rejected'])
            self.assertFalse(result['sessions_or_full_login_tested'])
            self.assertIsNone(state['identity'])
            self.assertEqual(len(calls), 8)
            self.assertEqual([c[0][1] for c in calls[1:]],
                             ['sudo-password', 'sudo-password', 'password-auth', 'password-auth',
                              'system-auth', 'system-auth', 'sudo-yubikey'])
            self.assertEqual(sum('acct_mgmt' in c[0] for c in calls), 3)
            self.assertFalse(any('open_session' in c[0] or 'chauthtok' in c[0] for c in calls))
            self.assertIn('--no-create-home', commands[0])
            self.assertIn('--system', commands[0])  # System accounts do not create mail spools.
            self.assertEqual(commands[-1], ['/usr/sbin/userdel', pam.USER])
            self.assertTrue(all(c.args == (RUN_ID,) and c.kwargs == {'root_phase': True}
                                for c in guard.call_args_list))

    def test_unexpected_results_and_timeout_redact_output_and_still_restore_fixture(self):
        for failure in ('result', subprocess.TimeoutExpired(['pamtester'], 30, output='private', stderr='private')):
            with self.subTest(failure=type(failure).__name__), fixture() as (state, commands, _, _, secret):
                state['failure'] = failure
                with self.assertRaises(ValueError) as raised:
                    pam.exercise(RUN_ID)
                self.assertNotIn(secret, str(raised.exception))
                self.assertNotIn('private', str(raised.exception))
                self.assertIsNone(state['identity'])
                self.assertEqual(commands[-1], ['/usr/sbin/userdel', pam.USER])

    def test_identity_collision_refuses_before_any_write_or_password(self):
        for collision in ('name', 'uid', 'home', 'group'):
            with self.subTest(collision=collision), fixture() as (state, commands, sensitive, *_):
                with contextlib.ExitStack() as stack:
                    if collision == 'name':
                        state['identity'] = ('foreign',)
                    elif collision == 'uid':
                        stack.enter_context(patch.object(pam.pwd, 'getpwuid', return_value=object()))
                    elif collision == 'home':
                        stack.enter_context(patch.object(pam.os.path, 'lexists', return_value=True))
                    else:
                        stack.enter_context(patch.object(pam.grp, 'getgrgid', return_value=SimpleNamespace(gr_name='foreign')))
                    with self.assertRaises(ValueError):
                        pam.exercise(RUN_ID)
                self.assertEqual(commands, [])
                self.assertEqual(sensitive, [])

    def test_partial_useradd_failure_still_removes_only_the_matching_fixture(self):
        with fixture() as (state, commands, sensitive, *_):
            execute = guest.execute.side_effect
            def partial(argv):
                result = execute(argv)
                if argv[0] == '/usr/sbin/useradd':
                    raise ValueError('synthetic failure after identity publication')
                return result
            with patch.object(guest, 'execute', side_effect=partial), self.assertRaisesRegex(ValueError, 'publication'):
                pam.exercise(RUN_ID)
            self.assertIsNone(state['identity'])
            self.assertEqual(commands[-1], ['/usr/sbin/userdel', pam.USER])
            self.assertEqual(sensitive, [])

    def test_independent_identity_or_table_edits_are_preserved_and_reported(self):
        for kind in ('identity', 'baseline'):
            with self.subTest(kind=kind), fixture() as (state, commands, *_):
                state['changed_identity'] = kind == 'identity'
                state['failure'] = 'result' if kind == 'identity' else 'baseline'
                with self.assertRaisesRegex(ValueError, 'independently' if kind == 'identity' else 'baseline'):
                    pam.exercise(RUN_ID)
                if kind == 'identity':
                    self.assertIsNotNone(state['identity'])
                    self.assertFalse(any(c[0].endswith('/userdel') for c in commands))
                else:
                    self.assertEqual(state['hashes'], {'table': 'independent edit'})

    def test_unapproved_services_and_multiline_input_never_spawn(self):
        with fixture() as (_, _, sensitive, *_):
            for service, password in [('sshd', 'input'), ('../sudo-password', 'input'),
                                      ('password-auth', 'one\ntwo'), ('password-auth', '\0')]:
                with self.subTest(service=service), self.assertRaises(ValueError):
                    pam.authenticate(RUN_ID, service, password, accepted=True)
            self.assertEqual(sensitive, [])

    def test_account_table_reader_is_bounded_and_refuses_links_without_returning_contents(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'table'
            path.write_text('synthetic private table')
            with patch.object(pam, 'TABLES', (path,)):
                result = pam.table_hashes()
                self.assertNotIn('synthetic', repr(result))
                self.assertEqual(len(result[str(path)]), 64)
                path.write_bytes(b'x' * (512 * 1024 + 1))
                with self.assertRaisesRegex(ValueError, 'Unsupported'):
                    pam.table_hashes()
                path.unlink()
                path.symlink_to(Path(temporary) / 'absent')
                with self.assertRaisesRegex(ValueError, 'symlink'):
                    pam.table_hashes()


if __name__ == '__main__':
    unittest.main()
