"""Privileged diagnostics remain bounded, noninteractive and redacted."""
import json
import os
import subprocess
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import privileged_audit


class PrivilegedAuditTests(unittest.TestCase):
    def test_fixed_commands_filter_private_output_and_never_prompt_or_modify(self):
        calls = []
        def command(argv):
            calls.append(argv)
            self.assertEqual(argv[:3], ['sudo', '-n', '--'])
            if argv[3] == '/usr/sbin/nft':
                self.assertEqual(argv[4:], ['-j', 'list', 'tables'])
                return json.dumps({'nftables': [{'table': {'family': 'inet', 'name': 'host', 'private': 'PRIVATE'}},
                                               {'rule': {'private': 'PRIVATE'}}]})
            if argv[3] == '/usr/sbin/sshd':
                return 'passwordauthentication no\nhostkey /PRIVATE\n'
            if argv[3] == '/usr/bin/find':
                self.assertEqual(argv[4:8], ['/etc/polkit-1/rules.d', '-maxdepth', '1', '-type'])
                return '50-example.rules\n'
            if argv[3] == '/usr/sbin/visudo':
                self.assertEqual(argv[4:], ['-c'])
                return 'PRIVATE sudo diagnostic'
            if argv[3] == '/usr/sbin/semodule':
                self.assertEqual(argv[4:], ['-lfull'])
                return '400 local_powerprofiles pp\n'
            raise AssertionError(argv)
        report = privileged_audit.collect(command)
        self.assertEqual(len(calls), 5)
        self.assertTrue(all(s['available'] for s in report['sections'].values()))
        self.assertNotIn('PRIVATE', json.dumps(report))
        self.assertEqual(report['sections']['ssh_policy']['data'], {'passwordauthentication': 'no'})

    def test_denied_authentication_is_unknown_and_drops_raw_errors(self):
        def denied(argv):
            raise ValueError('PRIVATE error')
        report = privileged_audit.collect(denied)
        self.assertTrue(all(not s['available'] and s['data'] is None for s in report['sections'].values()))
        self.assertNotIn('PRIVATE', json.dumps(report))

    def test_authenticated_batch_is_isolated_and_cannot_execute_caller_commands(self):
        rows = [dict(argv=argv, available=True, output='safe') for argv in privileged_audit.READ_COMMANDS]
        process = subprocess.CompletedProcess([], 0, json.dumps(rows))
        with patch.object(privileged_audit.subprocess, 'run', return_value=process) as run:
            command = privileged_audit.authenticated_command()
        argv = run.call_args.args[0]
        self.assertEqual(argv[:6], ['sudo', '-A', '--', '/usr/bin/python3', '-I', '-c'])
        self.assertNotIn('sys.path', argv[6])
        self.assertNotIn('SUDO_ASKPASS', argv[6])
        self.assertNotIn('SEAHORSE_ASKPASS', argv[6])
        self.assertNotIn('input(', argv[6])
        self.assertEqual(command(['sudo', '-n', '--', '/usr/sbin/sshd', '-T']), 'safe')
        with self.assertRaises(ValueError):
            command(['sudo', '-n', '--', '/usr/bin/touch', '/should-not-exist'])

    def test_askpass_fallback_is_optional_respects_explicit_choice_and_never_mutates_session(self):
        rows = [dict(argv=argv, available=True, output='safe') for argv in privileged_audit.READ_COMMANDS]
        process = subprocess.CompletedProcess([], 0, json.dumps(rows))
        for explicit, present in [(None, True), (None, False), ('/custom/frontend', True), ('', True)]:
            env = {'DISPLAY': ':fixture'}
            if explicit is not None:
                env['SUDO_ASKPASS'] = explicit
            with self.subTest(explicit=explicit, present=present), patch.dict(os.environ, env, clear=True), patch.object(
                    Path, 'is_file', return_value=present), patch.object(privileged_audit.subprocess, 'run', return_value=process) as run:
                before = dict(os.environ)
                privileged_audit.authenticated_command()
                child = run.call_args.kwargs['env']
                self.assertEqual(dict(os.environ), before)
                if explicit is not None:
                    self.assertEqual(child['SUDO_ASKPASS'], explicit)
                elif present:
                    self.assertEqual(child['SUDO_ASKPASS'], str(privileged_audit.SEAHORSE_ASKPASS))
                else:
                    self.assertNotIn('SUDO_ASKPASS', child)
                self.assertEqual(run.call_args.args[0][:6], ['sudo', '-A', '--', '/usr/bin/python3', '-I', '-c'])

    def test_noninteractive_collection_never_selects_or_launches_an_askpass_frontend(self):
        with patch.object(privileged_audit, 'authenticated_command', side_effect=AssertionError('No authentication')):
            def unavailable(argv):
                self.assertEqual(argv[:3], ['sudo', '-n', '--'])
                raise ValueError('Unavailable')
            report = privileged_audit.collect(unavailable)
        self.assertTrue(all(not row['available'] for row in report['sections'].values()))

    def test_incomplete_publication_preserves_baseline_and_distribution_modules_are_summarized(self):
        def denied(argv):
            raise ValueError('denied')
        with self.assertRaisesRegex(ValueError, 'baseline preserved'):
            privileged_audit.publishable(privileged_audit.collect(denied))
        sections = {k: dict(available=True, classification='OBSERVED', data={}) for k in
            ('nft_tables', 'ssh_policy', 'polkit_files', 'sudo_policy_validation', 'selinux_modules')}
        sections['selinux_modules']['data'] = [dict(name='distribution', priority=100), dict(name='site', priority=400)]
        public = privileged_audit.publishable(dict(sections=sections, captured_at='test'))
        self.assertEqual(public['sections']['selinux_modules']['data'],
                         {'count': 2, 'priority_400_or_higher': [{'name': 'site', 'priority': 400}]})
