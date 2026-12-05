"""Mixed DMS rules preserve application outputs and reproduce persistent inputs."""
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
from workstation_core import catalog, coverage, dms_rules, drift
from workstation_core.sources import home_install_policy

TARGET = '.config/hypr/dms/windowrules.lua'


def block(identifier, name='Synthetic, comma name', opacity='0.8'):
    return (f'-- DMS-RULE: id={identifier}, name={name}\n'
            f'hl.window_rule({{ match = {{ class = "^org.fixture$" }}, opacity = {opacity} }})')


AUTO = block('dms-floating-windows')
USER = block('user-fixture')


def document(*blocks):
    return dms_rules.HEADER if not blocks else dms_rules.HEADER + '\n' + '\n\n'.join(blocks) + '\n'


class DmsRuleProjectionTests(unittest.TestCase):
    def test_reviewed_dms_and_dux_headers_preserve_current_brand_and_automatic_rules(self):
        for current_header in dms_rules.HEADERS:
            for desired_header in dms_rules.HEADERS:
                with self.subTest(current=current_header, desired=desired_header):
                    current = current_header + '\n' + AUTO + '\n\n' + block('old-user') + '\n'
                    desired = desired_header + '\n' + USER + '\n'
                    merged = dms_rules.merge(current, desired)
                    self.assertTrue(merged.startswith(current_header))
                    self.assertEqual(dict(dms_rules.rules(merged))['dms-floating-windows'], AUTO)
                    self.assertEqual([identifier for identifier, _ in dms_rules.rules(merged)],
                                     ['dms-floating-windows', 'user-fixture'])
                    self.assertEqual(dms_rules.capture(merged), current_header + '\n' + USER + '\n')
                    self.assertEqual(dms_rules.merge(merged, desired), merged)
                    self.assertEqual(dms_rules.merge(None, desired), desired)
        fresh = dms_rules.DUX_MODULAR_HEADER + '\n' + USER + '\n'
        self.assertEqual(dms_rules.capture(fresh), fresh)
        self.assertEqual(dms_rules.header(fresh), dms_rules.DUX_MODULAR_HEADER)
        foreign = dms_rules.DUX_HEADER.replace('Dux Shell', 'Unreviewed Publisher')
        with self.assertRaises(ValueError):
            dms_rules.capture(foreign + '\n' + USER + '\n')
        with self.assertRaises(ValueError):
            dms_rules.render([], foreign)

    def test_capture_excludes_only_the_reserved_id_and_keeps_order_multiple_calls_and_names(self):
        multi = block('multiple') + '\nhl.window_rule({ match = { title = "^second$" }, float = true })'
        text = document(USER, AUTO, multi)
        self.assertEqual(dms_rules.capture(text), document(USER, multi))
        self.assertEqual([name for name, _ in dms_rules.rules(dms_rules.capture(text))], ['user-fixture', 'multiple'])

    def test_merge_preserves_automatic_body_and_slots_without_touching_an_already_matching_file(self):
        automatic = AUTO + '  '
        text = document(block('first'), automatic, block('second'))
        desired = document(block('replacement-1'), block('replacement-2'), block('addition'))
        merged = dms_rules.merge(text, desired)
        self.assertIn(automatic + '\n', merged)
        self.assertEqual([name for name, _ in dms_rules.rules(merged)],
                         ['replacement-1', 'dms-floating-windows', 'replacement-2', 'addition'])
        self.assertEqual(dms_rules.merge(merged, desired), merged)
        self.assertEqual(dms_rules.merge(text, dms_rules.capture(text)), text)
        self.assertEqual(dms_rules.merge(text + '\n\n', dms_rules.capture(text)), text + '\n\n')

    def test_application_remove_add_and_reorder_alone_are_not_reconciled(self):
        desired = document(USER)
        for current in (document(USER), document(AUTO, USER), document(USER, AUTO),
                        document(block('dms-floating-windows', opacity='0.71'), USER)):
            with self.subTest(current=current):
                self.assertEqual(dms_rules.merge(current, desired), current)

    def test_reserved_desired_blocks_and_unknown_or_ambiguous_layouts_fail_closed(self):
        with self.assertRaisesRegex(ValueError, 'Reserved'):
            dms_rules.merge(document(USER), document(AUTO))
        for text in ('unrecognized Lua', document(USER, USER), document(USER) + 'os.execute("fixture")\n',
                     dms_rules.HEADER + '\n-- DMS-RULE: id=empty, name=Empty\n',
                     dms_rules.HEADER + '\n-- unrelated text\n'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                dms_rules.capture(text)

    def test_empty_source_rebuilds_a_loadable_module_without_inventing_an_automatic_rule(self):
        self.assertEqual(dms_rules.merge(None, document()), document())
        self.assertEqual(dms_rules.merge(document(AUTO), document()), document(AUTO))

    def test_manifest_format_cannot_be_mixed_with_other_ownership_policies(self):
        for change in ({'dms_window_rules': False}, {'json_keys': []}, {'ini_keys': True},
                       {'install_policy': 'create-only'}, {'link': '/outside'}, {'repository_template': True}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                home_install_policy({'source': 'domains/desktop/fragment', 'dms_window_rules': True, **change})


class DmsRuleManagerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / 'repository'
        self.home = Path(temporary.name) / 'account'
        self.source = self.root / 'domains/desktop/fragments/hypr/dms/windowrules.lua'
        self.source.parent.mkdir(parents=True)
        self.source.write_text(document(USER))
        self.target = self.home / TARGET
        self.target.parent.mkdir(parents=True)
        self.manifest = self.root / 'manifests/files.json'
        self.manifest.parent.mkdir()
        self.entry = dict(target=TARGET, source=str(self.source.relative_to(self.root)),
                          mode='0o644', capture=True, domain='desktop', dms_window_rules=True)
        self.manifest.write_text(json.dumps(dict(files=[self.entry], symlinks=[])))
        self.addCleanup(patch.stopall)
        patch.object(manage, 'ROOT', self.root).start()
        patch.object(manage, 'MANIFEST', self.manifest).start()
        self.silent = contextlib.redirect_stdout(io.StringIO())
        self.silent.__enter__()
        self.addCleanup(self.silent.__exit__, None, None, None)

    def test_apply_and_rollback_preserve_the_existing_automatic_and_prior_user_rules(self):
        before = document(AUTO, block('old-user'))
        self.target.write_text(before)
        self.target.chmod(0o600)
        backup = manage.apply(self.home, 'portable')
        self.assertEqual(self.target.read_text(), document(AUTO, USER))
        self.assertIsNone(manage.apply(self.home, 'portable'))
        manage.rollback(self.home, backup)
        self.assertEqual(self.target.read_text(), before)
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o600)

    def test_later_automatic_regeneration_does_not_drift_but_blocks_full_file_rollback(self):
        backup = manage.apply(self.home, 'portable')
        generated = document(USER, block('dms-floating-windows', opacity='0.72'))
        self.target.write_text(generated)
        self.assertEqual(manage.plan(self.home, 'portable'), [])
        self.assertIsNone(manage.apply(self.home, 'portable'))
        with self.assertRaisesRegex(ValueError, 'Changed after installation'):
            manage.rollback(self.home, backup)
        self.assertEqual(self.target.read_text(), generated)

    def test_capture_reproduces_only_persistent_rules_in_another_home(self):
        updated = block('edited-user')
        self.target.write_text(document(AUTO, updated))
        manage.capture(self.home, True)
        self.assertEqual(self.source.read_text(), document(updated))
        rebuilt = self.home.parent / 'rebuilt'
        backup = manage.apply(rebuilt, 'portable')
        self.assertEqual((rebuilt / TARGET).read_text(), document(updated))
        manage.rollback(rebuilt, backup)
        self.assertFalse((rebuilt / TARGET).exists())

    def test_bad_input_blocks_apply_before_backup_and_capture_before_source_writes(self):
        self.target.write_text(document(AUTO) + 'foreign unmarked content\n')
        with self.assertRaises(ValueError):
            manage.apply(self.home, 'portable')
        self.assertFalse((self.home / '.local/state/hyprland-setup/backups').exists())
        before = self.source.read_bytes()
        with self.assertRaises(ValueError):
            manage.capture(self.home, True)
        self.assertEqual(self.source.read_bytes(), before)

    def test_nonregular_targets_are_rejected_without_following_links(self):
        private = self.home.parent / 'private'
        private.write_text('external fixture')
        self.target.symlink_to(private)
        with self.assertRaises(ValueError):
            manage.apply(self.home, 'portable')
        self.assertEqual(private.read_text(), 'external fixture')
        self.target.unlink()
        os.mkfifo(self.target)
        with self.assertRaises(ValueError):
            manage.apply(self.home, 'portable')

    def test_application_edit_after_preview_blocks_the_write_and_is_preserved(self):
        self.target.write_text(document(AUTO, block('previous-user')))
        plan = manage.plan
        concurrent = document(block('dms-floating-windows', opacity='0.67'), block('previous-user'))
        def changed_after_preview(*args, **kwargs):
            changes = plan(*args, **kwargs)
            self.target.write_text(concurrent)
            return changes
        with patch.object(manage, 'plan', side_effect=changed_after_preview), self.assertRaisesRegex(ValueError, 'changed since preview'):
            manage.apply(self.home, 'portable')
        self.assertEqual(self.target.read_text(), concurrent)


class DmsRuleQueryTests(unittest.TestCase):
    def test_unmapped_fragment_files_are_reported_as_unreferenced(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fragment = root / 'domains/desktop/fragments/hypr/dms/unmapped.lua'
            fragment.parent.mkdir(parents=True)
            fragment.write_text(document())
            self.assertEqual(coverage.unreferenced(root, []), [str(fragment.relative_to(root))])

    def test_catalog_paths_and_configuration_coverage_describe_the_partial_ownership(self):
        data = catalog.build()
        resource = catalog.resolve(data, 'home:' + TARGET)
        self.assertEqual(resource['classification'], 'MANAGED')
        self.assertEqual(resource['comparison_scope'], 'dms-user-window-rules')
        self.assertEqual(resource['application_owned_rule_ids'], ['dms-floating-windows'])
        paths = coverage.paths(catalog.ROOT, data, resource=resource['id'])['resources']
        self.assertEqual(paths[0]['source_role'], 'persistent-rule-fragment')
        self.assertTrue(paths[0]['source'].startswith('domains/desktop/fragments/'))
        observed = catalog.resolve(data, 'observed-config:hypr')
        subset = next(row for row in observed['configuration_responsibilities']['resources'] if row['resource'] == resource['id'])
        self.assertEqual(subset['scope'], resource['comparison_scope'])

    def test_drift_reports_only_the_declared_subset(self):
        row = dict(target=TARGET, status='ok', current=dict(type='file', sha256='fixture', mode=0o644),
                   desired=dict(type='file', sha256='fixture', mode=0o644))
        with patch.object(ws, 'collect_managed', return_value=[row]):
            result = drift.collect(ws, Path('/synthetic-home'), 'portable', component='home:' + TARGET)
        value, = result['resources']
        self.assertEqual(value['status'], 'ok')
        self.assertEqual(value['comparison_scope'], 'dms-user-window-rules')
        self.assertIn('automatic', value['reason'])


if __name__ == '__main__':
    unittest.main()
