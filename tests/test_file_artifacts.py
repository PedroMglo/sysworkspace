"""Opaque public candidate review cannot become an installer or private-state reader."""
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import review_file_artifact as reviewer
import workstation as ws
from workstation_core import artifact_review, binary_observations, catalog, coverage, executable_catalog, manual_apps, queries


class FileArtifactTests(unittest.TestCase):
    def recipe(self, raw=b'public opaque artifact fixture'):
        value = json.loads((ws.ROOT / 'domains/development/recipes/bruno-appimage.json').read_text())
        value['artifact'].update(size=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        return value

    def test_opaque_snapshot_is_private_removed_and_never_parsed_or_executed(self):
        raw = b'public opaque artifact fixture'
        with tempfile.TemporaryDirectory() as temporary:
            supplied = Path(temporary) / 'candidate'
            supplied.write_bytes(raw)
            snapshots = []
            real = artifact_review.snapshot
            def snapshot(source, target, **kwargs):
                real(source, target, **kwargs)
                snapshots.append(target)
                self.assertEqual(target.read_bytes(), raw)
                self.assertEqual(target.stat().st_mode & 0o777, 0o600)
                self.assertNotEqual(target, supplied)
                supplied.write_bytes(b'concurrently replaced original')
            with patch.object(artifact_review, 'snapshot', side_effect=snapshot), \
                    patch.object(ws.subprocess, 'run', side_effect=AssertionError('No program execution')), \
                    patch.object(ws.subprocess, 'Popen', side_effect=AssertionError('No parser or installer')):
                result = reviewer.review(ws.ROOT, self.recipe(raw), supplied)
        self.assertTrue(result['verified'])
        self.assertEqual(result['sha256'], hashlib.sha256(raw).hexdigest())
        for field in ('installed', 'signature_verified', 'executable_validated', 'historical_origin_proven'):
            self.assertFalse(result[field])
        self.assertEqual(len(snapshots), 1)
        self.assertFalse(snapshots[0].parent.exists())

    def test_wrong_bytes_size_links_and_special_files_fail_without_reading_private_targets(self):
        raw = b'public opaque artifact fixture'
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            artifact = root / 'artifact'
            for content in (b'x' * len(raw), b'short'):
                artifact.write_bytes(content)
                with self.subTest(content=content), self.assertRaises(ValueError):
                    reviewer.review(ws.ROOT, self.recipe(raw), artifact)
            artifact.write_bytes(raw)
            (root / 'link').symlink_to(artifact)
            (root / 'alias').symlink_to(root, target_is_directory=True)
            os.mkfifo(root / 'fifo')
            for target in (root / 'link', root / 'alias/artifact', root / 'fifo'):
                with self.subTest(target=target), self.assertRaises((ValueError, OSError)):
                    reviewer.review(ws.ROOT, self.recipe(raw), target)
            self.assertEqual(artifact.read_bytes(), raw)

    def test_file_contract_is_closed_bounded_public_and_schema_is_not_boolean(self):
        for change in (dict(schema=True), dict(schema=2), dict(archive={}), dict(script='unreviewed'),
                       dict(reviewed_at='2026-02-30'), dict(procedure='../private.md'), dict(limitations=[])):
            value = dict(self.recipe(), **change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                manual_apps.contract(ws.ROOT, value)
        for key, value in [('size', True), ('size', 512 * 1024**2 + 1), ('sha256', 'unverified'),
                           ('url', 'http://example.org/candidate'), ('url', 'https://account:PRIVATE@example.org/a')]:
            recipe = self.recipe()
            recipe['artifact'][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                manual_apps.contract(ws.ROOT, recipe)
        for path in ['domains/services/recipes/ollama-release.json', 'domains/development/recipes/dbeaver-rpm.json']:
            recipe = json.loads((ws.ROOT / path).read_text())
            recipe['schema'] = True
            with self.subTest(path=path), self.assertRaises(ValueError):
                manual_apps.contract(ws.ROOT, recipe)
        for recipe in ([], None):
            with self.subTest(recipe=recipe), self.assertRaises(ValueError):
                manual_apps.contract(ws.ROOT, recipe)

    def test_preview_alias_and_mutation_rejection_do_not_open_artifacts_or_call_backend(self):
        for flag in ('--artifact', '--rpm'):
            with patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(ws.main(['prepare', 'bruno', flag, '/missing/candidate', '--json']), 0)
            value = json.loads(output.getvalue())
            self.assertFalse(value['execute'])
            self.assertEqual(value['command'][2], str(ws.ROOT / 'scripts/review_file_artifact.py'))
            self.assertEqual(value['command'][-2:], ['--artifact', '/missing/candidate'])
            run.assert_not_called()
        for options in (['--write'], ['--target-home', '/tmp/other-account']):
            with patch.object(ws.subprocess, 'run') as run, self.assertRaises(ValueError):
                ws.main(['prepare', 'bruno', '--artifact', '/missing/candidate', *options])
            run.assert_not_called()
        with patch.object(reviewer, 'review') as review, self.assertRaisesRegex(ValueError, 'registered'):
            reviewer.main(['--recipe', 'local/unregistered.json', '--artifact', '/missing/candidate'])
        review.assert_not_called()
        with patch.object(reviewer, 'review', return_value={'verified': True}) as review, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(reviewer.main(['--recipe', 'domains/development/recipes/bruno-appimage.json',
                                           '--artifact', '/explicit/candidate']), 0)
        self.assertEqual(review.call_args.args[1]['application'], 'bruno')

    def test_shared_registration_refuses_missing_duplicate_or_mismatched_owner_and_manifest_links(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'manifests').mkdir()
            (root / 'domains/example').mkdir(parents=True)
            reference = 'domains/example/candidate.json'
            (root / reference).write_text(json.dumps({'application': 'example'}))
            manifest = root / 'manifests/applications.json'
            app = dict(id='example', provenance=[reference])
            for apps in ([], [app, app], [dict(app, id='different')]):
                manifest.write_text(json.dumps({'applications': apps}))
                with self.subTest(apps=apps), self.assertRaisesRegex(ValueError, 'registered'):
                    manual_apps.registered_recipe(root, reference)
            manifest.unlink()
            private = root / 'private.json'
            private.write_text('PRIVATE_SENTINEL')
            manifest.symlink_to(private)
            with self.assertRaises(ValueError):
                manual_apps.registered_recipe(root, reference)
            manifest.unlink()
            os.mkfifo(manifest)
            with self.assertRaises(ValueError):
                manual_apps.registered_recipe(root, reference)
            self.assertEqual(private.read_text(), 'PRIVATE_SENTINEL')

    def test_candidates_keep_existing_selectors_and_do_not_adopt_installs_or_project_state(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline catalog only')):
            data = catalog.build()
        self.assertEqual(catalog.resolve(data, 'bruno')['id'], 'component:bruno')
        self.assertEqual(catalog.resolve(data, 'lazydocker')['id'], 'binary:lazydocker')
        for query, mode in [('bruno', 'file-artifact-review'), ('lazydocker-native', 'archive-artifact-review')]:
            item = catalog.resolve(data, query)
            members = catalog.members(data, item['id'])
            recipe, = [r for r in data['resources'] if r['id'] in members and r['kind'] == 'provenance']
            self.assertEqual(recipe['manual_installation']['mode'], mode)
            self.assertFalse(recipe['declarative'])
            application = next(a for a in catalog.read(ws.ROOT, 'applications')['applications'] if a['id'] == query)
            self.assertEqual(application['packages'], [])
            self.assertEqual(application['targets'], [])
            with self.assertRaisesRegex(ValueError, 'no declared HOME targets'):
                queries.home_plan_selection(ws.ROOT, query)
        self.assertEqual(catalog.resolve(data, 'observed-config:bruno')['classification'], 'SENSITIVE')
        policy = catalog.resolve(data, 'observed-config:lazydocker')['configuration_responsibilities']
        self.assertEqual(policy['remaining_configuration_policy']['application'], 'app:development-local-state')
        reference, = [e for e in data['relations'] if e['source'] == 'component:lazydocker-native'
                      and e['relation'] == 'references-local-policy']
        self.assertEqual(reference['target'], policy['remaining_configuration_policy']['application'])
        self.assertEqual(reference['scope'], 'reviewed-local-policy-reference')
        self.assertFalse(reference['effective'])
        for name in ['bruno.AppImage', 'lazydocker']:
            item = catalog.resolve(data, 'binary:' + name)
            self.assertEqual(item['manager'], 'none')
            self.assertFalse(item['declarative'])
            self.assertNotIn('desired', item)
            self.assertNotIn('origin_owner', item)
            self.assertFalse(item['provenance_review_complete'])
        self.assertNotIn('manual_entry_preservation_review', catalog.resolve(data, 'binary:agy'))

    def test_candidate_alone_never_closes_entry_review_and_policy_removal_reopens_only_two(self):
        data = catalog.build()
        before = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        real = catalog.read
        def read(root, name):
            value = real(root, name)
            if name == 'capture-policy':
                value['executables'] = [p for p in value['executables']
                    if not {'bruno.AppImage', 'lazydocker'} & set(p['names'])]
            return value
        with patch.object(catalog, 'read', side_effect=read):
            without = catalog.build()
            after = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        self.assertEqual(after - before, {'binary:bruno.AppImage', 'binary:lazydocker'})
        self.assertFalse(before - after)
        expected = copy.deepcopy(data)
        for name in ('bruno.AppImage', 'lazydocker'):
            catalog.resolve(expected, 'binary:' + name).pop('manual_entry_preservation_review')
        self.assertEqual(expected, without)

    def test_explicit_component_lookup_survives_missing_observations_without_manufacturing_presence(self):
        real = catalog.read
        def read(root, name):
            value = real(root, name)
            if name == 'observed/coverage':
                value['local_programs'] = []
                value['home_bin'] = []
                value['configurations'] = [r for r in value['configurations'] if r['name'] != 'lazydocker']
            elif name == 'catalog':
                value['components'].append(dict(id='future-tool', name='Future lookup', domain='development',
                    manager='external', classification='EXTERNAL', purpose='Explicit lookup only',
                    resources=['binary:future-global-tool']))
            return value
        with patch.object(catalog, 'read', side_effect=read), \
                patch.object(binary_observations, 'load', return_value=dict(entries=[])), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('No discovery')):
            data = catalog.build()
        for name in ['future-global-tool', 'bruno.AppImage', 'lazydocker', 'keepassxc-use-yubikey']:
            item = catalog.resolve(data, 'binary:' + name)
            with self.subTest(name=name):
                self.assertTrue(item['query_reference'])
                self.assertEqual(item['origin'], 'manifests/catalog.json')
                self.assertEqual(item['observed'], 'unknown')
                self.assertIsNone(item['published_name_observation'])
                self.assertNotIn('published_provenance', item)
                self.assertNotIn('manual_entry_preservation_review', item)
                self.assertFalse(item['declarative'])
                self.assertNotIn('desired', item)
                self.assertEqual(executable_catalog.observed_paths(item), [])
        self.assertEqual(catalog.resolve(data, 'lazydocker-native')['id'], 'component:lazydocker-native')
        self.assertEqual(catalog.resolve(data, 'keepassxc-local-helpers')['id'], 'component:keepassxc-local-helpers')
        for name in ['../private', 'bad/name', 'bad:identity', '', None]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                executable_catalog.definitions([], {}, query_names=[name])


if __name__ == '__main__':
    unittest.main()
