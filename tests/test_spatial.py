"""Workspace exit keeps its destination while compositor focus catches up."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPATIAL = ROOT / 'domains/desktop/home/.config/quickshell/spatial'


def function(source, name):
    match = re.search(r'^    function ' + name + r'\([^\n]*\) \{.*?^    \}',
                      source, re.MULTILINE | re.DOTALL)
    if not match:
        raise AssertionError(f'Missing QML function {name}')
    return match[0]


@unittest.skipUnless(shutil.which('node'), 'Node is required for QML interaction logic')
class ExitFocus(unittest.TestCase):
    def run_scenario(self, scenario):
        shell = (SPATIAL / 'shell.qml').read_text()
        overview = (SPATIAL / 'OverviewWindow.qml').read_text()
        functions = '\n'.join(function(shell, name) for name in
                              ('close', 'animate', 'settle', 'finishClose'))
        functions += '\n' + function(overview, 'syncSelection')
        script = '''
const assert = require('node:assert/strict');
let opened = true, mapped = true, armed = true, progress = 1, reducedMotion = false;
let pendingWindow = '', pendingWorkspace = 0, lastAction = '';
let selId = 6, activeId = 1, onNew = false, selectionExplicit = false;
const monitor = {activeWorkspace: null};
const origin = {id: 1, monitor}, destination = {id: 6, monitor};
monitor.activeWorkspace = origin;
const view = {hmon: monitor, focusedMon: true,
    get selId() {return selId;}, set selId(v) {selId = v;},
    get activeId() {return activeId;},
    get onNew() {return onNew;}, set onNew(v) {onNew = v;}};
const views = [view], calls = [];
const Hyprland = {toplevels: {values: []}, workspaces: {values: [origin, destination]},
                  activeToplevel: null};
const anim = {stop() {}, start() {}, easing: {}};
const Easing = {InOutCubic: 0};
const exitTimeout = {running: false, start() {this.running = true;},
                     stop() {this.running = false;}};
function lua(code) {if (code.includes('hl.dsp.focus')) calls.push(['workspace', pendingWorkspace]);}
function addr(t) {return t.address;}
function focusWorkspace(id) {calls.push(['workspace', id]);}
function focusWindow(address) {calls.push(['window', address]);}
FUNCTIONS
const root = {settle, finishClose};
const controller = {get mapped() {return mapped;}, get opened() {return opened;}, settle};
SCENARIO
'''.replace('FUNCTIONS', functions).replace('SCENARIO', scenario)
        result = subprocess.run(['node', '-e', script], capture_output=True,
                                text=True, timeout=10, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_previous_focus_cannot_replace_selection_or_expose_origin(self):
        self.run_scenario('''
close();
assert.equal(pendingWorkspace, 6);
syncSelection(); // Keyboard release reports the old workspace before the target.
assert.equal(selId, 6);
progress = 0; settle();
assert.equal(mapped, true);
assert.deepEqual(calls, [['workspace', 6]]);
settle(); assert.equal(calls.length, 1); // No focus/event feedback loop.
monitor.activeWorkspace = destination; activeId = 6; syncSelection();
assert.equal(mapped, false); assert.equal(exitTimeout.running, false);
assert.equal(pendingWorkspace, 0);
''')

    def test_explicit_selection_survives_old_focus_before_confirmation(self):
        self.run_scenario('''
selectionExplicit = true;
syncSelection(); assert.equal(selId, 6); assert.equal(opened, true);
close(); assert.equal(pendingWorkspace, 6);
''')

    def test_window_search_aligns_destination_and_waits_even_without_animation(self):
        self.run_scenario('''
selId = 1; reducedMotion = true;
const target = {address: '0xtarget', workspace: destination};
Hyprland.toplevels.values = [target]; pendingWindow = target.address;
close();
assert.equal(selId, 6); assert.equal(progress, 0); assert.equal(mapped, true);
assert.deepEqual(calls, [['window', '0xtarget']]);
Hyprland.activeToplevel = target;
monitor.activeWorkspace = destination; activeId = 6; syncSelection();
assert.equal(mapped, false); assert.equal(pendingWindow, '');
''')

    def test_disappearing_target_and_focus_timeout_do_not_trap_the_overlay(self):
        self.run_scenario('''
close(); progress = 0; settle();
assert.equal(mapped, true); assert.equal(exitTimeout.running, true);
finishClose(); // The actual recovery timer calls this if focus is unavailable.
assert.equal(mapped, false); assert.equal(pendingWorkspace, 0);
opened = true; mapped = true; progress = 1;
close(); Hyprland.workspaces.values = [origin]; progress = 0; settle();
assert.equal(mapped, false);
''')

    def test_handoff_to_launcher_or_alt_tab_does_not_reassert_old_selection(self):
        self.run_scenario('''
close(false); progress = 0; settle();
assert.equal(mapped, false); assert.deepEqual(calls, []);
''')


@unittest.skipUnless(shutil.which('node'), 'Node is required for QML interaction logic')
class ExistingAutonomyPolicy(unittest.TestCase):
    def run_script(self, script):
        result = subprocess.run(['node', '-e', script], capture_output=True,
                                text=True, timeout=10, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_auto_motion_preserves_autonomy_and_explicit_preference(self):
        shell = (SPATIAL / 'shell.qml').read_text()
        binding = re.search(r'^    readonly property bool reducedMotion: (.*?)'
                            r'(?=^    readonly property)', shell, re.MULTILINE | re.DOTALL)
        self.assertIsNotNone(binding)
        self.run_script('''
const assert = require('node:assert/strict');
const root = {poupanca: true};
const theme = {settings: {reduceMotion: false, animationSpeed: 1}};
function motion(motionPref) {return EXPRESSION;}
assert.equal(motion('auto'), true); // Existing autonomy profile.
assert.equal(motion(false), false); // An explicit preference still wins.
root.poupanca = false;
assert.equal(motion('auto'), false);
assert.equal(motion(true), true);
theme.settings.reduceMotion = true;
assert.equal(motion('auto'), true);
theme.settings.reduceMotion = false; theme.settings.animationSpeed = 0;
assert.equal(motion('auto'), true);
'''.replace('EXPRESSION', binding[1].strip()))

    def test_reduced_motion_does_not_wait_for_preview_readiness(self):
        shell = (SPATIAL / 'shell.qml').read_text()
        functions = '\n'.join(function(shell, name) for name in ('open', 'arm'))
        self.run_script('''
const assert = require('node:assert/strict');
for (const reducedMotion of [true, false]) {
    let opened = false, mapped = false, armed = false, progress = 0;
    let pendingWindow = 'old', pendingWorkspace = 9, lastAction = '';
    const statsItem = {}, animations = [], queued = [];
    const Hyprland = {refreshMonitors() {}, refreshWorkspaces() {}, refreshToplevels() {}};
    const anim = {stop() {}};
    const exitTimeout = {stop() {}};
    const armTimeout = {running: false, restart() {this.running = true;},
                        stop() {this.running = false;}};
    const Qt = {callLater(fn) {queued.push(fn);}};
    const Easing = {OutQuart: 1};
    function lua() {}
    function checkArm() {}
    function animate(...args) {animations.push(args);}
FUNCTIONS
    open();
    assert.equal(opened, true); assert.equal(mapped, true);
    assert.equal(pendingWindow, ''); assert.equal(pendingWorkspace, 0);
    if (reducedMotion) {
        assert.equal(armed, true); assert.equal(progress, 1);
        assert.equal(armTimeout.running, false); assert.equal(queued.length, 0);
        assert.equal(statsItem.armedBy, 'reduced-motion');
        assert.deepEqual(animations, []);
    } else {
        assert.equal(armed, false); assert.equal(progress, 0);
        assert.equal(armTimeout.running, true); assert.equal(queued.length, 1);
        arm(); // Normal mode still waits for readiness or timeout.
        assert.equal(statsItem.armedBy, 'ready');
        assert.deepEqual(animations, [[1, 400, Easing.OutQuart]]);
    }
    open(); // Reopening an already mapped overview has no extra work.
    assert.equal(queued.length, reducedMotion ? 0 : 1);
}
'''.replace('FUNCTIONS', functions))

    def test_autonomy_suppresses_existing_decorative_effects(self):
        bindings = {}
        for filename, pattern in (
                ('Card.qml', r'RectangularShadow \{.*?visible: ([^\n]+)'),
                ('OverviewWindow.qml', r'layer.enabled: ([^\n]+)'),
                ('WindowPreview.qml', r'RectangularShadow \{.*?visible: ([^\n]+)')):
            match = re.search(pattern, (SPATIAL / filename).read_text(), re.DOTALL)
            self.assertIsNotNone(match, filename)
            bindings[filename] = match[1].strip()
        self.run_script('''
const assert = require('node:assert/strict');
const controller = {poupanca: true, mapped: true};
const root = {p: 1, controller}, ov = {controller};
const pv = {controller, ipc: {fullscreen: false}};
function effects() {return [CARD, OVERVIEW, PREVIEW];}
assert.deepEqual(effects(), [false, false, false]);
controller.poupanca = false;
assert.deepEqual(effects(), [true, true, true]);
root.p = 0; controller.mapped = false; pv.ipc.fullscreen = true;
assert.deepEqual(effects(), [false, false, false]);
'''.replace('CARD', bindings['Card.qml'])
            .replace('OVERVIEW', bindings['OverviewWindow.qml'])
            .replace('PREVIEW', bindings['WindowPreview.qml']))


class CarouselExit(unittest.TestCase):
    @unittest.skipUnless(shutil.which('qs'), 'Native Qt animation probe is optional in CI')
    def test_exit_centers_destination_during_unfinished_carousel_animation(self):
        card = (SPATIAL / 'Card.qml').read_text()
        start = re.search(r'^    property real (?:carouselOffset|o):', card, re.MULTILINE).start()
        properties = card[start:card.index('    readonly property real a:', start)]
        template = '''import QtQuick
import Quickshell
ShellRoot {
    QtObject {
        id: state
        property bool opened: true
        property bool armed: true
        property bool reducedMotion: false
    }
    QtObject { id: selection; property int selIndex: 0 }
    Item {
        id: root
        property var controller: state
        property var view: selection
        property int slot: 1
        property bool present: true
PROPERTIES
    }
    Timer {
        interval: 50; running: true
        onTriggered: { selection.selIndex = 1; confirm.start(); }
    }
    Timer {
        id: confirm; interval: 40
        onTriggered: {
            const before = root.o;
            state.opened = false;
            console.warn("CAROUSEL_RESULT", JSON.stringify({before: before, after: root.o}));
            Qt.quit();
        }
    }
}
'''
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'shell.qml'
            path.write_text(template.replace('PROPERTIES', properties))
            result = subprocess.run(['qs', '--no-color', '-p', str(path)],
                                    env=dict(os.environ, QT_QPA_PLATFORM='offscreen'),
                                    capture_output=True, text=True, timeout=10, check=True)
        match = re.search(r'CAROUSEL_RESULT (\{[^\n]+\})', result.stdout + result.stderr)
        self.assertIsNotNone(match, result.stdout + result.stderr)
        values = json.loads(match[1])
        self.assertGreater(values['before'], 0)
        self.assertEqual(values['after'], 0)


if __name__ == '__main__':
    unittest.main()
