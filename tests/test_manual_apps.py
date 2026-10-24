"""Manual app preparation never doubles as activation or desired-state discovery."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, manual_apps
from repo_sources import source as repo_source


class ManualApplicationTests(unittest.TestCase):
    def recipe(self):
        return json.loads((ws.ROOT / 'domains/desktop/recipes/coucou-fork.json').read_text())

    def test_catalog_distinguishes_manual_prefix_pending_source_and_system_rpm(self):
        data = catalog.build()
        item = catalog.resolve(data, 'recipe:domains/desktop/recipes/coucou-fork.json')
        value = item['manual_installation']
        self.assertFalse(item['declarative'])
        self.assertEqual(item['classification'], 'MANUAL')
        self.assertEqual(value['source_registration'], 'pending')
        self.assertIsNone(value['source_commit'])
        self.assertEqual(value['version'], self.recipe()['version'])
        launcher = repo_source('.local/bin/coucou').read_text()
        self.assertIn('"$HOME/' + value['prefix'] + '/usr/bin/coucou"', launcher)
        rpm = catalog.resolve(data, 'package:coucou')
        self.assertEqual(rpm['classification'], 'MANUAL')
        self.assertEqual(rpm['desired'], 'manual prerequisite when group selected')
        recipe = self.recipe()
        self.assertEqual(recipe['system_rpm_fallback']['version'], '0.5.1-mochi.6')
        self.assertNotEqual(recipe['system_rpm_fallback']['version'], value['version'])
        self.assertIn('home:.local/bin/coucou', catalog.members(data, 'app:coucou'))

    def test_json_preview_never_reads_artifact_or_runs_any_installer(self):
        with tempfile.TemporaryDirectory() as temp:
            absent = Path(temp) / 'absent.rpm'
            with patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(ws.main(['prepare', 'coucou', '--rpm', str(absent), '--json']), 0)
            data = json.loads(output.getvalue())
            self.assertFalse(data['execute'])
            self.assertEqual(data['command'][:2], ['/usr/bin/python3', '-I'])
            self.assertNotIn('--apply', data['command'])
            self.assertFalse(absent.exists())
            run.assert_not_called()

    def test_delegation_selects_plan_or_publication_and_never_home_activation(self):
        for write in (False, True):
            with self.subTest(write=write), patch.object(ws.subprocess, 'run') as run, \
                    contextlib.redirect_stdout(io.StringIO()):
                args = ['prepare', 'coucou', '--rpm', '/tmp/pinned.rpm', '--target-home', '/tmp/test-account']
                self.assertEqual(ws.main(args + (['--write'] if write else [])), 0)
            run.assert_called_once()
            command = run.call_args.args[0]
            self.assertEqual(command[:3], ['/usr/bin/python3', '-I', str(ws.ROOT / 'scripts/coucou_user_install.py')])
            self.assertEqual('--apply' in command, write)
            self.assertNotIn('manage.py', ' '.join(command))

    def test_unknown_app_and_json_write_fail_before_processes(self):
        for args in (['prepare', 'unknown', '--rpm', '/tmp/file.rpm'],
                     ['prepare', 'coucou', '--rpm', '/tmp/file.rpm', '--json', '--write']):
            with patch.object(ws.subprocess, 'run') as run, self.assertRaises(ValueError):
                ws.main(args)
            run.assert_not_called()

    def test_contract_rejects_escaped_inconsistent_or_unreviewed_installers(self):
        cases = [('install', 'prefix', '../private'), ('install', 'prefix', '/tmp/app'),
                 ('install', 'prefix', '.local/opt/coucou/other'), ('install', 'launcher', '.ssh/identity'),
                 ('install', 'installer', '../outside.py'), ('install', 'installer', 'manifests/packages.json'),
                 ('artifact', 'sha256', 'unknown'), ('source', 'commit', 'uncommitted')]
        for section, key, value in cases:
            data = copy.deepcopy(self.recipe())
            data[section][key] = value
            with self.subTest(section=section, key=key), self.assertRaises(ValueError):
                manual_apps.contract(ws.ROOT, data)

    def test_installer_code_path_never_follows_a_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'scripts').mkdir()
            outside = root / 'private.py'
            outside.write_text('PRIVATE_VALUE')
            (root / 'scripts/installer.py').symlink_to(outside)
            with self.assertRaises(ValueError):
                manual_apps.installer_path(root, 'scripts/installer.py')
