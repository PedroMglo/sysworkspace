"""Explicit manual link decisions preserve external ownership and legacy selectors."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import capture_inventory
import workstation as ws
from workstation_core import binary_observations, catalog, coverage, executable_catalog, manual_apps, queries

NAMES = {'claude', 'codex', 'hf'}


class NativeCliLinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = capture_inventory.policy()
        cls.decisions = executable_catalog.preservation_policies(ws.ROOT, cls.policy)
        cls.data = catalog.build()

    def test_link_decisions_are_offline_entry_only_without_destination_or_provider_inference(self):
        original_open = Path.open
        def repo_only(path, *args, **kwargs):
            self.assertTrue(path.absolute().is_relative_to(ws.ROOT))
            return original_open(path, *args, **kwargs)
        with patch.object(Path, 'open', repo_only), \
                patch.object(Path, 'readlink', side_effect=AssertionError('No native links read')), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('No programs')):
            data = catalog.build()
            pending = {row['resource'] for row in coverage.report(ws.ROOT)['review_resources']}
        for name in NAMES:
            item = catalog.resolve(data, 'binary:' + name)
            review = item['manual_entry_preservation_review']
            self.assertTrue(review['complete_in_published_scope'])
            self.assertEqual(review['configuration_scope'], 'selected-symlink-entries-only')
            self.assertEqual(review['reviewed_locations'], ['account-local-bin'])
            self.assertEqual(review['historical_origin'], 'unknown-accepted')
            self.assertEqual(review['reconstruction'], 'not-requested')
            self.assertIn('link-destination-and-external-installation', review['unverified'])
            self.assertFalse(review['effective'])
            self.assertEqual(item['manager'], 'none')
            self.assertFalse(item['declarative'])
            self.assertFalse(item['provenance_review_complete'])
            self.assertNotIn(item['id'], pending)
            row = next(row for row in item['published_provenance']['candidates']
                       if row['location'] == 'account-local-bin')
            self.assertIsNone(row['provider'])
            self.assertEqual(row['target_scope'], 'external-uninspected')
            self.assertNotIn('target', row)

    def test_regular_decisions_do_not_start_accepting_symlinks_implicitly(self):
        item = copy.deepcopy(catalog.resolve(self.data, 'binary:gitleaks'))
        row = next(row for row in item['published_provenance']['candidates']
                   if row['location'] == 'account-local-bin')
        row.update(entry_type='symlink', execute_bits=None, target_scope='external-uninspected')
        review = executable_catalog.preservation_review(item, item['published_provenance'],
                                                       self.decisions, ['account-local-bin'])
        self.assertFalse(review['complete_in_published_scope'])
        self.assertEqual(review['configuration_scope'], 'selected-regular-executable-entries-only')

    def test_unavailable_replaced_recategorized_aliased_or_claimed_links_remain_unreviewed(self):
        original = catalog.resolve(self.data, 'binary:claude')
        for change in (dict(available=False), dict(entry_type='regular', execute_bits=True),
                       dict(execute_bits=False), dict(execute_bits=True),
                       dict(target_scope='supported-namespace-unverified'), dict(target_scope='global-directory'),
                       dict(directory_alias_of='account-bin'), dict(provider_status='metadata-ambiguous'),
                       dict(provider={'kind': 'npm', 'package': 'other'}, provider_status='metadata-confirmed')):
            item = copy.deepcopy(original)
            next(row for row in item['published_provenance']['candidates']
                 if row['location'] == 'account-local-bin').update(change)
            with self.subTest(change=change):
                review = executable_catalog.preservation_review(item, item['published_provenance'],
                                                               self.decisions, ['account-local-bin'])
                self.assertFalse(review['complete_in_published_scope'])
                self.assertEqual(review['unreviewed_locations'], ['account-local-bin'])

    def test_declared_writers_and_other_locations_never_get_a_second_owner(self):
        original = catalog.resolve(self.data, 'binary:claude')
        for scope in ('file', 'link-only', 'bootstrap-file'):
            item = copy.deepcopy(original)
            item['configuration_responsibilities']['resources'].append(
                dict(location='account-local-bin', scope=scope))
            review = executable_catalog.preservation_review(item, item['published_provenance'],
                                                           self.decisions, ['account-local-bin'])
            self.assertFalse(review['complete_in_published_scope'])
        review = executable_catalog.preservation_review(original, original['published_provenance'],
                                                       self.decisions, ['account-local-bin', 'account-bin'])
        self.assertFalse(review['complete_in_published_scope'])
        self.assertEqual(review['reviewed_locations'], ['account-local-bin'])
        self.assertEqual(review['unreviewed_locations'], ['account-bin'])

    def test_new_scope_is_closed_and_limited_to_account_local_bin(self):
        value = self.decisions['claude']
        for change in (dict(entry_type='regular'), dict(entry_type='any'),
                       dict(locations=['system-local-bin']), dict(locations=['account-bin']),
                       dict(locations=['account-local-bin', 'system-local-bin']),
                       dict(provider='native-installer'), dict(reconstruction='required')):
            policy = dict(self.policy, executables=[dict(value, **change)])
            with self.subTest(change=change), self.assertRaises(ValueError):
                executable_catalog.preservation_policies(ws.ROOT, policy)

    def test_withdrawal_reopens_exact_three_reviews_without_changing_observations_or_edges(self):
        policy = dict(self.policy, executables=[value for value in self.policy['executables']
                                               if not NAMES & set(value['names'])])
        real = catalog.read
        def read(root, name):
            return policy if name == 'capture-policy' else real(root, name)
        before_pending = {row['resource'] for row in coverage.report(ws.ROOT)['review_resources']}
        with patch.object(catalog, 'read', side_effect=read):
            after = catalog.build()
            pending = {row['resource'] for row in coverage.report(ws.ROOT)['review_resources']}
        expected = copy.deepcopy(self.data)
        for name in NAMES:
            catalog.resolve(expected, 'binary:' + name).pop('manual_entry_preservation_review')
        self.assertEqual(expected, after)
        self.assertEqual(pending - before_pending, {'binary:' + name for name in NAMES})
        self.assertFalse(before_pending - pending)

    def test_missing_observations_do_not_manufacture_link_proof_and_legacy_selectors_stay(self):
        for name in NAMES:
            self.assertEqual(catalog.resolve(self.data, name)['id'], 'binary:' + name)
        with patch.object(binary_observations, 'load', return_value=dict(entries=[])):
            data = catalog.build()
        for name in NAMES:
            self.assertNotIn('manual_entry_preservation_review', catalog.resolve(data, 'binary:' + name))
        self.assertEqual(catalog.resolve(data, 'native-clis')['classification'], 'MANUAL')

    def test_opaque_candidate_and_group_view_never_expand_home_or_claim_signature_verification(self):
        reference = 'domains/development/recipes/claude-native.json'
        recipe = manual_apps.registered_recipe(ws.ROOT, reference)
        contract = manual_apps.contract(ws.ROOT, recipe)
        self.assertEqual(contract['mode'], 'file-artifact-review')
        self.assertEqual(contract['application'], 'claude-native')
        app = next(a for a in catalog.read(ws.ROOT, 'applications')['applications'] if a['id'] == 'claude-native')
        self.assertEqual(app['targets'], [])
        self.assertEqual(app['packages'], [])
        self.assertNotIn('signature_verified', contract)
        for query in ('native-clis', 'claude-native', *('binary:' + name for name in sorted(NAMES))):
            with self.assertRaisesRegex(ValueError, 'no declared HOME targets'):
                queries.home_plan_selection(ws.ROOT, query)
        paths = coverage.paths(ws.ROOT, self.data, resource='native-clis')
        self.assertFalse(paths['declared_links'])
        self.assertEqual({row['resource'] for row in paths['observed_executables']},
                         {'binary:' + name for name in NAMES})
        self.assertTrue(all(row['source'] is None and row['deployment'] is False
                            for row in paths['observed_executables']))
