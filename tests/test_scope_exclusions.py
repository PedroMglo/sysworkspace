"""User exclusions preserve the machine and cannot suppress managed drift."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import binary_provenance, catalog, coverage, drift, effective_units, queries, scope_exclusions


class ScopeExclusionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = catalog.build()

    def test_user_decision_is_separate_from_provenance_and_shared_ollama_management(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline only')):
            report = coverage.report(ws.ROOT)
        excluded = {r['resource'] for r in report['scope_exclusions']}
        pending = {r['resource'] for r in report['review_resources']}
        for identifier in ('binary:@', 'binary:symbiont'):
            item = catalog.resolve(self.data, identifier)
            self.assertIn(identifier, excluded)
            self.assertNotIn(identifier, pending)
            self.assertEqual(item['scope_exclusion']['disposition'], 'ignore-until-user-review')
            self.assertEqual(item['scope_exclusion']['native_action'], 'none')
            self.assertEqual(item['manager'], 'none')
            self.assertFalse(item['declarative'])
            self.assertFalse(item['provenance_review_complete'])
            self.assertNotIn('manual_entry_preservation_review', item)
            self.assertNotIn('desired', item)
        self.assertNotIn('scope_exclusion', catalog.resolve(self.data, 'service:system:ollama.service'))
        self.assertNotIn('scope_exclusion', catalog.resolve(self.data, 'system:/etc/systemd/system/ollama.service'))
        self.assertNotIn('service:system:ollama.service', pending)
        self.assertEqual(catalog.resolve(self.data, 'service:system:ollama.service')['group'], 'ollama-startup')

    def test_withdrawing_exclusion_reopens_exactly_two_reviews_and_preserves_history_graph_and_writers(self):
        metadata = copy.deepcopy(catalog.read(ws.ROOT, 'catalog'))
        metadata.pop('scope_exclusions')
        original = catalog.read
        def read(root, name):
            return metadata if name == 'catalog' else original(root, name)
        with patch.object(catalog, 'read', side_effect=read):
            after = catalog.build()
            pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        before = copy.deepcopy(self.data)
        for item in before['resources']:
            item.pop('scope_exclusion', None)
        self.assertEqual(before, after)
        current = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        self.assertEqual(pending - current, {'binary:@', 'binary:symbiont'})

    def test_explicit_ignored_queries_refuse_before_native_metadata_or_commands(self):
        with patch.object(binary_provenance, 'locations', side_effect=AssertionError('No path probes')), \
                patch.object(effective_units, 'selection', side_effect=AssertionError('No systemd selection')), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('No native commands')):
            for name in ('@', 'symbiont'):
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'excluded by user'):
                    binary_provenance.collect(self.data, name, Path('/not-read'))
            for resource in ('ai-local', 'service:user:ai-local-ollama-unix-bridge.service'):
                with self.subTest(resource=resource), self.assertRaisesRegex(ValueError, 'excluded by user'):
                    effective_units.collect(self.data, resource)
            with self.assertRaisesRegex(ValueError, 'excluded by user'):
                queries.home_plan_selection(ws.ROOT, 'ai-local')

    def test_binary_batch_omits_ignored_names_before_python_scan_or_per_name_collection(self):
        data = dict(self.data, resources=[r for r in self.data['resources'] if r['id'] in ('binary:@', 'binary:symbiont')])
        with patch.object(binary_provenance.python_user_provenance, 'scan', side_effect=AssertionError('No Python scan')), \
                patch.object(binary_provenance, 'collect', side_effect=AssertionError('No per-name probes')):
            result = binary_provenance.collect_catalog(data, Path('/not-read'))
        self.assertEqual(result['excluded_names'], ['@', 'symbiont'])
        self.assertEqual(result['results'], [])
        self.assertEqual(result['names'], 0)

    def test_drift_of_ignored_component_has_no_native_probe_and_does_not_claim_absence(self):
        with patch.object(ws, 'section', side_effect=AssertionError('No native probe')), \
                patch.object(ws.packages, 'load', side_effect=AssertionError('No package planning')):
            result = drift.collect(ws, Path('/not-read'), 'original', component='ai-local')
        self.assertEqual(result['summary']['excluded'], 1)
        self.assertEqual(result['summary']['persistent_drift'], 0)
        self.assertIsNone(result['resources'][0]['current'])
        self.assertIsNone(result['resources'][0]['desired'])

    def test_invalid_or_managed_exclusions_cannot_hide_configuration(self):
        resources = {r['id']: copy.deepcopy(r) for r in self.data['resources']}
        policy = catalog.read(ws.ROOT, 'catalog')['scope_exclusions'][0]
        for kind in ('managed', 'desired', 'unknown', 'duplicate', 'date', 'path', 'fields'):
            changed = copy.deepcopy(policy)
            rows = copy.deepcopy(resources)
            if kind == 'managed':
                changed['resources'] = ['system:/etc/systemd/system/ollama.service']
            elif kind == 'desired':
                rows['binary:@']['desired'] = 'installed'
            elif kind == 'unknown':
                changed['resources'] = ['binary:not-published']
            elif kind == 'duplicate':
                changed['resources'].append(changed['resources'][0])
            elif kind == 'date':
                changed['reviewed_at'] = '2026-02-31'
            elif kind == 'path':
                changed['procedure'] = '../private.md'
            elif kind == 'fields':
                changed['delete'] = True
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                scope_exclusions.annotate(ws.ROOT, rows, {'scope_exclusions': [changed]})


if __name__ == '__main__':
    unittest.main()
