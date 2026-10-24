import base64
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system


class SystemManifestTests(unittest.TestCase):
    def test_every_file_has_a_source_and_valid_mode(self):
        for entry in system.MANIFEST['files']:
            self.assertTrue(system.repo_file(entry['path']).is_file(), entry['path'])
            self.assertIn(entry['mode'], ('0o644', '0o755', '0o440'))
            self.assertTrue(entry['path'].startswith(('/etc/', '/usr/local/')), entry['path'])

    def test_user_placeholder_is_substituted(self):
        rule = '/etc/polkit-1/rules.d/50-netmap-dump.rules'
        self.assertIn(b'@USER@', system.repo_file(rule).read_bytes())
        self.assertNotIn(b'@USER@', system.wanted(rule))

    def test_transaction_carries_content_and_ordered_actions(self):
        tx = system.transaction(['session', 'power', 'network'], compile_selinux=False)
        rule = next(f for f in tx['files'] if f['path'].endswith('50-netmap-dump.rules'))
        self.assertEqual(base64.b64decode(rule['content_b64']), system.wanted(rule['path']))
        self.assertEqual(rule['sha256'], hashlib.sha256(system.wanted(rule['path'])).hexdigest())
        self.assertEqual([f['path'] for f in tx['files']],
                         [f['path'] for f in system.files_for(['session', 'power', 'network'])])
        kinds = [(a['kind'], a.get('unit') or a.get('name')) for a in tx['actions']]
        self.assertEqual(kinds[0], ('daemon-reload', None))
        self.assertLess(kinds.index(('disable', 'gdm.service')), kinds.index(('enable', 'greetd.service')))
        self.assertLess(kinds.index(('selinux', 'local-powerprofiles')), kinds.index(('disable', 'tuned.service')))
        gdm = next(a for a in tx['actions'] if a.get('unit') == 'gdm.service')
        self.assertFalse(gdm['now'], 'gdm não pode ser parado com a sessão aberta')
        fw = next(a for a in tx['actions'] if a['kind'] == 'firewall-reload')
        self.assertEqual(fw['watch'], ['/etc/firewalld/'])

    def test_dry_run_prints_transaction_without_content(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            system.apply(['network'], dry=True)
        tx = json.loads(out.getvalue())
        self.assertTrue(tx['files'])
        self.assertTrue(all('content_b64' not in f and 'sha256' in f for f in tx['files']))

    def test_restart_watch_points_at_managed_files(self):
        paths = [f['path'] for f in system.MANIFEST['files']]
        for g, spec in system.MANIFEST['groups'].items():
            for r in spec.get('restart', []):
                for w in r['watch']:
                    self.assertTrue(any(p.startswith(w) for p in paths), (g, w))

    def test_predict_marks_actions(self):
        changes = [('UPDATE', {'path': '/etc/systemd/resolved.conf.d/10-no-llmnr.conf', 'group': 'network'}, b''),
                   ('ROOT?', {'path': '/etc/firewalld/zones/tailscale.xml', 'group': 'network'}, PermissionError)]
        states = {'proton-tailscale-routing.service': 'enabled', 'cockpit.socket': 'disabled'}
        with mock.patch.object(system, 'unit_state', lambda u: states[u]):
            got = {label: state for state, _g, label, _w in system.predict(['network'], changes)}
        self.assertEqual(got, {'daemon-reload': 'RUN', 'enable proton-tailscale-routing.service': 'ok',
                               'enable cockpit.socket': 'RUN', 'firewall-reload': 'MAYBE',
                               'restart systemd-resolved.service': 'RUN'})

    def test_performance_plan_explains_kernel_runtime_backup_and_recovery(self):
        changes = [('CREATE', {'path': '/etc/sysctl.d/99-swappiness.conf', 'group': 'performance'}, b'')]
        prediction = system.predict(['performance'], changes)
        row = next(row for row in prediction if row[2] == 'restart systemd-sysctl.service')
        self.assertEqual(row[0], 'RUN')
        self.assertIn('guarda escalares sysctl', row[3])
        self.assertIn('rollback protege', row[3])

    def test_diff_reports_mode_and_owner(self):
        entry = system.MANIFEST['files'][0]
        with tempfile.TemporaryDirectory() as tmp:
            live = Path(tmp) / 'f'
            live.write_bytes(system.wanted(entry['path']))
            live.chmod(0o600)
            fake = dict(entry, path=str(live))
            with mock.patch.object(system, 'files_for', lambda _g: [fake]), \
                    mock.patch.object(system, 'wanted', lambda _p: live.read_bytes()), \
                    mock.patch.object(system, 'owner_ids', lambda _e: (os.getuid(), os.getgid())):
                self.assertEqual(system.diff(['x'])[0][0], 'MODE')
                live.chmod(int(entry['mode'], 8))
                self.assertEqual(system.diff(['x'])[0][0], 'OK')

    def test_manual_group_is_never_default(self):
        self.assertFalse(system.MANIFEST['groups']['yubikey']['default'])
        defaults = [g for g, s in system.MANIFEST['groups'].items() if s.get('default')]
        self.assertNotIn('yubikey', defaults)


class FirewallZoneTests(unittest.TestCase):
    """A zona do Wi-Fi/VPN segue em redes públicas: nada de intervalos de portas abertos."""

    def zone(self):
        import xml.etree.ElementTree as ET
        return ET.parse(system.repo_file('/etc/firewalld/zones/FedoraWorkstation.xml')).getroot()

    def test_no_open_ports_on_wifi_zone(self):
        self.assertEqual(self.zone().findall('port'), [])

    def test_lan_only_services_require_a_source(self):
        z = self.zone()
        services = {s.get('name') for s in z.findall('service')}
        self.assertTrue(services <= {'dhcpv6-client', 'samba-client', 'mdns'}, services)
        for rule in z.findall('rule'):
            if rule.find('accept') is not None:
                self.assertIsNotNone(rule.find('source'), 'accept sem origem')


if __name__ == '__main__':
    unittest.main()
