import contextlib
import io
import json
from pathlib import Path
import sys
import unittest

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

    def test_root_script_backs_up_before_replacing(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            system.apply(['network'], dry=True)
        script = out.getvalue()
        self.assertIn('set -euo pipefail', script)
        self.assertIn('/var/backups/fedora-hyprland/', script)
        for entry in system.files_for(['network']):
            backup = script.index('"$B"' + entry['path'])
            install = script.index('install -D -m ' + entry['mode'][2:] + ' "$B/.new" ' + entry['path'])
            self.assertLess(backup, install, entry['path'])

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
