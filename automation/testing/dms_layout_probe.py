"""Exercise installed DMS layout functions in an offscreen, isolated Qt process.

Only the selected package functions and public blur library run. IO/reload,
compositor/settings, theme and capability names are synthetic. Shell never runs.
"""
import hashlib
import json
from pathlib import Path
import re
import subprocess

import manage
from workstation_core import dms_layout
from workstation_core.paths import safe_path
from workstation_core.sources import regular_source

SOURCE = Path('/usr/share/quickshell/dms/Services/HyprlandService.qml')
BLUR_SOURCE = Path('/usr/share/quickshell/dms/Common/BlurStrength.js')
FUNCTIONS = ('loadLayoutXrayState', 'generateLayoutConfig', 'doGenerateLayoutConfig',
             'setLayoutXray', 'setLayoutBarXray')
HELPERS = ('hyprSupports', 'luaString', 'luaTable', 'blurLines', 'decorationLines',
           'groupbarLines', 'tilingLayoutLines')
TARGET = '.config/hypr/dms/layout.lua'


def functions(text):
    selected = []
    for name in (*FUNCTIONS, *HELPERS):
        matches = re.findall(r'(?ms)^    function ' + name + r'\([^)]*\) \{.*?^    \}', text)
        if name in HELPERS and not matches:
            continue
        if len(matches) != 1:
            raise ValueError('Installed DMS layout function changed or is ambiguous: ' + name)
        selected.append(matches[0])
    return '\n'.join(selected)


def program(native_functions, content, settings, choices=None):
    if choices is not None and (set(choices) != set(dms_layout.INPUT_FIELDS)
                               or any(type(value) is not bool for value in choices.values())):
        raise ValueError('The native layout fixture requires exactly two boolean choices')
    return '''import QtQuick
import Quickshell
import "file:///usr/share/quickshell/dms/Common/BlurStrength.js" as BlurStrength
ShellRoot {
    Timer {
        running: true
        interval: 1
        onTriggered: {
        try {
        const SettingsData = ''' + json.dumps(settings) + ''';
        const Theme = {windowRadius: SettingsData.fixtureWindowRadius};
        SettingsData.getPrimaryBarConfig = () => ({spacing: SettingsData.fixtureSpacing});
        const input = ''' + json.dumps(content) + ''';
        const choices = ''' + json.dumps(choices) + ''';
        const CompositorService = {isHyprland: true};
        const StandardPaths = {ConfigLocation: 0, writableLocation: () => "/work/account/.config"};
        const Paths = {strip: value => value};
        const hyprDmsDir = "/work/account/.config/hypr/dms";
        const layoutPath = hyprDmsDir + "/layout.lua";
        const log = {warn: () => {}, info: () => {}};
        let layoutGenerationRunning = false, layoutGenerationPending = false;
        let _layoutXrayLoading = false, _layoutXrayLoaded = false;
        let layoutXrayEnabled = false, layoutBarXrayEnabled = true;
        let _layoutRequestRevision = 1, _frameTransitionRevision = 0, _layoutAppliedRevision = 0;
        const luaConfigStatusLoading = false, luaConfigStatusReady = true;
        let content = "", writes = 0, reloads = 0;
        const canWriteLuaConfig = () => true;
        const hyprOptionsReady = true, hyprOptionNames = SettingsData.fixtureHyprOptions || {};
        const loadHyprOptionNames = () => { throw new Error("No compositor option lookup in this fixture"); };
        const reloadConfig = callback => { reloads++; callback(true); };
        const layoutGenerationAction = {schedule: () => doGenerateLayoutConfig()};
        const Proc = {runCommand: (id, argv, callback) => {
            if (id === "hypr-read-layout-xray") {
                callback(input, 0);
                return;
            }
            if (id !== "hypr-write-layout" || argv[0] !== "sh" || argv[1] !== "-c")
                throw new Error("Unexpected native command; none was executed");
            const marker = "<< 'EOF'\\n";
            const offset = argv[2].indexOf(marker);
            if (offset < 0 || !argv[2].endsWith("EOF"))
                throw new Error("Native layout serialization changed");
            content = argv[2].slice(offset + marker.length, -3);
            writes++;
            callback("", 0);
        }};
''' + native_functions + '''
        loadLayoutXrayState();
        const loaded = {xray: layoutXrayEnabled, bar_xray: layoutBarXrayEnabled};
        if (choices !== null) {
            setLayoutXray(choices.xray);
            setLayoutBarXray(choices.bar_xray);
        }
        doGenerateLayoutConfig();
        console.warn("SYSWORKSPACE_LAYOUT_RESULT", JSON.stringify({loaded, content, writes, reloads}));
        Qt.quit();
        } catch (error) {
            console.warn("SYSWORKSPACE_LAYOUT_ERROR", String(error));
            Qt.quit();
        }
        }
    }
}
'''


def command(directory, sandbox):
    return sandbox(directory) + ['--perms', '0700', '--dir', '/tmp/runtime',
        '--setenv', 'QT_QPA_PLATFORM', 'offscreen', '--setenv', 'LANG', 'C.UTF-8',
        '/usr/bin/qs', '--no-color', '-p', '/work/layout-probe.qml']


def native_probe(directory, content, settings, sandbox, choices=None):
    if not SOURCE.is_file() or SOURCE.is_symlink():
        raise ValueError('Installed public DMS layout source unavailable')
    text = SOURCE.read_text()
    script = safe_path(directory, 'layout-probe.qml')
    manage.atomic_file(script, program(functions(text), content, settings, choices).encode(), 0o600)
    try:
        result = subprocess.run(command(directory, sandbox), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired as error:
        details = error.stderr or ''
        if isinstance(details, bytes):
            details = details.decode(errors='replace')
        raise ValueError('Native layout Qt fixture timed out; ' + details[-2500:]) from None
    if result.returncode:
        raise ValueError('Isolated native layout probe failed: ' + str(result.returncode) + '; ' + result.stderr[-2000:])
    rows = [line.split('SYSWORKSPACE_LAYOUT_RESULT ', 1)[1]
            for line in (result.stdout + result.stderr).splitlines() if 'SYSWORKSPACE_LAYOUT_RESULT ' in line]
    if len(rows) != 1:
        raise ValueError('Native layout fixture did not produce exactly one result; '
                         + (result.stdout + result.stderr)[-2000:])
    data = json.loads(rows[0])
    expected = choices if choices is not None else dms_layout.parse(content)['state']
    if (data['loaded'] != dms_layout.parse(content)['state'] or not data['writes']
            or data['writes'] != data['reloads'] or dms_layout.parse(data['content'])['state'] != expected):
        raise ValueError('Native layout input/generation roundtrip failed')
    data['native_module_sha256'] = hashlib.sha256(text.encode()).hexdigest()
    return data


def feature_settings():
    """Synthetic inputs covering the reviewed native formatter's optional fields."""
    base = dict(fixtureWindowRadius=21, fixtureSpacing=5, hyprlandLayoutGapsOverride=-1,
        hyprlandLayoutGapsOutOverride=-1, hyprlandLayoutBorderSize=2, hyprlandResizeOnBorder=True,
        frameEnabled=True, frameMode='separate', dankIslandEnabled=True,
        hyprlandWindowOpacity=100, hyprlandBorderGrabArea=15, hyprlandTilingLayout='',
        hyprlandBlurVariant='kawase', blurStrength=48, hyprlandGroupbarMiddleClickClose=True)
    yield 'blur-size', dict(base, blurStrength=12), ['\t\t\tsize = 6,'], ['\t\t\tpasses =']
    yield 'blur-passes', base, ['\t\t\tpasses = 2,'], ['\t\t\tsize =']
    full = dict(base, blurStrength=96, hyprlandWindowOpacity=83, hyprlandBorderGrabArea=20,
        hyprlandGlowEnabled=True, hyprlandGlowRange=5, hyprlandGlowRenderPower=2.5,
        hyprlandWobbleEnabled=True, hyprlandWobbleIntensity=70, hyprlandWobbleStiffness=180,
        hyprlandMotionBlurEnabled=True, hyprlandMotionBlurSamples=4,
        hyprlandGroupbarBlur=True, hyprlandGroupbarTextPadding=3,
        hyprlandGroupbarMiddleClickClose=False, hyprlandGroupbarDisableWhenOnly=True,
        hyprlandDwindlePreserveSplit=True, hyprlandDwindleSmartSplit=False, hyprlandDwindleForceSplit=2,
        hyprlandMasterOrientation='center', hyprlandMasterNewStatus='inherit',
        hyprlandMasterNewOnTop=True, hyprlandMasterSize=60,
        hyprlandScrollingDirection='down', hyprlandScrollingColumnWidth=65,
        hyprlandScrollingFullscreenOneColumn=True, hyprlandScrollingFollowFocus=False,
        hyprlandBlurRippleStrength=2.5, hyprlandBlurWaterStrength=3,
        hyprlandBlurAcrylicClarity=60, hyprlandBlurAuroraIntensity=75, hyprlandBlurAuroraSpeed=3.5,
        hyprlandBlurHazeIntensity=70, hyprlandBlurHazeIridescence=50,
        fixtureHyprOptions={name: True for name in (
            'decoration:blur:variant', 'decoration:glow:enabled', 'decoration:wobble:enabled',
            'decoration:motion_blur:enabled', 'group:groupbar:blur', 'group:groupbar:text_padding',
            'group:groupbar:middle_click_close', 'group:groupbar:disable_when_only')})
    common = ['extend_border_grab_area = 20,', 'active_opacity = 0.83,', 'inactive_opacity = 0.83,',
              'glow = {', 'wobble = {', 'motion_blur = {', 'groupbar = {', 'text_padding = 3,']
    for tiling in ('dwindle', 'master', 'scrolling'):
        yield tiling, dict(full, hyprlandTilingLayout=tiling), [*common, '\t' + tiling + ' = {'], []
    for variant in ('ripple', 'water', 'acrylic', 'aurora', 'haze'):
        yield variant, dict(full, hyprlandBlurVariant=variant), [*common, 'variant = "' + variant + '",', variant + ' = {'], []
    yield 'capabilities-off', dict(full, fixtureHyprOptions={}, hyprlandBlurVariant='aurora'), ['passes = 3,'], [
        'variant =', 'glow = {', 'wobble = {', 'motion_blur = {', 'groupbar = {']


def exercise_features(directory, content, sandbox):
    cases = []
    for name, settings, required, forbidden in feature_settings():
        workspace = directory / ('feature-' + name)
        workspace.mkdir()
        result = native_probe(workspace, content, settings, sandbox)
        output = result['content']
        if any(marker not in output for marker in required) or any(marker in output for marker in forbidden):
            raise ValueError('Native formatter did not exercise required geometry: ' + name)
        parsed = dms_layout.parse(output)
        flipped = dict(xray=not parsed['state']['xray'], bar_xray=not parsed['state']['bar_xray'])
        fallback = dms_layout.with_state(dms_layout.parse(content), flipped)
        merged = dms_layout.merge(output, fallback)
        captured = dms_layout.capture(output, fallback)
        if (dms_layout.parse(merged)['prefix'] != parsed['prefix']
                or dms_layout.parse(merged)['state'] != flipped
                or dms_layout.parse(captured)['prefix'] != dms_layout.parse(content)['prefix']):
            raise ValueError('Geometry changed or was captured as desired state: ' + name)
        cases.append(dict(name=name, native_output_recognized=True,
                          merge_preserved_geometry=True, capture_preserved_initial_fallback=True))
    return cases


def exercise_layout(directory, fixture, sandbox):
    if not BLUR_SOURCE.is_file() or BLUR_SOURCE.is_symlink():
        raise ValueError('Installed public Dux blur library unavailable')
    entries, hashes, cli, _execute = fixture(directory)
    entry = next(row for row in entries if row['target'] == TARGET)
    if entry.get('dms_layout_state') is not True or entry.get('capture') is not True:
        raise ValueError('Layout exercise requires the reviewed two-input fragment')
    hashes['automation/testing/dms_layout_probe.py'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    source = regular_source(directory / 'repository', entry['source'])
    fallback = dms_layout.parse(source.read_text())['prefix']
    fallback_radius = int(re.search(r'rounding = ([0-9]+),', fallback)[1])
    cases = []
    for index, (xray, bar) in enumerate(((False, False), (False, True), (True, False), (True, True))):
        choices = dict(xray=xray, bar_xray=bar)
        writer = directory / ('writer-' + str(index))
        writer.mkdir()
        home = writer / 'account'
        cli('apply', home)
        settings = dict(fixtureWindowRadius=fallback_radius + 10 + index, fixtureSpacing=11 + index,
                        hyprlandLayoutGapsOverride=-1, hyprlandLayoutGapsOutOverride=-1,
                        hyprlandLayoutRadiusOverride=-1, hyprlandLayoutBorderSize=-1,
                        hyprlandResizeOnBorder=True, frameEnabled=True, frameMode='separate', dankIslandEnabled=True,
                        hyprlandWindowOpacity=100, hyprlandBorderGrabArea=15, hyprlandTilingLayout='',
                        hyprlandBlurVariant='kawase', blurStrength=0, hyprlandGroupbarMiddleClickClose=True)
        target = safe_path(home, TARGET)
        edited = native_probe(writer, target.read_text(), settings, sandbox, choices)
        # Model only Proc's file write, from the actual native function output.
        # Its shell/reload requests were intercepted, never executed.
        manage.atomic_file(safe_path(home, TARGET), edited['content'].encode(), 0o644)
        cli('capture', home, ['--target', TARGET, '--write'])
        captured = source.read_text()
        if dms_layout.parse(captured)['prefix'] != fallback or dms_layout.parse(captured)['state'] != choices:
            raise ValueError('Capture adopted generated geometry or lost the xray preference')
        rebuilt = directory / ('rebuilt-' + str(index))
        account = rebuilt / 'account'
        cli('apply', account)
        settings.update(fixtureWindowRadius=fallback_radius + 20 + index, hyprlandLayoutGapsOverride=-2,
                        frameMode='connected', dankIslandEnabled=False)
        output = native_probe(rebuilt, safe_path(account, TARGET).read_text(), settings, sandbox)
        if output['loaded'] != choices or dms_layout.parse(output['content'])['prefix'] == fallback:
            raise ValueError('Native rebuild failed to load captured inputs or vary generated geometry')
        manage.atomic_file(safe_path(account, TARGET), output['content'].encode(), 0o644)
        before = manage.state(safe_path(account, TARGET))
        journals = list(safe_path(account, '.local/state/hyprland-setup/backups').iterdir())
        backup, = journals
        cli('apply', account)
        if manage.state(safe_path(account, TARGET)) != before or list(
                safe_path(account, '.local/state/hyprland-setup/backups').iterdir()) != journals:
            raise ValueError('Reapply replaced generated geometry or dynamic layer targets')
        try:
            cli('rollback', account, ['--backup', str(backup)])
        except ValueError as error:
            if 'Changed after installation' not in str(error):
                raise
        else:
            raise ValueError('Rollback discarded a later native layout generation')
        cli('rollback', account, ['--backup', str(backup), '--force'])
        if safe_path(account, TARGET).exists():
            raise ValueError('Explicit fixture rollback did not restore initial absence')
        edited_layers = set(dms_layout.parse(edited['content'])['layers']) - {'.*'}
        rebuilt_layers = set(dms_layout.parse(output['content'])['layers']) - {'.*'}
        if bar and (edited_layers != {'bar', 'dankisland', 'frame'} or rebuilt_layers != {'bar'}):
            raise ValueError('Native frame/island targets did not track their synthetic context')
        cases.append(dict(inputs=choices, capture_preserved_fallback=True, rebuild_loaded_inputs=True,
                          reapply_preserved_generation=True, default_rollback_protected_generation=True,
                          explicit_fixture_force_restored_absence=True))
    feature_cases = exercise_features(directory, source.read_text(), sandbox)
    return dict(passed=True, source_hashes=hashes, native_module_sha256=edited['native_module_sha256'],
        native_blur_sha256=hashlib.sha256(BLUR_SOURCE.read_bytes()).hexdigest(), feature_cases=feature_cases,
        cases=cases, native_functions=list(FUNCTIONS), native_generator_functions_exercised=True,
        proc_and_reload_intercepted=True, generated_shell_never_executed=True,
        native_configuration_changed=False, full_dms_service_started=False,
        graphical_session_proven=False, full_session_rebuild_proven=False)
