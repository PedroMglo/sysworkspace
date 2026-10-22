"""Declared file ownership is independent of observed executable provenance."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, coverage, executable_catalog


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

    def test_real_catalog_keeps_provenance_review_open_with_known_file_managers(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline only')):
            data = catalog.build()
            report = coverage.report(ws.ROOT)
        binary = catalog.resolve(data, 'binary:rede')
        declaration = binary['configuration_responsibilities']['resources'][0]
        self.assertEqual(declaration['manager'], 'manage')
        self.assertEqual(declaration['source'], catalog.resolve(data, declaration['resource'])['source'])
        self.assertEqual(binary['manager'], 'none')
        self.assertFalse(binary['declarative'])
        pending = next(r for r in report['review_resources'] if r['resource'] == binary['id'])
        self.assertEqual(pending['configuration_managers'], ['manage'])
        self.assertIn('unresolved-entry-origin', pending['review_dimensions'])
        self.assertIn('home:.local/bin/rede', catalog.members(data, binary['id']))
        self.assertNotIn('system:/usr/local/sbin/netmap-dump', catalog.members(data, binary['id']))
