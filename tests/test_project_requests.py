"""Pinned external restart requests explain impact without acquiring authority."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, coverage, service_contracts as contracts

OWNER = 'component:ai-local-stack'
UNIT = 'service:system:ollama.service'


def fixture():
    resources = {OWNER: dict(kind='component', manager='external', classification='EXTERNAL',
                             external_repository='Example/project'), UNIT: dict(kind='service')}
    edge = dict(source=OWNER, target=UNIT, relation='may-request-restart', confidence='confirmed',
        scope='reviewed-project-command', effective=False,
        condition='Only if explicitly executed; permission and success remain unknown',
        evidence=dict(path='review.md', text='Source calls restart', external_references=[
            dict(repository='Example/project', revision='1' * 40, path='scripts/host.py', sha256='2' * 64)]))
    return resources, edge


class ProjectRequestTests(unittest.TestCase):
    def test_pinned_project_request_projects_source_evidence_and_condition_without_native_reads(self):
        resources, edge = fixture()
        with patch.object(Path, 'read_text', side_effect=AssertionError('No project reads')), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('No program execution')):
            routes = contracts.request_routes(resources, [edge, edge])
        route, = routes[UNIT]
        self.assertEqual(route['source'], OWNER)
        self.assertEqual(route['relation'], 'may-request-restart')
        self.assertEqual(route['scope'], 'reviewed-project-command')
        self.assertEqual(route['condition'], edge['condition'])
        self.assertEqual(route['evidence'], edge['evidence'])
        self.assertFalse(route['effective'])

    def test_project_request_requires_external_owner_and_own_pinned_public_reference(self):
        for change in (dict(kind='home'), dict(manager='manage'), dict(classification='OBSERVED'),
                       dict(external_repository='Different/project'), dict(external_repository='../private')):
            resources, edge = fixture()
            resources[OWNER].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                contracts.request_routes(resources, [edge])
        for change in (dict(repository='Other/project'), dict(revision='HEAD'), dict(path='/private/config'),
                       dict(path='secrets/token'), dict(sha256='unverified')):
            resources, edge = fixture()
            edge['evidence']['external_references'][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                contracts.request_routes(resources, [edge])
        for references in (None, [], 'wrong-type'):
            resources, edge = fixture()
            edge['evidence']['external_references'] = references
            with self.subTest(references=references), self.assertRaises(ValueError):
                contracts.request_routes(resources, [edge])

    def test_inferred_effective_ordering_or_unscoped_requests_do_not_become_declared_project_routes(self):
        for change in (dict(confidence='inferred'), dict(confidence='unknown'), dict(effective=True),
                       dict(scope='effective-systemd'), dict(scope='declared-command'),
                       dict(relation='after'), dict(relation='invokes')):
            resources, edge = fixture()
            edge.update(change)
            with self.subTest(change=change):
                self.assertFalse(contracts.request_routes(resources, [edge]))
        resources, edge = fixture()
        edge.pop('effective')
        self.assertFalse(contracts.request_routes(resources, [edge]))

    def test_real_ollama_request_keeps_activation_review_unknown_and_deployment_selection_unchanged(self):
        real = catalog.read
        def without_startup_intent(root, name):
            data = real(root, name)
            if name == 'system':
                data['groups']['ollama-startup'].pop('enable')
            return data
        # Isolate a project request from the separately chosen host startup action.
        with patch.object(catalog, 'read', side_effect=without_startup_intent), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline catalog only')):
            data = catalog.build()
            before = copy.deepcopy(data)
            unit = catalog.resolve(data, UNIT)
            activation = unit['responsibilities']['activation']
            route, = [r for r in activation['request_routes'] if r['relation'] == 'may-request-restart']
            self.assertEqual(route['source'], OWNER)
            reference, = route['evidence']['external_references']
            self.assertEqual(reference['repository'], 'PedroMglo/ai-local-stack')
            self.assertEqual(reference['path'], 'config/services/ollama_host.py')
            self.assertEqual(activation['declared'], [])
            self.assertEqual(activation['authorization'], 'unverified')
            self.assertEqual(activation['remaining_request_routes'], 'unknown')
            self.assertEqual(unit['activation_intent'], 'not-declared')
            self.assertNotIn('policy_authority', activation)
            self.assertFalse(contracts.review_complete(unit))
            self.assertIn('activation-authority', unit['responsibilities']['declaration_review']['missing'])
            self.assertNotIn('desired', unit)
            self.assertNotIn('origin_owner', unit)
            self.assertEqual(catalog.members(data, OWNER), {OWNER})
            self.assertNotIn(OWNER, catalog.members(data, UNIT))
            pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
            self.assertIn(UNIT, pending)
            paths = coverage.paths(ws.ROOT, data, resource=UNIT)
            self.assertFalse(any(row.get('requester') == OWNER for row in paths['request_sources']))
            graph = catalog.dependencies(data, OWNER)
            self.assertTrue(any(e['source'] == OWNER and e['target'] == UNIT
                                and e['relation'] == 'may-request-restart' for e in graph['relations']))
            self.assertEqual(data, before)

    def test_removing_only_project_request_changes_no_other_authority_or_review(self):
        data = catalog.build()
        real = catalog.read
        def read(root, name):
            result = real(root, name)
            if name == 'catalog':
                result['relations'] = [e for e in result['relations'] if e['relation'] != 'may-request-restart']
            return result
        before_pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        with patch.object(catalog, 'read', side_effect=read):
            without = catalog.build()
            after_pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        self.assertEqual(before_pending, after_pending)
        original = copy.deepcopy(catalog.resolve(data, UNIT))
        original['responsibilities']['activation']['request_routes'] = []
        self.assertEqual(original, catalog.resolve(without, UNIT))
        for identifier in (OWNER, UNIT, 'component:ollama', 'component:ai-local'):
            self.assertEqual(catalog.members(data, identifier), catalog.members(without, identifier))


if __name__ == '__main__':
    unittest.main()
