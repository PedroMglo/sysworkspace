"""Household scope, privacy and prefix validation; no real traffic or containers."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import household

ROOT = Path(__file__).resolve().parents[1]


class HouseholdTests(unittest.TestCase):
    def args(self, *argv):
        p = argparse.ArgumentParser()
        household.add_parser(p.add_subparsers(dest='command'))
        return p.parse_args(['home', *argv])

    def test_authoritative_intent_is_candidate_only(self):
        value = household.load(ROOT)
        self.assertFalse(value['production']['automatic_activation'])
        self.assertTrue(all(r['state'] == 'candidate' for r in value['networks']))

    def test_duplicate_and_overlapping_candidates_fail(self):
        value = household.load(ROOT)
        for prefix in ('192.168.10.0/24', '192.168.10.0/25'):
            broken = deepcopy(value)
            broken['networks'][1]['prefix'] = prefix
            with patch.object(household, 'checked_json', return_value=broken), self.assertRaises(ValueError):
                household.load(ROOT)

    def test_overlap_ignores_defaults_but_not_broad_routes(self):
        candidates = [{'id': 'iot', 'prefix': '192.168.20.0/24'}]
        self.assertEqual(household.overlaps(candidates, [{'dst': 'default'}, {'dst': '0.0.0.0/0'}]), [])
        rows = household.overlaps(candidates, [{'dst': '192.168.0.0/16', 'dev': 'vpn'}, {'dst': 'fe80::/64'}])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['interface'], 'vpn')

    def test_bad_runtime_response_is_unavailable(self):
        with patch.object(household.network, 'run', return_value={'available': True, 'text': '{}'}):
            self.assertFalse(household.read(['ip'])['available'])

    def test_inventory_rejects_duplicates_addresses_and_unknown_fields(self):
        row = dict.fromkeys(household.FIELDS, None)
        row.update(id='synthetic-sensor', cloud_dependency='unknown')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'inventory.json'
            for rows in ([row, row], [row | {'ip': 'invalid'}], [row | {'token': 'no'}]):
                path.write_text(json.dumps(dict(schema=1, devices=rows)))
                with self.assertRaises(ValueError):
                    household.devices(path)
            path.write_text(json.dumps(dict(schema=1, devices=[row])))
            self.assertEqual(household.devices(path)[0]['id'], 'synthetic-sensor')

    def test_missing_inventory_is_empty_not_discovered_devices(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(household.devices(Path(tmp) / 'missing.json'), [])

    def test_inventory_refuses_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'link'
            path.symlink_to('/nonexistent')
            with self.assertRaises(ValueError):
                household.devices(path)

    def test_default_observation_is_passive_and_redacted(self):
        def reader(argv):
            if 'neigh' in argv:
                return {'available': True, 'data': [{'dst': '192.168.1.1', 'lladdr': 'aa:bb:cc:dd:ee:ff', 'state': ['REACHABLE']}]}
            return {'available': True, 'data': []}
        with patch.object(household, 'read', side_effect=reader), \
                patch.object(household.network, 'run', return_value={'available': True, 'text': ''}), \
                patch.object(household.network, 'status', return_value={}), \
                patch.object(household, 'runtime_networks') as runtimes, \
                patch.object(household, 'active_checks') as active:
            data = household.observe(ROOT)
        runtimes.assert_not_called()
        active.assert_not_called()
        self.assertNotIn('aa:bb:cc:dd:ee:ff', json.dumps(data))
        self.assertNotIn('192.168.1.1', json.dumps(data))
        self.assertFalse(data['inventory']['observed'][0]['adopted'])

    def test_plan_does_not_observe_or_apply(self):
        with patch.object(household, 'observe') as observe, patch('builtins.print'):
            self.assertEqual(household.handle(self.args('plan'), ROOT), 0)
        observe.assert_not_called()

    def test_invalid_execution_options_refused_before_observation(self):
        for argv in (('status', '--execute'), ('status', '--active'), ('doctor', '--workloads')):
            with patch.object(household, 'observe') as observe, self.assertRaises(ValueError):
                household.handle(self.args(*argv), ROOT)
            observe.assert_not_called()

    def test_existing_snapshot_prevents_collection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'existing'
            path.touch()
            with patch.object(household, 'observe') as observe, self.assertRaises(ValueError):
                household.handle(self.args('status', '--output', str(path)), ROOT)
            observe.assert_not_called()

    def test_lab_mutations_are_delegated_only_with_explicit_flag(self):
        with patch.object(Path, 'is_file', return_value=True), patch.object(Path, 'is_symlink', return_value=False), \
                patch.object(household.subprocess, 'call', return_value=0) as call:
            household.handle(self.args('lab', 'start'), ROOT)
            self.assertNotIn('--execute', call.call_args.args[0])
            household.handle(self.args('lab', 'start', '--execute'), ROOT)
            self.assertIn('--execute', call.call_args.args[0])

    def test_production_service_delegates_to_project_without_activating_host(self):
        with patch.object(Path, 'is_file', return_value=True), patch.object(Path, 'is_symlink', return_value=False), \
                patch.object(household.subprocess, 'call', return_value=0) as call:
            household.handle(self.args('service', 'configure'), ROOT)
            argv = call.call_args.args[0]
            self.assertTrue(argv[1].endswith('/home-infrastructure/home.py'))
            self.assertEqual(argv[2], 'configure')
            self.assertNotIn('--execute', argv)
            self.assertNotIn('systemctl', argv)

    def test_release_deployment_requires_exact_tag_and_explicit_execution(self):
        with patch.object(Path, 'is_file', return_value=True), patch.object(Path, 'is_symlink', return_value=False), \
                patch.object(household.subprocess, 'call', return_value=0) as call:
            with self.assertRaises(ValueError):
                household.handle(self.args('service', 'deploy'), ROOT)
            household.handle(self.args('service', 'deploy', '--release', 'v0.1.0'), ROOT)
            self.assertEqual(call.call_args.args[0][-2:], ['--tag', 'v0.1.0'])
            self.assertNotIn('--execute', call.call_args.args[0])
            household.handle(self.args('service', 'deploy', '--release', 'v0.1.0', '--execute'), ROOT)
            self.assertIn('--execute', call.call_args.args[0])

    def test_passive_view_never_activates_inactive_avahi(self):
        commands = []
        def run(argv, **kwargs):
            commands.append(argv)
            return dict(available=False, text='inactive')
        with patch.object(household, 'read', return_value={'available': False, 'data': None}), \
                patch.object(household.network, 'run', side_effect=run), \
                patch.object(household.network, 'status', return_value={}):
            value = household.observe(ROOT)
        self.assertFalse(value['discovery']['available'])
        self.assertFalse(any(c[0] == 'avahi-browse' for c in commands))
