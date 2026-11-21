"""Authentication reconstruction is explicit, guest-only and bounded to public policy."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_authentication as auth
import vm_guest as guest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import workstation as ws


class AuthenticationVMTests(unittest.TestCase):
    def test_every_phase_refuses_host_before_policy_reads_sudo_or_authselect(self):
        with patch.object(guest, 'ROOT', Path('/not-a-test-guest')), patch.object(
                guest, 'execute', side_effect=AssertionError('No host process')), patch.object(
                auth, 'policy', side_effect=AssertionError('No host policy read')), patch.object(
                guest, 'save', side_effect=AssertionError('No host checkpoint')):
            for phase in ('apply', 'rollback', 'verify', 'reboot', 'poweroff',
                          'apply-root', 'rollback-root', 'verify-root', 'interrupt-root'):
                with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, 'only runs'):
                    auth.check('a' * 32, phase)

    def test_payload_is_the_real_opt_in_group_and_rejects_expansion_or_privilege_changes(self):
        payload = auth.policy(system)
        self.assertEqual(tuple(row['path'] for row in payload['files']), auth.TARGETS)
        mutations = []
        for field, value in [('path', '/etc/shadow'), ('owner', 'fedora:fedora'), ('mode', '0o666')]:
            changed = copy.deepcopy(payload)
            changed['files'][0][field] = value
            mutations.append(changed)
        changed = copy.deepcopy(payload)
        changed['actions'].append(dict(kind='restart', unit='sshd.service'))
        mutations.append(changed)
        changed = copy.deepcopy(payload)
        changed['files'].append(changed['files'][0])
        mutations.append(changed)
        for value in mutations:
            fixture = SimpleNamespace(MANIFEST=system.MANIFEST, transaction=lambda *a, **k: value)
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'exceeds'):
                auth.policy(fixture)
        fixture = SimpleNamespace(MANIFEST={'groups': {'yubikey': {'default': True}}},
                                  transaction=lambda *a, **k: payload)
        with self.assertRaisesRegex(ValueError, 'exceeds'):
            auth.policy(fixture)

    def test_rendered_controls_must_match_without_nouserok_or_unexpanded_templates(self):
        password = ('auth required pam_env.so\nauth required pam_faildelay.so delay=2000000\n'
                    'auth sufficient pam_u2f.so cue\nauth sufficient pam_unix.so\n'
                    'auth required pam_deny.so\naccount required pam_unix.so\n')
        auth.render_contract(password, password)
        for mutation in (password.replace('cue', 'cue nouserok'),
                         password.replace('sufficient pam_u2f', 'required pam_u2f'),
                         password.replace('pam_deny.so', 'pam_permit.so'),
                         password.replace('auth sufficient pam_unix.so', ''),
                         password + 'auth sufficient pam_unix.so {if "fixture":nullok}\n'):
            for pair in ((mutation, password), (password, mutation)):
                with self.subTest(pair=pair), self.assertRaisesRegex(ValueError, 'controls differ'):
                    auth.render_contract(*pair)

    def test_central_cli_only_previews_vm_and_rejects_non_vm_environment(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Preview only')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'authentication', '--json']), 0)
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'authentication'])
        self.assertEqual(fedora_vm.SCENARIOS['authentication'][0], 'vm_authentication.py')
        for environment in ('container', 'dms-outputs', 'docker-config'):
            with self.subTest(environment=environment), patch.object(ws.subprocess, 'run', side_effect=AssertionError('No host process')):
                with self.assertRaises(ValueError):
                    ws.main(['test', '--environment', environment, '--scenario', 'authentication', '--execute'])


if __name__ == '__main__':
    unittest.main()
