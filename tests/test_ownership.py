"""Origin observations must not adopt services or expose private fragment paths."""
from pathlib import Path
import contextlib
import io
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import ownership, ownership_observations, queries


class OwnershipTests(unittest.TestCase):
    def test_aliases_are_resolved_without_environment_or_unit_contents(self):
        process = subprocess.CompletedProcess([], 0, 'Id=example.service\nNames=example.service alias.service\nFragmentPath=/usr/lib/systemd/system/example.service\nEnvironment=PRIVATE_VALUE\n')
        with patch.object(ownership, 'execute', return_value=process) as run:
            result = ownership.unit_metadata('system', ['alias.service'])
        self.assertIn('alias.service', result)
        self.assertNotIn('Environment', result['alias.service'])
        self.assertIn('--property=Documentation,FragmentPath,Id,Names,NeedDaemonReload,SourcePath,Transient,UnitFileState', run.call_args.args[0])

    def test_one_missing_unit_does_not_hide_other_unit_metadata(self):
        def execute(argv):
            name = argv[-1]
            return subprocess.CompletedProcess([], 1 if name == 'missing.service' else 0,
                '' if name == 'missing.service' else 'Id=valid.service\nNames=valid.service\nFragmentPath=/usr/lib/systemd/system/valid.service\n')
        with patch.object(ownership, 'execute', side_effect=execute):
            result = ownership.unit_metadata('system', ['missing.service', 'valid.service'])
        self.assertEqual(set(result), {'valid.service'})

    def test_publication_drops_private_paths_and_unsupported_origins(self):
        data = {'captured_at': '2026-10-20T16:00:00+00:00', 'note': ownership_observations.NOTE, 'units': [
            {'unit': 'example.service', 'scope': 'user', 'fragment': '/private/PROJECT/unit',
             'provider': {'package': 'example', 'summary': 'Example program'}},
            {'unit': 'unknown.service', 'scope': 'user', 'fragment': '/private/OTHER', 'provider': None}]}
        result = ownership.publishable(data)
        self.assertEqual(result['units'], [{'unit': 'example.service', 'scope': 'user',
                                           'package': 'example', 'summary': 'Example program'}])
        self.assertNotIn('/private', str(result))

    def test_failed_rpm_query_cannot_publish_stdout_or_errors(self):
        result = subprocess.CompletedProcess([], 1, 'PRIVATE_VALUE', 'PRIVATE_ERROR')
        with patch.object(ownership, 'execute', return_value=result):
            self.assertIsNone(ownership.rpm_provider('/private/path'))

    def test_timeout_is_reported_without_private_output(self):
        error = subprocess.TimeoutExpired(['rpm'], 30, output='PRIVATE_VALUE')
        with patch.object(ownership.subprocess, 'run', side_effect=error), self.assertRaises(ValueError) as raised:
            ownership.execute(['rpm'])
        self.assertNotIn('PRIVATE', str(raised.exception))

    def test_failed_scope_collection_preserves_published_baseline(self):
        data = {'captured_at': 'test', 'note': 'observed', 'units': [
            {'unit': 'valid.service', 'scope': 'system', 'provider': {'package': 'valid', 'summary': 'Valid'}}],
            'scopes': {'system': {'units_available': True}, 'user': {'units_available': False}}}
        adapter = SimpleNamespace(ROOT=Path('/repo'), write_json=unittest.mock.Mock())
        args = SimpleNamespace(command='owners', output=None, write=True)
        with patch.object(ownership, 'collect', return_value=data), self.assertRaisesRegex(ValueError, 'baseline preserved'):
            queries.handle(args, adapter)
        adapter.write_json.assert_not_called()

    def test_same_rpm_provider_in_multiple_architectures_is_not_unknown(self):
        result = subprocess.CompletedProcess([], 0, 'example\tExample\nexample\tExample\n')
        with patch.object(ownership, 'execute', return_value=result):
            self.assertEqual(ownership.rpm_provider('/usr/lib/example')['package'], 'example')
        result.stdout += 'other\tOther owner\n'
        with patch.object(ownership, 'execute', return_value=result):
            self.assertIsNone(ownership.rpm_provider('/usr/lib/example'))

    def test_rpm_candidates_keep_distinct_names_without_reading_the_path(self):
        result = subprocess.CompletedProcess([], 0, 'zebra\tZebra\nalpha\tAlpha\nalpha\tAlpha\n')
        with patch.object(ownership, 'execute', return_value=result) as execute, \
                patch.object(Path, 'read_text', side_effect=AssertionError('No file reads')):
            self.assertEqual(ownership.rpm_candidates('/private/unit'),
                             [{'package': 'alpha', 'summary': 'Alpha'}, {'package': 'zebra', 'summary': 'Zebra'}])
        self.assertEqual(execute.call_args.args[0],
                         ['/usr/bin/rpm', *ownership.RPM_OPTIONS, '-qf', '--qf', '%{NAME}\t%{SUMMARY}\n', '--', '/private/unit'])

    def test_malformed_or_oversized_rpm_metadata_is_unknown_without_partial_candidates(self):
        for text in ('', 'name\tSummary\nBROKEN', 'bad/name\tSummary\n', 'name\tSummary\tEXTRA\n',
                     'name\tControl\x1b\n', 'name\tOne\nname\tTwo\n', 'x' * 65537,
                     ''.join(f'p{i}\tSummary\n' for i in range(17))):
            with self.subTest(size=len(text)), patch.object(ownership, 'execute',
                    return_value=subprocess.CompletedProcess([], 0, text)):
                self.assertIsNone(ownership.rpm_candidates('/vendor/unit'))
        with patch.object(ownership, 'execute') as execute:
            self.assertIsNone(ownership.rpm_candidates('relative/path'))
            execute.assert_not_called()

    def test_collection_queries_shared_paths_once_and_publishes_ambiguity_without_paths(self):
        def section(function, *args):
            try:
                return dict(available=True, data=function(*args))
            except ValueError:
                return dict(available=False, data=None)
        adapter = SimpleNamespace(section=section,
            collect_units=lambda user: [dict(unit='example.service', state='enabled')])
        candidates = [{'package': 'alpha', 'summary': 'Alpha'}, {'package': 'beta', 'summary': 'Beta'}]
        for failed in (False, True):
            with self.subTest(failed=failed), patch.object(ownership, 'unit_metadata',
                    return_value={'example.service': {'FragmentPath': '/private/shared-unit'}}), \
                    patch.object(ownership, 'unit_paths', return_value=[Path('/vendor')]), \
                    patch.object(ownership, 'rpm_candidates', side_effect=ValueError('PRIVATE') if failed else None,
                                 return_value=candidates) as rpm:
                result = ownership.collect(adapter)
                rpm.assert_called_once_with('/private/shared-unit')
                self.assertEqual(len(result['units']), 2)
                self.assertTrue(all(row['available'] and row['provider'] is None for row in result['units']))
                status = 'unavailable' if failed else 'metadata-ambiguous'
                self.assertTrue(all(row['provider_status'] == status for row in result['units']))
                public = ownership.publishable(result)
                self.assertEqual(public['units'], [])
                self.assertEqual(len(public.get('ambiguous_units', [])), 0 if failed else 2)
                self.assertNotIn('/private', str(public))
                self.assertNotIn('PRIVATE', str(public))

    def test_capture_accepts_only_ambiguous_origins_without_fabricating_unique_rows(self):
        scope = dict(units_available=True, metadata_observed=1, listed=1, unit_paths_available=True)
        data = dict(captured_at='2026-10-20T16:00:00+00:00', note=ownership_observations.NOTE,
            scopes={'system': scope, 'user': dict(scope, listed=0, metadata_observed=0)}, units=[
                dict(unit='example.service', scope='system', provider=None, provider_status='metadata-ambiguous',
                     available=True, provider_evidence='rpm-fragment', provider_candidates=[
                         dict(package='alpha', summary='Alpha'), dict(package='beta', summary='Beta')])])
        adapter = SimpleNamespace(ROOT=Path('/repo'), write_json=unittest.mock.Mock())
        args = SimpleNamespace(command='owners', output=None, write=True, json=True)
        with patch.object(ownership, 'collect', return_value=data), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(queries.handle(args, adapter), 0)
        public = adapter.write_json.call_args.args[1]
        self.assertEqual(public['units'], [])
        self.assertEqual(len(public['ambiguous_units']), 1)

    def test_origin_lookup_respects_precedence_and_does_not_read_private_units(self):
        with tempfile.TemporaryDirectory() as temp:
            local, vendor = Path(temp) / 'local', Path(temp) / 'vendor'
            local.mkdir()
            vendor.mkdir()
            name = 'example@.service'
            (local / name).write_text('PRIVATE_VALUE')
            (vendor / name).write_text('vendor')
            with patch.object(Path, 'read_text', side_effect=AssertionError('Must not read units')):
                self.assertEqual(ownership.origin_file([local, vendor], name), str(local / name))
                (local / name).unlink()
                (local / name).symlink_to('/dev/null')
                self.assertEqual(ownership.origin_file([local, vendor], name), str(vendor / name))
            with self.assertRaises(ValueError):
                ownership.origin_file([local, vendor], '../private')
