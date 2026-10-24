"""Private generator inputs stay native; unknown SourcePath never becomes a source."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import capture_inventory
import workstation as ws
from workstation_core import catalog, coverage, generated_input_policy as policy, service_contracts

UNIT = 'service:system:sshd-unix-local.socket'
OWNER = 'component:ssh-local'


class SshInputPreservationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('No native probes')):
            cls.data = catalog.build()
            cls.resources = {r['id']: r for r in cls.data['resources']}
            cls.decision = policy.policies(capture_inventory.policy())['ssh-local']

    def test_private_preservation_does_not_attribute_a_source_or_authorize_a_listener(self):
        item = self.resources[UNIT]
        review = item['generated_input_preservation_review']
        self.assertTrue(review['complete_in_published_scope'])
        self.assertEqual(review['manager'], 'manual-native')
        self.assertEqual(review['input_reference']['resource'], OWNER)
        self.assertEqual(review['native_sourcepath'], 'not-reported')
        self.assertEqual(review['input_values'], 'native-private; not captured')
        self.assertEqual(review['desired_listener_state'], 'not-declared')
        self.assertFalse(review['effective'])
        self.assertNotIn('input_path', review)
        self.assertNotIn('source', review)
        self.assertEqual(item['published_generation']['input'], dict(kind='not-reported', path=None,
            resource=None, package=None, provider_status='not-applicable'))
        self.assertEqual(item['classification'], 'DYNAMIC')
        self.assertEqual(item['manager'], 'none')
        self.assertFalse(item['declarative'])
        self.assertNotIn('desired', item)
        self.assertEqual(item['responsibilities']['activation']['declared'], [])
        self.assertFalse(item['responsibilities']['declaration_review']['complete_in_scope'])
        self.assertIn('generated-input-review', item['responsibilities']['declaration_review']['missing'])

    def test_withdrawing_only_the_policy_reopens_only_the_socket_without_a_graph_or_writer_change(self):
        original = catalog.read
        def without_policy(root, name):
            data = original(root, name)
            if name == 'capture-policy':
                data['generated_inputs'] = [p for p in data['generated_inputs'] if p['kind'] != 'ssh-local']
            return data
        with patch.object(catalog, 'read', side_effect=without_policy), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('No native probes')):
            data = catalog.build()
            previous = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('No native probes')):
            current = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        self.assertEqual(previous - current, {UNIT})
        self.assertEqual(current - previous, set())
        self.assertEqual(data['relations'], self.data['relations'])
        self.assertEqual({r['id'] for r in data['resources']}, set(self.resources))
        self.assertNotIn('generated_input_preservation_review', catalog.resolve(data, UNIT))
        self.assertEqual(catalog.members(data, UNIT), catalog.members(self.data, UNIT))
        for item in data['resources']:
            self.assertEqual(item.get('desired'), self.resources[item['id']].get('desired'))

    def test_incomplete_changed_or_wrong_generator_metadata_cannot_borrow_the_decision(self):
        original = self.resources[UNIT]
        generation = original['published_generation']
        for change in (dict(scope='user'), dict(unit='sshd-extra.socket'), dict(available=False),
                       dict(confirmed_generated=False), dict(metadata_complete=False), dict(fresh=False),
                       dict(documented_generators=[]), dict(input=dict(generation['input'], path='/PRIVATE'))):
            item = dict(original, published_generation=dict(generation, **change))
            with self.subTest(change=change):
                self.assertIsNone(policy.ssh_preservation(item, self.decision, self.resources))
        for change in (dict(name='zram-generator'), dict(package='openssh-server'),
                       dict(provider_status='unconfirmed')):
            item = dict(original, published_generation=dict(generation,
                documented_generators=[dict(generation['documented_generators'][0], **change)]))
            with self.subTest(change=change):
                self.assertIsNone(policy.ssh_preservation(item, self.decision, self.resources))
        for change in (dict(id='service:system:sshd-extra.socket'), dict(declarative=True),
                       dict(manager='system'), dict(classification='OBSERVED'), dict(desired='enable')):
            with self.subTest(change=change):
                self.assertIsNone(policy.ssh_preservation(dict(original, **change), self.decision, self.resources))

    def test_all_three_pinned_authorities_and_the_external_component_are_required(self):
        for section, field in (('configuration', 'base_fragment'), ('activation', 'policy_authority'),
                               ('implementation', 'authority')):
            for change in (None, dict(effective=True), dict(resource='component:other'),
                           dict(manager='system'), dict(scope='live'), dict(references=[])):
                item = copy.deepcopy(self.resources[UNIT])
                if change is None:
                    del item['responsibilities'][section][field]
                else:
                    item['responsibilities'][section][field].update(change)
                with self.subTest(section=section, change=change):
                    self.assertIsNone(policy.ssh_preservation(item, self.decision, self.resources))
        for change in (dict(manager='system'), dict(classification='MANAGED'),
                       dict(external_repository='other/project'), dict(configuration_locations=[])):
            resources = dict(self.resources, **{OWNER: dict(self.resources[OWNER], **change)})
            with self.subTest(change=change):
                self.assertIsNone(policy.ssh_preservation(resources[UNIT], self.decision, resources))

    def test_declared_writers_and_activation_intent_block_delegation(self):
        for path in self.resources[OWNER]['configuration_locations']:
            for target in (path, path + '/override'):
                resources = dict(self.resources)
                resources['system:test'] = dict(id='system:test', kind='system', target=target, declarative=True)
                with self.subTest(target=target):
                    self.assertIsNone(policy.ssh_preservation(resources[UNIT], self.decision, resources))
        for section, field, value in [('configuration', 'resources', [dict(role='drop-in')]),
                                       ('activation', 'declared', [dict(kind='enable')])]:
            item = copy.deepcopy(self.resources[UNIT])
            item['responsibilities'][section][field] = value
            with self.subTest(section=section):
                self.assertIsNone(policy.ssh_preservation(item, self.decision, self.resources))

    def test_reprojection_clears_the_derived_review_and_policy_validation_precedes_capture(self):
        resources = copy.deepcopy(self.resources)
        service_contracts.annotate(ws.ROOT, resources, self.data['relations'])
        self.assertNotIn('generated_input_preservation_review', resources[UNIT])
        self.assertIsNone(policy.ssh_preservation(resources[UNIT], self.decision, resources))
        self.assertIsNone(policy.ssh_preservation(self.resources[UNIT], None, self.resources))
        for change in (dict(manager='system'), dict(disposition='enable'), dict(reviewed_at='2026-02-30')):
            data = capture_inventory.policy()
            next(p for p in data['generated_inputs'] if p['kind'] == 'ssh-local').update(change)
            with self.subTest(change=change), patch.object(capture_inventory.json, 'loads', return_value=data), \
                    patch.object(ws, 'inventory', side_effect=AssertionError('No native capture')), \
                    self.assertRaises(ValueError):
                capture_inventory.build()


if __name__ == '__main__':
    unittest.main()
