"""Fixed native API reads expose scalars, without adopting or changing firewall policy."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import audit, audit_extra, catalog

SERVICE = 'org.fedoraproject.FirewallD1'
VALUES = {'DefaultZone': 'FedoraWorkstation', 'FirewallBackend': 'nftables',
          'FlushAllOnReload': 'yes', 'CleanupOnExit': 'yes', 'IPv6_rpfilter2': 'loose',
          'StrictForwardPorts': 'no', 'NftablesTableOwner': 'yes', 'LogDenied': 'off'}


class Bus:
    def __init__(self):
        self.calls, self.owners = [], [':1.42', ':1.42']
        self.responses, self.failures = {}, set()

    def __call__(self, argv):
        self.calls.append(argv)
        prefix = ['busctl', '--auto-start=no', '--allow-interactive-authorization=no',
                  '--timeout=5', '--json=short', 'call']
        if argv[:len(prefix)] != prefix:
            raise AssertionError('Only fixed no-activation/noninteractive native calls')
        args = argv[len(prefix):]
        if args == ['org.freedesktop.DBus', '/org/freedesktop/DBus',
                    'org.freedesktop.DBus', 'GetNameOwner', 's', SERVICE]:
            owner = self.owners.pop(0)
            if isinstance(owner, Exception):
                raise owner
            return owner if isinstance(owner, dict) else json.dumps(dict(type='s', data=[owner]))
        if (args[:6] != [':1.42', '/org/fedoraproject/FirewallD1/config',
                        'org.freedesktop.DBus.Properties', 'Get', 'ss', SERVICE + '.config']
                or len(args) != 7 or args[-1] not in VALUES):
            raise AssertionError('Only selected Get properties on the bound owner')
        key = args[-1]
        if key in self.failures:
            raise ValueError('PRIVATE_AUTH_OR_ERROR')
        return self.responses.get(key, json.dumps(dict(type='v', data=[dict(type='s', data=VALUES[key])])))


class FirewalldAuditTests(unittest.TestCase):
    def test_exact_eight_native_scalars_use_one_owner_ten_read_only_calls_and_explicit_scope(self):
        bus = Bus()
        data = audit_extra.firewalld_configuration(bus)
        self.assertEqual(len(bus.calls), 10)
        self.assertEqual({k: v['value'] for k, v in data['properties'].items()}, VALUES)
        self.assertTrue(all(v['status'] == 'observed' for v in data['properties'].values()))
        self.assertTrue(data['daemon_owner_stable'])
        self.assertTrue(data['complete_in_supported_scope'])
        self.assertIn('configuration-model', data['scope'])
        self.assertIn('not file contents or desired policy', data['scope'])
        self.assertNotIn('desired', data)
        self.assertTrue(any('kernel/backend' in line for line in data['limitations']))

    def test_missing_owner_stops_before_property_reads_without_activation_or_default_assumption(self):
        for owner in (ValueError('PRIVATE_ERROR'), '', 'org.evil.Service', ':1.2;PRIVATE', ':1.' + '2' * 11):
            bus = Bus()
            bus.owners = [owner]
            with self.subTest(owner_type=type(owner).__name__), self.assertRaises(ValueError):
                audit_extra.firewalld_configuration(bus)
            self.assertEqual(len(bus.calls), 1)

    def test_invalid_or_unavailable_property_preserves_other_successes_without_raw_values(self):
        bad = [None, [], {'type': 's', 'data': ['PRIVATE_VALUE']},
               {'type': 'v', 'data': [{'type': 'b', 'data': False}]},
               {'type': 'v', 'data': [{'type': 's', 'data': 'PRIVATE_VALUE'}]},
               {'type': 'v', 'data': [{'type': 's', 'data': 'yes'}], 'PRIVATE': 'VALUE'},
               {'type': 'v', 'data': [{'type': 's', 'data': ['PRIVATE_VALUE']}]},
               {'type': 'v', 'data': []}, {'type': 'v', 'data': {}},
               {'type': 'v', 'data': [{'type': 's', 'data': 'yes'}, {'type': 's', 'data': 'no'}]}]
        for value in bad:
            bus = Bus()
            bus.responses['CleanupOnExit'] = json.dumps(value)
            data = audit_extra.firewalld_configuration(bus)
            self.assertFalse(data['complete_in_supported_scope'])
            self.assertEqual(data['properties']['CleanupOnExit']['status'], 'unknown')
            self.assertIsNone(data['properties']['CleanupOnExit']['value'])
            self.assertEqual(data['properties']['FirewallBackend']['value'], 'nftables')
            self.assertNotIn('PRIVATE', json.dumps(data))
        bus = Bus()
        bus.failures.add('LogDenied')
        data = audit_extra.firewalld_configuration(bus)
        self.assertEqual(data['properties']['LogDenied']['status'], 'unknown')
        self.assertEqual(data['properties']['DefaultZone']['value'], 'FedoraWorkstation')
        self.assertNotIn('PRIVATE', json.dumps(data))

    def test_size_type_name_and_enum_limits_are_enforced_without_raw_diagnostics(self):
        for key, raw in [('FirewallBackend', 'PRIVATE' * 2000), ('FirewallBackend', b'PRIVATE'),
                         ('DefaultZone', json.dumps(dict(type='v', data=[dict(type='s', data='a' * 18)]))),
                         ('DefaultZone', json.dumps(dict(type='v', data=[dict(type='s', data='../PRIVATE')]))),
                         ('IPv6_rpfilter2', json.dumps(dict(type='v', data=[dict(type='s', data='unsupported')])) )]:
            bus = Bus()
            bus.responses[key] = raw
            data = audit_extra.firewalld_configuration(bus)
            self.assertEqual(data['properties'][key]['status'], 'unknown')
            self.assertFalse(data['complete_in_supported_scope'])
            self.assertNotIn('PRIVATE', json.dumps(data))

    def test_daemon_restart_or_failed_revalidation_invalidates_previously_read_values(self):
        for final in (':1.99', ValueError('PRIVATE_ERROR'), 'invalid'):
            bus = Bus()
            bus.owners[-1] = final
            data = audit_extra.firewalld_configuration(bus)
            self.assertFalse(data['daemon_owner_stable'])
            self.assertFalse(data['complete_in_supported_scope'])
            self.assertTrue(all(r['status'] == 'unknown' and r['value'] is None for r in data['properties'].values()))
            self.assertNotIn('PRIVATE', json.dumps(data))

    def test_audit_selection_keeps_dynamic_classification_and_partial_completeness(self):
        bus = Bus()
        bus.failures.add('StrictForwardPorts')
        with patch.object(audit, 'command', side_effect=bus):
            result = audit.collect(Path('/unused'), only=['firewalld_configuration'])
        row = result['sections']['firewalld_configuration']
        self.assertTrue(row['available'])
        self.assertEqual(row['classification'], 'DYNAMIC')
        self.assertFalse(row['complete_in_supported_scope'])
        self.assertEqual(result['selected_probes'], ['firewalld_configuration'])

    def test_unavailable_probe_does_not_turn_daemon_absence_or_denial_into_missing_policy(self):
        command = Mock(side_effect=ValueError('PRIVATE_ERROR'))
        with patch.object(audit, 'command', command):
            result = audit.collect(Path('/unused'), only=['firewalld_configuration'])
        row = result['sections']['firewalld_configuration']
        self.assertFalse(row['available'])
        self.assertIsNone(row['data'])
        self.assertEqual(command.call_count, 1)
        self.assertNotIn('PRIVATE', json.dumps(result))

    def test_domain_and_cli_delegate_to_existing_probe_allowlist_without_desired_resources(self):
        data = catalog.build()
        root = Path(__file__).resolve().parents[1]
        mapping = catalog.read(root, 'catalog')['domain_observations']['networking']
        self.assertIn('firewalld_configuration', mapping)
        before = {r['id'] for r in data['resources'] if r.get('declarative')}
        with patch.object(audit, 'command', side_effect=Bus()), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['audit', '--probe', 'firewalld_configuration', '--json']), 0)
        result = json.loads(output.getvalue())
        self.assertEqual(result['selected_probes'], ['firewalld_configuration'])
        self.assertTrue(result['sections']['firewalld_configuration']['complete_in_supported_scope'])
        self.assertEqual(before, {r['id'] for r in catalog.build()['resources'] if r.get('declarative')})


if __name__ == '__main__':
    unittest.main()
