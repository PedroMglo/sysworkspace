"""Xray intent survives native layout regeneration without adopting its outputs."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import manage
import workstation as ws
from workstation_core import catalog, coverage, dms_layout, drift
from workstation_core.sources import home_install_policy

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('layout_probe', ROOT / 'automation/testing/dms_layout_probe.py')
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)
TARGET = '.config/hypr/dms/layout.lua'
REVIEWED = (ROOT / 'tests/fixtures/dms-layout-generated.lua').read_text()
DUX_GEOMETRY = json.loads((ROOT / 'tests/fixtures/dms-layout-dux-geometry.json').read_text())


def layout(xray=False, bar=True, radius=27, targets=('bar', 'frame')):
    prefix = REVIEWED[:REVIEWED.index('\nhl.layer_rule')].replace('rounding = 10', f'rounding = {radius}')
    namespaces = (['.*'] if xray else []) + (list(targets) if bar else [])
    blocks = [f'hl.layer_rule({{\n\tmatch = {{ namespace = "^dms:{name}$" }},\n\txray = true,\n}})'
              for name in namespaces]
    if not bar:
        blocks.append('-- bar-xray off')
    return prefix + '\n' + '\n\n'.join(blocks) + '\n'


class DmsLayoutProjectionTests(unittest.TestCase):
    def test_native_generated_optional_geometry_preserves_outputs_and_captures_only_inputs(self):
        self.assertEqual(DUX_GEOMETRY['schema'], 1)
        self.assertEqual(set(DUX_GEOMETRY['cases']), {name for name, *_ in probe.feature_settings()})
        for name, example in DUX_GEOMETRY['cases'].items():
            with self.subTest(name=name):
                content = example['content']
                parsed = dms_layout.parse(content)
                self.assertEqual(parsed['state'], example['state'])
                merged = dms_layout.merge(content, REVIEWED)
                self.assertEqual(dms_layout.parse(merged)['prefix'], parsed['prefix'])
                self.assertEqual(dms_layout.parse(merged)['state'], dms_layout.parse(REVIEWED)['state'])
                captured = dms_layout.capture(content, REVIEWED)
                self.assertEqual(dms_layout.parse(captured)['prefix'], dms_layout.parse(REVIEWED)['prefix'])
                self.assertEqual(dms_layout.parse(captured)['state'], example['state'])

    def test_dms_2_1_island_rule_is_preserved_generator_output(self):
        island = dms_layout.ISLAND_NO_ANIM
        prefix = REVIEWED[:REVIEWED.index('\nhl.layer_rule')].replace(
            '\t\trounding = 10,\n', '\t\trounding = 10,\n\t\tblur = {\n\t\t\tpasses = 2,\n\t\t},\n')
        content = prefix + '\n' + island + '\nhl.layer_rule({\n\tmatch = { namespace = "^dms:bar$" },\n\txray = true,\n})\n'
        parsed = dms_layout.parse(content)
        self.assertEqual(parsed['state'], {'xray': False, 'bar_xray': True})
        self.assertTrue(parsed['prefix'].endswith(island))
        self.assertEqual(dms_layout.with_state(parsed, parsed['state']), content)
        self.assertIn(island, dms_layout.merge(content, layout(bar=False)))
        self.assertNotIn(island, dms_layout.capture(content, REVIEWED))
        with self.assertRaises(ValueError):
            dms_layout.parse(content.replace('no_anim = true', 'no_anim = os.execute("x")'))

    def test_extended_geometry_rejects_code_unknown_fields_duplicates_and_inconsistent_tables(self):
        content = DUX_GEOMETRY['cases']['aurora']['content']
        examples = [content + 'os.execute("synthetic")\n',
            content.replace('passes = 3,', 'passes = 3,\n\t\t\tpasses = 4,'),
            content.replace('render_power = 2.5,', 'render_power = helper(),'),
            content.replace('render_power = 2.5,', 'render_power = 1e999,'),
            content.replace('intensity = 0.75,', 'intensity = 0.75 + 1,'),
            content.replace('aurora = {', 'foreign = {'),
            content.replace('variant = "aurora",', 'variant = "water",'),
            content.replace('inactive_opacity = 0.83,', 'inactive_opacity = 0.82,'),
            content.replace('\t\t\tvariant = "aurora",\n', ''),
            content.replace('\t\tgaps_out = 5,\n', ''),
            content.replace('resize_on_border = true,', 'resize_on_border = false,'),
            content.replace('middle_click_close = false,', 'middle_click_close = true,'),
            content.replace('glow = {', 'unreviewed_shader = {')]
        master = DUX_GEOMETRY['cases']['master']['content']
        examples.extend([master.replace('layout = "master",', 'layout = "foreign",'),
                         master.replace('layout = "master",', 'layout = "dwindle",'),
                         master.replace('orientation = "center",', 'orientation = "escape\\\\value",')])
        for index, text in enumerate(examples):
            self.assertNotEqual(text, content if index < 13 else master)
            with self.subTest(index=index), self.assertRaises(ValueError):
                dms_layout.parse(text)

    def test_geometry_parser_is_bounded_and_rejects_unfinished_or_empty_tables(self):
        for content in (REVIEWED + ' ' * 65536, REVIEWED[:REVIEWED.index('})')],
                        REVIEWED.replace('\t\trounding = 10,\n', '')):
            with self.subTest(length=len(content)), self.assertRaises(ValueError):
                dms_layout.parse(content)

    def test_all_four_input_states_follow_the_reviewed_native_serialization(self):
        for xray in (False, True):
            for bar in (False, True):
                with self.subTest(xray=xray, bar=bar):
                    self.assertEqual(dms_layout.parse(layout(xray, bar))['state'], dict(xray=xray, bar_xray=bar))

    def test_generated_geometry_and_layer_targets_do_not_become_desired_state(self):
        current = layout(radius=33, targets=('bar', 'dankisland', 'frame'))
        self.assertEqual(dms_layout.merge(current, REVIEWED), current)
        self.assertEqual(dms_layout.capture(current, REVIEWED), REVIEWED)
        without_gaps = current.replace('\t\tgaps_in = 4,\n\t\tgaps_out = 4,\n', '')
        self.assertEqual(dms_layout.merge(without_gaps, REVIEWED), without_gaps)

    def test_input_change_preserves_existing_geometry_and_requires_later_regeneration(self):
        current = layout(True, False, radius=31)
        merged = dms_layout.merge(current, REVIEWED)
        self.assertEqual(dms_layout.parse(merged)['prefix'], dms_layout.parse(current)['prefix'])
        self.assertEqual(dms_layout.parse(merged)['state'], dict(xray=False, bar_xray=True))
        self.assertEqual(dms_layout.parse(merged)['layers'], ['bar'])
        self.assertEqual(dms_layout.merge(merged, REVIEWED), merged)

    def test_capture_changes_only_the_two_inputs_of_the_reviewed_initial_fallback(self):
        changed = dms_layout.capture(layout(True, False, radius=39), REVIEWED)
        self.assertEqual(dms_layout.parse(changed)['prefix'], dms_layout.parse(REVIEWED)['prefix'])
        self.assertEqual(dms_layout.parse(changed)['state'], dict(xray=True, bar_xray=False))
        self.assertEqual(dms_layout.merge(None, changed), changed)
        self.assertEqual(dms_layout.capture(layout(True, False, radius=19), changed), changed)

    def test_unknown_duplicate_or_incomplete_formats_fail_closed(self):
        cases = [REVIEWED + 'os.execute("synthetic")\n', REVIEWED.replace('dms:bar', 'dms:new-namespace'),
                 REVIEWED + '\n-- bar-xray off\n', REVIEWED.replace('gaps_in', 'unreviewed_key'),
                 REVIEWED.replace('border_size = 2,', 'border_size = true,'),
                 REVIEWED.replace('resize_on_border = true,', 'resize_on_border = 1,'),
                 REVIEWED.replace('rounding = 10', 'rounding = -1'),
                 layout(targets=('bar', 'bar')), layout(targets=('frame',)), 'foreign Lua']
        for content in cases:
            with self.subTest(content=content), self.assertRaises(ValueError):
                dms_layout.parse(content)

    def test_the_format_is_exclusive_and_cannot_silently_be_disabled(self):
        for extra in ({'dms_layout_state': False}, {'dms_window_rules': True}, {'json_keys': []},
                      {'ini_keys': True}, {'link': 'outside'}, {'install_policy': 'create-only'}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                home_install_policy({'dms_layout_state': True, 'source': 'domains/desktop/layout', **extra})


class DmsLayoutManagerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.repo, self.home = root / 'repo', root / 'account'
        self.source = self.repo / 'domains/desktop/fragments/layout.lua'
        self.source.parent.mkdir(parents=True)
        self.source.write_text(REVIEWED)
        self.target = self.home / TARGET
        self.target.parent.mkdir(parents=True)
        manifest = self.repo / 'manifests/files.json'
        manifest.parent.mkdir()
        entry = dict(source=str(self.source.relative_to(self.repo)), target=TARGET,
                     capture=True, mode='0o644', dms_layout_state=True)
        manifest.write_text(json.dumps(dict(files=[entry], symlinks=[])))
        for name, value in (('ROOT', self.repo), ('MANIFEST', manifest)):
            handle = patch.object(manage, name, value)
            handle.start()
            self.addCleanup(handle.stop)
        self.output = contextlib.redirect_stdout(io.StringIO())
        self.output.__enter__()
        self.addCleanup(self.output.__exit__, None, None, None)

    def test_extended_geometry_apply_capture_and_rollback_use_existing_transactions(self):
        before = DUX_GEOMETRY['cases']['master']['content']
        self.target.write_text(before)
        backup = manage.apply(self.home, 'portable')
        after = self.target.read_text()
        self.assertEqual(dms_layout.parse(after)['prefix'], dms_layout.parse(before)['prefix'])
        self.assertEqual(dms_layout.parse(after)['state'], dms_layout.parse(REVIEWED)['state'])
        self.assertIsNone(manage.apply(self.home, 'portable'))
        generated = DUX_GEOMETRY['cases']['haze']['content']
        self.target.write_text(generated)
        manage.capture(self.home, True)
        self.assertEqual(dms_layout.parse(self.source.read_text())['prefix'], dms_layout.parse(REVIEWED)['prefix'])
        self.assertEqual(dms_layout.parse(self.source.read_text())['state'], dms_layout.parse(generated)['state'])
        with self.assertRaisesRegex(ValueError, 'Changed after installation'):
            manage.rollback(self.home, backup)
        self.assertEqual(self.target.read_text(), generated)
        manage.rollback(self.home, backup, force=True)
        self.assertEqual(self.target.read_text(), before)

    def test_initial_install_is_identical_idempotent_and_restorable_with_legacy_file_states(self):
        backup = manage.apply(self.home, 'portable')
        self.assertEqual(self.target.read_text(), REVIEWED)
        self.assertIsNone(manage.apply(self.home, 'portable'))
        metadata = json.loads((backup / 'transaction.json').read_text())
        self.assertEqual(metadata['records'][0]['after']['type'], 'file')
        self.assertNotIn('dms_layout_state', metadata['records'][0]['after'])
        manage.rollback(self.home, backup)
        self.assertFalse(self.target.exists())

    def test_reapply_preserves_later_geometry_and_dynamic_namespace_changes(self):
        manage.apply(self.home, 'portable')
        generated = layout(radius=35, targets=('bar', 'dankisland', 'frame'))
        self.target.write_text(generated)
        self.assertIsNone(manage.apply(self.home, 'portable'))
        self.assertEqual(self.target.read_text(), generated)

    def test_changed_input_gets_a_plan_notice_preserves_geometry_and_rolls_back(self):
        previous = layout(True, False, radius=24)
        self.target.write_text(previous)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            backup = manage.apply(self.home, 'portable')
        self.assertIn('DMS regeneration', output.getvalue())
        self.assertEqual(dms_layout.parse(self.target.read_text())['prefix'], dms_layout.parse(previous)['prefix'])
        manage.rollback(self.home, backup)
        self.assertEqual(self.target.read_text(), previous)

    def test_capture_and_rebuild_preserve_input_but_do_not_capture_generated_geometry(self):
        self.target.write_text(layout(True, False, radius=37))
        manage.capture(self.home, True)
        captured = self.source.read_text()
        self.assertEqual(dms_layout.parse(captured)['prefix'], dms_layout.parse(REVIEWED)['prefix'])
        rebuilt = self.home.parent / 'rebuilt'
        manage.apply(rebuilt, 'portable')
        self.assertEqual((rebuilt / TARGET).read_text(), captured)

    def test_later_regeneration_blocks_whole_file_rollback(self):
        backup = manage.apply(self.home, 'portable')
        generated = layout(radius=20)
        self.target.write_text(generated)
        with self.assertRaisesRegex(ValueError, 'Changed after installation'):
            manage.rollback(self.home, backup)
        self.assertEqual(self.target.read_text(), generated)

    def test_unsupported_output_blocks_capture_and_apply_before_source_or_target_writes(self):
        before = self.source.read_bytes()
        self.target.write_text('unknown native output')
        with self.assertRaises(ValueError):
            manage.apply(self.home, 'portable')
        with self.assertRaises(ValueError):
            manage.capture(self.home, True)
        self.assertEqual(self.source.read_bytes(), before)
        self.assertFalse((self.home / '.local/state/hyprland-setup/backups').exists())

    def test_symlinks_and_special_targets_are_rejected_without_reading_external_data(self):
        outside = self.home.parent / 'outside'
        outside.write_text('external synthetic input')
        self.target.symlink_to(outside)
        with self.assertRaises(ValueError):
            manage.apply(self.home, 'portable')
        self.assertEqual(outside.read_text(), 'external synthetic input')
        self.target.unlink()
        os.mkfifo(self.target)
        with self.assertRaises(ValueError):
            manage.apply(self.home, 'portable')


class DmsLayoutQueryAndProbeTests(unittest.TestCase):
    def test_extended_probe_cannot_report_success_for_legacy_geometry_only(self):
        with tempfile.TemporaryDirectory() as temporary, \
                patch.object(probe, 'native_probe', return_value={'content': REVIEWED}):
            with self.assertRaisesRegex(ValueError, 'required geometry'):
                probe.exercise_features(Path(temporary), REVIEWED, lambda _: ['/usr/bin/bwrap'])

    def test_catalog_and_paths_identify_inputs_fallback_outputs_and_activation(self):
        data = catalog.build()
        item = catalog.resolve(data, 'home:' + TARGET)
        self.assertEqual(item['managed_input_fields'], ['xray', 'bar_xray'])
        self.assertEqual(item['comparison_scope'], 'dms-layout-state')
        row, = coverage.paths(catalog.ROOT, data, resource=item['id'])['resources']
        self.assertEqual(row['source_role'], 'persistent-state-and-initial-fallback')
        self.assertIn('does not restart', row['activation'])

    def test_drift_labels_the_input_scope_without_comparing_generated_geometry(self):
        row = dict(target=TARGET, status='ok', current=dict(type='file', sha256='fixture', mode=0o644),
                   desired=dict(type='file', sha256='fixture', mode=0o644))
        with patch.object(ws, 'collect_managed', return_value=[row]):
            result = drift.collect(ws, Path('/synthetic'), 'portable', component='home:' + TARGET)
        record, = result['resources']
        self.assertEqual(record['comparison_scope'], 'dms-layout-state')
        self.assertEqual(record['status'], 'ok')
        self.assertIn('regeneration required', record['reason'])

    def test_probe_rejects_unknown_functions_and_non_boolean_input_choices(self):
        with self.assertRaises(ValueError):
            probe.functions('changed native source')
        synthetic = '\n'.join('    function ' + name + '() {\n        return;\n    }' for name in probe.FUNCTIONS)
        self.assertEqual(probe.functions(synthetic), synthetic)
        with self.assertRaises(ValueError):
            probe.functions(synthetic + '\n' + synthetic)
        helper = '    function luaTable() {\n        return [];\n    }'
        self.assertIn(helper, probe.functions(synthetic + '\n' + helper))
        with self.assertRaises(ValueError):
            probe.functions(synthetic + '\n' + helper + '\n' + helper)
        for choices in ({'xray': True}, {'xray': True, 'bar_xray': 1}):
            with self.assertRaises(ValueError):
                probe.program(synthetic, REVIEWED, {}, choices)

    def test_probe_command_is_offscreen_isolated_bounded_and_does_not_execute_generated_shell(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            data = dict(loaded=dict(xray=False, bar_xray=True), content=REVIEWED, writes=1, reloads=1)
            def execute(command, **kwargs):
                self.assertEqual(kwargs['timeout'], 30)
                self.assertIs(kwargs['stdin'], subprocess.DEVNULL)
                self.assertIn('--clearenv', command)
                self.assertIn('--unshare-all', command)
                self.assertIn('offscreen', command)
                self.assertEqual(command[-4:], ['/usr/bin/qs', '--no-color', '-p', '/work/layout-probe.qml'])
                return subprocess.CompletedProcess(command, 0, 'SYSWORKSPACE_LAYOUT_RESULT ' + json.dumps(data), '')
            synthetic = '\n'.join('    function ' + name + '() {\n        return;\n    }' for name in probe.FUNCTIONS)
            module = directory / 'HyprlandService.qml'
            module.write_text(synthetic)
            with patch.object(probe, 'SOURCE', module), patch.object(probe.subprocess, 'run', side_effect=execute):
                result = probe.native_probe(directory, REVIEWED, {}, lambda work: ['/usr/bin/bwrap', '--clearenv', '--unshare-all'])
            self.assertEqual(result['content'], REVIEWED)
            program = (directory / 'layout-probe.qml').read_text()
            self.assertIn('file:///usr/share/quickshell/dms/Common/BlurStrength.js', program)
            self.assertNotIn('const BlurStrength =', program)

    def test_native_fixture_error_is_reported_without_misleading_generation_success(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            module = directory / 'HyprlandService.qml'
            module.write_text('\n'.join('    function ' + name + '() {\n        return;\n    }'
                                        for name in probe.FUNCTIONS))
            error = subprocess.CompletedProcess([], 0,
                'SYSWORKSPACE_LAYOUT_ERROR ReferenceError: synthetic dependency missing\n', '')
            with patch.object(probe, 'SOURCE', module), patch.object(probe.subprocess, 'run', return_value=error):
                with self.assertRaisesRegex(ValueError, 'synthetic dependency missing'):
                    probe.native_probe(directory, REVIEWED, {}, lambda work: ['/usr/bin/bwrap'])
            self.assertIn('SYSWORKSPACE_LAYOUT_ERROR', (directory / 'layout-probe.qml').read_text())


if __name__ == '__main__':
    unittest.main()
