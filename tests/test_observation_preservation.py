"""Explicit observed-only choices preserve unknowns without adopting local inputs."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import binary_observations, catalog, coverage, ownership_observations, scope_exclusions


class ObservationPreservationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('No native commands')):
            cls.data = catalog.build()
        cls.metadata = catalog.read(ws.ROOT, 'catalog')
        cls.decision, = cls.metadata['observation_preservations']
        cls.identifiers = set(cls.decision['resources'])

    def test_selected_names_are_preserved_with_unknown_ownership_and_no_reconstruction(self):
        self.assertEqual(len(self.identifiers), 7)
        for identifier in self.identifiers:
            item = catalog.resolve(self.data, identifier)
            review = item['observation_preservation_review']
            self.assertEqual(review['disposition'], 'preserve-observed')
            self.assertEqual(review['reconstruction'], 'not-declared')
            self.assertEqual(review['ownership'], 'unverified')
            self.assertEqual(review['historical_origin'], 'unverified')
            self.assertEqual(review['private_recovery'], 'not-proved')
            self.assertEqual(review['native_action'], 'none')
            self.assertTrue(review['complete_in_published_scope'])
            self.assertFalse(review['effective'])
            self.assertEqual(item['classification'], 'OBSERVED')
            self.assertEqual(item['manager'], 'none')
            self.assertFalse(item['declarative'])
            self.assertNotIn('desired', item)
            self.assertNotIn('source', item)
            self.assertNotIn('scope_exclusion', item)
            self.assertNotIn('origin_owner', item)
            if item['kind'] == 'service':
                self.assertFalse(item['responsibilities']['declaration_review']['complete_in_scope'])

    def test_withdrawing_decision_reopens_only_seven_names_without_graph_or_desired_changes(self):
        original = catalog.read
        def without_decision(root, name):
            data = original(root, name)
            if name == 'catalog':
                data.pop('observation_preservations')
            return data
        with patch.object(catalog, 'read', side_effect=without_decision), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('No native commands')):
            data = catalog.build()
            previous = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        current = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        self.assertEqual(previous - current, self.identifiers)
        self.assertEqual(current - previous, set())
        self.assertEqual(data['relations'], self.data['relations'])
        self.assertEqual({r['id']: r.get('desired') for r in data['resources']},
                         {r['id']: r.get('desired') for r in self.data['resources']})
        self.assertEqual({r['id'] for r in data['resources']}, {r['id'] for r in self.data['resources']})
        for identifier in self.identifiers:
            self.assertNotIn('observation_preservation_review', catalog.resolve(data, identifier))
            self.assertEqual(catalog.members(data, identifier), catalog.members(self.data, identifier))

    def test_coverage_separates_preservation_from_ignored_queries_and_keeps_paths_available(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('No native commands')):
            report = coverage.report(ws.ROOT)
            for identifier in self.identifiers:
                scope_exclusions.require_in_scope(catalog.resolve(self.data, identifier))
                result = coverage.paths(ws.ROOT, self.data, resource=identifier)
                self.assertEqual(result['resources'], [])
                self.assertEqual(result['declared_links'], [])
        self.assertEqual({r['resource'] for r in report['observation_preservations']}, self.identifiers)
        self.assertTrue(self.identifiers.isdisjoint(r['resource'] for r in report['scope_exclusions']))
        self.assertEqual(len(report['scope_exclusions']), 7)

    def test_invalid_duplicate_unknown_or_outside_repository_decisions_are_rejected(self):
        for kind in ('date', 'path', 'fields', 'duplicate', 'unknown', 'overlap'):
            decision = copy.deepcopy(self.decision)
            values = [decision]
            if kind == 'date':
                decision['reviewed_at'] = '2026-02-30'
            elif kind == 'path':
                decision['procedure'] = '../private.md'
            elif kind == 'fields':
                decision['install'] = True
            elif kind == 'duplicate':
                decision['resources'].append(decision['resources'][0])
            elif kind == 'unknown':
                decision['resources'] = ['binary:not-published']
            elif kind == 'overlap':
                values.append(dict(decision, id='second-decision'))
            resources = {r['id']: copy.deepcopy(r) for r in self.data['resources']}
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                scope_exclusions.preserve_observations(ws.ROOT, resources, {'observation_preservations': values})

    def test_conflicting_writers_desired_classification_or_exclusions_cannot_be_hidden(self):
        identifier = 'service:user:cloud-upload-mosaic.service'
        decision = dict(self.decision, resources=[identifier])
        for kind in ('manager', 'declarative', 'desired', 'classification', 'generated', 'excluded',
                     'fragment', 'configuration', 'activation', 'authority'):
            resources = {r['id']: copy.deepcopy(r) for r in self.data['resources']}
            item = resources[identifier]
            if kind in ('manager', 'declarative', 'desired', 'classification'):
                item.update({kind: {'manager': 'manage', 'declarative': True,
                                   'desired': 'enable', 'classification': 'SENSITIVE'}[kind]})
            elif kind == 'generated':
                item['published_generation'] = {'input': 'not-captured'}
            elif kind == 'excluded':
                item['scope_exclusion'] = {'disposition': 'ignore-until-user-review'}
            elif kind in ('fragment', 'configuration'):
                item['responsibilities']['configuration'][
                    'base_fragment' if kind == 'fragment' else 'resources'] = {'manager': 'external'}
            else:
                item['responsibilities']['activation'][
                    'policy_authority' if kind == 'authority' else 'declared'] = {'manager': 'manage'}
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                scope_exclusions.preserve_observations(ws.ROOT, resources,
                    {'observation_preservations': [decision]})
        resources = {r['id']: copy.deepcopy(r) for r in self.data['resources']}
        resources['binary:cloud-upload']['declarations'] = [{'resource': 'home:example'}]
        with self.assertRaises(ValueError):
            scope_exclusions.preserve_observations(ws.ROOT, resources,
                {'observation_preservations': [dict(self.decision, resources=['binary:cloud-upload'])]})

    def test_reprojection_withdraws_only_its_annotation_and_consultation_procedure(self):
        resources = {r['id']: copy.deepcopy(r) for r in self.data['resources']}
        before = copy.deepcopy(resources)
        scope_exclusions.preserve_observations(ws.ROOT, resources, {})
        for identifier in self.identifiers:
            self.assertNotIn('observation_preservation_review', resources[identifier])
            self.assertNotIn('procedure', resources[identifier])
        for identifier in set(resources) - self.identifiers:
            self.assertEqual(resources[identifier], before[identifier])
        scope_exclusions.preserve_observations(ws.ROOT, resources, self.metadata)
        self.assertEqual(resources, before)

    def test_missing_snapshots_keep_symbolic_queries_without_manufacturing_presence(self):
        original = catalog.read
        def without_observations(root, name):
            data = original(root, name)
            if name == 'observed/services':
                return dict(schema=1, system=[], user=[])
            if name == 'observed/coverage':
                data['local_programs'] = []
                data['home_bin'] = []
            return data
        with patch.object(catalog, 'read', side_effect=without_observations), \
                patch.object(binary_observations, 'load', return_value=dict(entries=[])), \
                patch.object(ownership_observations, 'load', return_value=None), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('No discovery')):
            data = catalog.build()
        for identifier in self.identifiers:
            item = catalog.resolve(data, identifier)
            with self.subTest(identifier=identifier):
                self.assertTrue(item['query_reference'])
                self.assertEqual(item['observed'], 'unknown')
                self.assertEqual(item['origin'], 'manifests/catalog.json')
                self.assertFalse(item['declarative'])
                self.assertNotIn('desired', item)
                self.assertNotIn('published_provenance', item)
                self.assertNotIn('published_observation', item)
                self.assertEqual(item['observation_preservation_review']['current_presence'], 'not-verified')

    def test_symbolic_references_reject_invalid_names_and_private_or_traversal_paths(self):
        for identifier in ('binary:../private', 'binary:bad/name', 'binary:', 'service:other:unit.service',
                           'service:user:../private.service', 'component:private', 'system:/etc/private'):
            decision = dict(self.decision, resources=[identifier])
            with self.subTest(identifier=identifier), self.assertRaises(ValueError):
                scope_exclusions.observation_references(ws.ROOT, {'observation_preservations': [decision]})


if __name__ == '__main__':
    unittest.main()
