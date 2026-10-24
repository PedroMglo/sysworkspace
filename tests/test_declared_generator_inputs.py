"""Declared Zram input ownership must not become a native SourcePath or swap state."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import capture_inventory
import workstation as ws
from workstation_core import catalog, coverage, generated_input_policy as policy, queries, service_contracts

OUTPUT = 'service:system:dev-zram0.swap'
INPUT = 'system:/etc/systemd/zram-generator.conf'


class DeclaredGeneratorInputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = catalog.build()
        cls.resources = {r['id']: r for r in cls.data['resources']}
        cls.decision = policy.policies(capture_inventory.policy())['zram']

    def test_offline_contract_keeps_sourcepath_unknown_and_output_dynamic_without_deployment(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('No native process')):
            data = catalog.build()
            report = coverage.report(ws.ROOT)
            paths = coverage.paths(ws.ROOT, data, resource=OUTPUT)
        output = catalog.resolve(data, OUTPUT)
        review = output['declared_generator_input_review']
        self.assertEqual(output['published_generation']['input']['kind'], 'not-reported')
        self.assertIsNone(output['published_generation']['input']['resource'])
        self.assertEqual(output['classification'], 'DYNAMIC')
        self.assertFalse(output['declarative'])
        self.assertNotIn('desired', output)
        self.assertFalse(review['effective'])
        self.assertEqual(review['desired_swap_state'], 'not-declared')
        self.assertEqual(review['managed_input']['resource'], INPUT)
        self.assertEqual(review['managed_input']['manager'], 'system')
        self.assertEqual(review['external_input_references']['values'], 'not-adopted')
        self.assertIn('generator-execution-and-authenticity', review['unverified'])
        self.assertNotIn(OUTPUT, {r['resource'] for r in report['review_resources']})
        self.assertEqual(report['generated_units']['declared_input_contracts'], 1)
        self.assertEqual({r['resource'] for r in paths['resources']}, {INPUT})
        self.assertFalse(paths['declared_generator_inputs'][0]['deployment'])
        self.assertEqual(catalog.members(data, OUTPUT), {OUTPUT})
        self.assertFalse(any(e['source'] == OUTPUT and e['relation'] == 'generated-from' for e in data['relations']))
        with self.assertRaisesRegex(ValueError, 'no declared HOME targets'):
            queries.home_plan_selection(ws.ROOT, OUTPUT)

    def test_removing_only_the_policy_reopens_exactly_one_review_and_removes_only_its_derived_edge(self):
        decisions = copy.deepcopy(capture_inventory.policy())
        decisions['generated_inputs'] = [p for p in decisions['generated_inputs'] if p['kind'] != 'zram']
        original = catalog.read
        def read(root, name):
            return decisions if name == 'capture-policy' else original(root, name)
        with patch.object(catalog, 'read', side_effect=read):
            after = catalog.build()
            pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        before_pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        self.assertEqual(pending - before_pending, {OUTPUT})
        self.assertFalse(before_pending - pending)
        self.assertEqual({r['id'] for r in self.data['resources']}, {r['id'] for r in after['resources']})
        self.assertEqual([e for e in self.data['relations'] if e.get('scope') != policy.DECLARED_INPUT_SCOPE], after['relations'])
        self.assertNotIn('declared_generator_input_review', catalog.resolve(after, OUTPUT))
        self.assertEqual(self.resources[INPUT], catalog.resolve(after, INPUT))

    def test_incomplete_stale_wrong_generator_or_reported_native_source_does_not_borrow_the_contract(self):
        original = self.resources[OUTPUT]['published_generation']
        changes = [dict(scope='user'), dict(unit='dev-zram1.swap'), dict(available=False),
                   dict(fresh=False), dict(metadata_complete=False), dict(confirmed_generated=False),
                   dict(documented_generators=[]), dict(input=dict(original['input'], kind='external-uninspected'))]
        for key, value in [('name', 'systemd-ssh-generator'), ('package', 'other'), ('provider_status', 'unconfirmed')]:
            changes.append(dict(documented_generators=[dict(original['documented_generators'][0], **{key: value})]))
        for change in changes:
            with self.subTest(change=change):
                generation = dict(original, **change)
                resources = copy.deepcopy(self.resources)
                resources[OUTPUT]['published_generation'] = generation
                self.assertIsNone(policy.zram_preservation(generation, self.decision, resources))

    def test_managed_input_contract_and_deferred_selection_must_remain_exact(self):
        for key, value in [('manager', 'external'), ('declarative', False), ('target', '/etc/other')]:
            resources = copy.deepcopy(self.resources)
            resources[INPUT][key] = value
            with self.subTest(key=key):
                self.assertIsNone(policy.zram_preservation(resources[OUTPUT]['published_generation'], self.decision, resources))
        for key, value in [('mode', '0o666'), ('owner', 'fedora:fedora'), ('capture', True),
                           ('validation', 'other'), ('group', 'network'), ('source', 'other')]:
            resources = copy.deepcopy(self.resources)
            resources[INPUT]['desired'][key] = value
            with self.subTest(key=key):
                self.assertIsNone(policy.zram_preservation(resources[OUTPUT]['published_generation'], self.decision, resources))
        for key, value in [('activation', 'immediate'), ('default', True)]:
            resources = copy.deepcopy(self.resources)
            resources['system-group:zram']['desired'][key] = value
            with self.subTest(key=key):
                self.assertIsNone(policy.zram_preservation(resources[OUTPUT]['published_generation'], self.decision, resources))

    def test_additional_declared_input_or_output_writers_reopen_the_administrative_review(self):
        for kind in ('override', 'output', 'activation', 'missing-source'):
            resources = copy.deepcopy(self.resources)
            if kind == 'override':
                resources['system:/etc/systemd/zram-generator.conf.d/override.conf'] = dict(
                    id='system:/etc/systemd/zram-generator.conf.d/override.conf', kind='system',
                    target='/etc/systemd/zram-generator.conf.d/override.conf', declarative=True)
            elif kind == 'output':
                resources[OUTPUT]['desired'] = 'enable'
            elif kind == 'activation':
                resources[OUTPUT]['responsibilities']['activation']['declared'] = [dict(kind='enable')]
            else:
                resources.pop(INPUT)
            with self.subTest(kind=kind):
                self.assertIsNone(policy.zram_preservation(resources[OUTPUT]['published_generation'], self.decision, resources))

    def test_reprojection_discards_stale_review_and_relation_without_touching_reported_metadata(self):
        resources = copy.deepcopy(self.resources)
        relations = copy.deepcopy(self.data['relations'])
        self.assertEqual(policy.declaration_edges(resources, relations), relations)
        service_contracts.annotate(ws.ROOT, resources, relations)
        self.assertNotIn('declared_generator_input_review', resources[OUTPUT])
        self.assertNotIn('declared_input', resources[OUTPUT]['responsibilities']['generation'])
        self.assertEqual(resources[OUTPUT]['published_generation'], self.resources[OUTPUT]['published_generation'])
        self.assertFalse(any(e.get('scope') == policy.DECLARED_INPUT_SCOPE
                             for e in policy.declaration_edges(resources, relations)))

    def test_policy_validation_is_shared_and_precedes_native_capture(self):
        for key, value in [('manager', 'system'), ('disposition', 'preserve-local'), ('references', ['file:///etc/shadow'])]:
            changed = dict(self.decision, **{key: value})
            with self.subTest(key=key), self.assertRaises(ValueError):
                policy.policies({'generated_inputs': [changed]})
        decisions = copy.deepcopy(capture_inventory.policy())
        next(p for p in decisions['generated_inputs'] if p['kind'] == 'zram')['manager'] = 'system'
        with patch.object(capture_inventory.json, 'loads', return_value=decisions), \
                patch.object(ws, 'inventory', side_effect=AssertionError('No native capture')), \
                self.assertRaises(ValueError):
            capture_inventory.build()


if __name__ == '__main__':
    unittest.main()
