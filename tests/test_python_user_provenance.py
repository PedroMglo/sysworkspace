"""RECORD membership must never become imports, filesystem traversal or pip requirements."""
import csv
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import binary_provenance as bp, python_user_provenance as py


class PythonUserProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name)
        self.system = self.home / 'system'
        self.bin = self.home / '.local/bin'
        self.bin.mkdir(parents=True)
        (self.bin / 'cli').write_text('PRIVATE_PROGRAM_CONTENT')
        (self.bin / 'cli').chmod(0o755)

    def distribution(self, name='Example', version='1.0', python='3.14', record=None):
        site = self.home / '.local/lib' / ('python' + python) / 'site-packages'
        directory = site / (name + '-' + version + '.dist-info')
        directory.mkdir(parents=True)
        (directory / 'METADATA').write_text('Metadata-Version: 2.4\nName: ' + name + '\nVersion: ' + version + '\n\nPRIVATE_BODY\n')
        output = io.StringIO()
        csv.writer(output).writerows(record if record is not None else [['../../../bin/cli', '', '']])
        (directory / 'RECORD').write_text(output.getvalue())
        (directory / 'INSTALLER').write_text('pip\n')
        (directory / 'direct_url.json').write_text('PRIVATE_AUTH_URL')
        return directory

    def scan(self):
        return py.scan(self.home, {'cli'}, bp.metadata_text)

    def test_record_relative_path_maps_only_the_selected_global_bin_entry(self):
        self.distribution(record=[['../../../bin/cli', 'sha256=not-verified', '20'],
                                  ['/PRIVATE_PROJECT/.venv/bin/other', '', '']])
        result = self.scan()
        provider = result['matches']['cli']['account-local-bin'][0]
        self.assertEqual((provider['kind'], provider['package'], provider['version']), ('python-user', 'Example', '1.0'))
        self.assertEqual(provider['registry'], 'unknown')
        self.assertEqual(provider['installer'], 'pip')
        self.assertTrue(result['summary']['complete'])
        self.assertNotIn('PRIVATE', json.dumps(result))

    def test_absolute_paths_and_case_sensitive_names_are_supported_without_opening_targets(self):
        self.distribution(record=[[str(self.bin / 'cli'), '', ''], [str(self.bin / 'CLI'), '', '']])
        def read(path):
            self.assertIn(path.name, ('METADATA', 'RECORD', 'INSTALLER'))
            return bp.metadata_text(path)
        result = py.scan(self.home, {'cli'}, read)
        self.assertEqual(set(result['matches']), {'cli'})

    def test_symlinked_dist_info_or_metadata_is_unavailable_without_private_reads(self):
        directory = self.distribution()
        target = self.home / 'PRIVATE_PROJECT'
        directory.rename(target)
        directory.symlink_to(target, target_is_directory=True)
        with patch.object(bp, 'metadata_text', side_effect=AssertionError('Must not read project metadata')):
            result = self.scan()
        self.assertFalse(result['summary']['complete'])
        self.assertEqual(result['matches'], {})
        self.assertNotIn('PRIVATE', json.dumps(result))

    def test_symlinked_site_packages_is_not_traversed(self):
        directory = self.distribution()
        site = directory.parent
        target = self.home / 'PRIVATE_SITE'
        site.rename(target)
        site.symlink_to(target, target_is_directory=True)
        with patch.object(bp, 'metadata_text', side_effect=AssertionError('No external metadata')):
            result = self.scan()
        self.assertFalse(result['summary']['complete'])
        self.assertEqual(result['matches'], {})

    def test_missing_record_is_unknown_and_does_not_hide_other_distributions(self):
        broken = self.distribution('Broken')
        (broken / 'RECORD').unlink()
        self.distribution('Working')
        result = self.scan()
        self.assertFalse(result['summary']['complete'])
        self.assertEqual(result['matches']['cli']['account-local-bin'][0]['package'], 'Working')

    def test_ambiguous_python_versions_are_preserved_instead_of_selecting_an_owner(self):
        self.distribution(python='3.13')
        self.distribution(python='3.14')
        result = bp.collect({'resources': [], 'relations': []}, 'cli', self.home, self.system, lambda path: None)
        row = next(r for r in result['candidates'] if r['location'] == 'account-local-bin')
        self.assertIsNone(row['provider'])
        self.assertEqual(row['provider_status'], 'metadata-ambiguous')
        self.assertEqual({p['python'] for p in row['provider_candidates']}, {'3.13', '3.14'})

    def test_duplicate_identity_or_malformed_record_cannot_supply_provider_evidence(self):
        directory = self.distribution()
        (directory / 'METADATA').write_text('Name: one\nName: two\nVersion: 1\n')
        self.assertEqual(self.scan()['matches'], {})
        (directory / 'METADATA').write_text('Name: one\nVersion: 1\n')
        (directory / 'RECORD').write_text('../../../bin/cli,,,\n')
        self.assertEqual(self.scan()['matches'], {})

    def test_distribution_and_byte_limits_leave_explicit_incomplete_scope(self):
        self.distribution()
        with patch.object(py, 'MAX_DISTRIBUTIONS', 0):
            result = self.scan()
        self.assertFalse(result['summary']['complete'])
        with patch.object(py, 'MAX_BYTES', 1):
            result = self.scan()
        self.assertFalse(result['summary']['complete'])

    def test_import_side_effects_and_direct_urls_are_never_used(self):
        directory = self.distribution()
        (directory.parent / 'trigger.pth').write_text('PRIVATE_IMPORT_SIDE_EFFECT')
        def read(path):
            self.assertNotIn(path.name, ('direct_url.json', 'trigger.pth', 'cli'))
            return bp.metadata_text(path)
        result = py.scan(self.home, {'cli'}, read)
        self.assertNotIn('PRIVATE', json.dumps(result))
        data = bp.collect({'resources': [], 'relations': []}, 'cli', self.home, self.system, lambda path: None, result)
        row = next(r for r in data['candidates'] if r['location'] == 'account-local-bin')
        self.assertEqual(row['provider_status'], 'metadata-confirmed')
        self.assertEqual(row['provider']['registry'], 'unknown')
