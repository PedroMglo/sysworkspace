"""SSH observations preserve uncertainty and never expose unselected native output."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import audit, audit_extra, privileged_audit
from workstation_core import catalog, coverage
from workstation_core.sandbox import command as sandbox


class SshPolicyTests(unittest.TestCase):
    def test_catalog_locates_external_inputs_without_creating_managed_ssh_policy(self):
        root = Path(__file__).resolve().parents[1]
        with patch.object(subprocess, 'run', side_effect=AssertionError('Offline query only')):
            data = catalog.build()
            component = catalog.resolve(data, 'ssh')
            mapping = coverage.paths(root, data, resource='ssh')
        self.assertEqual(component['manager'], 'external')
        self.assertEqual(component['classification'], 'EXTERNAL')
        self.assertFalse(component['declarative'])
        self.assertEqual(component['procedure'], 'domains/security/SSH.md')
        self.assertEqual(len(mapping['external_locations']), 4)
        self.assertTrue(all(row['source'] is None for row in mapping['external_locations']))
        self.assertFalse(any(row['target'].startswith('/etc/ssh/') for row in mapping['resources']))

    def test_empty_unsupported_oversized_or_ambiguous_responses_cannot_be_available(self):
        for text in ('', 'hostkey /PRIVATE\n', 'passwordauthentication\n',
                     'passwordauthentication no\npasswordauthentication yes\n',
                     'port 22022\nport 22023\n', 'passwordauthentication PRIVATE VALUE\n',
                     ' ' * (1024 * 1024 + 1), None):
            with self.subTest(response=str(text)[:90]), self.assertRaises(ValueError):
                audit_extra.ssh_policy(lambda argv: text)

    def test_only_selected_scalars_are_exported_without_echoing_private_fields(self):
        calls = []
        def command(argv):
            calls.append(argv)
            return ('passwordauthentication\tno\npermitrootlogin prohibit-password\n'
                    'allowtcpforwarding remote\nport 22\n'
                    'hostkey /PRIVATE\nauthorizedkeyscommand /PRIVATE\nsetenv PRIVATE=VALUE\n')
        result = audit_extra.ssh_policy(command)
        self.assertEqual(calls, [['sshd', '-T']])
        self.assertEqual(result, dict(passwordauthentication='no', permitrootlogin='prohibit-password',
                                      allowtcpforwarding='remote', port='22'))
        self.assertNotIn('PRIVATE', json.dumps(result))

    def test_both_auditors_report_unavailable_and_preserve_publication_on_empty_selection(self):
        def command(argv):
            if 'sshd' in argv or '/usr/sbin/sshd' in argv:
                return 'hostkey /PRIVATE\n'
            raise ValueError('Private failure')
        with tempfile.TemporaryDirectory() as temporary:
            # The ordinary runner catches the probe failure instead of reporting {}.
            with patch.object(audit, 'command', side_effect=command):
                report = audit.collect(Path(temporary), only=['ssh_policy'])
        self.assertFalse(report['sections']['ssh_policy']['available'])
        protected = privileged_audit.collect(command)
        self.assertFalse(protected['sections']['ssh_policy']['available'])
        with self.assertRaisesRegex(ValueError, 'baseline preserved'):
            privileged_audit.publishable(protected)
        self.assertNotIn('PRIVATE', json.dumps(report) + json.dumps(protected))

    @unittest.skipUnless(os.geteuid() != 0 and shutil.which('sshd') and shutil.which('ssh-keygen') and shutil.which('bwrap'),
                         'Native OpenSSH/Bubblewrap requires a non-root account')
    def test_native_dump_and_match_context_use_only_disposable_public_config(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            # OpenSSH looks up its account even for a generated test key. Supply
            # one synthetic record, never the host passwd/group/shadow files.
            passwd = directory / 'passwd'
            passwd.write_text(f'fixture:x:{os.getuid()}:{os.getgid()}:Fixture:/work/account:/bin/sh\n')
            def isolated():
                return sandbox(directory) + ['--ro-bind', str(passwd), '/etc/passwd']
            config = directory / 'sshd_config'
            key = subprocess.run(isolated() + ['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519',
                '-N', '', '-C', 'sysworkspace-disposable', '-f', '/work/hostkey'],
                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
            self.assertEqual(key.returncode, 0, key.stderr)
            config.write_text('Port 22022\nHostKey /work/hostkey\nBanner /PRIVATE_NOT_READ\nPasswordAuthentication no\n'
                              'PermitRootLogin no\nX11Forwarding yes\n'
                              'Match User sysworkspace-fixture\n    X11Forwarding no\n')
            def native(context=()):
                # The installed OpenSSH requires -T for -C. Only this disposable
                # generated key is available; no host private keys are mounted.
                argv = isolated() + ['/usr/bin/sshd', '-T' if context else '-G',
                                              '-f', '/work/sshd_config', *context]
                result = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True,
                                        text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout
            before = config.read_bytes()
            global_policy = audit_extra.ssh_policy(lambda argv: native())
            matched = audit_extra.ssh_policy(lambda argv: native([
                '-C', 'user=sysworkspace-fixture,host=fixture.invalid,addr=192.0.2.5,laddr=192.0.2.10,lport=22022']))
            self.assertEqual(global_policy['port'], '22022')
            self.assertEqual(global_policy['passwordauthentication'], 'no')
            self.assertEqual(global_policy['x11forwarding'], 'yes')
            self.assertEqual(matched['x11forwarding'], 'no')
            self.assertNotIn('PRIVATE', json.dumps(global_policy) + json.dumps(matched))
            self.assertEqual(config.read_bytes(), before)
            config.write_text('Port 22022\nPort 22023\n')
            with self.assertRaisesRegex(ValueError, 'ambiguous'):
                audit_extra.ssh_policy(lambda argv: native())


if __name__ == '__main__':
    unittest.main()
