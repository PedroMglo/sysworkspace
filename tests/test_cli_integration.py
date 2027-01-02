"""Selective deployment must leave unrelated live preferences alone."""
import contextlib
from datetime import datetime
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import manage
import system
import workstation
from workstation_core.sources import source_for
from workstation_core import drift, service_health

TARGETS = ['.local/bin/sysworkspace', '.config/sysworkspace/repository']


class CliIntegrationTests(unittest.TestCase):
    def test_flatpak_observation_does_not_initialize_missing_user_repo(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(
                os.environ, {'FLATPAK_USER_DIR': temp + '/custom-flatpak'}):
            user_dir = Path(temp) / 'custom-flatpak'
            system = 'example.System\tflathub\tstable\tx86_64\n'
            user = 'example.User\tflathub\tstable\tx86_64\n'
            with patch.object(workstation, 'query', return_value=system) as query:
                self.assertEqual([app['scope'] for app in workstation.collect_flatpak()], ['system'])
                self.assertEqual(query.call_count, 1)
                self.assertIn('--system', query.call_args.args[0])
            self.assertFalse(user_dir.exists())

            (user_dir / 'app').mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, 'sem metadados'):
                workstation.collect_flatpak()

            (user_dir / 'repo').mkdir()
            (user_dir / 'repo/config').touch()
            with patch.object(workstation, 'query', side_effect=[user, system]):
                matches = workstation.collect_flatpak()
            self.assertEqual({app['scope']: app['id'] for app in matches},
                             {'user': 'example.User', 'system': 'example.System'})

    def test_status_preserves_other_home_results_on_unsupported_dms_layout(self):
        layout = '.config/hypr/dms/layout.lua'
        source = source_for(manage.ROOT, layout)
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            path = home / layout
            path.parent.mkdir(parents=True)
            contents = source.read_text() + '\nunsupported_fixture()\n'
            path.write_text(contents)
            with (patch.object(workstation, 'collect_rpm', return_value=[]),
                  patch.object(workstation, 'collect_flatpak', return_value=[]),
                  patch.object(system, 'diff', return_value=[]),
                  contextlib.redirect_stdout(io.StringIO()) as out):
                workstation.main(['status', '--target-home', temp, '--json'])
            observed = json.loads(out.getvalue())['home']
            self.assertTrue(observed['available'])
            self.assertFalse(observed['complete'])
            rows = {row['target']: row for row in observed['data']}
            self.assertEqual(rows[layout]['status'], 'unknown')
            self.assertEqual(rows['.zshrc']['status'], 'missing')
            self.assertEqual(path.read_text(), contents)
            self.assertFalse((home / '.local').exists())

    def test_machine_observation_contract_keeps_top_level_types(self):
        with tempfile.TemporaryDirectory() as temp:
            commands = {
                ('status', '--target-home', temp): {
                    'profile': str, 'packages': dict, 'home': dict, 'system': dict,
                    'flatpak': dict, 'applications': list,
                },
                ('doctor',): {
                    'catalog': str, 'recovery_required': bool, 'recovery_status_complete': bool,
                    'runtime_review_required': bool, 'home_recovery': dict,
                },
                ('health',): {
                    'sources': list, 'backups': type(None), 'backup_evidence': str,
                },
                ('coverage',): {
                    'complete': bool, 'pending': dict, 'domains': list, 'live_audit_complete': type(None),
                },
                ('drift', '--target-home', temp, '--component', 'sysworkspace'): {
                    'scope': dict, 'summary': dict, 'resources': list, 'limitations': list,
                },
            }
            with (patch.object(workstation, 'collect_rpm', return_value=[]),
                  patch.object(workstation, 'collect_flatpak', return_value=[]),
                  patch.object(system, 'diff', return_value=[]),
                  patch.object(system, 'last_transaction', return_value=None),
                  patch.object(manage, 'history', return_value=[]),
                  patch.object(service_health, 'collect', side_effect=lambda scope: {
                      'scope': scope, 'available': False, 'services': None,
                  })):
                for args, fields in commands.items():
                    with self.subTest(command=args[0]), contextlib.redirect_stdout(io.StringIO()) as out:
                        code = workstation.main([*args, '--json'])
                        self.assertEqual(code or 0, 1 if args[0] == 'health' else 0)
                    report = json.loads(out.getvalue())
                    self.assertIs(type(report['schema']), int)
                    self.assertEqual(report['schema'], 1)
                    self.assertIsNotNone(datetime.fromisoformat(report['captured_at']).utcoffset())
                    for field, expected in fields.items():
                        self.assertIs(type(report[field]), expected, field)

    def test_global_entry_runs_outside_checkout_and_rolls_back_only_selected_targets(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            home = Path(temp) / 'account'
            unrelated = home / '.config/dms/settings.json'
            unrelated.parent.mkdir(parents=True)
            unrelated.write_text('private invalid JSON must not be read')
            backup = manage.apply(home, 'original', TARGETS)
            pointer = home / TARGETS[1]
            self.assertEqual(pointer.read_text().strip(), str(manage.ROOT))
            self.assertEqual(pointer.stat().st_mode & 0o777, 0o600)
            self.assertIsNone(manage.apply(home, 'original', TARGETS))
            env = dict(os.environ, HOME=str(home))
            env.pop('SYSWORKSPACE_REPO', None)
            result = subprocess.run([str(home / TARGETS[0]), 'paths', '--domain', 'automation', '--json'],
                cwd=temp, env=env, capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(result.stdout)['repository'], str(manage.ROOT))
            observed = drift.collect(workstation, home, 'original', component='sysworkspace')
            self.assertEqual(observed['summary'], {'ok': 2, 'drift': 0, 'unknown': 0, 'excluded': 0,
                                                   'runtime_differences': 0, 'persistent_drift': 0})
            manage.rollback(home, backup)
            self.assertFalse(pointer.exists())
            self.assertFalse((home / TARGETS[0]).exists())
            self.assertEqual(unrelated.read_text(), 'private invalid JSON must not be read')

    def test_unknown_target_fails_before_inspection_or_writes(self):
        with patch.object(manage, 'state') as state, self.assertRaisesRegex(ValueError, 'Undeclared'):
            manage.apply(Path('/nonexistent/account'), 'original', ['.config/unknown'])
        state.assert_not_called()

    def test_real_component_plan_ignores_unrelated_private_configuration_and_creates_no_backups(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary) / 'account'
            unrelated = home / '.config/dms/settings.json'
            unrelated.parent.mkdir(parents=True)
            unrelated.write_text('private invalid JSON must not be read')
            mime = home / '.config/mimeapps.list'
            mime.write_text('[Default Applications]\ninode/directory=fixture.desktop;\n[Private]\nuntouched=fixture\n')
            before = {str(p.relative_to(home)): p.read_bytes() for p in home.rglob('*') if p.is_file()}
            result = subprocess.run([sys.executable, '-I', str(workstation.ROOT / 'sysworkspace'),
                'plan', '--component', 'mime', '--layer', 'home', '--target-home', str(home)],
                cwd=temporary, capture_output=True, text=True, check=True)
            after = {str(p.relative_to(home)): p.read_bytes() for p in home.rglob('*') if p.is_file()}
            self.assertEqual(after, before)
            self.assertFalse((home / '.local').exists())
            self.assertIn('.config/mimeapps.list', result.stdout)
            self.assertIn('.config/hyprland-mimeapps.list', result.stdout)
            self.assertNotIn('.config/dms/settings.json', result.stdout)

    def test_central_launchers_ignore_caller_pythonpath_and_user_site_startup(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            base = Path(temp)
            home = base / 'account'
            poison = base / 'project-pythonpath'
            poison.mkdir()
            (poison / 'platform.py').write_text('raise RuntimeError("caller module loaded")\n')
            marker = base / 'user-site-executed'
            for version in ('3.12', '3.13', '3.14'):
                site = home / '.local/lib' / ('python' + version) / 'site-packages'
                site.mkdir(parents=True)
                (site / 'test.pth').write_text('import pathlib; pathlib.Path(' + repr(str(marker)) + ').touch()\n')
            manage.apply(home, 'original', TARGETS)
            env = dict(os.environ, HOME=str(home), PYTHONPATH=str(poison))
            env.pop('SYSWORKSPACE_REPO', None)
            for launcher in (home / TARGETS[0], manage.ROOT / 'sysworkspace'):
                result = subprocess.run([str(launcher), 'inspect', 'sysworkspace', '--json'],
                    cwd=poison, env=env, capture_output=True, text=True, check=True)
                self.assertEqual(json.loads(result.stdout)['resource']['id'], 'component:sysworkspace')
                self.assertFalse(marker.exists())

    def test_empty_selection_cannot_apply_all_and_legacy_keyword_is_supported(self):
        with patch.object(manage, 'state') as state:
            for method in (manage.items, manage.plan, manage.apply):
                with self.assertRaisesRegex(ValueError, 'Empty HOME selection'):
                    method(Path('/nonexistent/account'), 'original', [])
            with self.assertRaisesRegex(ValueError, 'Empty HOME selection'):
                manage.apply(Path('/nonexistent/account'), 'original', only=[])
            state.assert_not_called()
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            home = Path(temp)
            manage.apply(home, 'original', only=TARGETS)
            self.assertTrue((home / TARGETS[0]).is_file())

    def test_central_cli_forwards_selection_and_rejects_other_layers(self):
        with patch.object(workstation.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
            workstation.main(['plan', '--layer', 'home', '--home-target', TARGETS[0]])
            self.assertEqual(run.call_args.args[0][-2:], ['--target', TARGETS[0]])
        with patch.object(workstation.subprocess, 'run') as run, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                workstation.main(['apply', '--layer', 'packages', '--home-target', TARGETS[0]])
            run.assert_not_called()

    def test_launcher_does_not_fall_back_from_missing_registration_or_follow_links(self):
        loader = SourceFileLoader('global_sysworkspace', str(source_for(manage.ROOT, TARGETS[0])))
        module = module_from_spec(spec_from_loader(loader.name, loader))
        loader.exec_module(module)
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {}, clear=True):
            home = Path(temp)
            with self.assertRaises(FileNotFoundError):
                module.repository(home)
            pointer = home / TARGETS[1]
            pointer.parent.mkdir(parents=True)
            pointer.symlink_to(manage.ROOT / 'README.md')
            with self.assertRaisesRegex(ValueError, 'symlink'):
                module.repository(home)

    def test_repository_template_cannot_be_captured(self):
        manifest = {'symlinks': [], 'files': [{'target': TARGETS[1], 'source':
            'domains/automation/home/' + TARGETS[1], 'mode': '0o600', 'capture': True, 'repository_template': True}]}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'manifest.json'
            path.write_text(json.dumps(manifest))
            with patch.object(manage, 'MANIFEST', path), self.assertRaisesRegex(ValueError, 'non-capturable'):
                manage.items(Path(temp), 'original', [TARGETS[1]])
