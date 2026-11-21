"""Failure history is sanitized evidence, not an assertion about current health."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import test_experience_analysis as fixtures
from workstation_core.experience import recent_events
from workstation_core.experience.observations import Observations, Unavailable


def record(**fields):
    return dict(__REALTIME_TIMESTAMP='1792951061104558', **fields)


class RecentEventReaderTests(unittest.TestCase):
    def test_native_no_match_exit_one_is_empty_but_warnings_and_failures_are_unavailable(self):
        response = Mock(returncode=1, stdout='', stderr='')
        with patch.object(recent_events.subprocess, 'run', return_value=response) as run:
            value = recent_events.read('networking')
        self.assertEqual(value['events'], [])
        self.assertFalse(value['truncated'])
        self.assertEqual(run.call_args.kwargs['timeout'], 5)
        self.assertIs(run.call_args.kwargs['stdin'], recent_events.subprocess.DEVNULL)
        for response in (Mock(returncode=1, stdout='', stderr='permission-fixture'),
                         Mock(returncode=2, stdout='', stderr=''),
                         Mock(returncode=1, stdout='partial-fixture', stderr='')):
            with patch.object(recent_events.subprocess, 'run', return_value=response):
                with self.assertRaisesRegex(ValueError, 'private diagnostics omitted'):
                    recent_events.read('networking')

    def test_crash_metadata_uses_current_uid_boot_window_and_never_reads_a_core_or_message(self):
        reader = Mock(return_value=json.dumps(record(COREDUMP_PID='42', COREDUMP_SIGNAL_NAME='SIGABRT',
                                                    MESSAGE='private fixture not retained')))
        with patch.object(recent_events.os, 'getuid', return_value=123):
            result = recent_events.read('desktop', reader)
        argv = reader.call_args.args[0]
        self.assertEqual(argv[0], 'journalctl')
        for arg in ('-b', 'COREDUMP_UID=123', 'COREDUMP_EXE=/usr/bin/Hyprland', '--since=-24h', '-n', '32'):
            self.assertIn(arg, argv)
        self.assertNotIn('MESSAGE', argv[-1])
        self.assertEqual(result['events'], [dict(kind='compositor-crash', at='2026-10-25T17:57:41+00:00',
                                                pid=42, signal='SIGABRT')])
        self.assertNotIn('private fixture', json.dumps(result))
        self.assertIn('Não verifica o estado atual', result['scope'])

    def test_vpn_retains_fixed_codes_and_dates_only_even_when_message_contains_private_data(self):
        reader = Mock(return_value='\n'.join(json.dumps(record(MESSAGE=message)) for message in (
            'local_agent.LocalAgentError: Tokio(Kind(UnexpectedEof)) authenticated-url secret-fixture',
            'core.localagent_mixin:228 | INFO | Connect timeout account-fixture',
            'core.vpnconnector:491 | INFO | CONN:STATE_CHANGED | Error endpoint-fixture')))
        result = recent_events.read('networking', reader)
        self.assertEqual([r['kind'] for r in result['events']], ['vpn-agent-eof', 'vpn-agent-timeout', 'vpn-error'])
        self.assertNotIn('fixture', json.dumps(result))
        argv = reader.call_args.args[0]
        self.assertIn('--user', argv)
        self.assertIn('protonvpn-app.service', argv)
        self.assertTrue(any(arg.startswith('--grep=') for arg in argv))
        self.assertNotIn('sudo', argv)

    def test_empty_visible_window_never_claims_no_failures_or_current_health(self):
        value = recent_events.read('desktop', lambda argv: '')
        self.assertEqual(value['events'], [])
        self.assertFalse(value['truncated'])
        self.assertIn('não prova ausência de falhas', value['scope'])

    def test_limit_is_partial_and_oversized_or_malformed_response_is_declined(self):
        crash = json.dumps(record(COREDUMP_PID='42', COREDUMP_SIGNAL_NAME='SIGSEGV'))
        value = recent_events.read('desktop', lambda argv: '\n'.join([crash] * 32))
        self.assertTrue(value['truncated'])
        for text in ('\n'.join([crash] * 33), 'x' * (recent_events.MAX_BYTES + 1),
                     '{', '[]', json.dumps(record(COREDUMP_PID='not-a-pid', COREDUMP_SIGNAL_NAME='SIGABRT')),
                     json.dumps(record(COREDUMP_PID='42', COREDUMP_SIGNAL_NAME='not-a-signal')),
                     json.dumps(dict(__REALTIME_TIMESTAMP=['invalid']))):
            with self.subTest(text=text[:70]), self.assertRaises(ValueError):
                recent_events.read('desktop', lambda argv: text)
        with self.assertRaises(ValueError):
            recent_events.read('networking', lambda argv: json.dumps(record(MESSAGE='unselected message')))


class RecentEventAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.AnalysisTests('test_home_difference_has_decision_evidence_owner_and_exact_correction')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def test_recent_failure_is_visible_without_claiming_the_service_is_broken_now(self):
        def events(domain):
            return dict(events=[dict(kind='compositor-crash' if domain == 'desktop' else 'vpn-agent-timeout',
                                     at='2026-10-25T17:57:41+00:00')], truncated=False, scope='Fixture visible journal window')
        with patch.object(self.fixture.observations, 'events', side_effect=events) as read:
            result = self.fixture.run_analysis()
        self.assertEqual(read.call_count, 2)
        failures = [r for r in result['findings'] if r['resource'].startswith('events:')]
        self.assertEqual(len(failures), 2)
        for row in failures:
            self.assertEqual(row['category'], 'problem')
            self.assertIn('históricos', row['reason'])
            self.assertIn('pode já ter recuperado', row['reason'])
            self.assertEqual(row['scope'], 'Fixture visible journal window')
            self.assertTrue(all(a['kind'] == 'procedure' for a in row['actions']))
            self.assertNotIn('apply', json.dumps(row['actions']))

    def test_unavailable_history_is_unknown_while_other_results_remain_available(self):
        with patch.object(self.fixture.observations, 'events', side_effect=ValueError('private-fixture')):
            result = self.fixture.run_analysis()
        self.assertEqual(result['counts']['unknown'], 2)
        self.assertEqual(result['counts']['problem'], 0)
        self.assertEqual(result['counts']['difference'], 1)
        self.assertNotIn('private-fixture', json.dumps(result))

    def test_selected_components_and_unrelated_domains_do_not_query_global_events(self):
        with patch.object(self.fixture.observations, 'events', side_effect=AssertionError('Unselected read')):
            self.fixture.run_analysis('desktop', component='component:example')
            self.fixture.run_analysis('packages')

    def test_domain_selection_and_cache_refresh_are_exact(self):
        value = dict(events=[], truncated=True, scope='Fixture limited journal window')
        with patch.object(self.fixture.observations, 'events', return_value=deepcopy(value)) as read:
            result = self.fixture.run_analysis('desktop')
            read.assert_called_once_with('desktop')
            self.assertEqual(result['counts']['unknown'], 1)
            self.fixture.run_analysis('desktop')
            self.assertEqual(read.call_count, 1)
            self.fixture.run_analysis('desktop', refresh=True)
            self.assertEqual(read.call_count, 2)

    def test_alternate_home_does_not_read_the_active_session_journal(self):
        observer = Observations(self.fixture.service)
        with patch.object(recent_events, 'read', side_effect=AssertionError('Host access')):
            with self.assertRaises(Unavailable):
                observer.events('desktop')


if __name__ == '__main__':
    unittest.main()
