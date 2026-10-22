"""Host probes must report uncertainty and omit sensitive payloads."""
from pathlib import Path
import contextlib
import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import audit, catalog, network_checks

ROOT = Path(__file__).resolve().parents[1]


class HostAuditTests(unittest.TestCase):
    def test_selection_runs_only_requested_probes_and_deduplicates(self):
        selected, other = Mock(return_value='read-only'), Mock(side_effect=AssertionError('not selected'))
        with patch.object(audit, 'probes', return_value={'one': ('DYNAMIC', selected), 'two': ('SENSITIVE', other)}):
            data = audit.collect(Path('/unused'), only=['one', 'one'])
        self.assertEqual(set(data['sections']), {'one'})
        self.assertEqual(data['selected_probes'], ['one'])
        selected.assert_called_once_with()
        other.assert_not_called()

    def test_unknown_or_empty_selection_fails_before_running_any_probe(self):
        probe = Mock(side_effect=AssertionError('no read'))
        with patch.object(audit, 'probes', return_value={'one': ('DYNAMIC', probe)}):
            for selection in ([], ['unknown'], ['one', 'unknown']):
                with self.subTest(selection=selection), self.assertRaises(ValueError):
                    audit.collect(Path('/unused'), only=selection)
        probe.assert_not_called()

    def test_cli_domain_selection_reuses_the_authoritative_catalog_mapping(self):
        wanted = catalog.read(ROOT, 'catalog')['domain_observations']['networking']
        with patch.object(audit, 'collect', return_value={'sections': {}}) as collect, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ws.main(['audit', '--domain', 'networking', '--json']), 0)
        collect.assert_called_once_with(Path.home().absolute(), only=wanted)
        with patch.object(audit, 'collect', return_value={'sections': {}}) as collect, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ws.main(['audit', '--probe', 'routing_decisions', '--json']), 0)
        collect.assert_called_once_with(Path.home().absolute(), only=['routing_decisions'])

    def test_cli_domain_and_probe_selection_are_exclusive(self):
        with patch.object(audit, 'collect') as collect, contextlib.redirect_stderr(io.StringIO()), \
                self.assertRaises(SystemExit):
            ws.main(['audit', '--domain', 'networking', '--probe', 'routing_decisions'])
        collect.assert_not_called()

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


class RouteDecisionTests(unittest.TestCase):
    def command(self, argv):
        self.seen.append(argv)
        if 'link' in argv:
            return json.dumps([{'ifname': argv[-1], 'address': 'PRIVATE_MAC',
                'linkinfo': {'info_kind': 'dummy' if argv[-1] == 'ks0' else 'wireguard',
                             'info_data': {'PRIVATE': 'VALUE'}}}])
        return json.dumps([{'dev': 'ks0' if '-6' in argv else 'vpn0', 'table': '245447468',
                            'dst': 'PRIVATE_DESTINATION', 'gateway': 'PRIVATE_GATEWAY', 'prefsrc': 'PRIVATE_SOURCE',
                            'uid': 999999, 'cache': ['PRIVATE_STATE']}])

    def setUp(self):
        self.seen = []

    def test_four_existing_probes_use_kernel_metadata_without_guessing_device_owner(self):
        data = network_checks.route_decisions(ROOT, self.command)
        self.assertTrue(data['complete_in_supported_scope'])
        self.assertEqual({r['probe'] for r in data['probes']}, {'v4', 'v6', 'ts4', 'ts6'})
        self.assertEqual([r['data']['device_metadata']['kind'] for r in data['probes']],
                         ['wireguard', 'dummy', 'wireguard', 'dummy'])
        self.assertTrue(all(r['data']['table'] == 245447468 for r in data['probes']))
        self.assertNotIn('PRIVATE', json.dumps(data))
        self.assertNotIn('999999', json.dumps(data))
        self.assertEqual(len(self.seen), 6)  # One metadata read per selected device.
        probes = network_checks.rede(ROOT).PROBES
        expected = [['ip', family, '-j', 'route', 'get', destination, *(['mark', mark] if mark else [])]
                    for _, family, destination, mark, _ in probes]
        self.assertEqual([a for a in self.seen if 'route' in a], expected)
        for argv in self.seen:
            self.assertEqual(argv[0], 'ip')
            self.assertTrue('get' in argv or 'show' in argv)

    def test_omitted_table_and_type_are_not_inferred(self):
        def command(argv):
            return self.command(argv) if 'link' in argv else '[{"dev":"vpn0"}]'
        data = network_checks.route_decisions(ROOT, command)
        self.assertTrue(data['complete_in_supported_scope'])
        for row in data['probes']:
            self.assertIsNone(row['data']['table'])
            self.assertFalse(row['data']['table_reported'])
            self.assertIsNone(row['data']['route_type'])
            self.assertFalse(row['data']['type_reported'])

    def test_partial_device_read_keeps_route_but_does_not_claim_complete_metadata(self):
        def command(argv):
            if 'link' in argv:
                raise ValueError('PRIVATE_DEVICE_ERROR')
            return self.command(argv)
        data = network_checks.route_decisions(ROOT, command)
        self.assertFalse(data['complete_in_supported_scope'])
        self.assertTrue(all(r['available'] for r in data['probes']))
        self.assertTrue(all(not r['data']['device_metadata']['available'] for r in data['probes']))
        self.assertNotIn('PRIVATE', json.dumps(data))

    def test_failed_lookup_does_not_hide_successful_other_family_or_infer_blocking(self):
        def command(argv):
            if '-6' in argv:
                raise ValueError('PRIVATE_KERNEL_ERROR')
            return self.command(argv)
        data = network_checks.route_decisions(ROOT, command)
        self.assertFalse(data['complete_in_supported_scope'])
        self.assertEqual([r['available'] for r in data['probes']], [True, False, True, False])
        self.assertNotIn('PRIVATE', json.dumps(data))
        self.assertTrue(all(r['data'] is None for r in data['probes'] if not r['available']))

    def test_malformed_routes_or_wrong_device_metadata_never_look_complete(self):
        for value in ({}, [], [None], [{}], [{'dev': 'vpn0'}, {'dev': 'other'}],
                      [{'dev': 'PRIVATE bad device'}], [{'dev': 'vpn0', 'table': 'PRIVATE_TABLE'}],
                      [{'dev': 'vpn0', 'table': True}], [{'dev': 'vpn0', 'type': 'PRIVATE_TYPE'}]):
            data = network_checks.route_decisions(ROOT, lambda argv: json.dumps(value))
            with self.subTest(value=value):
                self.assertFalse(data['complete_in_supported_scope'])
                self.assertNotIn('PRIVATE', json.dumps(data))

    def test_changed_probe_contract_is_rejected_before_live_reads(self):
        original = network_checks.rede(ROOT)
        for change in ('missing', 'duplicate', 'family', 'mark', 'shape'):
            probes = copy.deepcopy(list(original.PROBES))
            if change == 'missing':
                probes.pop()
            elif change == 'duplicate':
                probes[-1] = probes[0]
            elif change == 'family':
                probes[0] = (*probes[0][:2], '::1', *probes[0][3:])
            elif change == 'mark':
                probes[-1] = (*probes[-1][:3], 'PRIVATE_MARK', probes[-1][4])
            else:
                probes[0] = None
            module = Mock(PROBES=probes)
            command = Mock(side_effect=AssertionError('no live read'))
            with self.subTest(change=change), patch.object(network_checks, 'rede', return_value=module), \
                    self.assertRaises(ValueError):
                network_checks.route_decisions(ROOT, command)
            command.assert_not_called()
