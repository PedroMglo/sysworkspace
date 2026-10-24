"""Manager reports cannot introduce interpreter probes, private traversal or requirements."""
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
import workstation as ws
from workstation_core import binary_observations as obs, binary_provenance as bp, catalog, drift, queries, uv_python_provenance as uv


class UVPythonReportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home, self.system = self.root / 'home', self.root / 'system'
        self.name = 'python3.13'
        self.key = 'cpython-3.13.14-linux-x86_64-gnu'
        self.target = self.home / uv.BASE / self.key / 'bin' / self.name
        self.target.parent.mkdir(parents=True)
        self.target.write_text('PRIVATE_EXECUTABLE_CONTENT')
        self.target.chmod(0o755)
        self.link = self.home / '.local/bin' / self.name
        self.link.parent.mkdir(parents=True)
        self.link.symlink_to(self.target)
        self.report = self.root / 'report.json'
        self.row = dict(key=self.key, version='3.13.14', path=str(self.target), symlink=None,
            implementation='cpython', variant='default', os='linux', libc='gnu', arch='x86_64',
            url='https://PRIVATE.invalid/token', private='PRIVATE_FIELD')
        self.write([self.row])

    def write(self, rows):
        self.report.write_text(json.dumps(rows))

    def index(self):
        return uv.load(self.report, self.home, bp.metadata_text)

    def collect(self, index=None, name=None):
        return bp.collect(dict(resources=[], relations=[]), name or self.name,
            self.home, self.system, rpm=lambda p: None, uv_python_index=index)

    def local(self, report):
        return next(r for r in report['candidates'] if r['location'] == 'account-local-bin')

    def test_explicit_report_matches_without_executing_or_reading_programs_and_default_stays_uninspected(self):
        index = self.index()
        with patch('subprocess.run', side_effect=AssertionError('No interpreter or manager probes')), \
                patch.object(bp, 'metadata_text', side_effect=AssertionError('No executable contents')):
            ordinary, imported = self.collect(), self.collect(index)
        self.assertEqual(self.local(ordinary)['target_scope'], 'external-uninspected')
        self.assertIsNone(self.local(ordinary)['provider'])
        row = self.local(imported)
        self.assertEqual(row['provider']['kind'], 'uv-python')
        self.assertEqual(row['target_scope'], 'uv-python-report')
        self.assertIn('authenticity', row['provider']['evidence'])
        self.assertNotIn('PRIVATE', json.dumps(imported))

    def test_import_rejects_duplicate_identity_path_indirection_and_invalid_metadata_without_raw_errors(self):
        for rows in ([], [self.row, self.row], [dict(self.row, key='PRIVATE')],
                     [dict(self.row, version='PRIVATE')], [dict(self.row, arch=[])],
                     [dict(self.row, path='/PRIVATE/project/.venv/bin/python3.13')],
                     [dict(self.row, symlink='/PRIVATE/target')], ['PRIVATE']):
            self.write(rows)
            with self.subTest(rows=rows), self.assertRaises(ValueError) as error:
                self.index()
            self.assertNotIn('PRIVATE', str(error.exception))

    def test_report_limits_links_and_fifos_fail_before_read_or_inventory(self):
        self.report.write_text('x' * (bp.METADATA_LIMIT + 1))
        with self.assertRaises(ValueError):
            self.index()
        self.report.unlink()
        self.report.symlink_to(self.root / 'PRIVATE')
        with self.assertRaises(ValueError):
            self.index()
        self.report.unlink()
        bp.os.mkfifo(self.report)
        with self.assertRaises(ValueError):
            self.index()
        args = SimpleNamespace(command='binary', write=True, target_home=self.home,
            uv_python_report=self.report, catalog=False, name=self.name, output=None, json=True)
        adapter = SimpleNamespace(ROOT=self.root, write_json=Mock())
        with patch.object(Path, 'home', return_value=self.home), \
                patch.object(catalog, 'build', side_effect=AssertionError('Invalid report must fail before inventory')), \
                self.assertRaises(ValueError):
            queries.handle(args, adapter)
        adapter.write_json.assert_not_called()

    def test_unsafe_or_changed_targets_do_not_gain_provider_and_wrong_names_are_not_traversed(self):
        index = self.index()
        self.target.chmod(0o777)
        self.assertIsNone(self.local(self.collect(index))['provider'])
        self.target.unlink()
        self.target.symlink_to(self.root / 'PRIVATE_PROJECT')
        self.assertIsNone(self.local(self.collect(index))['provider'])
        self.target.unlink()
        self.target.write_text('PRIVATE')
        self.target.chmod(0o755)
        wrong = self.link.with_name('unrelated')
        wrong.symlink_to(self.target)
        self.assertIsNone(self.local(self.collect(index, 'unrelated'))['provider'])
        original = Path.lstat
        calls = 0
        def changed(path, *args, **kwargs):
            nonlocal calls
            if path == self.target:
                calls += 1
                if calls == 2:
                    path.chmod(0o700)
            return original(path, *args, **kwargs)
        with patch.object(Path, 'lstat', changed):
            self.assertIsNone(self.local(self.collect(index))['provider'])

    def test_project_redirects_are_rejected_before_traversal_even_with_a_supplied_report(self):
        index = self.index()
        runtime = self.target.parents[1]
        external = self.root / 'PRIVATE_PROJECT'
        runtime.rename(external)
        runtime.symlink_to(external, target_is_directory=True)
        original = Path.lstat
        def guarded(path, *args, **kwargs):
            if path.is_relative_to(external):
                self.fail('Private project traversal')
            return original(path, *args, **kwargs)
        with patch.object(Path, 'lstat', guarded), patch.object(bp, 'metadata_text', side_effect=AssertionError('No private reads')):
            row = self.local(self.collect(index))
        self.assertIsNone(row['provider'])
        self.assertNotIn('PRIVATE', json.dumps(row))

    def minor_alias(self, destination=None):
        alias = self.home / uv.BASE / 'cpython-3.13-linux-x86_64-gnu'
        alias.symlink_to(destination or self.key, target_is_directory=True)
        self.link.unlink()
        target = alias / 'bin' / self.name
        self.link.symlink_to(target)
        self.write([dict(self.row, path=str(target))])
        return alias

    def test_documented_minor_directory_alias_matches_only_the_reported_version_without_following_it(self):
        alias = self.minor_alias()
        index = self.index()
        original = Path.lstat
        def guarded(path, *args, **kwargs):
            if path != alias and path.is_relative_to(alias):
                self.fail('Collector must not stat through a directory alias')
            return original(path, *args, **kwargs)
        with patch.object(Path, 'lstat', guarded), patch('subprocess.run', side_effect=AssertionError('No programs')):
            row = self.local(self.collect(index))
        self.assertEqual(row['provider']['version'], '3.13.14')
        self.assertEqual(row['target_scope'], 'uv-python-report')

    def test_private_wrong_version_or_changed_minor_alias_remains_unconfirmed(self):
        private = self.root / 'PRIVATE_PROJECT'
        alias = self.minor_alias(private)
        index = self.index()
        original = Path.lstat
        def guarded(path, *args, **kwargs):
            if path.is_relative_to(private):
                self.fail('Private alias destination traversed')
            return original(path, *args, **kwargs)
        with patch.object(Path, 'lstat', guarded):
            self.assertIsNone(self.local(self.collect(index))['provider'])
        alias.unlink()
        alias.symlink_to('cpython-3.13.99-linux-x86_64-gnu', target_is_directory=True)
        self.assertIsNone(self.local(self.collect(index))['provider'])
        alias.unlink()
        alias.symlink_to(self.key, target_is_directory=True)
        calls = 0
        def changed(path, *args, **kwargs):
            nonlocal calls
            if path == self.target:
                calls += 1
                if calls == 2:
                    alias.unlink()
                    alias.symlink_to(self.key, target_is_directory=True)
            return original(path, *args, **kwargs)
        with patch.object(Path, 'lstat', changed):
            self.assertIsNone(self.local(self.collect(index))['provider'])

    def test_published_runtime_is_observed_and_excluded_from_drift_or_installation(self):
        captured = obs.merge(dict(schema=1, scope=obs.SCOPE, entries=[]), self.collect(self.index()))
        self.assertNotIn('PRIVATE', json.dumps(captured))
        with patch.object(obs, 'load', return_value=captured):
            data = catalog.build()
        binary = catalog.resolve(data, 'binary:' + self.name)
        identifier = 'python-runtime:uv:' + self.key
        runtime = catalog.resolve(data, identifier)
        self.assertEqual(runtime['kind'], 'python-runtime')
        self.assertEqual(runtime['classification'], 'OBSERVED')
        self.assertFalse(runtime['declarative'])
        self.assertNotIn('desired', runtime)
        self.assertEqual(catalog.members(data, binary['id']), {binary['id']})
        edge = next(r for r in data['relations'] if r['source'] == binary['id'] and r['target'] == identifier)
        self.assertEqual(edge['method'], 'explicit-uv-python-report')
        self.assertFalse(edge['effective'])
        with patch.object(catalog, 'build', return_value=data), \
                patch.object(ws, 'section', side_effect=AssertionError('No runtime/version probe')):
            result = drift.collect(ws, self.home, 'portable', component=identifier)
        self.assertEqual(result['resources'][0]['status'], 'excluded')

    def test_canonical_snapshot_rejects_wrong_name_location_type_or_nonmatching_provider(self):
        published = obs.merge(dict(schema=1, scope=obs.SCOPE, entries=[]), self.collect(self.index()))
        for change in ('name', 'type', 'location', 'scope', 'identity'):
            bad = copy.deepcopy(published)
            entry = bad['entries'][0]
            row = self.local(entry)
            if change == 'name':
                entry['name'] = 'python3.11'
            if change == 'type':
                row['entry_type'] = 'regular'
            if change == 'location':
                row['location'] = 'system-local-bin'
            if change == 'scope':
                row['target_scope'] = 'global-directory'
            if change == 'identity':
                row['provider']['installation_key'] = 'PRIVATE'
            with self.subTest(change=change), self.assertRaises(ValueError):
                obs.validate(bad)

    def test_cli_import_publishes_only_selected_metadata_through_existing_writer(self):
        args = SimpleNamespace(command='binary', write=True, target_home=self.home,
            uv_python_report=self.report, catalog=False, name=self.name, output=None, json=True)
        adapter = SimpleNamespace(ROOT=self.root, write_json=Mock())
        report = self.collect(self.index())
        with patch.object(Path, 'home', return_value=self.home), patch.object(catalog, 'build', return_value={}), \
                patch.object(bp, 'collect', return_value=report) as collect, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(queries.handle(args, adapter), 0)
        self.assertIn('uv_python_index', collect.call_args.kwargs)
        self.assertEqual(adapter.write_json.call_args.args[0], self.root / obs.RELATIVE)
        self.assertNotIn('PRIVATE', json.dumps(adapter.write_json.call_args.args[1]))


if __name__ == '__main__':
    unittest.main()
