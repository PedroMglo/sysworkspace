"""Manual authority must not turn reconstruction candidates into native policy."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, coverage, queries, service_authorities as authorities, service_contracts

UNIT = 'service:system:sdisk-ssd-ext-attach.service'
OWNER = 'component:optional-ssd'


class ManualServiceAuthorityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline only')):
            cls.data = catalog.build()
        cls.edge = next(e for e in cls.data['relations'] if e['relation'] == authorities.MANUAL_ROLE)

    def fixture(self):
        resources = {r['id']: copy.deepcopy(r) for r in self.data['resources']}
        unit = resources[UNIT]
        unit['responsibilities']['configuration'].pop('base_fragment')
        unit['responsibilities']['activation'].pop('policy_authority')
        unit.pop('manual_service_preservation_review')
        return resources, copy.deepcopy(self.edge)

    def test_explicit_manual_contract_keeps_native_bytes_runtime_and_enablement_unknown(self):
        item = catalog.resolve(self.data, UNIT)
        contract = item['responsibilities']
        review = contract['declaration_review']
        self.assertTrue(review['complete_in_scope'])
        self.assertEqual(review['source']['kind'], 'manual-local-preservation')
        self.assertEqual(review['activation']['kind'], 'manual-local-preservation')
        self.assertEqual(contract['configuration']['base_fragment']['resource'], OWNER)
        self.assertEqual(contract['activation']['policy_authority']['desired_enablement'], 'not-declared')
        self.assertEqual(contract['activation']['declared'], [])
        self.assertEqual(item['activation_intent'], 'not-declared')
        self.assertEqual(contract['deployment_origin']['status'], 'not-declared')
        self.assertEqual(contract['runtime']['observed'], 'unknown')
        self.assertEqual(contract['installation_origin']['status'], 'unknown')
        self.assertEqual(item['manager'], 'none')
        self.assertFalse(item['declarative'])
        self.assertNotIn('desired', item)
        self.assertIn('private-parameters', item['manual_service_preservation_review']['unverified'])
        self.assertIn('manual-native-recovery', item['manual_service_preservation_review']['unverified'])
        pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        self.assertNotIn(UNIT, pending)

    def test_service_paths_find_three_candidates_without_expanding_membership_or_plan(self):
        before = copy.deepcopy(self.data)
        with patch.object(Path, 'readlink', side_effect=AssertionError('No native resolution')), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('No native calls')):
            data = coverage.paths(ws.ROOT, self.data, resource=UNIT)
        self.assertEqual(data['resources'], [])
        self.assertEqual(len(data['reconstruction_sources']), 3)
        for row in data['reconstruction_sources']:
            self.assertEqual(row['resource'], UNIT)
            self.assertEqual(row['authority'], OWNER)
            self.assertEqual(row['manager'], 'manual-native')
            self.assertEqual(row['classification'], 'MANUAL')
            self.assertFalse(row['deployment'])
            self.assertFalse(row['native_path_verified'])
        self.assertEqual(catalog.members(self.data, UNIT), {UNIT})
        self.assertEqual(self.data, before)
        with self.assertRaisesRegex(ValueError, 'no declared HOME targets'):
            queries.home_plan_selection(ws.ROOT, UNIT)
        self.assertEqual(coverage.paths(ws.ROOT, self.data, resource=UNIT, domain='security')['reconstruction_sources'], [])
        self.assertEqual(len(coverage.paths(ws.ROOT, self.data, resource=UNIT, domain='storage')['reconstruction_sources']), 3)
        self.assertEqual(len(coverage.paths(ws.ROOT, self.data, resource=OWNER)['reconstruction_sources']), 3)
        all_paths = coverage.paths(ws.ROOT, self.data)
        self.assertEqual(len([r for r in all_paths['reconstruction_sources'] if r['resource'] == OWNER]), 3)
        self.assertFalse(any(r['resource'] == UNIT for r in all_paths['reconstruction_sources']))

    def test_removing_contract_keeps_candidates_but_reopens_authority_without_changing_declarations(self):
        real = catalog.read
        def without_contract(root, name):
            value = real(root, name)
            if name == 'catalog':
                value['relations'] = [e for e in value['relations'] if e['relation'] != authorities.MANUAL_ROLE]
            return value
        with patch.object(catalog, 'read', side_effect=without_contract):
            data = catalog.build()
            pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        item = catalog.resolve(data, UNIT)
        self.assertFalse(service_contracts.review_complete(item))
        self.assertIn(UNIT, pending)
        self.assertNotIn('manual_service_preservation_review', item)
        self.assertEqual(item['responsibilities']['declaration_review']['missing'],
                         ['fragment-authority', 'activation-authority'])
        self.assertEqual(len(coverage.paths(ws.ROOT, data, resource=OWNER)['reconstruction_sources']), 3)
        self.assertEqual({r['id'] for r in data['resources']}, {r['id'] for r in self.data['resources']})
        self.assertEqual([e for e in self.data['relations'] if e['relation'] != authorities.MANUAL_ROLE], data['relations'])
        for field in ('manager', 'classification', 'declarative', 'activation_intent', 'published_observation'):
            self.assertEqual(item[field], catalog.resolve(self.data, UNIT)[field])

    def test_conflicting_writers_providers_dynamic_outputs_and_duplicate_authorities_are_rejected(self):
        changes = [lambda u: u.update(manager='system'), lambda u: u.update(declarative=True),
            lambda u: u.update(published_generation={'unknown': True}),
            lambda u: u.update(origin_owner='rpm-fixture'), lambda u: u.update(origin_candidates=['rpm-fixture']),
            lambda u: u['responsibilities']['configuration']['resources'].append(dict(role='fragment')),
            lambda u: u['responsibilities']['configuration']['resources'].append(dict(role='mask')),
            lambda u: u['responsibilities']['activation']['declared'].append(dict(kind='enable')),
            lambda u: u['responsibilities']['configuration'].update(base_fragment={'manager': 'external'}),
            lambda u: u['responsibilities']['activation'].update(policy_authority={'manager': 'application'})]
        for change in changes:
            resources, edge = self.fixture()
            change(resources[UNIT])
            with self.subTest(change=changes.index(change)), self.assertRaisesRegex(ValueError, 'conflicts'):
                authorities.project_manual(resources, [edge])
        resources, edge = self.fixture()
        with self.assertRaisesRegex(ValueError, 'Multiple manual'):
            authorities.project_manual(resources, [edge, edge])

    def test_scope_policy_owner_and_exact_fragment_mapping_are_required(self):
        for change in (dict(manager='system'), dict(disposition='enable'), dict(historical_origin='proved'),
                       dict(reconstruction='apply'), dict(recovery='automatic'), dict(reviewed_at='2026-02-30'),
                       dict(references=['https://account:PRIVATE@example.invalid'])):
            resources, edge = self.fixture()
            edge['policy'].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                authorities.project_manual(resources, [edge])
        for change in (dict(effective=True), dict(scope='runtime')):
            resources, edge = self.fixture()
            edge.update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                authorities.project_manual(resources, [edge])
        for change in (dict(manager='system'), dict(classification='MANAGED'), dict(procedure=None),
                       dict(reconstruction_sources=[])):
            resources, edge = self.fixture()
            resources[OWNER].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                authorities.project_manual(resources, [edge])

    def test_inferred_edge_does_not_assign_authority_and_annotate_discards_old_derived_policy(self):
        resources, edge = self.fixture()
        before = copy.deepcopy(resources)
        edge['confidence'] = 'inferred'
        authorities.project_manual(resources, [edge])
        self.assertEqual(resources, before)
        resources = {r['id']: copy.deepcopy(r) for r in self.data['resources']}
        service_contracts.annotate(ws.ROOT, resources, self.data['relations'])
        self.assertNotIn('manual_service_preservation_review', resources[UNIT])
        self.assertFalse(service_contracts.declaration_review(resources[UNIT])['complete_in_scope'])

    def test_missing_observation_keeps_explicit_administration_without_asserting_installed_state(self):
        real = catalog.read
        def without_services(root, name):
            return dict(schema=1, system=[], user=[]) if name == 'observed/services' else real(root, name)
        with patch.object(catalog, 'read', side_effect=without_services), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline only')):
            data = catalog.build()
        item = catalog.resolve(data, UNIT)
        self.assertTrue(service_contracts.review_complete(item))
        self.assertNotIn('published_observation', item)
        self.assertEqual(item['observed'], 'unknown')
        self.assertFalse(item['manual_service_preservation_review']['native_path_verified'])
        self.assertEqual(item['responsibilities']['runtime']['observed'], 'unknown')

    def test_manual_policy_validation_and_required_template_are_enforced_by_catalog_gate(self):
        real = catalog.read
        for missing_template in (False, True):
            def invalid(root, name):
                value = real(root, name)
                if name == 'catalog':
                    if missing_template:
                        owner = next(c for c in value['components'] if c['id'] == 'optional-ssd')
                        owner['reconstruction_sources'] = []
                    else:
                        edge = next(e for e in value['relations'] if e['relation'] == authorities.MANUAL_ROLE)
                        edge['policy']['disposition'] = 'enable'
                return value
            with self.subTest(missing_template=missing_template), \
                    patch.object(catalog, 'read', side_effect=invalid), self.assertRaises(ValueError):
                catalog.build()


if __name__ == '__main__':
    unittest.main()
