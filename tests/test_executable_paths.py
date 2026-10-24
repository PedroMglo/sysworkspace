"""Observed locations must remain useful without becoming deployment or live proof."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import binary_provenance, catalog, coverage, executable_catalog, queries

NAME = 'binary:cloud-upload'


class ExecutablePathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline only')):
            cls.data = catalog.build()

    def test_observed_helper_is_locatable_without_a_source_or_native_probe(self):
        before = copy.deepcopy(self.data)
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('No program execution')), \
                patch.object(Path, 'readlink', side_effect=AssertionError('No target resolution')), \
                patch.object(binary_provenance, 'collect', side_effect=AssertionError('No fresh discovery')):
            result = coverage.paths(ws.ROOT, self.data, resource=NAME)
        row, = result['observed_executables']
        self.assertEqual((row['anchor'], row['target']), ('HOME', '.local/bin/cloud-upload'))
        self.assertEqual(row['entry_type'], 'regular')
        self.assertEqual(row['observation_source'], 'manifests/observed/executables.json')
        self.assertEqual(row['captured_at'], catalog.resolve(self.data, NAME)['published_provenance']['captured_at'])
        self.assertIsNone(row['source'])
        self.assertFalse(row['deployment'])
        self.assertFalse(row['native_path_verified'])
        self.assertEqual(row['manager'], 'none')
        self.assertEqual(result['resources'], [])
        self.assertEqual(self.data, before)
        with self.assertRaisesRegex(ValueError, 'no declared HOME targets'):
            queries.home_plan_selection(ws.ROOT, NAME)

    def test_multiple_roots_and_aliases_are_not_collapsed_into_a_chosen_executable(self):
        item = copy.deepcopy(catalog.resolve(self.data, NAME))
        for candidate in item['published_provenance']['candidates']:
            candidate.update(entry_type='regular', execute_bits=True)
        result = executable_catalog.observed_paths(item)
        self.assertEqual({row['target'] for row in result}, {
            '.local/bin/cloud-upload', 'bin/cloud-upload', '/usr/local/bin/cloud-upload',
            '/usr/local/sbin/cloud-upload', '/usr/bin/cloud-upload', '/usr/sbin/cloud-upload'})
        alias = next(row for row in result if row['location'] == 'system-sbin')
        self.assertEqual(alias['directory_alias_of'], 'system-bin')
        self.assertFalse(any('selected' in row or 'effective' in row for row in result))

    def test_symlinks_never_expose_private_targets_or_provider_fields(self):
        item = copy.deepcopy(catalog.resolve(self.data, NAME))
        candidate = next(row for row in item['published_provenance']['candidates']
                         if row['location'] == 'account-local-bin')
        candidate.update(entry_type='symlink', target_scope='external-uninspected',
                         target='/PRIVATE/path', provider={'PRIVATE': 'value'})
        result = executable_catalog.observed_paths(item)
        row, = result
        self.assertEqual(row['target_scope'], 'external-uninspected')
        self.assertEqual(row['entry_type'], 'symlink')
        self.assertNotIn('PRIVATE', json.dumps(result))

    def test_name_only_snapshot_does_not_acquire_file_type_or_execute_permission(self):
        item = copy.deepcopy(catalog.resolve(self.data, NAME))
        item.pop('published_provenance')
        item['published_name_observation'] = dict(captured='2026-01-01',
            locations=['account-bin', 'account-local-bin'], type='name-only; file type unknown')
        result = executable_catalog.observed_paths(item)
        self.assertEqual({row['target'] for row in result}, {'bin/cloud-upload', '.local/bin/cloud-upload'})
        self.assertTrue(all(row['entry_type'] == 'unknown' and row['execute_bits'] is None
                            and row['observation_kind'] == 'name-only' for row in result))
        data = dict(self.data, resources=[item])
        result = coverage.paths(ws.ROOT, data, resource=NAME)
        self.assertTrue(all(row['observation_source'] == 'manifests/observed/coverage.json'
                            for row in result['observed_executables']))

    def test_explicit_absence_or_incomplete_metadata_never_revives_an_older_name(self):
        item = copy.deepcopy(catalog.resolve(self.data, NAME))
        item['published_name_observation'] = dict(captured='2025-01-01', locations=['account-local-bin'])
        for candidate in item['published_provenance']['candidates']:
            candidate.update(entry_type='absent-in-this-location', execute_bits=None)
        self.assertEqual(executable_catalog.observed_paths(item), [])
        item['published_provenance']['candidates'][0].update(available=False, entry_type='regular')
        self.assertEqual(executable_catalog.observed_paths(item), [])

    def test_no_observation_does_not_turn_a_declared_name_into_observed_presence(self):
        item = copy.deepcopy(catalog.resolve(self.data, NAME))
        item.pop('published_provenance')
        item['published_name_observation'] = None
        self.assertEqual(executable_catalog.observed_paths(item), [])
        for name in ('../PRIVATE', '/PRIVATE', 'name/PRIVATE'):
            item['name'] = name
            self.assertEqual(executable_catalog.observed_paths(item), [])
        data = coverage.paths(ws.ROOT, self.data, resource='home:.local/bin/rede')
        self.assertEqual(data['observed_executables'], [])
        self.assertTrue(data['resources'][0]['source'].startswith('domains/networking/'))

    def test_domain_selection_and_profile_do_not_broaden_members_or_sources(self):
        result = coverage.paths(ws.ROOT, self.data, profile='portable', resource=NAME, domain='security')
        self.assertEqual(result['observed_executables'], [])
        self.assertEqual(result['resources'], [])
        portable = coverage.paths(ws.ROOT, self.data, profile='portable', resource=NAME)
        original = coverage.paths(ws.ROOT, self.data, resource=NAME)
        self.assertEqual(portable['observed_executables'], original['observed_executables'])
        self.assertEqual(catalog.members(self.data, NAME), {NAME})

    def test_cli_json_reports_dated_entry_without_a_native_backend(self):
        output = io.StringIO()
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('No native backend')), \
                contextlib.redirect_stdout(output):
            self.assertEqual(ws.main(['paths', NAME, '--json']), 0)
        result = json.loads(output.getvalue())
        self.assertEqual(result['observed_executables'][0]['target'], '.local/bin/cloud-upload')
        self.assertIn('not current presence', result['observed_executables_scope'])


if __name__ == '__main__':
    unittest.main()
