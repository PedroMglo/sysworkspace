"""Use pipx receipts for global metadata without importing or executing their apps."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import binary_observations as obs, binary_provenance as bp, catalog, coverage, queries


class PipxProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.home, self.system = self.root / 'home', self.root / 'system'
        self.bin = self.home / '.local/bin'
        self.bin.mkdir(parents=True)
        self.environment = self.home / '.local/share/pipx/venvs/example'
        self.target = self.environment / 'bin/cli'
        self.target.parent.mkdir(parents=True)
        self.target.write_text('PRIVATE_APP_MUST_NOT_BE_READ_OR_EXECUTED')
        self.target.chmod(0o755)
        (self.bin / 'cli').symlink_to(self.target)
        self.metadata = self.environment / 'pipx_metadata.json'
        self.value = dict(pipx_metadata_version='0.6', backend='uv',
            source_interpreter='/PRIVATE_INTERPRETER', venv_args=['PRIVATE_ARGUMENT'],
            injected_packages={}, main_package=dict(
                package='example', package_version='1.2.3', suffix='', include_apps=True, include_dependencies=False,
                apps=['cli'], app_paths=[{'__type__': 'Path', '__Path__': str(self.target)}],
                package_or_url='https://PRIVATE_CREDENTIALS@example.invalid', pip_args=['PRIVATE_AUTH']))
        self.write()

    def write(self):
        self.metadata.write_text(json.dumps(self.value))

    def collect(self):
        return bp.collect({'resources': [], 'relations': []}, 'cli', self.home, self.system,
                          rpm=lambda path: None, python_index={'summary': {'complete': True}, 'matches': {}})

    def local(self, result):
        return next(row for row in result['candidates'] if row['location'] == 'account-local-bin')

    def test_both_supported_schemas_read_only_the_selected_receipt_not_apps_or_interpreters(self):
        original = bp.metadata_text
        original_open = bp.os.open
        reads = []
        def metadata(path):
            self.assertEqual(path, self.metadata)
            reads.append(path)
            return original(path)
        def open_metadata(path, *args, **kwargs):
            self.assertEqual(path, self.metadata)
            return original_open(path, *args, **kwargs)
        for schema in ('0.5', '0.6'):
            with self.subTest(schema=schema):
                self.value['pipx_metadata_version'] = schema
                self.write()
                with patch.object(bp, 'metadata_text', side_effect=metadata), \
                        patch.object(bp.os, 'open', side_effect=open_metadata), \
                        patch.object(bp.ownership, 'execute', side_effect=AssertionError('No program calls')):
                    report = self.collect()
                row = self.local(report)
                self.assertEqual(row['target_scope'], 'pipx-global-tool')
                self.assertTrue(row['execute_bits'])
                self.assertEqual(obs.provider(row['provider']), dict(kind='pipx', package='example',
                    version='1.2.3', environment='example', registry='unknown'))
                self.assertNotIn('PRIVATE', json.dumps(report))
        self.assertEqual(reads, [self.metadata, self.metadata])

    def test_mismatched_stale_unsupported_or_ambiguous_receipts_remain_unconfirmed(self):
        changes = [({'pipx_metadata_version': '0.12'}, {}), ({'pipx_metadata_version': True}, {}),
            ({'injected_packages': {'private': {'apps': ['cli'], 'package_or_url': 'PRIVATE_URL'}}}, {}),
            ({}, {'package': 'other'}), ({}, {'package_version': 'PRIVATE/version'}),
            ({}, {'include_apps': 1}), ({}, {'include_dependencies': True}), ({}, {'include_dependencies': 0}),
            ({}, {'suffix': '-custom'}), ({}, {'apps': ['other']}),
            ({}, {'apps': ['cli', 'cli']}), ({}, {'app_paths': []}),
            ({}, {'app_paths': [{'__type__': 'Path', '__Path__': str(self.target)}] * 2}),
            ({}, {'app_paths': [{'__type__': 'Path', '__Path__': '../PRIVATE_TARGET'}]}),
            ({}, {'app_paths': [{'__type__': 'Path', '__Path__': str(self.environment / 'bin/other')}]}),
            ({}, {'app_paths': [{'__type__': 'NotPath', '__Path__': str(self.target)}]}),
            ({}, {'app_paths': [str(self.target)]})]
        original = copy.deepcopy(self.value)
        for top, main in changes:
            with self.subTest(top=top, main=list(main)):
                self.value = copy.deepcopy(original)
                self.value.update(top)
                self.value['main_package'].update(main)
                self.write()
                row = self.local(self.collect())
                self.assertIsNone(row['provider'])
                self.assertEqual(row['target_scope'], 'supported-namespace-unverified')
                self.assertNotIn('PRIVATE', json.dumps(row))

    def test_missing_special_or_linked_receipts_do_not_claim_an_absent_program(self):
        self.metadata.unlink()
        for kind in ('missing', 'fifo', 'symlink'):
            with self.subTest(kind=kind):
                if kind == 'fifo':
                    os.mkfifo(self.metadata)
                elif kind == 'symlink':
                    private = self.root / 'PRIVATE_RECEIPT'
                    private.write_text('PRIVATE_CREDENTIALS')
                    self.metadata.symlink_to(private)
                result = self.collect()
                row = self.local(result)
                self.assertEqual(row['entry_type'], 'symlink')
                self.assertIsNone(row['provider'])
                self.assertTrue(result['search_complete'])
                self.assertNotIn('PRIVATE', json.dumps(result))
                if kind != 'missing':
                    self.metadata.unlink()

    def test_project_linked_pipx_environment_is_never_traversed(self):
        private = self.root / 'PRIVATE_PROJECT'
        self.environment.rename(private)
        self.environment.symlink_to(private, target_is_directory=True)
        with patch.object(bp, 'metadata_text', side_effect=AssertionError('No project metadata')):
            row = self.local(self.collect())
        self.assertIsNone(row['provider'])
        self.assertEqual(row['target_scope'], 'supported-namespace-unverified')
        self.assertNotIn('PRIVATE', json.dumps(row))

    def test_custom_legacy_or_nested_layouts_and_dependency_apps_are_not_assumed_supported(self):
        link = self.bin / 'cli'
        for target in (self.home / '.local/pipx/venvs/example/bin/cli',
                       self.root / 'PRIVATE_CUSTOM/venvs/example/bin/cli',
                       self.environment / 'nested/bin/cli'):
            link.unlink()
            link.symlink_to(target)
            with patch.object(bp, 'metadata_text', side_effect=AssertionError('No unsupported metadata')):
                self.assertIsNone(self.local(self.collect())['provider'])
        link.unlink()
        link.symlink_to(self.target)
        self.value['main_package'].update(apps=['different'], apps_of_dependencies=['cli'],
            include_dependencies=True, app_paths_of_dependencies={'dependency': [str(self.target)]})
        self.write()
        self.assertIsNone(self.local(self.collect())['provider'])

    def test_published_provider_has_closed_fields_and_requires_the_matching_entry_scope(self):
        report = self.collect()
        result = obs.merge(dict(schema=1, scope=obs.SCOPE, entries=[]), report)
        self.assertNotIn(str(self.home), json.dumps(result))
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assertEqual(obs.validate(result), result)
        for field, value in [('entry_type', 'regular'), ('execute_bits', False),
                             ('target_scope', 'external-uninspected')]:
            bad = copy.deepcopy(report)
            self.local(bad)[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                obs.entry(bad)
        for field, value in [('environment', 'other'), ('registry', 'pypi')]:
            bad = copy.deepcopy(report)
            self.local(bad)['provider'][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                obs.entry(bad)

    def test_observed_pipx_tool_has_procedure_and_relationship_without_becoming_desired(self):
        captured = obs.merge(dict(schema=1, scope=obs.SCOPE, entries=[]), self.collect())
        with patch.object(obs, 'load', return_value=captured):
            data = catalog.build()
            review = coverage.report(catalog.ROOT)
            for resource in ('binary:cli', 'observed-tool:pipx:example'):
                with self.assertRaisesRegex(ValueError, 'no declared HOME targets'):
                    queries.home_plan_selection(catalog.ROOT, resource)
        binary = catalog.resolve(data, 'binary:cli')
        tool = catalog.resolve(data, 'observed-tool:pipx:example')
        self.assertEqual((tool['kind'], tool['tool_kind'], tool['manager']), ('tool', 'pipx', 'external'))
        self.assertEqual(tool['procedure'], 'domains/development/PIPX.md')
        self.assertFalse(tool['declarative'])
        self.assertNotIn('desired', tool)
        self.assertTrue(binary['provenance_review_complete'])
        self.assertEqual(catalog.members(data, binary['id']), {binary['id']})
        self.assertEqual(obs.target(self.local(self.collect())['provider'], {tool['id']: tool}), tool['id'])
        edge = next(row for row in data['relations'] if row['source'] == binary['id'] and row['target'] == tool['id'])
        self.assertFalse(edge['effective'])
        self.assertEqual(edge['method'], 'pipx-metadata')
        self.assertNotIn(binary['id'], {row['resource'] for row in review['review_resources']})

    def test_withdrawn_receipt_reopens_provenance_without_erasing_other_names_or_dates(self):
        empty = dict(schema=1, scope=obs.SCOPE, entries=[])
        result = obs.merge(empty, self.collect())
        other = copy.deepcopy(result['entries'][0])
        other['name'] = 'other'
        before = obs.validate(dict(schema=1, scope=obs.SCOPE, entries=[*result['entries'], other]))
        self.metadata.unlink()
        after = obs.merge(before, self.collect())
        self.assertTrue(obs.unresolved(after['entries'][0]))
        self.assertEqual(before['entries'][1], after['entries'][1])
        self.assertFalse(obs.unresolved(before['entries'][0]))
