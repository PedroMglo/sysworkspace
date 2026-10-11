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


if __name__ == '__main__':
    unittest.main()
