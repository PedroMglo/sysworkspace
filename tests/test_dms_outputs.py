"""The optional native-generator exercise keeps all writes in a disposable HOME."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('dms_outputs', ROOT / 'automation/testing/dms_outputs.py')
dms_outputs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dms_outputs)
workstation = dms_outputs.importlib.import_module('workstation')


def css_result(command, directory):
    """Simulate only the external GTK provider; the real exercise uses GTK."""
    if dms_outputs.gtk_probe.PROGRAM not in command:
        return None
    version = command[-2]
    missing = version == '4.0' and not (directory / 'account' / dms_outputs.GTK_TARGETS[1]).is_file()
    return dms_outputs.subprocess.CompletedProcess(command, int(missing),
        json.dumps(dict(gtk_version=version, errors=int(missing), warnings=0)), '')


class DmsOutputExerciseTests(unittest.TestCase):
    def test_preferences_preview_selects_only_isolated_public_library_probe(self):
        with patch.object(workstation.subprocess, 'run') as launched, contextlib.redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(workstation.main(['test', '--environment', 'dms-preferences', '--json']), 0)
        launched.assert_not_called()
        command = json.loads(stream.getvalue())['command']
        self.assertIn('-I', command)
        self.assertIn('--roundtrip', command)
        self.assertNotIn('--live', command)
        self.assertEqual(command[-1], str(ROOT / 'local/dms-preferences-report.json'))
        for options in (['--scenario', 'layout'], ['--fetch'], ['--build'], ['--json', '--execute']):
            with self.subTest(options=options), patch.object(workstation.subprocess, 'run') as launched, self.assertRaises(ValueError):
                workstation.main(['test', '--environment', 'dms-preferences', *options])
            launched.assert_not_called()

    def test_layout_preview_is_explicit_offscreen_and_only_available_in_the_dms_sandbox(self):
        with patch.object(workstation.subprocess, 'run') as launched, contextlib.redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(workstation.main(['test', '--environment', 'dms-outputs', '--scenario', 'layout', '--json']), 0)
        launched.assert_not_called()
        self.assertEqual(json.loads(stream.getvalue())['command'][-2:], ['--scenario', 'layout'])
        for environment in ('container', 'vm'):
            with patch.object(workstation.subprocess, 'run') as launched, self.assertRaises(ValueError):
                workstation.main(['test', '--environment', environment, '--scenario', 'layout', '--execute'])
            launched.assert_not_called()
        with patch.object(dms_outputs.subprocess, 'run', side_effect=AssertionError('Preview only')), patch.object(
                dms_outputs.tempfile, 'TemporaryDirectory', side_effect=AssertionError('No fixture')), contextlib.redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(dms_outputs.main(['--scenario', 'layout']), 0)
        result = json.loads(stream.getvalue())
        self.assertFalse(result['execute'])
        self.assertEqual(result['targets'], [dms_outputs.layout_probe.TARGET])
        self.assertIn('offscreen', result['command'])
        self.assertIn('--unshare-all', result['command'])
        self.assertNotIn('/usr/bin/dms', result['command'])

    def test_rules_preview_is_explicit_and_only_available_in_the_dms_sandbox(self):
        with patch.object(workstation.subprocess, 'run') as launched, contextlib.redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(workstation.main(['test', '--environment', 'dms-outputs', '--scenario', 'rules', '--json']), 0)
        launched.assert_not_called()
        self.assertEqual(json.loads(stream.getvalue())['command'][-2:], ['--scenario', 'rules'])
        for environment in ('container', 'vm'):
            with patch.object(workstation.subprocess, 'run') as launched, self.assertRaises(ValueError):
                workstation.main(['test', '--environment', environment, '--scenario', 'rules', '--execute'])
            launched.assert_not_called()

    def test_rule_plan_does_not_launch_an_editor_or_prepare_a_home(self):
        with patch.object(dms_outputs.subprocess, 'run', side_effect=AssertionError('Plan only')), patch.object(
                dms_outputs.tempfile, 'TemporaryDirectory', side_effect=AssertionError('No fixture')), contextlib.redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(dms_outputs.main(['--scenario', 'rules']), 0)
        plan = json.loads(stream.getvalue())
        self.assertFalse(plan['execute'])
        self.assertEqual(plan['targets'], [dms_outputs.RULE_TARGET])
        self.assertIn('--clearenv', plan['command'])
        self.assertIn('SYNTHETIC_RULE_JSON', plan['command'])

    def test_central_cli_previews_and_rejects_unrelated_test_options_before_running(self):
        with patch.object(workstation.subprocess, 'run') as launched, contextlib.redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(workstation.main(['test', '--environment', 'dms-outputs', '--json']), 0)
        launched.assert_not_called()
        preview = json.loads(stream.getvalue())
        self.assertEqual(preview['environment'], 'dms-outputs')
        self.assertEqual(preview['command'][1], '-I')
        self.assertEqual(preview['command'][-2:], [str(ROOT / 'automation/testing/dms_outputs.py'), '--run'])
        with patch.object(workstation.subprocess, 'run') as launched, contextlib.redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(workstation.main(['test', '--environment', 'dms-outputs', '--scenario', 'bindings', '--json']), 0)
        launched.assert_not_called()
        self.assertEqual(json.loads(stream.getvalue())['command'][-2:], ['--scenario', 'bindings'])
        for extra in (['--build'], ['--fetch'], ['--scenario', 'performance']):
            with patch.object(workstation.subprocess, 'run') as launched, self.assertRaises(ValueError):
                workstation.main(['test', '--environment', 'dms-outputs', '--execute', *extra])
            launched.assert_not_called()

    def test_default_plan_does_not_write_create_or_launch_a_process(self):
        with patch.object(dms_outputs.subprocess, 'run', side_effect=AssertionError('Plan executed')), patch.object(
                dms_outputs.tempfile, 'TemporaryDirectory', side_effect=AssertionError('Plan created files')), contextlib.redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(dms_outputs.main([]), 0)
        plan = json.loads(stream.getvalue())
        self.assertFalse(plan['execute'])
        command = plan['command']
        self.assertIn('--unshare-all', command)
        self.assertIn('--clearenv', command)
        self.assertNotIn('--share-net', command)
        self.assertEqual(command[command.index('--bind') + 1:command.index('--bind') + 3],
                         ['/TEMPORARY_TEST_DIRECTORY', '/work'])
        self.assertNotIn('--dev-bind', command)
        self.assertIn('--run-user-templates=false', command)

    def test_private_destination_rejects_symlink_ancestry_before_mounting(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'outside').mkdir()
            (root / 'alias').symlink_to(root / 'outside', target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'symlink'):
                dms_outputs.sandbox(root / 'alias' / 'workspace')
            with self.assertRaisesRegex(ValueError, 'absolute'):
                dms_outputs.sandbox(Path('relative'))

    def test_synthetic_generator_output_is_preserved_and_rollback_remains_reviewed(self):
        # The full real generator is optional; CI simulates only that external
        # program, using the actual reviewed sources, manager and rollback.
        original_run = dms_outputs.subprocess.run
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            entries = json.loads(dms_outputs.manage.MANIFEST.read_text())['files']
            lualine_seed = next(ROOT / entry['source'] for entry in entries
                                if entry['target'] == dms_outputs.EDITOR_TARGETS[1]).read_bytes()
            def generated(command, **kwargs):
                if command[0] == '/usr/sbin/matchpathcon':
                    return original_run(command, **kwargs)  # read-only policy backend in isolated Python
                css = css_result(command, directory)
                if css is not None:
                    return css
                self.assertEqual(kwargs['stdin'], dms_outputs.subprocess.DEVNULL)
                for relative in dms_outputs.GENERATED_TARGETS:
                    target = directory / 'account' / relative
                    self.assertTrue(target.is_file())
                    if relative == dms_outputs.EDITOR_TARGETS[1]:
                        target.write_bytes(lualine_seed)  # A constant output may equal its seed.
                    else:
                        target.write_text('synthetic application output for ' + relative + '\n')
                consumer = directory / 'consumer-bin/kitty'
                self.assertEqual(consumer.read_text(), '#!/bin/sh\nexit 0\n')
                self.assertEqual(consumer.stat().st_mode & 0o777, 0o700)
                return dms_outputs.subprocess.CompletedProcess(command, 0, 'fixture output', '')
            with patch.object(dms_outputs.subprocess, 'run', side_effect=generated):
                result = dms_outputs.exercise(directory)
            self.assertTrue(result['passed'])
            self.assertTrue(result['default_rollback_preserved_generation'])
            self.assertTrue(result['explicit_fixture_force_restored_absence'])
            self.assertEqual(result['terminal_outputs_generated'], list(dms_outputs.TERMINAL_TARGETS))
            self.assertEqual(result['terminal_consumer_fixture'], 'kitty-exit-only')
            self.assertFalse(result['native_terminal_session_exercised'])
            self.assertEqual(result['editor_outputs_generated'], list(dms_outputs.EDITOR_TARGETS))
            self.assertFalse(result['native_editor_session_exercised'])
            self.assertEqual(result['gtk_outputs_generated'], list(dms_outputs.GTK_TARGETS))
            self.assertEqual(result['modes'], ['dark', 'light'])
            self.assertEqual(len(result['gtk_css_load_checks']), 6)
            self.assertTrue(result['gtk4_missing_palette_rejected'])
            self.assertTrue(result['gtk4_import_preserved'])
            self.assertFalse(result['native_gtk_rendering_proven'])
            self.assertFalse(result['cursor_real_generation_proven'])
            self.assertFalse(result['full_session_rebuild_proven'])
            self.assertNotIn(str(Path.home()), json.dumps(result['source_hashes']))

    def test_generator_cannot_redirect_followup_reads_through_an_external_parent(self):
        original_run = dms_outputs.subprocess.run
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            directory, outside = root / 'workspace', root / 'outside'
            directory.mkdir()
            outside.mkdir()
            private = outside / 'colors.lua'
            private.write_text('external private fixture')
            def redirected(command, **kwargs):
                if command[0] == '/usr/sbin/matchpathcon':
                    return original_run(command, **kwargs)
                css = css_result(command, directory)
                if css is not None:
                    return css
                parent = directory / 'account/.config/hypr/dms'
                parent.rename(parent.with_name('previous'))
                parent.symlink_to(outside, target_is_directory=True)
                return dms_outputs.subprocess.CompletedProcess(command, 0, '', '')
            read_bytes = Path.read_bytes
            def no_external_read(path):
                if path == private or path.resolve().is_relative_to(outside):
                    raise AssertionError('External data must not be read')
                return read_bytes(path)
            with patch.object(dms_outputs.subprocess, 'run', side_effect=redirected), patch.object(
                    Path, 'read_bytes', no_external_read), self.assertRaisesRegex(ValueError, 'symlink parent'):
                dms_outputs.exercise(directory)
            self.assertEqual(private.read_text(), 'external private fixture')

    def test_missing_terminal_regeneration_is_not_a_successful_color_proof(self):
        original_run = dms_outputs.subprocess.run
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            def only_hyprland(command, **kwargs):
                if command[0] == '/usr/sbin/matchpathcon':
                    return original_run(command, **kwargs)
                css = css_result(command, directory)
                if css is not None:
                    return css
                target = directory / 'account/.config/hypr/dms/colors.lua'
                target.write_text('only Hyprland was regenerated\n')
                return dms_outputs.subprocess.CompletedProcess(command, 0, '', '')
            with patch.object(dms_outputs.subprocess, 'run', side_effect=only_hyprland):
                with self.assertRaisesRegex(ValueError, 'different regular output: .config/kitty/'):
                    dms_outputs.exercise(directory)

    def test_missing_editor_generation_is_rejected_even_when_all_other_outputs_changed(self):
        original_run = dms_outputs.subprocess.run
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            def without_editor(command, **kwargs):
                if command[0] == '/usr/sbin/matchpathcon':
                    return original_run(command, **kwargs)
                css = css_result(command, directory)
                if css is not None:
                    return css
                for relative in dms_outputs.GENERATED_TARGETS:
                    if relative not in dms_outputs.EDITOR_TARGETS:
                        (directory / 'account' / relative).write_text('generated fixture\n')
                return dms_outputs.subprocess.CompletedProcess(command, 0, '', '')
            with patch.object(dms_outputs.subprocess, 'run', side_effect=without_editor):
                with self.assertRaisesRegex(ValueError, 'different regular output: .config/nvim/'):
                    dms_outputs.exercise(directory)

    def test_missing_gtk_generation_is_rejected_even_when_other_outputs_changed(self):
        original_run = dms_outputs.subprocess.run
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            def without_gtk(command, **kwargs):
                if command[0] == '/usr/sbin/matchpathcon':
                    return original_run(command, **kwargs)
                css = css_result(command, directory)
                if css is not None:
                    return css
                for relative in dms_outputs.GENERATED_TARGETS:
                    if relative not in dms_outputs.GTK_TARGETS:
                        (directory / 'account' / relative).write_text('generated fixture\n')
                return dms_outputs.subprocess.CompletedProcess(command, 0, '', '')
            with patch.object(dms_outputs.subprocess, 'run', side_effect=without_gtk):
                with self.assertRaisesRegex(ValueError, 'different regular output: .config/gtk-3.0/'):
                    dms_outputs.exercise(directory)

    def test_existing_editor_and_gtk_outputs_are_preserved_without_capture_or_application_execution(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            targets = list(dms_outputs.EDITOR_TARGETS + dms_outputs.GTK_TARGETS)
            entries = dms_outputs.manage.selected_entries(
                json.loads(dms_outputs.manage.MANIFEST.read_text()), targets)
            for entry in entries:
                self.assertFalse(entry['capture'])
                self.assertEqual(entry['install_policy'], 'create-only')
                self.assertIn('/seeds/', entry['source'])
                target = home / entry['target']
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text('application-owned editor output\n')
                target.chmod(0o600)
            sources = {entry['source']: (ROOT / entry['source']).read_bytes() for entry in entries}
            read_text = Path.read_text
            def no_editor_content_read(path, *args, **kwargs):
                if path in [home / relative for relative in targets]:
                    raise AssertionError('Capture must not read editor outputs')
                return read_text(path, *args, **kwargs)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertIsNone(dms_outputs.manage.apply(home, 'portable', targets))
                with patch.object(Path, 'read_text', no_editor_content_read):
                    dms_outputs.manage.capture(home, write=True, targets=targets)
            for relative in targets:
                self.assertEqual((home / relative).read_text(), 'application-owned editor output\n')
                self.assertEqual((home / relative).stat().st_mode & 0o777, 0o600)
            for relative, content in sources.items():
                self.assertEqual((ROOT / relative).read_bytes(), content)
            data = dms_outputs.importlib.import_module('workstation_core.catalog').build()
            for relative in targets:
                self.assertTrue(any(edge['source'] == 'home:' + relative
                                    and edge['target'] == 'package:dms-cli'
                                    and edge['relation'] == 'generated-by'
                                    and edge['confidence'] == 'confirmed' for edge in data['relations']))

    def test_persistent_binding_capture_rebuild_and_rollback_use_only_temporary_sources(self):
        original_run = dms_outputs.subprocess.run
        source = ROOT / 'domains/desktop/home/.config/hypr/dms/binds-user.lua'
        original = source.read_bytes()
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            def native_editor(command, **kwargs):
                if command[0] != '/usr/bin/bwrap':
                    return original_run(command, **kwargs)
                work = Path(command[command.index('--bind') + 1])
                self.assertIn(work.name, ('writer', 'rebuilt'))
                self.assertFalse((directory / 'repository').is_relative_to(work))
                target = work / 'account' / dms_outputs.BINDING_TARGET
                if 'set' in command:
                    target.write_text('-- ' + dms_outputs.BINDING_MARKER + '\n')
                    data = dict(success=True)
                else:
                    data = dict(binds={'fixture': [dict(description=target.read_text())]})
                return dms_outputs.subprocess.CompletedProcess(command, 0, json.dumps(data), '')
            with patch.object(dms_outputs.subprocess, 'run', side_effect=native_editor):
                result = dms_outputs.exercise_bindings(directory)
            self.assertTrue(result['selected_capture_preserved_input'])
            self.assertTrue(result['rebuilt_binding_visible'])
            self.assertTrue(result['idempotent'])
            self.assertTrue(result['rollback_restored_absence'])
            self.assertEqual(source.read_bytes(), original)
            self.assertFalse(result['full_session_rebuild_proven'])
            self.assertIn('domains/desktop/home/.config/hypr/hyprland.lua', result['source_hashes'])
            self.assertIn('scripts/manage.py', result['source_hashes'])

    def test_persistent_input_is_explicitly_loaded_after_base_binds_and_not_a_disposable_seed(self):
        manifest = json.loads((ROOT / 'manifests/files.json').read_text())
        entry = next(e for e in manifest['files'] if e['target'] == dms_outputs.BINDING_TARGET)
        self.assertTrue(entry['capture'])
        self.assertNotEqual(entry.get('install_policy'), 'create-only')
        main = next(e for e in manifest['files'] if e['target'] == '.config/hypr/hyprland.lua')
        config = (ROOT / main['source']).read_text()
        self.assertLess(config.index('require("dms.binds")'), config.index('require("dms.binds-user")'))
        self.assertEqual(manifest['files'][0]['target'], dms_outputs.BINDING_TARGET)

    def test_selective_migration_allows_missing_input_and_surfaces_invalid_existing_input(self):
        lua = shutil.which('lua')
        if not lua:
            self.skipTest('Lua unavailable')
        main = ROOT / 'domains/desktop/home/.config/hypr/hyprland.lua'
        script = '''
package.path = arg[2] .. "/?.lua"
for _, name in ipairs({"conf.monitors", "conf.input", "conf.look", "conf.workspaces",
    "conf.rules", "conf.binds", "conf.plugins", "conf.perfis", "dms.colors",
    "dms.layout", "dms.cursor", "dms.binds", "dms.windowrules"}) do
    package.preload[name] = function() return true end
end
dofile(arg[1])
print(tostring(DMS_USER_BIND_TEST))
'''
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / 'dms/binds-user.lua'
            target.parent.mkdir()
            def load():
                return dms_outputs.subprocess.run([lua, '-', str(main), str(root)],
                    input=script, capture_output=True, text=True, timeout=10)
            absent = load()
            self.assertEqual(absent.returncode, 0, absent.stderr)
            self.assertEqual(absent.stdout.strip(), 'nil')
            target.write_text('DMS_USER_BIND_TEST = true\n')
            present = load()
            self.assertEqual(present.returncode, 0, present.stderr)
            self.assertEqual(present.stdout.strip(), 'true')
            target.write_text('this is not valid Lua\n')
            invalid = load()
            self.assertNotEqual(invalid.returncode, 0)
            self.assertIn('binds-user.lua', invalid.stderr)

    @unittest.skipUnless(os.name == 'posix', 'Linux execution guard')
    def test_root_execution_is_rejected_before_any_application_or_process(self):
        with patch.object(dms_outputs.os, 'geteuid', return_value=0), patch.object(
                dms_outputs, 'exercise', side_effect=AssertionError('Root exercise')), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                dms_outputs.main(['--run'])
        self.assertEqual(error.exception.code, 2)
