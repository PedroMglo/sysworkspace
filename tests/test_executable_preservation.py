"""Manual preservation cannot establish a provider or adopt unknown global tools."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import capture_inventory
import workstation as ws
from workstation_core import binary_observations, catalog, coverage, executable_catalog, queries


class ExecutablePreservationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = capture_inventory.policy()
        cls.decisions = executable_catalog.preservation_policies(ws.ROOT, cls.policy)
        cls.data = catalog.build()

    def test_explicit_decision_keeps_global_entries_manual_without_provider_or_desired_installation(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline only')):
            report = coverage.report(ws.ROOT)
        pending = {r['resource'] for r in report['review_resources']}
        for name in ('gitleaks', 'actionlint'):
            item = catalog.resolve(self.data, 'binary:' + name)
            review = item['manual_entry_preservation_review']
            with self.subTest(name=name):
                self.assertEqual(review['manager'], 'manual-native')
                self.assertEqual(review['disposition'], 'preserve-observed')
                self.assertTrue(review['complete_in_published_scope'])
                self.assertEqual(review['reviewed_locations'], ['account-local-bin'])
                self.assertEqual(review['historical_origin'], 'unknown-accepted')
                self.assertEqual(review['reconstruction'], 'not-requested')
                self.assertEqual(review['live_integrity'], 'not-verified')
                self.assertIn('manual-native-recovery', review['unverified'])
                self.assertEqual(item['manager'], 'none')
                self.assertEqual(item['classification'], 'OBSERVED')
                self.assertFalse(item['declarative'])
                self.assertFalse(item['provenance_review_complete'])
                self.assertNotIn('desired', item)
                self.assertNotIn(item['id'], pending)
                self.assertFalse(any(e['source'] == item['id'] and e['relation'] == 'provided-by'
                                     for e in self.data['relations']))
                with self.assertRaisesRegex(ValueError, 'no declared HOME targets'):
                    queries.home_plan_selection(ws.ROOT, item['id'])
        self.assertEqual(report['executable_names']['with_manual_entry_preservation_review'], 15)
        self.assertNotIn('binary:agy', pending)
        self.assertFalse(report['complete'])

    def test_removing_decision_reopens_only_two_reviews_without_changing_nodes_relations_or_observations(self):
        policy = dict(self.policy, executables=[value for value in self.policy['executables']
            if not {'gitleaks', 'actionlint'} & set(value['names'])])
        real = catalog.read
        def read(root, name):
            return policy if name == 'capture-policy' else real(root, name)
        with patch.object(catalog, 'read', side_effect=read):
            after = catalog.build()
            pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        before = copy.deepcopy(self.data)
        for item in before['resources']:
            if item['id'] in ('binary:gitleaks', 'binary:actionlint'):
                item.pop('manual_entry_preservation_review', None)
        self.assertEqual(before, after)
        self.assertTrue({'binary:gitleaks', 'binary:actionlint'} <= pending)

    def test_global_scanners_preserve_manual_scope_independently_of_project_cache_and_other_entries(self):
        data = catalog.build()
        for name in ('shellcheck', 'trivy'):
            item = catalog.resolve(data, 'binary:' + name)
            review = item['manual_entry_preservation_review']
            self.assertTrue(review['complete_in_published_scope'])
            self.assertEqual(review['manager'], 'manual-native')
            self.assertEqual(review['reconstruction'], 'not-requested')
            self.assertEqual(review['live_integrity'], 'not-verified')
            self.assertFalse(item['provenance_review_complete'])
            self.assertEqual(item['manager'], 'none')
            self.assertFalse(item['declarative'])
            self.assertNotIn('desired', item)
        unselected = copy.deepcopy(catalog.resolve(data, 'binary:agy'))
        unselected['name'] = 'unreviewed-cli-fixture'
        self.assertIsNone(executable_catalog.preservation_review(
            unselected, unselected['published_provenance'], self.decisions, ['account-local-bin']))

    def test_private_helper_view_never_reads_native_sources_or_changes_legacy_application_selection(self):
        real_open = Path.open
        def repo_only(path, *args, **kwargs):
            if not path.absolute().is_relative_to(ws.ROOT):
                self.fail('Catalog attempted a non-repository file read')
            return real_open(path, *args, **kwargs)
        with patch.object(Path, 'open', repo_only), \
                patch.object(Path, 'readlink', side_effect=AssertionError('No private target lookup')), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('No program execution')):
            data = catalog.build()
            view = catalog.inspect(data, 'keepassxc-local-helpers')
            paths = coverage.paths(ws.ROOT, data, resource='keepassxc-local-helpers')
            legacy = queries.home_plan_selection(ws.ROOT, 'keepassxc')
        names = {'keepassxc-remember-yubikey', 'keepassxc-use-yubikey', 'keepassxc-yubikey-check'}
        self.assertEqual(view['resource']['classification'], 'MANUAL')
        self.assertEqual(view['resource']['domain'], 'security')
        self.assertEqual(view['procedures']['recover'], 'domains/security/KEEPASSXC.md')
        self.assertEqual({r['id'] for r in view['resources']},
                         {'component:keepassxc-local-helpers'} | {'binary:' + name for name in names})
        self.assertEqual(paths['resources'], [])
        self.assertEqual({r['resource'] for r in paths['observed_executables']}, {'binary:' + name for name in names})
        self.assertTrue(all(r['source'] is None and r['deployment'] is False
                            and r['native_path_verified'] is False for r in paths['observed_executables']))
        self.assertEqual(legacy['resource'], 'app:keepassxc')
        application = next(a for a in catalog.read(ws.ROOT, 'applications')['applications'] if a['id'] == 'keepassxc')
        self.assertEqual(set(legacy['home_targets']), set(application['targets']))
        with self.assertRaisesRegex(ValueError, 'no declared HOME targets'):
            queries.home_plan_selection(ws.ROOT, 'keepassxc-local-helpers')
        for name in names:
            item = catalog.resolve(data, 'binary:' + name)
            review = item['manual_entry_preservation_review']
            self.assertEqual(item['manager'], 'none')
            self.assertEqual(item['classification'], 'OBSERVED')
            self.assertFalse(item['declarative'])
            self.assertNotIn('desired', item)
            self.assertFalse(item['provenance_review_complete'])
            self.assertTrue(review['complete_in_published_scope'])
            self.assertEqual(review['reviewed_locations'], ['account-local-bin'])
            self.assertEqual(review['procedure'], 'domains/security/KEEPASSXC.md')
            self.assertEqual(review['live_integrity'], 'not-verified')
            self.assertIn('manual-native-recovery', review['unverified'])

    def test_private_helper_retention_reopens_exact_three_reviews_if_policy_or_metadata_is_missing(self):
        names = {'keepassxc-remember-yubikey', 'keepassxc-use-yubikey', 'keepassxc-yubikey-check'}
        policy = dict(self.policy, executables=[p for p in self.policy['executables'] if not names & set(p['names'])])
        real = catalog.read
        def read(root, name):
            return policy if name == 'capture-policy' else real(root, name)
        before_pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        selection = queries.home_plan_selection(ws.ROOT, 'keepassxc')
        with patch.object(catalog, 'read', side_effect=read):
            after = catalog.build()
            after_pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
            self.assertEqual(queries.home_plan_selection(ws.ROOT, 'keepassxc'), selection)
        self.assertEqual(after_pending - before_pending, {'binary:' + name for name in names})
        self.assertFalse(before_pending - after_pending)
        before = copy.deepcopy(self.data)
        for name in names:
            catalog.resolve(before, 'binary:' + name).pop('manual_entry_preservation_review')
        self.assertEqual(before, after)
        with patch.object(binary_observations, 'load', return_value=dict(entries=[])):
            missing = catalog.build()
            pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        for name in names:
            self.assertNotIn('manual_entry_preservation_review', catalog.resolve(missing, 'binary:' + name))
            self.assertIn('binary:' + name, pending)

    def test_other_locations_and_ambiguous_or_nonregular_entries_stay_pending(self):
        original = catalog.resolve(self.data, 'binary:gitleaks')
        for change in (dict(entry_type='symlink'), dict(entry_type='unknown'), dict(execute_bits=False),
                       dict(execute_bits=None), dict(available=False), dict(provider_status='metadata-ambiguous'),
                       dict(provider={'kind': 'rpm', 'package': 'fixture'}, provider_status='metadata-confirmed'),
                       dict(directory_alias_of='account-bin')):
            item = copy.deepcopy(original)
            record = item['published_provenance']
            next(r for r in record['candidates'] if r['location'] == 'account-local-bin').update(change)
            with self.subTest(change=change):
                review = executable_catalog.preservation_review(item, record, self.decisions, ['account-local-bin'])
                self.assertFalse(review['complete_in_published_scope'])
                self.assertEqual(review['unreviewed_locations'], ['account-local-bin'])
        item = copy.deepcopy(original)
        record = item['published_provenance']
        next(r for r in record['candidates'] if r['location'] == 'account-bin').update(
            entry_type='regular', execute_bits=True)
        review = executable_catalog.preservation_review(item, record, self.decisions,
                                                       ['account-bin', 'account-local-bin'])
        self.assertFalse(review['complete_in_published_scope'])
        self.assertEqual(review['reviewed_locations'], ['account-local-bin'])
        self.assertEqual(review['unreviewed_locations'], ['account-bin'])

    def test_declared_writer_and_observed_alias_do_not_acquire_a_second_owner(self):
        item = copy.deepcopy(catalog.resolve(self.data, 'binary:gitleaks'))
        item['configuration_responsibilities']['resources'].append(dict(location='account-local-bin'))
        review = executable_catalog.preservation_review(item, item['published_provenance'],
                                                       self.decisions, ['account-local-bin'])
        self.assertFalse(review['complete_in_published_scope'])
        item['configuration_responsibilities']['resources'] = [dict(location='account-bin')]
        next(r for r in item['published_provenance']['candidates'] if r['location'] == 'account-bin').update(
            directory_alias_of='account-local-bin')
        review = executable_catalog.preservation_review(item, item['published_provenance'],
                                                       self.decisions, ['account-local-bin'])
        self.assertFalse(review['complete_in_published_scope'])

    def test_missing_metadata_and_reprojection_remove_previously_derived_review(self):
        with patch.object(binary_observations, 'load', return_value=dict(entries=[])):
            data = catalog.build()
            pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        for name in ('gitleaks', 'actionlint'):
            item = catalog.resolve(data, 'binary:' + name)
            self.assertNotIn('manual_entry_preservation_review', item)
            self.assertIn(item['id'], pending)
        item = copy.deepcopy(catalog.resolve(self.data, 'binary:gitleaks'))
        item.pop('published_provenance')
        binary_observations.project({item['id']: item}, [], lambda *a, **k: self.fail('No new providers'), self.decisions)
        self.assertNotIn('manual_entry_preservation_review', item)

    def test_decision_is_closed_exact_and_shared_by_capture_and_catalog(self):
        decision = self.policy['executables'][0]
        for change in (dict(names=['../private']), dict(names=['gitleaks|other']), dict(names=['gitleaks', 'gitleaks']),
                       dict(locations=['private-location']), dict(locations=[]), dict(manager='manage'),
                       dict(disposition='install'), dict(historical_origin='proven'), dict(reconstruction='required'),
                       dict(recovery='automatic'), dict(procedure='domains/development/MISSING.md'),
                       dict(procedure='/etc/PRIVATE.md'), dict(reviewed_at='2026-02-30'),
                       dict(references=['https://account:PRIVATE@example.invalid'])):
            invalid = dict(self.policy, executables=[dict(decision, **change)])
            with self.subTest(change=change), self.assertRaises(ValueError):
                executable_catalog.preservation_policies(ws.ROOT, invalid)
        for invalid in (dict(self.policy, executables=[decision, decision]), dict(self.policy, executables='bad')):
            with self.subTest(invalid_type=type(invalid['executables']).__name__), self.assertRaises(ValueError):
                executable_catalog.preservation_policies(ws.ROOT, invalid)
        invalid = json.dumps(dict(self.policy, executables=[dict(decision, manager='manage')]))
        with patch.object(Path, 'read_text', return_value=invalid), self.assertRaises(ValueError):
            capture_inventory.policy()


if __name__ == '__main__':
    unittest.main()
