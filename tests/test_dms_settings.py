"""DMS fixes and settings audit operate on disposable sources, never the desktop."""
from repo_sources import source as repo_source
import importlib.machinery
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import json
import os
import re
import shutil
import subprocess
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader('dms_session_local', str(repo_source('.local/bin/dms-session-local')))
spec = importlib.util.spec_from_loader(loader.name, loader)
session = importlib.util.module_from_spec(spec)
loader.exec_module(session)
audit_spec = importlib.util.spec_from_file_location('audit_dms_settings', ROOT / 'scripts/audit_dms_settings.py')
audit = importlib.util.module_from_spec(audit_spec)
audit_spec.loader.exec_module(audit)


class VisibilityPatchTests(unittest.TestCase):
    def modern_source(self, base):
        source = base / 'package'
        for relative, marker in session.MODERN_MARKERS.items():
            path = source / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(marker + '\n')
        return source

    def test_redesigned_package_is_used_without_copy_or_cache_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            source = self.modern_source(base)
            before = {p: p.read_bytes() for p in source.rglob('*.qml')}
            with patch.object(session.shutil, 'copytree', side_effect=AssertionError('No copy expected')):
                target, statuses = session.prepare(source, base / 'cache')
            self.assertEqual(target, source)
            self.assertEqual(set(statuses.values()), {'upstream-redesigned'})
            self.assertFalse((base / 'cache').exists())
            self.assertEqual(before, {p: p.read_bytes() for p in source.rglob('*.qml')})

    def test_unknown_or_mixed_redesigned_package_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            source = self.modern_source(base)
            widget = source / session.MODERN_WIDGET
            original = widget.read_text()
            for text in ('unknown layout', original * 2, original + session.OLD):
                widget.write_text(text)
                with self.subTest(text=text), self.assertRaises(ValueError):
                    session.prepare(source, base / 'cache')
                self.assertFalse((base / 'cache').exists())
            widget.write_text(original)
            legacy = source / session.WIDGET
            legacy.parent.mkdir(parents=True, exist_ok=True)
            legacy.write_text(session.OLD)
            with self.assertRaisesRegex(ValueError, 'Both legacy'):
                session.fixes(source)

    def test_redesigned_launch_delegates_to_packaged_cli_without_config_override(self):
        with tempfile.TemporaryDirectory() as temp:
            source = self.modern_source(Path(temp))
            with patch.object(session, 'SOURCE', source), patch.object(sys, 'argv', ['dms-session-local']), \
                    patch.object(session.os, 'execv') as execute, \
                    patch.dict(os.environ, XDG_CACHE_HOME=str(Path(temp) / 'cache')):
                session.main()
            execute.assert_called_once_with('/usr/bin/dms', ['dms', 'run', '--session'])
            self.assertFalse((Path(temp) / 'cache').exists())

    def test_redesigned_check_does_not_prepare_or_launch(self):
        with tempfile.TemporaryDirectory() as temp:
            source = self.modern_source(Path(temp))
            with patch.object(session, 'SOURCE', source), patch.object(sys, 'argv', ['dms-session-local', '--check']), \
                    patch.object(session, 'prepare', side_effect=AssertionError('No prepare expected')), \
                    patch.object(session.os, 'execv', side_effect=AssertionError('No launch expected')), \
                    patch('builtins.print'):
                self.assertEqual(session.main(), 0)

    def test_patch_targets_only_visibility_binding(self):
        source = session.OLD + '\nrestoreMode: Binding.RestoreNone\n'
        fixed, status = session.patched_widget(source)
        self.assertEqual(status, 'patched')
        self.assertIn(session.NEW, fixed)
        self.assertIn('restoreMode: Binding.RestoreNone', fixed)

    def test_upstream_fix_is_idempotent(self):
        self.assertEqual(session.patched_widget(session.NEW), (session.NEW, 'already-patched'))

    def test_unrecognized_or_ambiguous_source_is_rejected(self):
        for source in ['unrelated QML', session.OLD * 2]:
            with self.subTest(source=source), self.assertRaises(ValueError):
                session.patched_widget(source)

    def test_island_editor_receives_selected_bar_and_is_idempotent(self):
        fixed, status = session.patched_editor(session.EDITOR_OLD)
        self.assertEqual(status, 'patched')
        self.assertIn('barId: widgetsTab.selectedBarId', fixed)
        self.assertEqual(session.patched_editor(fixed), (fixed, 'upstream-fixed'))
        with self.assertRaises(ValueError):
            session.patched_editor('changed upstream')

    def test_cache_copy_preserves_package_and_tracks_all_files(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            source = base / 'package'
            (source / session.WIDGET).parent.mkdir(parents=True)
            (source / session.WIDGET).write_text(session.OLD)
            (source / session.EDITOR).parent.mkdir(parents=True)
            (source / session.EDITOR).write_text(session.EDITOR_OLD)
            (source / 'shell.qml').write_text('ShellRoot {}')
            cache = base / 'cache'
            first, status = session.prepare(source, cache)
            self.assertEqual(set(status.values()), {'patched'})
            self.assertEqual((source / session.WIDGET).read_text(), session.OLD)
            self.assertEqual((first / session.WIDGET).read_text(), session.NEW)
            self.assertEqual(session.prepare(source, cache)[0], first)
            (source / 'shell.qml').write_text('ShellRoot { id: changed }')
            self.assertNotEqual(session.prepare(source, cache)[0], first)

    @unittest.skipUnless(shutil.which('qs'), 'native Qt/Quickshell probe is optional in CI')
    def test_native_qt_reproduces_bug_and_preserves_conditional_visibility(self):
        template = '''import QtQuick
import Quickshell
ShellRoot {
    property int phase: 0
    property var observations: ({})
    FloatingWindow {
        visible: true
        Item {
            id: root
            property bool widgetEnabled: true
            property var item: plain
            visible: widgetEnabled
            Item { id: plain }
            BINDING
        }
        Item {
            id: conditionalHost
            property bool feature: false
            visible: root.widgetEnabled
            Item { id: conditional; visible: conditionalHost.feature }
        }
    }
    Timer {
        running:true; repeat:true; interval:30
        onTriggered: {
            if (phase === 0) root.widgetEnabled = false;
            if (phase === 1) {
                observations.hidden = !plain.visible;
                root.widgetEnabled = true;
            }
            if (phase === 2) {
                observations.restored = plain.visible;
                observations.conditionalHidden = !conditional.visible;
                conditionalHost.feature = true;
            }
            if (phase === 3) {
                observations.conditionalRestored = conditional.visible;
                console.warn("VISIBILITY_RESULT", JSON.stringify(observations));
                Qt.quit();
            }
            phase++;
        }
    }
}
'''
        with tempfile.TemporaryDirectory() as temp:
            results = []
            for binding in [session.OLD, session.NEW]:
                path = Path(temp) / 'shell.qml'
                path.write_text(template.replace('BINDING', binding))
                result = subprocess.run(['qs', '--no-color', '-p', str(path)], check=True,
                                        env=dict(os.environ, QT_QPA_PLATFORM='offscreen'),
                                        capture_output=True, text=True, timeout=10)
                match = re.search(r'VISIBILITY_RESULT (\{[^\n]+\})', result.stdout + result.stderr)
                self.assertIsNotNone(match)
                results.append(json.loads(match[1]))
            self.assertFalse(results[0]['restored'])
            self.assertEqual(results[1], {'hidden': True, 'restored': True,
                                         'conditionalHidden': True, 'conditionalRestored': True})


class AuditTests(unittest.TestCase):
    def test_roundtrip_uses_only_public_libraries_in_the_shared_sandbox(self):
        original_read = Path.read_text
        def read(path, *args, **kwargs):
            if str(path) == '/usr/share/quickshell/dms/Common/SettingsData.qml':
                return 'readonly property int settingsConfigVersion: 42'
            if str(path) == '/usr/share/quickshell/dms/Common/SessionData.qml':
                return 'readonly property int sessionConfigVersion: 7'
            return original_read(path, *args, **kwargs)
        def run(argv, **options):
            self.assertIn('--unshare-all', argv)
            self.assertIn('--clearenv', argv)
            self.assertIn('--die-with-parent', argv)
            self.assertIn('--new-session', argv)
            workspace = Path(argv[argv.index('--bind') + 1])
            program = (workspace / 'shell.qml').read_text()
            for placeholder in ('@UTIL@', '@DESIRED@', '@SETTINGS_VERSION@', '@SESSION_VERSION@'):
                self.assertNotIn(placeholder, program)
            self.assertIn('file:///usr/share/quickshell/dms/Common/settings/SettingsStore.js', program)
            self.assertNotIn('--live', argv)
            self.assertEqual(options['stdin'], subprocess.DEVNULL)
            return SimpleNamespace(stdout='SYSWORKSPACE_STORE_RESULT {"settings":{"failures":[]}}', stderr='')
        with patch.object(Path, 'read_text', read), patch.object(audit.subprocess, 'run', run), \
                patch.object(audit.os, 'geteuid', return_value=1000):
            self.assertEqual(audit.store_probe(Path('/usr/share/quickshell/dms')), {'settings': {'failures': []}})

    def test_roundtrip_rejects_arbitrary_source_checkouts_before_reading_them(self):
        with patch.object(Path, 'read_text', side_effect=AssertionError('No private source read')):
            with self.assertRaisesRegex(ValueError, 'installed public'):
                audit.store_probe(Path('/a/project/checkout'))

    def test_roundtrip_rejects_root_before_reading_or_executing_sources(self):
        with patch.object(audit.os, 'geteuid', return_value=0), \
                patch.object(Path, 'read_text', side_effect=AssertionError('No source read')):
            with self.assertRaisesRegex(ValueError, 'without sudo'):
                audit.store_probe(Path('/usr/share/quickshell/dms'))

    def test_live_probe_cleans_up_and_preserves_other_plugin_settings(self):
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / 'dms'
            config.mkdir()
            settings = config / 'plugin_settings.json'
            settings.write_text(json.dumps({'existing': {'enabled': True}}))
            calls = []

            def fake_ipc(*args):
                calls.append(args)
                if args[:2] == ('plugins', 'enable'):
                    current = json.loads(settings.read_text())
                    current[audit.PLUGIN_ID] = {'enabled': True}
                    current['concurrent'] = {'enabled': True}
                    settings.write_text(json.dumps(current))
                    return 'PLUGIN_ENABLE_SUCCESS'
                if args == (audit.TARGET, 'state'):
                    return json.dumps({'open': False, 'index': 0, 'connected': True,
                                       'tabs': [{'id': 'wallpaper', 'index': 0, 'visible': True}],
                                       'rows': []})
                if args == (audit.TARGET, 'release'):
                    current = json.loads(settings.read_text())
                    current.pop(audit.PLUGIN_ID)
                    settings.write_text(json.dumps(current))
                    return 'RELEASED'
                return 'OK'

            with patch.dict(os.environ, XDG_CONFIG_HOME=temp), patch.object(audit, 'ipc', fake_ipc), \
                    patch.object(audit.time, 'sleep'), patch('builtins.print'):
                snapshots = audit.collect_live()
            self.assertEqual(len(snapshots), 1)
            self.assertFalse((config / 'plugins/SysworkspaceSettingsAudit').exists())
            self.assertEqual(json.loads(settings.read_text()), {
                'existing': {'enabled': True}, 'concurrent': {'enabled': True}})
            self.assertIn((audit.TARGET, 'release'), calls)

    def test_checked_in_report_has_complete_consistent_evidence(self):
        report = json.loads((ROOT / 'docs/reports/dms-settings-1.6.3.json').read_text())
        self.assertEqual(report['entries'], len(report['settings']))
        self.assertEqual(report['entries'], sum(report['summary'].values()))
        self.assertFalse(report['errors'])
        self.assertEqual(len({row['section'] for row in report['settings']}), report['entries'])
        self.assertGreater(report['pages_checked'], 0)
        self.assertFalse(any(row['failures'] for row in report['persistence'].values()))

    def fixtures(self, base):
        (base / 'translations').mkdir()
        (base / 'Modules/Settings').mkdir(parents=True)
        (base / 'Modules/Settings/Test.qml').write_text('SettingsToggleRow { settingKey: "example" }')
        entries = [{'tabIndex': 0, 'section': 'example', 'label': 'Example'},
                   {'tabIndex': 0, 'section': '_tab_0', 'label': 'Page'}]
        (base / 'translations/settings_search_index.json').write_text(json.dumps(entries))
        return [{'tab': {'index': 0}, 'state': {'rows': [
            {'section': 'example', 'visible': True, 'enabled': True,
             'text': 'private-value-must-never-be-exported'}]}}]

    def test_every_entry_is_classified_without_field_contents(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            report = audit.inventory(base, self.fixtures(base))
            self.assertEqual(report['entries'], 2)
            self.assertEqual(report['summary'], {'rendered': 1, 'page-or-dynamic-section': 1})
            self.assertFalse(report['errors'])
            self.assertNotIn('private-value', json.dumps(report))
            self.assertTrue(all(row['action_test'] == 'not-exercised' for row in report['settings']))

    def test_missing_control_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            snapshots = self.fixtures(base)
            snapshots[0]['state']['rows'] = []
            self.assertEqual(audit.inventory(base, snapshots)['errors'][0]['kind'], 'control-validation')

    def test_capability_guard_is_not_a_missing_control(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            snapshots = self.fixtures(base)
            path = base / 'translations/settings_search_index.json'
            entries = json.loads(path.read_text())
            entries[0]['conditionKey'] = 'isNiri'
            path.write_text(json.dumps(entries))
            snapshots[0]['state'].update(rows=[], conditions={'isNiri': False})
            report = audit.inventory(base, snapshots)
            self.assertFalse(report['errors'])
            self.assertEqual(report['settings'][0]['status'], 'capability-unavailable')

    def test_failed_loader_and_invalid_range_are_errors(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            snapshots = self.fixtures(base)
            snapshots[0]['state']['rows'][0]['valueInRange'] = False
            snapshots[0]['state']['rows'].append({'active': True, 'status': 3})
            report = audit.inventory(base, snapshots)
            self.assertEqual(len(report['errors']), 2)

    def test_static_inventory_does_not_claim_live_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            self.fixtures(base)
            report = audit.inventory(base, [])
            self.assertEqual(report['pages_checked'], 0)
            self.assertEqual(report['summary'], {'static-only': 2})


if __name__ == '__main__':
    unittest.main()
