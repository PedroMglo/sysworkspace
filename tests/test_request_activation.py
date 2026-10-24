"""Request-only activation decisions cannot infer enablement or expand deployment."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, coverage, queries, service_contracts as contracts

SYSTEM_UNIT = 'service:system:netmap-dump.service'
USER_UNIT = 'service:user:rede-vigiar.service'
TIMER = 'service:user:rede-vigiar.timer'
COMMAND = 'home:.local/bin/rede'


class RequestActivationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = catalog.build()
        cls.decisions = [e for e in cls.data['relations'] if e['relation'] == contracts.REQUEST_AUTHORITY]

    def fixture(self, identifier=SYSTEM_UNIT):
        resources = copy.deepcopy({r['id']: r for r in self.data['resources']})
        unit = resources[identifier]
        unit.pop('request_activation_review')
        unit['responsibilities']['activation'].pop('policy_authority')
        unit['responsibilities']['declaration_review'] = contracts.declaration_review(unit)
        edges = copy.deepcopy([e for e in self.decisions if e['source'] == identifier])
        return resources, edges

    def test_two_explicit_decisions_identify_existing_sources_without_enablement_or_native_claims(self):
        pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        for identifier, requester in ((SYSTEM_UNIT, COMMAND), (USER_UNIT, TIMER)):
            unit = catalog.resolve(self.data, identifier)
            activation = unit['responsibilities']['activation']
            review = unit['request_activation_review']
            with self.subTest(identifier=identifier):
                self.assertTrue(contracts.review_complete(unit))
                self.assertEqual(activation['declared'], [])
                self.assertEqual(unit['activation_intent'], 'not-declared')
                self.assertEqual(review['resource'], requester)
                self.assertEqual(review['manager'], 'manage')
                self.assertEqual(review['source']['manifest'], 'manifests/files.json')
                self.assertEqual(review['mode'], 'requester-driven')
                self.assertEqual(review['independent_enablement'], 'not-managed')
                self.assertFalse(review['effective'])
                self.assertFalse(review['deployment'])
                self.assertIn('request-authorization-and-success', review['unverified'])
                self.assertEqual(unit['responsibilities']['runtime']['observed'], 'unknown')
                self.assertEqual(unit['responsibilities']['configuration']['remaining_configuration'], 'unknown')
                self.assertEqual(unit['responsibilities']['installation_origin']['status'], 'unknown')
                self.assertNotIn('desired', unit)
                self.assertNotIn(identifier, pending)
        self.assertNotIn('service:system:ollama.service', pending)
        self.assertEqual(catalog.resolve(self.data, 'service:system:ollama.service')['group'], 'ollama-startup')
        self.assertNotIn('service:user:beszel-agent-when-docked.service', pending)
        beszel = catalog.resolve(self.data, 'service:user:beszel-agent-when-docked.service')
        self.assertEqual(beszel['observation_preservation_review']['disposition'], 'preserve-observed')
        self.assertFalse(beszel['responsibilities']['declaration_review']['complete_in_scope'])

    def test_removing_decisions_reopens_exactly_two_reviews_and_preserves_members_paths_and_plans(self):
        real = catalog.read
        def read(root, name):
            data = real(root, name)
            if name == 'catalog':
                data['relations'] = [e for e in data['relations'] if e['relation'] != contracts.REQUEST_AUTHORITY]
            return data
        before_pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline only')):
            expected_selection = queries.home_plan_selection(ws.ROOT, USER_UNIT)
            with patch.object(catalog, 'read', side_effect=read):
                without = catalog.build()
                after_pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
                self.assertEqual(queries.home_plan_selection(ws.ROOT, USER_UNIT), expected_selection)
        self.assertEqual(after_pending - before_pending, {SYSTEM_UNIT, USER_UNIT})
        self.assertFalse(before_pending - after_pending)
        self.assertEqual({r['id'] for r in self.data['resources']}, {r['id'] for r in without['resources']})
        for identifier in (SYSTEM_UNIT, USER_UNIT, 'component:netmap'):
            self.assertEqual(catalog.members(self.data, identifier), catalog.members(without, identifier))
            self.assertEqual(coverage.paths(ws.ROOT, self.data, resource=identifier),
                             coverage.paths(ws.ROOT, without, resource=identifier))
        self.assertEqual(expected_selection['home_targets'], ['.config/systemd/user/rede-vigiar.service'])
        with self.assertRaisesRegex(ValueError, 'no declared HOME targets'):
            queries.home_plan_selection(ws.ROOT, SYSTEM_UNIT)

    def test_missing_inferred_runtime_ordering_or_ambiguous_route_cannot_establish_authority(self):
        changes = (None, dict(confidence='inferred'), dict(effective=True), dict(scope='runtime'),
                   dict(relation='after'), dict(source='home:unknown'))
        for change in changes:
            resources, edges = self.fixture()
            routes = resources[SYSTEM_UNIT]['responsibilities']['activation']['request_routes']
            if change is None:
                routes.clear()
            else:
                routes[0].update(change)
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'confirmed declared request route'):
                contracts.project_request_authorities(resources, edges)
        resources, edges = self.fixture()
        routes = resources[SYSTEM_UNIT]['responsibilities']['activation']['request_routes']
        routes.append(copy.deepcopy(routes[0]))
        with self.assertRaises(ValueError):
            contracts.project_request_authorities(resources, edges)

    def test_fragment_requester_and_scope_must_be_complete_and_nonconflicting(self):
        for change in ('source-missing', 'unit-mask', 'requester-partial', 'requester-absent', 'enablement',
                       'other-authority', 'generated', 'template', 'cross-scope'):
            resources, edges = self.fixture(USER_UNIT)
            unit = resources[USER_UNIT]
            contract = unit['responsibilities']
            if change == 'source-missing':
                contract['deployment_origin']['status'] = 'not-declared'
            elif change == 'unit-mask':
                contract['deployment_origin']['candidates'][0]['kind'] = 'mask-link'
            elif change == 'requester-partial':
                resources[TIMER]['responsibilities']['deployment_origin']['status'] = 'not-declared'
            elif change == 'requester-absent':
                source = resources[TIMER]['responsibilities']['configuration']['resources'][0]['resource']
                resources[source]['declarative'] = False
                for row in resources[TIMER]['responsibilities']['activation']['declared']:
                    resources[row['resource']]['declarative'] = False
            elif change == 'enablement':
                contract['activation']['declared'] = [dict(kind='enable', manager='system')]
            elif change == 'other-authority':
                contract['activation']['policy_authority'] = dict(manager='external')
            elif change == 'generated':
                unit['published_generation'] = dict(generator='fixture')
            elif change == 'template':
                unit['name'] = 'fixture@.service'
            else:
                resources[TIMER]['scope'] = 'system'
            with self.subTest(change=change), self.assertRaises(ValueError):
                contracts.project_request_authorities(resources, edges)
        for desired in (dict(install_policy='create-only'), dict(json_keys=['private']), dict(link='/dev/null')):
            resources, edges = self.fixture()
            resources[COMMAND]['desired'].update(desired)
            with self.subTest(desired=desired), self.assertRaisesRegex(ValueError, 'complete declared requester source'):
                contracts.project_request_authorities(resources, edges)

    def test_policy_is_closed_and_duplicate_or_hypothetical_authorities_do_not_take_ownership(self):
        for change in (dict(mode='enable'), dict(independent_enablement='disabled'),
                       dict(request_relation='after'), dict(request_relation=[]), dict(reviewed_at='2026-02-30'),
                       dict(references=['https://account:PRIVATE@example.invalid']), dict(extra=True)):
            resources, edges = self.fixture()
            edges[0]['policy'].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                contracts.project_request_authorities(resources, edges)
        resources, edges = self.fixture()
        with self.assertRaisesRegex(ValueError, 'Multiple declared request'):
            contracts.project_request_authorities(resources, edges * 2)
        resources, edges = self.fixture()
        edges[0]['confidence'] = 'inferred'
        before = copy.deepcopy(resources)
        contracts.project_request_authorities(resources, edges)
        self.assertEqual(resources, before)

    def test_catalog_gate_rejects_a_decision_when_its_evidenced_route_is_no_longer_declared(self):
        real = catalog.read
        def read(root, name):
            data = real(root, name)
            if name == 'catalog':
                data['relations'] = [e for e in data['relations']
                    if not (e['source'] == COMMAND and e['target'] == SYSTEM_UNIT
                            and e['relation'] == 'may-request-start')]
            return data
        with patch.object(catalog, 'read', side_effect=read), self.assertRaisesRegex(ValueError, 'confirmed declared'):
            catalog.build()


if __name__ == '__main__':
    unittest.main()
