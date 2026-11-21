#!/usr/bin/env python3
"""Apply reviewed DMS UI fixes in a cache copy, preserving the packaged files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

SOURCE = Path('/usr/share/quickshell/dms')
WIDGET = Path('Modules/DankBar/WidgetHost.qml')
EDITOR = Path('Modules/Settings/WidgetsTab.qml')
OLD = '''    Binding {
        target: root.item
        when: root.item && !root.widgetEnabled
        property: "visible"
        value: false
        restoreMode: Binding.RestoreBinding
    }

'''
NEW = '''    // sysworkspace: the section delegate already hides disabled widgets.
    // Binding the child too can capture inherited false and keep it hidden on re-enable.
'''
EDITOR_OLD = '''                        sourceComponent: IslandHomeLayoutEditor {
                            settingKey: ""
                        }'''
EDITOR_NEW = EDITOR_OLD.replace('                            settingKey:',
                               '                            barId: widgetsTab.selectedBarId\n                            settingKey:')
WORKSPACES = Path('Widgets/WorkspaceSwitcherModel.qml')
SLOT_OLD = '''        if (slot.ws !== ws)
            slot.ws = ws;'''
SLOT_NEW = '''        // Do not read/write slot.ws while evaluating workspaceList: doing so
        // makes the list depend on the records it replaces (QML binding loop).
        Qt.callLater(function() {
            if (slot.ws !== ws)
                slot.ws = ws;
        });'''
ICONS = Path('Services/IconThemeService.qml')
ICON_OLD = '''    function _rebuild() {
        if (!_initialized || _probing)'''
ICON_NEW = '''    function _rebuild() {
        // QS_ICON_THEME selects Qt's native icon provider for this session.
        // Avoid streaming every inherited theme file through the GUI thread.
        if (Quickshell.env("QS_ICON_THEME")) {
            _publishIndex(managedTheme, Object.create(null));
            return;
        }
        if (!_initialized || _probing)'''
KEYBINDS = Path('Modals/KeybindsContent.qml')
KEY_HEIGHT = 'implicitHeight: Math.max(Theme.menuItemHeight, keycapsCol.implicitHeight + Theme.spacingS * 2)'
KEY_HEIGHT_NEW = 'implicitHeight: Math.max(Theme.menuItemHeight, keycapsCol.implicitHeight + Theme.spacingS * 2, keybindDescription.implicitHeight + Theme.spacingS * 2)'
KEY_LABEL = '''                // Description / Action (Leading)
                StyledText {
                    Layout.fillWidth: true'''
KEY_LABEL_NEW = KEY_LABEL.replace('                    Layout.fillWidth:',
                                  '                    id: keybindDescription\n                    Layout.fillWidth:')
KEY_WRAP = '''                    elide: Text.ElideRight
                    wrapMode: Text.NoWrap'''
KEY_WRAP_NEW = '''                    elide: Text.ElideNone
                    wrapMode: Text.Wrap'''
PRIVACY_FACTORY = Path('Modules/SurfaceWidgets/SurfaceWidgetFactory.qml')
PRIVACY_OLD = '''        PrivacyIndicator {
            widgetThickness: surfaceContext.widgetThickness
            section: root.getWidgetSection(parent) || "right"
            parentScreen: surfaceContext.screen
        }'''
PRIVACY_HOOK = '''            // Register this exact widget when either side is created/reloaded.
            readonly property var audioPrivacyExtension: PluginService.pluginDaemonInstances.audioPrivacy ?? null
            function registerAudioPrivacy() {
                if (audioPrivacyExtension)
                    audioPrivacyExtension.connectIndicator(sysworkspacePrivacyIndicator);
            }
            onAudioPrivacyExtensionChanged: Qt.callLater(registerAudioPrivacy)
            Component.onCompleted: Qt.callLater(registerAudioPrivacy)'''
PRIVACY_NEW = PRIVACY_OLD.replace('        PrivacyIndicator {',
                                  '        PrivacyIndicator {\n            id: sysworkspacePrivacyIndicator\n' + PRIVACY_HOOK)

AUDIO_INPUT = Path('Modules/ControlCenter/Details/AudioInputDetail.qml')
AUDIO_PROPERTY = '    readonly property string title: I18n.tr("Audio Input")'
AUDIO_PROPERTY_NEW = AUDIO_PROPERTY + '\n    property var inputSelectionHandler: null'
AUDIO_SELECT = '                                AudioService.setDefaultSourceByName(modelData.name);'
AUDIO_SELECT_NEW = '''                                if (root.inputSelectionHandler)
                                    root.inputSelectionHandler(modelData.name);
                                else
                                    AudioService.setDefaultSourceByName(modelData.name);'''


def patched_audio_input(text):
    status = 'already-patched'
    for old, new in [(AUDIO_PROPERTY, AUDIO_PROPERTY_NEW), (AUDIO_SELECT, AUDIO_SELECT_NEW)]:
        # The property marker is intentionally retained in the replacement.
        if new in text:
            continue
        text, status = replace_reviewed(text, old, new, 'audio input selection')
    return text, status


def replace_reviewed(text, old, new, name):
    if text.count(new) == 1 and old not in text:
        return text, 'already-patched'
    if text.count(old) != 1:
        raise ValueError(f'{name} changed; review the DMS 2 fix')
    return text.replace(old, new, 1), 'patched'


def patched_icons(text):
    return replace_reviewed(text, ICON_OLD, ICON_NEW, 'IconThemeService')


def patched_privacy_factory(text):
    return replace_reviewed(text, PRIVACY_OLD, PRIVACY_NEW, 'privacy indicator factory')


def patched_keybinds(text):
    status = 'already-patched'
    for old, new in [(KEY_HEIGHT, KEY_HEIGHT_NEW), (KEY_LABEL, KEY_LABEL_NEW),
                     (KEY_WRAP, KEY_WRAP_NEW)]:
        text, result = replace_reviewed(text, old, new, 'KeybindsContent')
        if result == 'patched':
            status = result
    return text, status


def patched_workspaces(text):
    if text.count(SLOT_NEW) == 1:
        return text, 'already-patched'
    if text.count(SLOT_OLD) != 1:
        raise ValueError('WorkspaceSwitcherModel changed; review the slot update fix')
    return text.replace(SLOT_OLD, SLOT_NEW, 1), 'patched'


def patched_widget(text):
    if text.count(NEW) == 1 and OLD not in text:
        return text, 'already-patched'
    if text.count(OLD) != 1:
        raise ValueError('WidgetHost changed; review the visibility fix for this DMS version')
    return text.replace(OLD, NEW, 1), 'patched'


def patched_editor(text):
    if text.count(EDITOR_NEW) == 1 and EDITOR_OLD not in text:
        return text, 'upstream-fixed'
    if text.count(EDITOR_OLD) != 1:
        raise ValueError('WidgetsTab changed; review the Island editor barId fix for this DMS version')
    return text.replace(EDITOR_OLD, EDITOR_NEW, 1), 'patched'


def fixes(source):
    if (source / WORKSPACES).is_file():
        # DMS 2 moved the bar/editor. The 1.6 patches must not disable 2.x fixes.
        return {WORKSPACES: patched_workspaces((source / WORKSPACES).read_text()),
                ICONS: patched_icons((source / ICONS).read_text()),
                KEYBINDS: patched_keybinds((source / KEYBINDS).read_text()),
                PRIVACY_FACTORY: patched_privacy_factory((source / PRIVACY_FACTORY).read_text()),
                AUDIO_INPUT: patched_audio_input((source / AUDIO_INPUT).read_text())}
    return {WIDGET: patched_widget((source / WIDGET).read_text()),
            EDITOR: patched_editor((source / EDITOR).read_text())}


def prepare(source, cache):
    """Content keyed copies also refresh when an unrelated packaged QML file changes."""
    patched = fixes(source)
    fingerprint = hashlib.sha256()
    for text, _ in patched.values():
        fingerprint.update(text.encode())
    for path in sorted(source.rglob('*')):
        if path.is_file():
            fingerprint.update(str(path.relative_to(source)).encode())
            fingerprint.update(path.read_bytes())
    target = cache / fingerprint.hexdigest()[:20]
    if not (target / 'shell.qml').is_file():
        cache.mkdir(parents=True, exist_ok=True, mode=0o700)
        with tempfile.TemporaryDirectory(dir=cache, prefix='.build-') as temp:
            staged = Path(temp) / 'shell'
            shutil.copytree(source, staged)
            for relative, (text, _) in patched.items():
                (staged / relative).write_text(text)
            # Only the user service starts this helper; concurrent starts can share a copy.
            if not target.exists():
                staged.rename(target)
    return target, {str(path): status for path, (_, status) in patched.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='validate the patch without starting DMS')
    args = parser.parse_args()
    try:
        patched = fixes(SOURCE)
        if args.check:
            print(json.dumps({'fixes': {str(path): status for path, (_, status) in patched.items()}, 'source': str(SOURCE)}))
            return 0
        cache = Path(os.environ.get('XDG_CACHE_HOME', Path.home() / '.cache')) / 'DankMaterialShell/sysworkspace'
        target, _ = prepare(SOURCE, cache)
    except (OSError, ValueError) as error:
        print(f'DMS local UI fix unavailable: {error}', file=sys.stderr)
        if args.check:
            return 1
        # Keep the desktop available after an unsupported package update.
        os.execv('/usr/bin/dms', ['dms', 'run', '--session'])
    os.execv('/usr/bin/dms', ['dms', '--config', str(target), 'run', '--session'])


if __name__ == '__main__':
    raise SystemExit(main())
