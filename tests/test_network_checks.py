"""Verify declared network policy with fixture responses; never touch the live network."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, network_checks as checks

TAILSCALE = '''tailscale (active)
  target: default
  ingress-priority: 0
  egress-priority: 0
  icmp-block-inversion: no
  interfaces: tailscale0
  sources:
  services: ssh
  ports:
  protocols:
  forward: no
  masquerade: no
  forward-ports:
  source-ports:
  icmp-blocks:
  rich rules:
'''
WORKSTATION = '''FedoraWorkstation (default, active)
  target: default
  ingress-priority: 0
  egress-priority: 0
  icmp-block-inversion: no
  interfaces: proton0 pvpnksintrf1 wlan0
  sources:
  services: samba-client mdns dhcpv6-client
  ports:
  protocols:
  forward: yes
  masquerade: no
  forward-ports:
  source-ports:
  icmp-blocks:
  rich rules:
\trule family="ipv6" port port="8767" protocol="udp" reject
\trule family="ipv4" source address="192.168.68.0/22" service name="syncthing" accept
\trule family="ipv4" port port="8767" protocol="tcp" reject
\trule family="ipv4" source address="192.168.68.0/22" service name="ssh" accept
\trule family="ipv4" port port="8767" protocol="udp" reject
\trule family="ipv6" port port="8767" protocol="tcp" reject
'''
RULES = [
    {'priority': 0, 'src': 'all', 'table': 'local'},
    {'priority': 5190, 'src': 'all', 'fwmark': '0x80000', 'fwmask': '0xff0000', 'table': 'main', 'suppress_prefixlen': 0},
    {'priority': 5200, 'src': 'all', 'fwmark': '0x80000', 'fwmask': '0xff0000', 'table': '245447468'},
    {'priority': 5210, 'src': 'all', 'fwmark': '0x80000', 'fwmask': '0xff0000', 'table': 'main'},
    {'priority': 32766, 'src': 'all', 'table': 'main'},
]


class NetworkChecks(unittest.TestCase):
    def setUp(self):
        self.data = catalog.build()
        identifiers = {r['id'] for r in checks.definitions(ws.ROOT, catalog.read(ws.ROOT, 'system'))}
        self.resources = {r['id']: r for r in self.data['resources'] if r['id'] in identifiers}

    def observe(self, identifier, text, links=None):
        def command(argv):
            if argv == ['ip', '-j', 'link', 'show']:
                return json.dumps(links if links is not None else [{'ifname': 'tailscale0'}])
            return text
        return checks.observe(self.resources[identifier], ws.ROOT, command)

    def test_catalog_derives_checks_and_component_membership_offline(self):
        with patch.object(checks.audit.subprocess, 'run', side_effect=AssertionError('offline')):
            data = catalog.build()
        self.assertEqual(len(self.resources), 6)
        for component, expected in [('routing', 'check:routing'), ('cockpit', 'check:cockpit-listeners'),
                                     ('firewall', 'check:firewalld:tailscale:runtime')]:
            self.assertIn(expected, catalog.members(data, 'component:' + component))
        self.assertNotIn('check:firewalld:tailscale:runtime', catalog.members(data, 'component:routing'))
        for row in self.resources.values():
            self.assertNotIn('source', row)  # no duplicate deployment source or writer
            self.assertTrue((ws.ROOT / row['evidence']).is_file())

    def test_owned_rules_reuse_existing_validator_and_ignore_unrelated_transients(self):
        rows = copy.deepcopy(RULES)
        rows.append({'priority': 32000, 'src': 'PRIVATE_RUNTIME_PEER', 'table': '999'})
        output = self.observe('check:routing', json.dumps(rows))
        self.assertEqual(output['status'], 'ok')
        self.assertNotIn('PRIVATE', json.dumps(output))
        rows[1]['table'] = 254
        rows[1]['fwmark'] = 524288
        rows[1]['fwmask'] = 16711680
        rows[2]['table'] = 245447468
        self.assertEqual(self.observe('check:routing', json.dumps(rows))['status'], 'ok')

    def test_missing_duplicate_changed_or_shadowed_owned_rules_are_drift(self):
        wrong = copy.deepcopy(RULES)
        wrong[2]['table'] = 'main'
        for rows in [RULES[:2], [*RULES, RULES[2]], wrong,
                     [*RULES, {'priority': 100, 'src': 'PRIVATE_PEER', 'table': 'main'}]]:
            with self.subTest(rows=rows):
                output = self.observe('check:routing', json.dumps(rows))
                self.assertEqual(output['status'], 'drift')
                self.assertNotIn('PRIVATE', json.dumps(output))

    def test_stale_routing_source_contract_is_rejected_before_live_reads(self):
        manifest = catalog.read(ws.ROOT, 'system')
        entry = next(e for e in manifest['files'] if e['path'] == checks.ROUTING)
        module = checks.rede(ws.ROOT)
        module.TS_MARK = '0x1/0x1'
        with self.assertRaisesRegex(ValueError, 'mismatch'):
            checks.integration_contract(ws.ROOT, entry, module)

    def test_zone_policy_matches_sources_ignoring_order_and_runtime_devices(self):
        self.assertEqual(self.observe('check:firewalld:tailscale:permanent', TAILSCALE)['status'], 'ok')
        self.assertEqual(self.observe('check:firewalld:tailscale:runtime', TAILSCALE)['status'], 'ok')
        self.assertEqual(self.observe('check:firewalld:FedoraWorkstation:runtime', WORKSTATION)['status'], 'ok')
        permanent = WORKSTATION.replace('proton0 pvpnksintrf1 wlan0', '')
        self.assertEqual(self.observe('check:firewalld:FedoraWorkstation:permanent', permanent)['status'], 'ok')
        self.assertEqual(self.observe('check:firewalld:FedoraWorkstation:permanent', WORKSTATION)['status'], 'drift')

    def test_missing_rule_and_extra_exposure_are_policy_drift(self):
        for text, field in [(WORKSTATION.replace('\trule family="ipv4" port port="8767" protocol="tcp" reject\n', ''), 'rich rules'),
                            (WORKSTATION.replace('  ports:', '  ports: 1025-65535/tcp'), 'ports'),
                            (WORKSTATION.replace('target: default', 'target: ACCEPT'), 'target')]:
            output = self.observe('check:firewalld:FedoraWorkstation:runtime', text)
            self.assertEqual(output['status'], 'drift')
            self.assertIn(field, output['current']['different_fields'])
            self.assertNotIn('192.168', json.dumps(output))

    def test_runtime_assignment_only_required_when_explicit_interface_exists(self):
        wrong = TAILSCALE.replace('interfaces: tailscale0', 'interfaces:')
        output = self.observe('check:firewalld:tailscale:runtime', wrong)
        self.assertEqual(output['status'], 'drift')
        self.assertIn('declared-interface-assignment', output['current']['different_fields'])
        self.assertEqual(self.observe('check:firewalld:tailscale:runtime', wrong, links=[])['status'], 'ok')
        self.assertEqual(self.observe('check:firewalld:tailscale:permanent', wrong, links=[])['status'], 'drift')

    def test_unknown_versions_formats_and_failures_are_not_clean_or_absent(self):
        for text in ('', 'PRIVATE_ERROR', TAILSCALE.replace('  ports:\n', ''),
                     TAILSCALE.replace('  target:', '  new-version-field: default\n  target:'),
                     WORKSTATION.replace('\trule ', '    rule ')):
            self.assertEqual(self.observe('check:firewalld:tailscale:runtime', text)['status'], 'unknown')
        for text in ('{}', 'null', '[{}]', '[{"priority": "PRIVATE"}]'):
            self.assertEqual(self.observe('check:routing', text)['status'], 'unknown')
        def denied(argv):
            raise ValueError('PRIVATE_CREDENTIAL')
        result = checks.observe(self.resources['check:routing'], ws.ROOT, denied)
        self.assertEqual(result['status'], 'unknown')
        self.assertNotIn('PRIVATE', json.dumps(result))

    def test_cockpit_compares_effective_configured_listeners(self):
        self.assertEqual(self.observe('check:cockpit-listeners', '[::1]:9090 (Stream)\n127.0.0.1:9090 (Stream)\n')['status'], 'ok')
        for text in ('', '0.0.0.0:9090 (Stream)\n[::]:9090 (Stream)\n'):
            self.assertEqual(self.observe('check:cockpit-listeners', text)['status'], 'drift')

    def test_unknown_source_features_require_an_explicit_adapter(self):
        for text in ('<zone><source address="PRIVATE"/></zone>',
                     '<zone><rule family="ipv4"><log prefix="PRIVATE"/><accept/></rule></zone>'):
            with self.assertRaises(ValueError):
                checks.zone_contract(text)
        with self.assertRaises(ValueError):
            checks.socket_contract('[Socket]\nListenDatagram=9090\n')

    def test_zone_xml_refuses_entities_dtd_and_oversized_sources(self):
        for text in ('<!DOCTYPE zone [<!ENTITY leak SYSTEM "file:///never-read">]><zone>&leak;</zone>',
                     '<!DOCTYPE zone [<!ENTITY a "EXPANDED">]><zone>&a;</zone>',
                     '<zone>' + ' ' * (1024 * 1024) + '</zone>', '<zone>'):
            with self.subTest(text=text[:70]), self.assertRaises(ValueError):
                checks.zone_contract(text)

    def test_observation_has_a_fixed_read_only_command_surface(self):
        seen = []
        def command(argv):
            seen.append(argv)
            if argv[0] == 'firewall-cmd':
                return TAILSCALE
            if argv[0] == 'systemctl':
                return ''
            return json.dumps(RULES if 'rule' in argv else [{'ifname': 'tailscale0'}])
        for resource in self.resources.values():
            checks.observe(resource, ws.ROOT, command)
        for argv in seen:
            self.assertIn(argv[0], ('ip', 'firewall-cmd', 'systemctl'))
            self.assertFalse(any(x in argv for x in ('sudo', 'add', 'del', 'reload', '--reload', 'start', 'restart')))
        self.assertIn(['ip', '-4', '-j', 'rule', 'show'], seen)
        self.assertIn(['systemctl', 'show', 'cockpit.socket', '--property=Listen', '--value'], seen)


if __name__ == '__main__':
    unittest.main()
