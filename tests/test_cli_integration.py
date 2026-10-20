"""Selective deployment must leave unrelated live preferences alone."""
import contextlib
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
import workstation
from workstation_core.sources import source_for
from workstation_core import drift

TARGETS = ['.local/bin/sysworkspace', '.config/sysworkspace/repository']


class CliIntegrationTests(unittest.TestCase):
    def test_global_entry_runs_outside_checkout_and_rolls_back_only_selected_targets(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            home = Path(temp) / 'account'
            unrelated = home / '.config/DankMaterialShell/settings.json'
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
            self.assertEqual(observed['summary'], {'ok': 2, 'drift': 0, 'unknown': 0, 'excluded': 0})
            manage.rollback(home, backup)
            self.assertFalse(pointer.exists())
            self.assertFalse((home / TARGETS[0]).exists())
            self.assertEqual(unrelated.read_text(), 'private invalid JSON must not be read')

    def test_unknown_target_fails_before_inspection_or_writes(self):
        with patch.object(manage, 'state') as state, self.assertRaisesRegex(ValueError, 'Undeclared'):
            manage.apply(Path('/nonexistent/account'), 'original', ['.config/unknown'])
        state.assert_not_called()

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
