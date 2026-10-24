"""Request navigation must never broaden deployment or inspect live link targets."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, coverage, queries, service_contracts

SERVICE = 'service:user:rede-vigiar.service'
TIMER = 'service:user:rede-vigiar.timer'
FRAGMENT = 'home:.config/systemd/user/rede-vigiar.timer'
ACTIVATION = 'home:.config/systemd/user/timers.target.wants/rede-vigiar.timer'


class ServicePathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline only')):
            cls.data = catalog.build()

    def test_timer_request_sources_locate_fragment_and_link_without_enabling_or_expanding_plan(self):
        before = copy.deepcopy(self.data)
        item = catalog.resolve(self.data, SERVICE)
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('No live queries')):
            data = coverage.paths(ws.ROOT, self.data, resource=SERVICE)
        self.assertEqual({r['resource'] for r in data['request_sources']}, {FRAGMENT, ACTIVATION})
        self.assertEqual({r['resource'] for r in data['resources']}, {'home:.config/systemd/user/rede-vigiar.service'})
        link = next(r for r in data['request_sources'] if r['resource'] == ACTIVATION)
        self.assertIsNone(link['source'])
        self.assertEqual(link['manifest'], 'manifests/files.json')
        self.assertIn('rede-vigiar.timer', link['link_target'])
        for row in data['request_sources']:
            self.assertEqual(row['requester'], TIMER)
            self.assertEqual(row['selected_service'], SERVICE)
            self.assertEqual(row['relation'], 'triggers')
            self.assertFalse(row['effective'])
            self.assertFalse(row['deployment'])
            self.assertFalse(row['selected_member'])
        self.assertEqual(item['responsibilities']['activation']['declared'], [])
        self.assertEqual(item['responsibilities']['runtime']['observed'], 'unknown')
        selection = queries.home_plan_selection(ws.ROOT, SERVICE)
        self.assertEqual(selection['home_targets'], ['.config/systemd/user/rede-vigiar.service'])
        self.assertEqual(self.data, before)

    def test_on_demand_command_source_is_a_reference_not_a_home_target_of_the_system_service(self):
        query = 'service:system:netmap-dump.service'
        data = coverage.paths(ws.ROOT, self.data, resource=query)
        self.assertEqual([r['resource'] for r in data['request_sources']], ['home:.local/bin/rede'])
        row = data['request_sources'][0]
        self.assertEqual(row['roles'], ['command'])
        self.assertEqual(row['relation'], 'may-request-start')
        self.assertFalse(row['deployment'])
        self.assertIsNotNone(row['source'])
        with self.assertRaisesRegex(ValueError, 'no declared HOME targets'):
            queries.home_plan_selection(ws.ROOT, query)

    def test_declared_links_include_masks_and_activation_without_reading_any_target(self):
        with patch.object(Path, 'readlink', side_effect=AssertionError('No link target lookup')), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('No systemd calls')):
            mask = coverage.paths(ws.ROOT, self.data, resource='service:user:hyprpolkitagent.service')
            activation = coverage.paths(ws.ROOT, self.data, resource=TIMER)
        self.assertTrue(any(r['link_target'] == '/dev/null' for r in mask['declared_links']))
        row = next(r for r in activation['declared_links'] if r['resource'] == ACTIVATION)
        self.assertIsNone(row['source'])
        self.assertEqual(row['source_role'], 'declared-link')
        self.assertIn('not resolved or inspected', row['scope'])

    def test_component_member_references_remain_explicit_without_becoming_new_selection(self):
        before = catalog.members(self.data, 'component:netmap')
        data = coverage.paths(ws.ROOT, self.data, resource='netmap')
        timer = [r for r in data['request_sources'] if r['selected_service'] == SERVICE]
        self.assertEqual({r['resource'] for r in timer}, {FRAGMENT, ACTIVATION})
        self.assertTrue(all(r['selected_member'] for r in timer))
        self.assertTrue(all(r['deployment'] is False for r in timer))
        self.assertIn(ACTIVATION, {r['resource'] for r in data['declared_links']})
        self.assertEqual(catalog.members(self.data, 'component:netmap'), before)

    def test_unknown_inferred_or_runtime_routes_do_not_become_declared_paths(self):
        resources = {r['id']: r for r in self.data['resources']}
        original = catalog.resolve(self.data, SERVICE)
        for change in (dict(effective=True), dict(confidence='inferred'), dict(scope='runtime'),
                       dict(relation='after'), dict(source='service:user:unknown.service')):
            item = copy.deepcopy(original)
            item['responsibilities']['activation']['request_routes'][0].update(change)
            with self.subTest(change=change):
                self.assertEqual(service_contracts.request_configurations(resources, item), [])
        changed = copy.deepcopy(resources)
        for name in (FRAGMENT, ACTIVATION):
            changed[name]['declarative'] = False
        self.assertEqual(service_contracts.request_configurations(changed, original), [])

    def test_request_paths_are_one_hop_and_respect_domain_filter_without_changing_the_graph(self):
        data = copy.deepcopy(self.data)
        resources = {r['id']: r for r in data['resources']}
        resources[TIMER]['responsibilities']['activation']['request_routes'].append(dict(
            source='home:PRIVATE_UNINSPECTED', relation='may-request-start', scope='declared-command',
            effective=False, evidence=dict(path='PRIVATE_UNINSPECTED', text='PRIVATE')))
        before = copy.deepcopy(data)
        result = coverage.paths(ws.ROOT, data, resource=SERVICE)
        self.assertEqual({r['resource'] for r in result['request_sources']}, {FRAGMENT, ACTIVATION})
        self.assertNotIn('PRIVATE', json.dumps(result))
        other = coverage.paths(ws.ROOT, data, resource=SERVICE, domain='security')
        self.assertEqual(other['request_sources'], [])
        self.assertEqual(other['declared_links'], [])
        self.assertEqual(other['resources'], [])
        self.assertEqual(data, before)

    def test_cli_json_exposes_request_context_with_no_native_backend(self):
        output = io.StringIO()
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('No native backend')), \
                contextlib.redirect_stdout(output):
            self.assertEqual(ws.main(['paths', SERVICE, '--json']), 0)
        result = json.loads(output.getvalue())
        self.assertEqual(len(result['request_sources']), 2)
        self.assertIn('not activation intent', result['request_sources_scope'])


if __name__ == '__main__':
    unittest.main()
