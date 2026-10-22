"""FAB owns authentication; sysworkspace manages only a reviewed JSON preference."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import manage
import workstation as ws
from workstation_core import catalog, coverage, queries


TARGET = '.config/fab/config.json'


class FabricCLITests(unittest.TestCase):
    def test_catalog_maps_one_public_preference_and_global_tool_without_inventing_observation(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline declarations only')):
            data = catalog.build()
            chosen = queries.home_plan_selection(ws.ROOT, 'fabric-cli')
            paths = coverage.paths(ws.ROOT, data, resource='fabric-cli')
        self.assertEqual(chosen['home_targets'], [TARGET])
        home = catalog.resolve(data, 'home:' + TARGET)
        self.assertEqual(home['manager'], 'manage')
        self.assertEqual(home['source'], 'domains/development/fragments/fab/config.json')
        self.assertEqual(home['desired']['json_keys'], ['encryption_fallback_enabled'])
        self.assertEqual(home['desired']['mode'], '0o600')
        self.assertEqual(json.loads((ws.ROOT / home['source']).read_text()),
                         dict(encryption_fallback_enabled='true'))
        tool = catalog.resolve(data, 'tool:uv:ms-fabric-cli')
        self.assertEqual(tool['manager'], 'tooling')
        self.assertEqual(tool['desired']['python'], '3.13')
        self.assertNotIn('observed-config:fab', {r['id'] for r in data['resources']})
        row, = paths['application_local_locations']
        self.assertEqual(row['account_relative_target'], '.config/fab')
        self.assertIsNone(row['observed_resource'])
        self.assertFalse(row['deployment'])
        self.assertFalse(row['native_path_verified'])
        app = next(a for a in catalog.read(ws.ROOT, 'applications')['applications'] if a['id'] == 'fabric-cli')
        self.assertEqual(app['packages'], [])
        self.assertEqual(app['targets'], [TARGET])

    def test_partial_json_roundtrip_keeps_private_state_and_never_opens_authentication_files(self):
        entry = next(e for e in json.loads(manage.MANIFEST.read_text())['files'] if e['target'] == TARGET)
        content = (manage.ROOT / entry['source']).read_bytes()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / entry['source']
            source.parent.mkdir(parents=True)
            source.write_bytes(content)
            manifest = root / 'files.json'
            manifest.write_text(json.dumps(dict(schema=1, files=[entry], symlinks=[])))
            home = root / 'home'
            target = home / TARGET
            target.parent.mkdir(parents=True)
            before = json.dumps(dict(encryption_fallback_enabled='false', local='PRIVATE_SENTINEL'))
            target.write_text(before)
            target.chmod(0o600)
            forbidden = {target.parent / 'auth.json', target.parent / 'cache.bin'}
            for path in forbidden:
                path.write_bytes(b'PRIVATE_SENTINEL')
                path.chmod(0o600)
            opened = Path.open
            os_open = os.open

            def guard(path):
                if isinstance(path, (str, bytes, os.PathLike)):
                    self.assertNotIn(Path(os.fsdecode(path)), forbidden)

            def path_open(path, *args, **kwargs):
                guard(path)
                return opened(path, *args, **kwargs)

            def native_open(path, *args, **kwargs):
                guard(path)
                return os_open(path, *args, **kwargs)

            with patch.object(manage, 'ROOT', root), patch.object(manage, 'MANIFEST', manifest), \
                    patch.object(Path, 'open', path_open), patch.object(os, 'open', native_open), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual([r[0] for r in manage.plan(home, 'original', [TARGET])], [TARGET])
                backup = manage.apply(home, 'original', [TARGET])
                self.assertEqual(json.loads(target.read_text()),
                                 dict(encryption_fallback_enabled='true', local='PRIVATE_SENTINEL'))
                self.assertEqual(target.stat().st_mode & 0o777, 0o600)
                self.assertIsNone(manage.apply(home, 'original', [TARGET]))
                self.assertEqual(manage.plan(home, 'original', [TARGET]), [])
                manage.capture(home, write=True, targets=[TARGET])
                self.assertEqual(json.loads(source.read_text()), dict(encryption_fallback_enabled='true'))
                self.assertNotIn('PRIVATE_SENTINEL', source.read_text())
                records = json.loads((backup / 'transaction.json').read_text())['records']
                self.assertEqual([r['target'] for r in records], [TARGET])
                manage.rollback(home, backup)
                self.assertEqual(target.read_text(), before)
                self.assertEqual(target.stat().st_mode & 0o777, 0o600)
            for path in forbidden:
                self.assertEqual(path.read_bytes(), b'PRIVATE_SENTINEL')


if __name__ == '__main__':
    unittest.main()
