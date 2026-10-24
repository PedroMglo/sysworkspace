"""Declared file ownership is independent of observed executable provenance."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import binary_observations, catalog, coverage, executable_catalog


def source(identifier, target, manager, **fields):
    return dict(id=identifier, target=target, manager=manager, kind='home' if manager == 'manage' else 'system',
                domain='networking', origin='fixture-manifest.json', source='domains/networking/fixture', **fields)


class ExecutableResponsibilitiesTests(unittest.TestCase):
    def test_same_name_in_two_locations_preserves_each_declared_manager(self):
        files = [source('home:.local/bin/helper', '.local/bin/helper', 'manage'),
                 source('system:/usr/local/bin/helper', '/usr/local/bin/helper', 'system')]
        result = executable_catalog.definitions(files, {})[0]
        contract = result['configuration_responsibilities']
        self.assertEqual({r['location']: r['manager'] for r in contract['resources']},
                         {'account-local-bin': 'manage', 'system-local-bin': 'system'})
        self.assertTrue(all(r['scope'] == 'file' and r['evidence'] == 'fixture-manifest.json'
                            for r in contract['resources']))
        self.assertEqual(contract['live_integrity'], 'not-verified')
        self.assertEqual(contract['installation_history'], 'not-established')
        self.assertEqual(contract['remaining_entries'], 'unreviewed')

    def test_links_and_initial_seeds_do_not_claim_target_content_management(self):
        files = [source('home:.local/bin/link', '.local/bin/link', 'manage',
                        desired={'link': '/private/project/program'}),
                 source('home:.local/bin/seed', '.local/bin/seed', 'manage', installation_policy='create-only')]
        with patch.object(Path, 'read_bytes', side_effect=AssertionError('offline; no target reads')):
            result = executable_catalog.definitions(files, {})
        scopes = {r['name']: r['configuration_responsibilities']['resources'][0]['scope'] for r in result}
        self.assertEqual(scopes, {'link': 'link-only', 'seed': 'bootstrap-file'})

    def test_package_expectations_and_observed_names_do_not_acquire_file_ownership(self):
        command = dict(id='command:helper', name='helper', kind='command', domain='networking',
                       origin='manifests/packages.json')
        result = executable_catalog.definitions([command], {'captured': 'fixture', 'local_programs': ['other']})
        self.assertTrue(all(not r['configuration_responsibilities']['resources'] for r in result))
        self.assertEqual(next(r for r in result if r['name'] == 'helper')['declarations'][0]['relation'],
                         'declared-provider')

    def test_declared_file_writers_close_only_ownership_triage_without_claiming_provenance(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline only')):
            data = catalog.build()
            report = coverage.report(ws.ROOT)
        binary = catalog.resolve(data, 'binary:rede')
        declaration = binary['configuration_responsibilities']['resources'][0]
        self.assertEqual(declaration['manager'], 'manage')
        self.assertEqual(declaration['source'], catalog.resolve(data, declaration['resource'])['source'])
        self.assertEqual(binary['manager'], 'none')
        self.assertFalse(binary['declarative'])
        self.assertFalse(binary['provenance_review_complete'])
        review = binary['declared_entry_ownership_review']
        self.assertTrue(review['complete_in_published_scope'])
        self.assertEqual(review['declared_writers'],
                         [dict(location='account-local-bin', resources=['home:.local/bin/rede'])])
        self.assertEqual(review['installation_history'], 'not-established')
        self.assertEqual(review['live_integrity'], 'not-verified')
        self.assertNotIn(binary['id'], {r['resource'] for r in report['review_resources']})
        self.assertFalse(any(e['source'] == binary['id'] and e['relation'] == 'provided-by'
                             for e in data['relations']))
        self.assertIn('home:.local/bin/rede', catalog.members(data, binary['id']))
        self.assertNotIn('system:/usr/local/sbin/netmap-dump', catalog.members(data, binary['id']))

    def test_other_locations_links_seeds_and_missing_sources_remain_unreviewed(self):
        data = catalog.build()
        binary = catalog.resolve(data, 'binary:rede')
        record = copy.deepcopy(binary['published_provenance'])
        next(r for r in record['candidates'] if r['location'] == 'system-local-bin').update(
            entry_type='regular', execute_bits=True)
        review = binary_observations.declared_ownership(binary, record)
        self.assertFalse(review['complete_in_published_scope'])
        self.assertEqual(review['unreviewed_locations'], ['system-local-bin'])
        for change in (dict(scope='link-only'), dict(scope='bootstrap-file'), dict(source=None)):
            changed = copy.deepcopy(binary)
            changed['configuration_responsibilities']['resources'][0].update(change)
            with self.subTest(change=change):
                self.assertFalse(binary_observations.declared_ownership(
                    changed, binary['published_provenance'])['complete_in_published_scope'])
        for change in (dict(entry_type='symlink'), dict(execute_bits=False),
                       dict(provider_status='metadata-ambiguous')):
            changed = copy.deepcopy(binary['published_provenance'])
            next(r for r in changed['candidates'] if r['location'] == 'account-local-bin').update(change)
            with self.subTest(change=change):
                self.assertFalse(binary_observations.declared_ownership(binary, changed)['complete_in_published_scope'])

    def test_only_consistent_observed_linux_directory_aliases_connect_declared_locations(self):
        binary = catalog.resolve(catalog.build(), 'binary:restore-gdm')
        record = binary['published_provenance']
        self.assertTrue(binary_observations.declared_ownership(binary, record)['complete_in_published_scope'])
        for change in (dict(directory_alias_of='account-local-bin'), dict(execute_bits=False),
                       dict(entry_type='symlink'), dict(directory_alias_of=None)):
            changed = copy.deepcopy(record)
            next(r for r in changed['candidates'] if r['location'] == 'system-local-sbin').update(change)
            with self.subTest(change=change):
                self.assertFalse(binary_observations.declared_ownership(binary, changed)['complete_in_published_scope'])
        changed = copy.deepcopy(binary)
        item = changed['configuration_responsibilities']['resources'][0]
        changed['configuration_responsibilities']['resources'].append(dict(item, resource='other-writer'))
        self.assertFalse(binary_observations.declared_ownership(changed, record)['complete_in_published_scope'])

    def test_missing_observations_do_not_prove_all_entries_are_owned_or_absent(self):
        with patch.object(binary_observations, 'load', return_value=dict(entries=[])):
            data = catalog.build()
            report = coverage.report(ws.ROOT)
        binary = catalog.resolve(data, 'binary:rede')
        self.assertNotIn('declared_entry_ownership_review', binary)
        self.assertIn(binary['id'], {r['resource'] for r in report['review_resources']})
