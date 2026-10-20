"""Host probes must report uncertainty and omit sensitive payloads."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import audit


class HostAuditTests(unittest.TestCase):
    def test_failures_are_not_absence_and_do_not_echo_output(self):
        process = subprocess.CompletedProcess(['nft'], 1, 'PRIVATE_TOKEN', 'PRIVATE_ERROR')
        with patch.object(audit.subprocess, 'run', return_value=process), \
                patch.object(audit, 'probes', return_value={'nft': ('DYNAMIC', lambda: audit.command(['nft']))}):
            data = audit.collect(Path('/tmp'))
        self.assertFalse(data['sections']['nft']['available'])
        self.assertIsNone(data['sections']['nft']['data'])
        self.assertNotIn('PRIVATE', json.dumps(data))

    def test_links_do_not_retain_mac_or_peer_identity(self):
        raw = [{'ifname': 'tailscale0', 'operstate': 'UP', 'link_type': 'none',
                'address': 'PRIVATE_MAC', 'ifalias': 'PRIVATE_PEER'}]
        with patch.object(audit, 'command', return_value=json.dumps(raw)):
            output = audit.links()
        self.assertEqual(output[0]['ifname'], 'tailscale0')
        self.assertNotIn('PRIVATE', json.dumps(output))

    def test_names_never_follow_an_external_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'alias'
            path.symlink_to('/etc', target_is_directory=True)
            self.assertEqual(audit.names(path), {'classification': 'EXTERNAL', 'entries': None})

    def test_names_reject_symlinked_home_and_ancestors_before_enumeration(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            external = root / 'external'
            directory = external / 'account/.config/autostart'
            directory.mkdir(parents=True)
            (directory / 'PRIVATE_FILENAME.desktop').touch()
            (root / 'home').symlink_to(external / 'account', target_is_directory=True)
            (root / 'ancestor').symlink_to(external, target_is_directory=True)
            home = root / 'local-home'
            home.mkdir()
            (home / '.config').symlink_to(external / 'account/.config', target_is_directory=True)
            for path in (root / 'home/.config/autostart',
                         root / 'ancestor/account/.config/autostart', home / '.config/autostart'):
                with self.subTest(path=path), patch.object(Path, 'iterdir') as enumerate_directory:
                    self.assertEqual(audit.names(path), {'classification': 'EXTERNAL', 'entries': None})
                    enumerate_directory.assert_not_called()

    def test_symlinked_ancestor_remains_external_for_missing_or_internal_targets(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / 'local-config/autostart').mkdir(parents=True)
            (home / '.config').symlink_to(home / 'local-config', target_is_directory=True)
            (home / 'dangling').symlink_to(home / 'missing', target_is_directory=True)
            for path in (home / '.config/autostart', home / '.config/absent', home / 'dangling/autostart'):
                with self.subTest(path=path), patch.object(Path, 'iterdir') as enumerate_directory:
                    self.assertEqual(audit.names(path), {'classification': 'EXTERNAL', 'entries': None})
                    enumerate_directory.assert_not_called()

    def test_names_preserve_local_empty_missing_and_sorted_entries(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / '.config/autostart'
            directory.mkdir(parents=True)
            self.assertEqual(audit.names(directory), {'entries': []})
            self.assertEqual(audit.names(root / 'absent'), {'entries': [], 'exists': False})
            for name in ('z.desktop', 'a.desktop'):
                (directory / name).touch()
            self.assertEqual(audit.names(directory), {'entries': ['a.desktop', 'z.desktop']})

    def test_directory_probe_reports_external_without_exposing_filenames(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'external/autostart').mkdir(parents=True)
            (root / 'external/autostart/PRIVATE_FILENAME.desktop').touch()
            (root / '.config').symlink_to(root / 'external', target_is_directory=True)
            path = root / '.config/autostart'
            with patch.object(audit, 'probes', return_value={
                    'directories': ('OBSERVED', lambda: audit.directories([path]))}):
                result = audit.collect(root)
            self.assertEqual(result['sections']['directories']['data'][str(path)],
                             {'available': True, 'classification': 'EXTERNAL', 'entries': None})
            self.assertNotIn('PRIVATE_FILENAME', json.dumps(result))

    def test_unreadable_integration_directory_does_not_hide_other_directories(self):
        def names(path):
            if path.name == 'private':
                raise PermissionError()
            return {'entries': ['unit.container']}
        with patch.object(audit, 'names', side_effect=names):
            result = audit.directories([Path('/example/private'), Path('/example/readable')])
        self.assertFalse(result['/example/private']['available'])
        self.assertEqual(result['/example/readable']['entries'], ['unit.container'])

    def test_ports_show_exposure_without_process_arguments(self):
        raw = 'tcp LISTEN 0 4096 127.0.0.1:9090 0.0.0.0:*\nudp UNCONN 0 0 [::]:5353 [::]:*\n'
        with patch.object(audit, 'command', return_value=raw):
            ports = audit.ports()
        self.assertEqual({r['exposure'] for r in ports}, {'loopback', 'non-loopback'})

    def test_command_is_bounded_without_shell_or_privilege_escalation(self):
        with patch.object(audit.subprocess, 'run', return_value=subprocess.CompletedProcess(['test'], 0, 'ok')) as run:
            self.assertEqual(audit.command(['test']), 'ok')
        self.assertEqual(run.call_args.kwargs['timeout'], 12)
        self.assertNotIn('shell', run.call_args.kwargs)
        self.assertEqual(run.call_args.kwargs['stdin'], subprocess.DEVNULL)

    def test_partial_metadata_is_not_reported_as_complete_observation(self):
        with patch.object(audit, 'probes', return_value={'boot_policy': ('OBSERVED', lambda:
                {'complete_in_supported_scope': False, 'sources': {}})}):
            value = audit.collect(Path('/unused'))['sections']['boot_policy']
        self.assertTrue(value['available'])
        self.assertFalse(value['complete_in_supported_scope'])
