"""Publishing selected provenance must preserve unknowns, dates, privacy and ownership."""
import contextlib
import copy
import io
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import binary_observations as obs, binary_provenance as bp, catalog, coverage, queries

DATE = '2026-10-20T00:00:00+00:00'


def report(name='cli', provider=None):
    rows = [dict(location=location, available=True, entry_type='absent-in-this-location', execute_bits=None,
                 provider=None, provider_status='unconfirmed') for location in sorted(obs.LOCATIONS)]
    rows[0].update(entry_type='regular', execute_bits=True, provider=provider,
                   provider_status='metadata-confirmed' if provider else 'unconfirmed')
    return dict(name=name, captured_at=DATE, candidates=rows, python_user_metadata={'complete': True})


def empty():
    return dict(schema=1, scope=obs.SCOPE, entries=[])


class BinaryObservationsTests(unittest.TestCase):
    def test_only_selected_provider_fields_are_published_without_paths_credentials_or_scripts(self):
        data = report(provider={'kind': 'rpm', 'package': 'example', 'summary': 'PRIVATE_SUMMARY',
                                'path': '/PRIVATE_PATH', 'evidence': 'PRIVATE_ERROR'})
        data.update(declarations=[{'source': '/PRIVATE_PROJECT'}], private='PRIVATE_TOKEN')
        data['candidates'][0]['resolved_path'] = '/PRIVATE_DESTINATION'
        result = obs.merge(empty(), data)
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assertEqual(result['entries'][0]['candidates'][0]['provider'], {'kind': 'rpm', 'package': 'example'})
        self.assertEqual(obs.validate(result), result)

    def test_selected_capture_preserves_other_names_and_their_own_dates(self):
        initial = obs.merge(empty(), report('other'))
        before = copy.deepcopy(initial)
        result = obs.merge(initial, report('cli'))
        self.assertEqual(initial, before)
        self.assertEqual([e['name'] for e in result['entries']], ['cli', 'other'])
        self.assertEqual(result['entries'][1]['captured_at'], DATE)

    def test_empty_incomplete_duplicate_or_malformed_capture_never_replaces_baseline(self):
        previous = obs.merge(empty(), report('previous'))
        bad = report()
        bad['candidates'][0]['available'] = False
        for value in (bad, {'results': []}, {'results': [report(), report()]}, {'name': 'invalid'}):
            with self.assertRaises(ValueError):
                obs.merge(previous, value)
        self.assertEqual(previous['entries'][0]['name'], 'previous')

    def test_unknown_providers_and_ambiguous_scopes_remain_pending(self):
        value = obs.entry(report())
        self.assertTrue(obs.unresolved(value))
        value = report()
        value['candidates'][0].update(provider_status='metadata-ambiguous', provider_candidates=[
            {'kind': 'rpm', 'package': 'one'}, {'kind': 'rpm', 'package': 'two'}])
        self.assertTrue(obs.unresolved(obs.entry(value)))
        value['candidates'][0]['provider'] = {'kind': 'rpm', 'package': 'one'}
        with self.assertRaises(ValueError):
            obs.entry(value)

    def test_python_user_scope_is_explicit_and_never_infers_registry_or_desired_installation(self):
        provider = {'kind': 'python-user', 'package': 'Example', 'version': '1.0', 'python': '3.14',
                    'installer': 'pip', 'registry': 'unknown'}
        value = report(provider=provider)
        self.assertFalse(obs.unresolved(obs.entry(value)))
        value['python_user_metadata']['complete'] = False
        self.assertTrue(obs.unresolved(obs.entry(value)))
        value['candidates'][0]['provider']['registry'] = 'pypi'
        with self.assertRaises(ValueError):
            obs.entry(value)

    def test_existing_baseline_rejects_extra_fields_and_external_links(self):
        data = obs.merge(empty(), report())
        data['entries'][0]['desired'] = 'PRIVATE_REQUIREMENT'
        with self.assertRaises(ValueError):
            obs.validate(data)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / obs.RELATIVE
            source.parent.mkdir(parents=True)
            source.symlink_to(root / 'private')
            with self.assertRaises(ValueError):
                obs.load(root)

    def test_catalog_derives_provider_relations_without_adopting_observed_distributions(self):
        provider = {'kind': 'python-user', 'package': 'Example', 'version': '1.0', 'python': '3.14',
                    'installer': 'pip', 'registry': 'unknown'}
        captured = obs.merge(empty(), report('record-fixture', provider))
        with patch.object(obs, 'load', return_value=captured):
            data = catalog.build()
            result = coverage.report(catalog.ROOT)
        resource = catalog.resolve(data, 'binary:record-fixture')
        self.assertFalse(resource['declarative'])
        self.assertTrue(resource['provenance_review_complete'])
        target = next(e['target'] for e in data['relations'] if e['source'] == resource['id'] and e['relation'] == 'provided-by')
        item = catalog.resolve(data, target)
        self.assertEqual(item['kind'], 'python-distribution')
        self.assertFalse(item['declarative'])
        self.assertNotIn('desired', item)
        self.assertEqual(catalog.members(data, resource['id']), {resource['id']})
        self.assertNotIn(resource['id'], {r['resource'] for r in result['review_resources']})

    def test_successful_cli_capture_writes_only_observations_and_failure_writes_nothing(self):
        with tempfile.TemporaryDirectory() as temporary:
            adapter = SimpleNamespace(ROOT=Path(temporary), write_json=Mock())
            args = SimpleNamespace(command='binary', name='cli', catalog=False, target_home=Path.home(),
                                   write=True, output=None, json=True)
            with patch.object(catalog, 'build', return_value={}), patch.object(bp, 'collect', return_value=report()), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(queries.handle(args, adapter), 0)
            self.assertEqual(adapter.write_json.call_args.args[0], adapter.ROOT / obs.RELATIVE)
            adapter.write_json.reset_mock()
            bad = report()
            bad['candidates'][0]['available'] = False
            with patch.object(catalog, 'build', return_value={}), patch.object(bp, 'collect', return_value=bad), \
                    self.assertRaises(ValueError):
                queries.handle(args, adapter)
            adapter.write_json.assert_not_called()

    def test_alternate_home_cannot_publish_a_native_account_baseline(self):
        args = SimpleNamespace(command='binary', write=True, target_home=Path('/not-the-current-account'))
        with patch.object(bp, 'collect', side_effect=AssertionError('No probe')), self.assertRaisesRegex(ValueError, 'current account'):
            queries.handle(args, SimpleNamespace())

    def test_live_and_published_views_resolve_the_same_observed_provider_identity(self):
        value = {'kind': 'uv', 'package': 'example', 'environment': 'example', 'registry': 'manual'}
        resources = {'observed-tool:uv:example': {}}
        self.assertEqual(obs.target(value, resources), 'observed-tool:uv:example')
        resources['tool:uv:example'] = {}
        self.assertEqual(obs.target(value, resources), 'tool:uv:example')
