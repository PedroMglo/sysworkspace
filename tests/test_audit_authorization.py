"""Legacy inventory must not trigger server-side interactive authorization."""
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import audit


class AuditAuthorizationTests(unittest.TestCase):
    def test_ordinary_firewalld_cli_and_dbus_getters_are_refused_before_starting_a_process(self):
        commands = [
            ['firewall-cmd', '--get-active-zones'],
            ['/usr/bin/firewall-cmd', '--permanent', '--get-zones'],
            ['busctl', '--auto-start=no', '--allow-interactive-authorization=no', 'call',
             ':1.42', '/org/fedoraproject/FirewallD1/config', 'org.freedesktop.DBus.Properties',
             'Get', 'ss', 'org.fedoraproject.FirewallD1.config', 'DefaultZone']]
        with patch.object(audit.os, 'geteuid', return_value=1000), \
                patch.object(audit.subprocess, 'run', side_effect=AssertionError('Unexpected process')):
            for command in commands:
                with self.subTest(command=command), self.assertRaises(ValueError):
                    audit.command(command)

    def test_legacy_probe_returns_unknown_without_authentication_and_preserves_json_shape(self):
        with patch.object(audit.os, 'geteuid', return_value=1000), \
                patch.object(audit.subprocess, 'run', side_effect=AssertionError('Unexpected process')):
            data = audit.collect(Path.home(), ['firewall_zones', 'firewall_persistent_zones'])
        self.assertEqual(data['schema'], 1)
        self.assertTrue(all(not row['available'] and row['data'] is None for row in data['sections'].values()))

    def test_explicit_privileged_reader_keeps_existing_fixed_query_semantics(self):
        with patch.object(audit.os, 'geteuid', return_value=0), \
                patch.object(audit.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0,
                    stdout='fixture-zone\n', stderr='')) as run:
            self.assertEqual(audit.command(['firewall-cmd', '--get-active-zones']), 'fixture-zone\n')
        self.assertEqual(run.call_args.args[0], ['firewall-cmd', '--get-active-zones'])
        self.assertEqual(run.call_args.kwargs['stdin'], subprocess.DEVNULL)

    def test_legacy_dns_and_power_readers_do_not_autostart_daemons(self):
        with patch.object(audit.os, 'geteuid', return_value=1000), \
                patch.object(audit.subprocess, 'run', side_effect=AssertionError('Unexpected process')):
            data = audit.collect(Path.home(), ['dns_servers', 'power'])
        self.assertEqual(data['schema'], 1)
        self.assertTrue(all(not row['available'] and row['data'] is None for row in data['sections'].values()))
