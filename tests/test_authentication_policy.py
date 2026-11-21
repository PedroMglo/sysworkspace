"""P0 regression: public inputs, privilege boundary and real isolated PAM flow."""
import base64
import ctypes as C
import ctypes.util
import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import authentication as policy
import system
import system_root as helper


class AuthenticationPolicyTests(unittest.TestCase):
    def test_preview_rejects_2fa_and_retired_feature_before_render_or_activation(self):
        with patch.object(policy, 'command', side_effect=AssertionError('No command')):
            for features in ((), ('with-pam-u2f-2fa',), ('with-pam-u2f', 'with-pam-u2f-2fa')):
                with self.subTest(features=features), self.assertRaises(ValueError):
                    policy.preview(features)
        with patch.object(policy, 'command', return_value='with-pam-u2f\n') as command:
            with self.assertRaisesRegex(ValueError, 'Unsupported'):
                policy.preview(('with-pam-u2f', 'without-pam-u2f-nouserok'))
            command.assert_called_once_with(['authselect', 'list-features', policy.PROFILE])

    def test_stable_origin_config_rejects_bypass_or_ambiguous_options(self):
        source = system.wanted(helper.U2F_CONFIG)
        self.assertEqual(helper.u2f_origin(source), 'pam://fedora')
        for data in (source + b'nouserok = 1\n', source + b'origin = pam://other\n',
                     b'origin=pam://a\nappid=pam://b\n', b'origin=pam://$HOSTNAME\nappid=pam://$HOSTNAME\n'):
            with self.subTest(data=data), self.assertRaises(helper.StepError):
                helper.u2f_origin(data)

    def test_both_owned_templates_and_privilege_boundary_reject_old_policy(self):
        for name in ('system-auth', 'password-auth'):
            path = helper.AUTH_PROFILE + name
            source = system.wanted(path)
            helper.authentication_template(source)
            mutations = [source.replace(b'sufficient                                   pam_u2f', b'required                                     pam_u2f'),
                         source.replace(b'pam_u2f.so cue', b'pam_u2f.so cue nouserok'),
                         source.replace(b'pam_deny.so', b'pam_permit.so'),
                         source.replace(b'with-pam-u2f"', b'with-pam-u2f-2fa"'),
                         source.replace(b'auth        sufficient                                   pam_unix.so', b'auth        optional                                     pam_unix.so')]
            for candidate in mutations:
                with self.subTest(name=name, candidate=candidate), self.assertRaises(helper.StepError):
                    helper.authentication_template(candidate)
            # Guard is keyed by destination, even if a caller strips validation.
            candidate = mutations[0]
            tx = dict(groups=['yubikey'], actions=[], files=[dict(path=path, mode='0o644', owner='root:root',
                content_b64=base64.b64encode(candidate).decode(), sha256=hashlib.sha256(candidate).hexdigest())])
            with tempfile.TemporaryDirectory() as directory:
                env = helper.Env(directory, run=lambda *a, **k: subprocess.CompletedProcess(a, 0, '', ''),
                                 ids=lambda owner: (0, 0), out=io.StringIO())
                problems, wanted = helper.preflight(env, tx)
                self.assertTrue(any('PAM alternative policy refused' in p for p in problems))
                self.assertFalse(wanted)
                self.assertFalse(list(Path(directory).iterdir()))

    def test_symlink_replacement_never_writes_vendor_and_rollback_restores_link(self):
        path = helper.AUTH_PROFILE + 'system-auth'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            vendor = root / 'usr/share/authselect/default/local/system-auth'
            vendor.parent.mkdir(parents=True)
            vendor.write_bytes(b'vendor policy remains unchanged\n')
            target = root / path.lstrip('/')
            target.parent.mkdir(parents=True)
            target.symlink_to(vendor)
            # Use the existing transaction manager, including its symlink journal.
            env = helper.Env(directory, run=lambda *a, **k: subprocess.CompletedProcess(a, 0, '', ''),
                             ids=lambda owner: (os.getuid(), os.getgid()), out=io.StringIO())
            tx = system.transaction(['yubikey'], compile_selinux=False)
            tx['files'] = [f for f in tx['files'] if f['path'] == path]
            tx['actions'] = []
            self.assertEqual(helper.apply(env, tx), 0)
            journal = helper.last(env)
            self.assertFalse(target.is_symlink())
            self.assertEqual(target.read_bytes(), system.wanted(path))
            self.assertEqual(vendor.read_bytes(), b'vendor policy remains unchanged\n')
            self.assertEqual(helper.rollback(env, journal['dir']), 0)
            self.assertTrue(target.is_symlink())
            self.assertEqual(vendor.read_bytes(), b'vendor policy remains unchanged\n')


class NativePAMControlTests(unittest.TestCase):
    """Use libpam in a private config directory; never use host services/users.

    permit/deny stand in for factor outcomes. This proves control flow, not real
    hardware, password verification, SELinux sessions or graphical login.
    """
    @classmethod
    def setUpClass(cls):
        library = ctypes.util.find_library('pam')
        candidates = [Path('/usr/lib64/security'), Path('/usr/lib/x86_64-linux-gnu/security'),
                      Path('/lib/x86_64-linux-gnu/security'), Path('/usr/lib/aarch64-linux-gnu/security')]
        cls.modules = next((p for p in candidates if (p / 'pam_permit.so').is_file() and (p / 'pam_deny.so').is_file()), None)
        if not library or cls.modules is None:
            raise unittest.SkipTest('Native PAM/modules unavailable; input and privilege guards still run')
        cls.pam = C.CDLL(library)
        if not hasattr(cls.pam, 'pam_start_confdir'):
            raise unittest.SkipTest('libpam lacks isolated pam_start_confdir')
        cls.pam.pam_start_confdir.argtypes = [C.c_char_p, C.c_char_p, C.c_void_p, C.c_char_p, C.POINTER(C.c_void_p)]
        cls.pam.pam_authenticate.argtypes = [C.c_void_p, C.c_int]
        cls.pam.pam_acct_mgmt.argtypes = [C.c_void_p, C.c_int]
        cls.pam.pam_end.argtypes = [C.c_void_p, C.c_int]

    def authenticate(self, u2f, password, *, required_u2f=False, locked=False):
        # Controls/order come from the owned source; only factor modules change.
        source = system.wanted(helper.AUTH_PROFILE + 'system-auth').decode()
        stack = []
        for line in policy.rows(source, 'auth'):
            if '{include if' in line and 'with-pam-u2f"' not in line:
                continue
            tokens = line.split()
            module = tokens[2]
            result = {'pam_u2f.so': u2f, 'pam_unix.so': password, 'pam_deny.so': False}.get(module, True)
            control = 'required' if required_u2f and module == 'pam_u2f.so' else tokens[1]
            stub = self.modules / ('pam_permit.so' if result else 'pam_deny.so')
            stack.append(f'auth {control} {stub}')
        account_module = self.modules / ('pam_deny.so' if locked else 'pam_permit.so')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'system-auth').write_text('\n'.join(stack) + '\n')
            (root / 'fixture').write_text('auth substack system-auth\naccount required ' + str(account_module) + '\n')
            callback_type = C.CFUNCTYPE(C.c_int, C.c_int, C.c_void_p, C.c_void_p, C.c_void_p)
            callback = callback_type(lambda *args: 19)  # No conversation/credentials in this fixture.
            class Conversation(C.Structure):
                _fields_ = [('function', callback_type), ('data', C.c_void_p)]
            conversation = Conversation(callback, None)
            handle = C.c_void_p()
            status = self.pam.pam_start_confdir(b'fixture', b'isolated-control-fixture', C.byref(conversation),
                                              str(root).encode(), C.byref(handle))
            self.assertEqual(status, 0)
            try:
                status = self.pam.pam_authenticate(handle, 0)
                if status == 0:
                    status = self.pam.pam_acct_mgmt(handle, 0)
                return status == 0
            finally:
                self.pam.pam_end(handle, status)

    def test_factor_matrix_and_account_denial_with_real_libpam(self):
        for u2f, password in ((False, False), (True, False), (False, True), (True, True)):
            with self.subTest(u2f=u2f, password=password):
                self.assertEqual(self.authenticate(u2f, password), u2f or password)
                self.assertFalse(self.authenticate(u2f, password, locked=True))
        self.assertFalse(self.authenticate(False, True, required_u2f=True), 'Old 2FA policy blocks password fallback')


if __name__ == '__main__':
    unittest.main()
