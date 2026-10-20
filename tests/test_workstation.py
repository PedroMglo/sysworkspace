"""Workstation inventory must preserve uncertainty, private state and restoration boundaries."""
from repo_sources import source as repo_source
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import manage
import capture_inventory
import workstation as ws


def snapshot(**sections):
    data = {'schema': 1, 'profile': 'original'}
    for key in ('rpm', 'requested', 'flatpak', 'user_units', 'system_units', 'managed'):
        data[key] = {'available': True, 'data': sections.get(key, [])}
    return data


class WorkstationTests(unittest.TestCase):
    def test_published_inventory_omits_transient_scopes_but_snapshots_keep_them(self):
        units = [{'unit': 'dms.service', 'state': 'enabled'},
                 {'unit': 'app-private-123.scope', 'state': 'transient'},
                 {'unit': 'app-example@autostart.service', 'state': 'generated'}]
        observed = snapshot(user_units=units)
        observed.update(platform='Fedora test', paths={'available': True, 'data': {'.config': [], '.local/bin': []}})
        with patch.object(ws, 'inventory', return_value=observed), patch.object(ws, 'query', return_value=''):
            first = capture_inventory.build()
            units[1]['unit'] = 'app-private-987.scope'
            second = capture_inventory.build()
        self.assertEqual(first, second)
        published = json.loads(first['services.json'])['user']
        self.assertEqual([r['unit'] for r in published], ['dms.service', 'app-example@autostart.service'])
        self.assertEqual(len(observed['user_units']['data']), 3)

    def test_failed_collector_is_not_an_empty_installation(self):
        before = snapshot(rpm=[{'name': 'keepassxc', 'arch': 'x86_64', 'evra': '1'}])
        after = snapshot()
        after['rpm'] = {'available': False, 'data': None, 'error': 'rpm failed'}
        result = ws.diff_snapshots(before, after)['rpm']
        self.assertFalse(result['available'])
        self.assertNotIn('removed', result)

    def test_package_diff_keeps_architectures_and_multiple_kernels(self):
        before = snapshot(rpm=[{'name': 'lib', 'arch': arch, 'evra': '1'} for arch in ('i686', 'x86_64')]
                          + [{'name': 'kernel', 'arch': 'x86_64', 'evra': v} for v in ('1', '2')])
        after = snapshot(rpm=[{'name': 'lib', 'arch': 'x86_64', 'evra': '2'}]
                         + [{'name': 'kernel', 'arch': 'x86_64', 'evra': v} for v in ('2', '3')])
        result = ws.diff_snapshots(before, after)['rpm']
        self.assertEqual(len(result['removed']), 1)
        self.assertEqual(result['removed'][0][0]['arch'], 'i686')
        kernels = next(row for row in result['changed'] if row['key'][0] == 'kernel')
        self.assertEqual([row['evra'] for row in kernels['before']], ['1', '2'])
        self.assertEqual([row['evra'] for row in kernels['after']], ['2', '3'])

    def test_flatpak_installations_are_distinct(self):
        app = {'id': 'org.example.App', 'scope': 'system', 'branch': 'stable', 'arch': 'x86_64'}
        result = ws.diff_snapshots(snapshot(flatpak=[app]),
                                   snapshot(flatpak=[dict(app, scope='user')]))['flatpak']
        self.assertEqual(len(result['added']), 1)
        self.assertEqual(len(result['removed']), 1)

    def test_incompatible_profile_cannot_look_like_configuration_drift(self):
        after = snapshot()
        after['profile'] = 'portable'
        with self.assertRaisesRegex(ValueError, 'mesmo perfil'):
            ws.diff_snapshots(snapshot(), after)

    def test_failed_command_reports_failure_without_echoing_private_output(self):
        result = ws.subprocess.CompletedProcess(['rpm'], 1, 'private output', 'private error')
        with patch.object(ws.subprocess, 'run', return_value=result):
            value = ws.section(ws.collect_rpm)
        self.assertFalse(value['available'])
        self.assertNotIn('private', json.dumps(value))

    def test_snapshot_write_refuses_symlink_destination(self):
        with tempfile.TemporaryDirectory() as temp:
            outside = Path(temp) / 'outside'
            outside.write_text('keep')
            destination = Path(temp) / 'alias'
            destination.symlink_to(outside)
            with self.assertRaisesRegex(ValueError, 'symlink'):
                ws.write_json(destination, {})
            self.assertEqual(outside.read_text(), 'keep')

    def test_apply_needs_an_explicit_layer(self):
        with patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                ws.main(['apply'])
        self.assertEqual(error.exception.code, 2)
        run.assert_not_called()

    def test_capture_preview_executes_nothing(self):
        with patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ws.main(['capture']), 0)
        run.assert_not_called()

    def test_adoption_preview_does_not_write_or_install(self):
        with tempfile.TemporaryDirectory() as temp:
            manifest = Path(temp) / 'packages.json'
            original = {'grupos': {'apps': {'pacotes': [], 'descricao': 'Apps'}}, 'sistema': []}
            manifest.write_text(json.dumps(original))
            with patch.object(ws.packages, 'MANIFEST', manifest), contextlib.redirect_stdout(io.StringIO()):
                ws.track_package('example', 'apps', None, False)
            self.assertEqual(json.loads(manifest.read_text()), original)
            with self.assertRaisesRegex(ValueError, 'Nome de pacote'):
                ws.track_package('--installroot=/tmp/other', 'apps', None, True)

    def test_ini_fragment_cannot_capture_keepass_private_identity(self):
        fragment = (repo_source('.config/keepassxc/keepassxc.ini')).read_text()
        live = fragment + '\n[KeeShare]\nOwn=PRIVATE_IDENTITY\n[Browser]\nCustomProxyLocation=PRIVATE_PATH\n'
        captured = manage.ini_capture(live, fragment)
        self.assertNotIn('PRIVATE', captured)
        self.assertNotIn('[KeeShare]', captured)
        merged = manage.ini_merge(live, fragment)
        self.assertIn('Own=PRIVATE_IDENTITY', merged)
        self.assertIn('CustomProxyLocation=PRIVATE_PATH', merged)


if __name__ == '__main__':
    unittest.main()
