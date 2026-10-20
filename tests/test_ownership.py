"""Origin observations must not adopt services or expose private fragment paths."""
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import ownership, queries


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
        data = {'captured_at': 'test', 'note': 'observed', 'units': [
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
