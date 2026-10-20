"""Executable origins need metadata evidence without traversing private/workload state."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import binary_provenance as bp, catalog, executable_catalog, ownership


class BinaryProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.home, self.system = self.root / 'home', self.root / 'system'
        self.bin = self.home / '.local/bin'
        self.bin.mkdir(parents=True)
        self.data = {'resources': [], 'relations': []}

    def file(self, path, value='PRIVATE_EXECUTABLE_CONTENT', mode=0o755):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)
        path.chmod(mode)
        return path

    def collect(self, name, rpm=lambda path: None):
        return bp.collect(self.data, name, self.home, self.system, rpm)

    def local(self, result):
        return next(r for r in result['candidates'] if r['location'] == 'account-local-bin')

    def uv(self, *, private=False, wrong_path=False):
        base = self.home / '.local/share/uv/tools/example'
        target = self.file(base / 'bin/cli')
        (self.bin / 'cli').symlink_to(target)
        receipt = {'tool': {'requirements': [{'name': 'example', **({'url': 'PRIVATE_AUTH_URL'} if private else {})}],
                   'entrypoints': [{'name': 'cli', 'from': 'example',
                                   'install-path': str(self.bin / ('other' if wrong_path else 'cli'))}]}}
        # Exact receipt syntax, without an external TOML writer.
        requirement = 'name="example"' + (', url="PRIVATE_AUTH_URL"' if private else '')
        text = '[tool]\nrequirements = [{' + requirement + '}]\nentrypoints = [' + \
            '{name="cli", from="example", install-path=' + json.dumps(receipt['tool']['entrypoints'][0]['install-path']) + '}]\n'
        self.file(base / 'uv-receipt.toml', text, 0o600)

    def npm(self, bin_value='cli.js'):
        directory = self.home / '.local/lib/node_modules/@scope/example'
        target = self.file(directory / 'cli.js')
        (self.bin / 'cli').symlink_to(target)
        self.file(directory / 'package.json', json.dumps({'name': '@scope/example', 'version': '1.2.3',
            'bin': {'cli': bin_value}, 'scripts': {'preinstall': 'PRIVATE_COMMAND'}, '_authToken': 'PRIVATE_AUTH'}), 0o600)
        return directory

    def test_regular_entry_never_reads_contents_or_executes_target_and_keeps_unconfirmed_origin(self):
        self.file(self.bin / 'cli')
        with patch.object(bp, 'metadata_text', side_effect=AssertionError('no metadata for a regular unknown program')), \
                patch.object(bp.os, 'open', side_effect=AssertionError('no program contents')):
            result = self.collect('cli')
        row = self.local(result)
        self.assertEqual(row['entry_type'], 'regular')
        self.assertTrue(row['execute_bits'])
        self.assertIsNone(row['provider'])
        self.assertNotIn('PRIVATE', json.dumps(result))

    def test_external_project_link_is_not_followed_or_exported(self):
        private = self.file(self.root / 'PRIVATE_PROJECT/.venv/bin/cli')
        (self.bin / 'cli').symlink_to(private)
        original = Path.lstat
        def lstat(path, *args, **kwargs):
            if path.is_relative_to(self.root / 'PRIVATE_PROJECT'):
                self.fail('Private project target was traversed')
            return original(path, *args, **kwargs)
        with patch.object(Path, 'lstat', lstat), patch.object(bp, 'metadata_text', side_effect=AssertionError('no private reads')):
            result = self.collect('cli')
        self.assertEqual(self.local(result)['target_scope'], 'external-uninspected')
        self.assertNotIn('PRIVATE', json.dumps(result))

    def test_rpm_membership_is_entry_evidence_separate_from_file_integrity(self):
        self.file(self.system / 'usr/bin/cli', mode=0o644)
        result = self.collect('cli', rpm=lambda path: {'package': 'example', 'summary': 'Example RPM'})
        row = next(r for r in result['candidates'] if r['location'] == 'system-bin')
        self.assertEqual(row['provider']['kind'], 'rpm')
        self.assertFalse(row['execute_bits'])
        self.assertIn('contents not verified', row['provider']['evidence'])

    def test_declared_provider_and_observed_provider_are_reported_without_conflating_them(self):
        self.file(self.bin / 'cli')
        self.data = {'resources': [{'id': 'binary:cli', 'declarations': [
            {'resource': 'command:cli', 'relation': 'declared-provider', 'location': None}]},
            {'id': 'command:cli'}, {'id': 'package:expected'}],
            'relations': [{'source': 'command:cli', 'target': 'package:expected', 'relation': 'provided-by'}]}
        result = self.collect('cli', rpm=lambda path: {'package': 'observed-other', 'summary': 'Other'})
        self.assertEqual(result['declared_packages'], [{'id': 'package:expected'}])
        self.assertEqual(self.local(result)['provider']['package'], 'observed-other')

    def test_failed_provider_probe_is_unconfirmed_and_never_exports_private_errors(self):
        self.file(self.bin / 'cli')
        def unavailable(path):
            raise ValueError('PRIVATE_ERROR')
        result = self.collect('cli', rpm=unavailable)
        self.assertEqual(self.local(result)['provider_status'], 'unconfirmed')
        self.assertNotIn('PRIVATE', json.dumps(result))

    def test_uv_requires_entrypoint_install_path_and_drops_private_urls(self):
        self.uv(private=True)
        result = self.collect('cli')
        provider = self.local(result)['provider']
        self.assertEqual((provider['kind'], provider['package'], provider['registry']), ('uv', 'example', 'manual'))
        self.assertNotIn('PRIVATE', json.dumps(result))

    def test_uv_stale_receipt_cannot_claim_a_different_installation_path(self):
        self.uv(wrong_path=True)
        result = self.collect('cli')
        self.assertIsNone(self.local(result)['provider'])
        self.assertEqual(self.local(result)['target_scope'], 'supported-namespace-unverified')

    def test_npm_requires_matching_global_package_and_bin_without_hooks_or_authentication(self):
        self.npm()
        result = self.collect('cli')
        provider = self.local(result)['provider']
        self.assertEqual(provider['package'], '@scope/example')
        self.assertEqual(provider['version'], '1.2.3')
        self.assertNotIn('PRIVATE', json.dumps(result))

    def test_npm_escaping_bin_or_symlinked_package_metadata_is_unconfirmed(self):
        directory = self.npm('../outside.js')
        self.assertIsNone(self.local(self.collect('cli'))['provider'])
        metadata = directory / 'package.json'
        metadata.unlink()
        metadata.symlink_to(self.file(self.root / 'PRIVATE_METADATA', 'PRIVATE_AUTH'))
        self.assertIsNone(self.local(self.collect('cli'))['provider'])

    def test_global_npm_link_to_a_project_package_does_not_read_project_metadata(self):
        directory = self.npm()
        external = self.root / 'PRIVATE_PROJECT'
        directory.rename(external)
        directory.symlink_to(external, target_is_directory=True)
        with patch.object(bp, 'metadata_text', side_effect=AssertionError('No project metadata')):
            result = self.collect('cli')
        self.assertIsNone(self.local(result)['provider'])
        self.assertNotIn('PRIVATE', json.dumps(result))

    def test_symlink_ancestors_are_unavailable_and_never_reported_as_empty(self):
        self.bin.rmdir()
        other = self.root / 'PRIVATE_EXTERNAL'
        other.mkdir()
        self.bin.symlink_to(other, target_is_directory=True)
        result = self.collect('cli')
        self.assertFalse(result['search_complete'])
        self.assertFalse(self.local(result)['available'])
        self.assertNotIn('PRIVATE', json.dumps(result))

    def test_merged_system_directory_alias_is_allowed_only_to_another_exact_search_root(self):
        self.file(self.system / 'usr/bin/cli')
        (self.system / 'usr/sbin').symlink_to('bin', target_is_directory=True)
        result = self.collect('cli')
        row = next(r for r in result['candidates'] if r['location'] == 'system-sbin')
        self.assertEqual(row['directory_alias_of'], 'system-bin')
        self.assertEqual(row['entry_type'], 'regular')
        self.assertTrue(result['search_complete'])

    def test_metadata_limits_reject_large_files_and_fifos_before_reading(self):
        path = self.file(self.root / 'too-large', 'x' * (bp.METADATA_LIMIT + 1))
        with self.assertRaisesRegex(ValueError, 'metadata'):
            bp.metadata_text(path)
        fifo = self.root / 'fifo'
        bp.os.mkfifo(fifo)
        with self.assertRaisesRegex(ValueError, 'metadata'):
            bp.metadata_text(fifo)

    def test_path_options_and_shell_fragments_are_not_executable_names(self):
        for name in ('../private', '/usr/bin/cli', '-option', 'cli;command', 'cli argument', '', None):
            with self.assertRaises(ValueError):
                self.collect(name)

    def test_named_directory_is_not_assumed_to_be_an_executable(self):
        (self.bin / 'cli').mkdir()
        with patch.object(ownership, 'rpm_provider', side_effect=AssertionError('no directory provider lookup')):
            result = bp.collect(self.data, 'cli', self.home, self.system)
        self.assertEqual(self.local(result)['entry_type'], 'non-program-entry')

    def test_catalog_names_remain_observed_and_declared_files_are_the_only_members(self):
        data = catalog.build()
        resource = catalog.resolve(data, 'binary:projeto')
        self.assertFalse(resource['declarative'])
        self.assertEqual(resource['classification'], 'OBSERVED')
        self.assertIn('home:.local/bin/projeto', catalog.members(data, resource['id']))
        definitions = executable_catalog.definitions([], {'captured': 'test', 'local_programs': ['entry']})
        self.assertIn('file type unknown', definitions[0]['published_name_observation']['type'])
        self.assertEqual(catalog.resolve(data, 'binary:ip')['declarations'][0]['relation'], 'declared-provider')

    def test_same_name_package_expectation_and_home_source_keep_separate_evidence(self):
        read = catalog.read
        def changed(root, name):
            value = read(root, name)
            if name == 'packages':
                value['comandos']['projeto'] = 'python3'
            return value
        with patch.object(catalog, 'read', side_effect=changed):
            data = catalog.build()
        edges = [e for e in data['relations'] if e['source'] == 'binary:projeto']
        self.assertTrue(any(e['relation'] == 'configured-by' and e['evidence'] == 'manifests/files.json' for e in edges))
        self.assertTrue(any(e['relation'] == 'declared-provider' and e['evidence'] == 'manifests/packages.json' for e in edges))

    def test_cli_reports_only_requested_name_and_private_json_output(self):
        result = {'schema': 1, 'name': 'cli', 'candidates': []}
        with patch.object(bp, 'collect', return_value=result) as collected, \
                patch.object(ws, 'write_json') as written, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['binary', 'cli', '--json', '--output', str(self.root / 'report.json')]), 0)
        self.assertEqual(json.loads(output.getvalue())['name'], 'cli')
        self.assertEqual(collected.call_args.args[1], 'cli')
        written.assert_called_once_with(self.root / 'report.json', result)

    def test_catalog_batch_only_queries_explicit_names_and_preserves_each_scope(self):
        data = {'resources': [{'kind': 'executable-name', 'name': 'first'},
                              {'kind': 'executable-name', 'name': 'second'},
                              {'kind': 'package', 'name': 'not-a-command'}]}
        def observe(data, name, home, python_index=None):
            return {'name': name, 'search_complete': name == 'first', 'candidates': [{'provider': None}]}
        with patch.object(bp, 'collect', side_effect=observe) as queried:
            result = bp.collect_catalog(data, self.home)
        self.assertEqual({call.args[1] for call in queried.call_args_list}, {'first', 'second'})
        self.assertFalse(result['search_complete'])
        self.assertEqual(result['names'], 2)
        with patch.object(bp, 'MAX_NAMES', 1), self.assertRaisesRegex(ValueError, 'bounded batch'):
            bp.collect_catalog(data, self.home)

    def test_cli_catalog_batch_is_explicit_and_read_only(self):
        result = {'names': 1, 'search_complete': True, 'results': []}
        with patch.object(bp, 'collect_catalog', return_value=result) as collected, \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['binary', '--catalog', '--json']), 0)
        self.assertTrue(json.loads(output.getvalue())['search_complete'])
        collected.assert_called_once()

    def test_rpm_backend_is_fixed_and_uses_file_arguments_after_option_terminator(self):
        with patch.object(ownership, 'execute', return_value=subprocess.CompletedProcess([], 1, 'PRIVATE_ERROR')) as run:
            self.assertIsNone(ownership.rpm_provider('/usr/bin/cli'))
        argv = run.call_args.args[0]
        self.assertEqual(argv[0], '/usr/bin/rpm')
        self.assertEqual(argv[-2:], ['--', '/usr/bin/cli'])
