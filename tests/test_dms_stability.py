"""Regression probes for DMS 2; never attach to the running desktop."""
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader(
    'dms_stability_session', str(ROOT / 'home/.local/bin/dms-session-local'))
spec = importlib.util.spec_from_loader(loader.name, loader)
session = importlib.util.module_from_spec(spec)
loader.exec_module(session)


class DmsTwoPatchTests(unittest.TestCase):
    def test_dms_two_does_not_require_obsolete_bar_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / 'source'
            fixtures = {
                session.WORKSPACES: session.SLOT_OLD,
                session.ICONS: session.ICON_OLD,
                session.PRIVACY_FACTORY: session.PRIVACY_OLD,
                session.AUDIO_INPUT: session.AUDIO_PROPERTY + '\n' + session.AUDIO_SELECT,
                session.KEYBINDS: '\n'.join([
                    session.KEY_HEIGHT, session.KEY_LABEL, session.KEY_WRAP]),
                Path('shell.qml'): 'ShellRoot {}',
            }
            for path, value in fixtures.items():
                (source / path).parent.mkdir(parents=True, exist_ok=True)
                (source / path).write_text(value)
            target, status = session.prepare(source, Path(temp) / 'cache')
            self.assertEqual(set(status.values()), {'patched'})
            self.assertEqual(session.prepare(source, Path(temp) / 'cache')[0], target)
            for path in [session.WORKSPACES, session.ICONS, session.KEYBINDS, session.PRIVACY_FACTORY, session.AUDIO_INPUT]:
                self.assertEqual((source / path).read_text(), fixtures[path])
                self.assertEqual(session.fixes(target)[path][1], 'already-patched')

    def test_unknown_sources_fail_before_generating_a_partial_copy(self):
        for patcher in [session.patched_workspaces, session.patched_icons,
                        session.patched_keybinds, session.patched_privacy_factory, session.patched_audio_input]:
            with self.subTest(patcher=patcher.__name__), self.assertRaises(ValueError):
                patcher('unrecognized upstream revision')

    def test_native_icons_do_not_change_default_theme_policy(self):
        result, _ = session.patched_icons(session.ICON_OLD)
        self.assertIn('if (Quickshell.env("QS_ICON_THEME"))', result)
        self.assertIn('_publishIndex(managedTheme, Object.create(null))', result)
        self.assertIn('if (!_initialized || _probing)', result)

    @unittest.skipUnless(shutil.which('qs'), 'native QML probe is optional in CI')
    def test_privacy_registration_survives_both_lifecycle_orders(self):
        template = '''import QtQuick
import Quickshell
ShellRoot {
    id: root
    property int phase: 0
    property var widget: null
    QtObject { id: service; property var pluginDaemonInstances: ({}) }
    QtObject {
        id: first
        property var seen: []
        function connectIndicator(item) { if (!seen.includes(item)) seen.push(item); }
    }
    QtObject {
        id: second
        property var seen: []
        function connectIndicator(item) { if (!seen.includes(item)) seen.push(item); }
    }
    Component {
        id: indicator
        Item {
            id: sysworkspacePrivacyIndicator
            PRIVACY_HOOK
        }
    }
    Timer {
        interval: 50; running: true; repeat: true
        onTriggered: {
            if (root.phase === 0) root.widget = indicator.createObject(root);
            if (root.phase === 1) service.pluginDaemonInstances = {audioPrivacy: first};
            if (root.phase === 2) service.pluginDaemonInstances = {};
            if (root.phase === 3) service.pluginDaemonInstances = {audioPrivacy: second};
            if (root.phase === 4) {
                root.widget.destroy();
                root.widget = indicator.createObject(root);
            }
            if (root.phase === 5) {
                console.warn("PRIVACY_RESULT", JSON.stringify([first.seen.length, second.seen.length]));
                Qt.quit();
            }
            root.phase++;
        }
    }
}
'''
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'shell.qml'
            path.write_text(template.replace('PRIVACY_HOOK', session.PRIVACY_HOOK.replace('PluginService', 'service')))
            result = subprocess.run(
                ['qs', '--no-color', '-p', str(path)], check=True,
                env=dict(os.environ, QT_QPA_PLATFORM='offscreen', XDG_RUNTIME_DIR=temp),
                capture_output=True, text=True, timeout=10)
            output = result.stdout + result.stderr
            self.assertIn('PRIVACY_RESULT [1,2]', output)
            self.assertNotIn('TypeError', output)
            self.assertNotIn('Binding loop detected', output)

    @unittest.skipUnless(shutil.which('qs'), 'native QML probe is optional in CI')
    def test_qml_slot_updates_preserve_identity_without_binding_loops(self):
        template = '''import QtQuick
import Quickshell
ShellRoot {
    id: root
    property int revision: 0
    property int phase: 0
    property var pool: ({})
    property var raw: [{id: 1, name: String(revision)}]
    property bool evaluating: false
    property var workspaceList: {
        evaluating = true;
        const result = raw.map(ws => slotFor(ws.id, ws));
        evaluating = false;
        return result;
    }
    property var firstSlot: null
    property Component slotComponent: Component {
        QtObject {
            property var ws: null
            onWsChanged: if (root.evaluating) console.warn("MUTATED_IN_BINDING")
        }
    }
    function slotFor(key, ws) {
        let slot = pool[key];
        if (!slot) { slot = slotComponent.createObject(root); pool[key] = slot; }
        SLOT_UPDATE
        return slot;
    }
    Timer {
        running: true; repeat: true; interval: 50
        onTriggered: {
            if (phase === 0) { firstSlot = workspaceList[0]; revision = 1; }
            if (phase === 1) revision = 2;
            if (phase === 2) {
                console.warn("SLOT_RESULT", JSON.stringify({
                    stable: firstSlot === workspaceList[0], name: workspaceList[0].ws.name}));
                Qt.quit();
            }
            phase++;
        }
    }
}
'''
        with tempfile.TemporaryDirectory() as temp:
            outputs = []
            for update in [session.SLOT_OLD, session.SLOT_NEW]:
                path = Path(temp) / 'shell.qml'
                path.write_text(template.replace('SLOT_UPDATE', update))
                result = subprocess.run(
                    ['qs', '--no-color', '-p', str(path)], check=True,
                    env=dict(os.environ, QT_QPA_PLATFORM='offscreen', XDG_RUNTIME_DIR=temp),
                    capture_output=True, text=True, timeout=10)
                outputs.append(result.stdout + result.stderr)
            self.assertIn('MUTATED_IN_BINDING', outputs[0])
            self.assertNotIn('MUTATED_IN_BINDING', outputs[1])
            self.assertNotIn('Binding loop detected', outputs[1])
            match = re.search(r'SLOT_RESULT (\{[^\n]+\})', outputs[1])
            self.assertIsNotNone(match)
            self.assertEqual(json.loads(match[1]), {'stable': True, 'name': '2'})


if __name__ == '__main__':
    unittest.main()
