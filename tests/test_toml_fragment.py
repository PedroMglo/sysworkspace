"""TOML Kit integration preserves private state through the existing HOME journal."""
from contextlib import contextmanager, redirect_stdout
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import manage
from workstation_core import toml_fragment as toml
from workstation_core.sources import home_install_policy
from workstation_core.sandbox import command as sandbox


@contextmanager
def repository(source_text, fields=None, target='config.toml'):
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        source = root / 'domains/desktop/fragments/preferences.toml'
        source.parent.mkdir(parents=True)
        source.write_text(source_text)
        home = root / 'home'
        home.mkdir()
        entry = dict(target=target, source=str(source.relative_to(root)), mode='0o600', capture=True,
                     install_policy='toml-fragment')
        entry.update(fields or {})
        manifest = root / 'files.json'
        manifest.write_text(json.dumps(dict(schema=1, files=[entry], symlinks=[])))
        with patch.object(manage, 'ROOT', root), patch.object(manage, 'MANIFEST', manifest):
            yield root, home, source, home / target


class TomlFragmentTests(unittest.TestCase):
    def test_native_atuin_reads_merged_fixture_and_rejects_invalid_type_without_account_access(self):
        if os.geteuid() == 0:
            self.skipTest('Native application consumer requires a non-root account')
        for name in ('atuin', 'bwrap'):
            binary = Path('/usr/bin') / name
            if not binary.exists():
                self.skipTest('Optional native Atuin/Bubblewrap consumer is unavailable')
            info = binary.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
                self.fail('Native consumer requires a regular root-owned public executable')
        target = '.config/atuin/config.toml'
        before = 'enter_accept = false\n[extra_headers]\nAuthorization="PRIVATE_SENTINEL"\n[sync]\nrecords=false\n'
        with tempfile.TemporaryDirectory(prefix='sysworkspace-atuin-consumer-') as temporary:
            directory = Path(temporary)
            home = directory / 'account'
            path = home / target
            path.parent.mkdir(parents=True)
            path.write_text(before)
            path.chmod(0o600)
            with redirect_stdout(io.StringIO()):
                backup = manage.apply(home, 'portable', [target])
            merged = path.read_text()
            data = tomllib.loads(merged)
            self.assertTrue(data['enter_accept'])
            self.assertFalse(data['sync']['records'])
            self.assertEqual(data['extra_headers']['Authorization'], 'PRIVATE_SENTINEL')

            def invoke():
                return subprocess.run(sandbox(directory) + ['/usr/bin/atuin', 'init', 'zsh'],
                    stdin=subprocess.DEVNULL, capture_output=True, timeout=30)

            result = invoke()
            self.assertEqual(result.returncode, 0, 'Isolated native Atuin rejected the merged fixture')
            self.assertTrue(result.stdout)
            self.assertNotIn(b'PRIVATE_SENTINEL', result.stdout + result.stderr)
            self.assertEqual(path.read_text(), merged)
            # Same native path, wrong type: do not mistake ignored configuration
            # or a default fallback for successful application consumption.
            invalid = merged.replace('enter_accept = true', 'enter_accept = "not-a-boolean"', 1)
            self.assertNotEqual(invalid, merged)
            path.write_text(invalid)
            result = invoke()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b'boolean', result.stderr.lower())
            path.write_text(merged)
            with redirect_stdout(io.StringIO()):
                self.assertIsNone(manage.apply(home, 'portable', [target]))
                manage.rollback(home, backup)
            self.assertEqual(path.read_text(), before)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            # Generated integration code is never sourced or executed by this test.

    def test_real_atuin_fragment_preserves_sync_and_authentication_and_captures_only_ui(self):
        entry = next(e for e in json.loads(manage.MANIFEST.read_text())['files']
                     if e['target'] == '.config/atuin/config.toml')
        source = (manage.ROOT / entry['source']).read_text()
        current = 'enter_accept=false\n[extra_headers]\nAuthorization="PRIVATE_SENTINEL"\n[sync]\nrecords=false\n'
        self.assertEqual(tomllib.loads(source), dict(enter_accept=True, sync=dict(records=True)))
        merged = tomllib.loads(toml.merge(current, source, entry['toml_initial_keys']))
        self.assertTrue(merged['enter_accept'])
        self.assertFalse(merged['sync']['records'])
        self.assertEqual(merged['extra_headers']['Authorization'], 'PRIVATE_SENTINEL')
        captured = toml.capture(current, source, entry['toml_initial_keys'])
        self.assertEqual(tomllib.loads(captured), dict(enter_accept=False, sync=dict(records=True)))
        self.assertNotIn('PRIVATE_SENTINEL', captured)
        self.assertTrue(tomllib.loads(toml.merge(None, source, entry['toml_initial_keys']))['sync']['records'])

    def test_real_openlogi_profiles_preserve_generated_metadata_and_capture_only_reviewed_preferences(self):
        entry = next(e for e in json.loads(manage.MANIFEST.read_text())['files']
                     if e['target'] == '.config/openlogi/config.toml')
        for profile in ('original', 'portable'):
            source = manage.home_source(manage.ROOT, entry, profile).read_text()
            library, _, values, selected = toml.selection(source, entry['toml_initial_keys'])
            self.assertTrue(selected)
            self.assertEqual(values['schema_version'], 7)
            forbidden = {'identity', 'links', 'capabilities', 'selected_device', 'update_prompt_seen'}
            self.assertFalse(forbidden.intersection(segment for path in selected for segment in path))
            current_values = dict(values)
            current_values.update(schema_version=99, selected_device='PRIVATE_SENTINEL',
                                  identity=dict(secret='PRIVATE_SENTINEL'), capabilities=['PRIVATE_SENTINEL'])
            current_values['app_settings'] = dict(values['app_settings'], launch_at_login=False, update_prompt_seen=True)
            current = library.dumps(current_values)
            merged = tomllib.loads(toml.merge(current, source, entry['toml_initial_keys']))
            self.assertEqual(merged['schema_version'], 99)
            self.assertEqual(merged['identity'], current_values['identity'])
            self.assertEqual(merged['selected_device'], 'PRIVATE_SENTINEL')
            self.assertTrue(merged['app_settings']['launch_at_login'])
            self.assertTrue(merged['app_settings']['update_prompt_seen'])
            captured = toml.capture(current, source, entry['toml_initial_keys'])
            self.assertNotIn('PRIVATE_SENTINEL', captured)
            captured_values = tomllib.loads(captured)
            self.assertEqual(captured_values['schema_version'], 7)
            self.assertFalse(captured_values['app_settings']['launch_at_login'])
            self.assertNotIn('update_prompt_seen', captured_values['app_settings'])

    def test_partial_snapshot_refuses_symlinks_and_nonregular_files_without_waiting(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            private = root / 'private'
            private.write_text('PRIVATE_SENTINEL')
            linked = root / 'link'
            linked.symlink_to(private)
            with self.assertRaisesRegex(ValueError, 'regular'):
                manage.partial_snapshot(linked)
            fifo = root / 'fifo'
            os.mkfifo(fifo)
            with self.assertRaisesRegex(ValueError, 'regular'):
                manage.partial_snapshot(fifo)
            self.assertEqual(private.read_text(), 'PRIVATE_SENTINEL')
            self.assertEqual(manage.partial_snapshot(root / 'absent'), ({'type': 'absent'}, None))

    def test_roundtrip_keeps_comments_formatting_unselected_types_and_quoted_device_keys(self):
        source = 'schema_version=7\n[app]\nenabled=true\n[devices."serial:fixture".bindings]\nBack="Copy"\n'
        current = '# keep\nschema_version = 9\ncredential = "PRIVATE_SENTINEL" # local\nwhen=1979-05-27T07:32:00Z\nodd=nan\n[app]\nenabled = false # preference\nprivate="unchanged"\n[devices."serial:fixture".bindings]\nBack="Paste"\nForward="BrowserForward"\n'
        merged = toml.merge(current, source, [['schema_version']])
        values = tomllib.loads(merged)
        self.assertEqual(values['schema_version'], 9)
        self.assertTrue(values['app']['enabled'])
        self.assertEqual(values['devices']['serial:fixture']['bindings']['Back'], 'Copy')
        self.assertEqual(values['devices']['serial:fixture']['bindings']['Forward'], 'BrowserForward')
        self.assertIn('credential = "PRIVATE_SENTINEL" # local', merged)
        self.assertIn('# preference', merged)
        self.assertEqual(toml.merge(merged, source, [['schema_version']]), merged)

    def test_identical_values_preserve_original_bytes_even_with_different_source_style(self):
        source = '[app]\nvalue = "same"\n'
        current = '# untouched\n[app]\nvalue=\'same\' # original\nprivate={flag=true, amount=1}\n'
        self.assertEqual(toml.merge(current, source), current)
        self.assertEqual(toml.merge(None, source), source)

    def test_capture_uses_only_fragment_leaves_and_keeps_initial_metadata_from_git(self):
        source = 'schema_version=7\n[app]\nenabled=true\nmissing=3\n'
        current = 'schema_version=99\nauth="PRIVATE_SENTINEL"\n[app]\nenabled=false\n[devices]\nprivate="PRIVATE_SENTINEL"\n'
        captured = toml.capture(current, source, [['schema_version']])
        self.assertEqual(tomllib.loads(captured), dict(schema_version=7, app=dict(enabled=False)))
        self.assertNotIn('PRIVATE_SENTINEL', captured)
        with self.assertRaisesRegex(ValueError, 'type differs'):
            toml.capture('[app]\nenabled="PRIVATE_SENTINEL"\n', source, [['schema_version']])

    def test_dotted_keys_inline_tables_arrays_and_multiline_strings_use_the_library(self):
        source = '["quoted.table"]\n"key.with.dot" = [1,2]\n'
        current = 'message = """[not.a.table]\nPRIVATE_SENTINEL\n"""\n"quoted.table" = {"key.with.dot" = [3], local = true}\n'
        merged = toml.merge(current, source)
        self.assertEqual(tomllib.loads(merged)['quoted.table']['key.with.dot'], [1, 2])
        self.assertTrue(tomllib.loads(merged)['quoted.table']['local'])
        self.assertIn('PRIVATE_SENTINEL', merged)

    def test_shape_conflicts_invalid_input_size_and_bad_initial_paths_fail_closed(self):
        for current, source in [('[app]\nvalue=1\n', 'app=1\n'),
                                ('app=1\n', '[app]\nvalue=1\n'),
                                ('value="PRIVATE_SENTINEL\n', 'value=true\n'),
                                ('x=' + ' ' * toml.LIMIT, 'value=true\n')]:
            with self.subTest(source=source), self.assertRaises(ValueError) as error:
                toml.merge(current, source)
            self.assertNotIn('PRIVATE_SENTINEL', str(error.exception))
        for initial in (['bad'], [[]], [['a'], ['a']], [['a'], ['a', 'b']], [['missing']]):
            with self.subTest(initial=initial), self.assertRaises(ValueError):
                toml.merge(None, 'a=1\nvalue=true\n', initial)
        self.assertEqual(toml.merge('schema=9\nprivate=true\n', 'schema=7\n', [['schema']]),
                         'schema=9\nprivate=true\n')
        with self.assertRaisesRegex(ValueError, 'needs reviewed'):
            toml.merge(None, '')

    def test_missing_library_fails_explicitly_and_does_not_fall_back_to_full_replacement(self):
        with patch.dict(sys.modules, {'tomlkit': None}), self.assertRaisesRegex(ValueError, 'requires TOML Kit'):
            toml.merge('private="PRIVATE_SENTINEL"\n', 'value=true\n')

    def test_partial_policy_is_exclusive_and_older_policy_validator_refuses_it(self):
        entry = dict(source='domains/desktop/fragments/config.toml', install_policy='toml-fragment')
        self.assertEqual(home_install_policy(entry), 'toml-fragment')
        for field in ('link', 'ini_keys', 'json_keys', 'json_initial_keys', 'dms_window_rules', 'application_writer'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                home_install_policy(dict(entry, **{field: True}))
        with self.assertRaises(ValueError):
            home_install_policy(dict(source='home/example', toml_initial_keys=[['schema']]))
        # This is the legacy gate's actual accepted policy set, not an ignored new field.
        self.assertNotIn(entry['install_policy'], ('replace', 'create-only'))

    def test_home_plan_apply_idempotence_capture_and_rollback_preserve_private_data(self):
        source_text = 'schema=7\n[app]\nenabled=true\n'
        before = '# local\nschema=9\nauth="PRIVATE_SENTINEL"\n[app]\nenabled=false\n'
        with repository(source_text, dict(toml_initial_keys=[['schema']])) as (_, home, source, target):
            target.write_text(before)
            target.chmod(0o600)
            with redirect_stdout(io.StringIO()):
                backup = manage.apply(home, 'original')
                self.assertEqual(manage.plan(home, 'original'), [])
            self.assertEqual(tomllib.loads(target.read_text())['schema'], 9)
            self.assertIn('PRIVATE_SENTINEL', target.read_text())
            target.write_text(target.read_text().replace('enabled=true', 'enabled=false'))
            with redirect_stdout(io.StringIO()):
                manage.capture(home, write=True)
            self.assertFalse(tomllib.loads(source.read_text())['app']['enabled'])
            self.assertEqual(tomllib.loads(source.read_text())['schema'], 7)
            self.assertNotIn('PRIVATE_SENTINEL', source.read_text())
            # Restore the exact applied bytes to exercise the ordinary conflict guard.
            target.write_text(toml.merge(before, source_text, [['schema']]))
            with redirect_stdout(io.StringIO()):
                manage.rollback(home, backup)
            self.assertEqual(target.read_text(), before)

    def test_partial_preimage_is_from_the_bytes_merged_not_a_later_application_edit(self):
        source_text = '[app]\nenabled=true\n'
        before = 'auth="old-private"\n[app]\nenabled=false\n'
        later = 'auth="new-private"\n[app]\nenabled=false\n'
        with repository(source_text) as (_, home, _, target):
            target.write_text(before)
            target.chmod(0o600)
            merge = toml.merge
            changed = False
            def edit_after_merge(*args, **kwargs):
                nonlocal changed
                result = merge(*args, **kwargs)
                if not changed:
                    target.write_text(later)
                    changed = True
                return result
            with patch.object(toml, 'merge', side_effect=edit_after_merge), redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
                manage.apply(home, 'original')
            self.assertEqual(target.read_text(), later)

    def test_ini_and_json_preimages_also_preserve_an_application_edit_during_merge(self):
        variants = [('ini', '[app]\nenabled=yes\n', '[app]\nenabled=no\nauth=old\n', '[app]\nenabled=no\nauth=new\n', dict(ini_keys=True)),
                    ('json', '{"enabled":true}', '{"enabled":false,"auth":"old"}', '{"enabled":false,"auth":"new"}', dict(json_keys=['enabled']))]
        for kind, source, before, later, fields in variants:
            with self.subTest(kind=kind), repository(source, dict(install_policy='replace', **fields)) as (_, home, _, target):
                target.write_text(before)
                target.chmod(0o600)
                changed = False
                function = manage.ini_merge if kind == 'ini' else json.dumps
                def edit_after_merge(*args, **kwargs):
                    nonlocal changed
                    result = function(*args, **kwargs)
                    eligible = kind == 'ini' or isinstance(args[0], dict) and args[0] == dict(enabled=True, auth='old')
                    if eligible and not changed:
                        target.write_text(later)
                        changed = True
                    return result
                owner, name = (manage, 'ini_merge') if kind == 'ini' else (json, 'dumps')
                with patch.object(owner, name, side_effect=edit_after_merge), redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
                    manage.apply(home, 'original')
                self.assertEqual(target.read_text(), later)
