import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Services.Pipewire
import qs.Common
import qs.Services
import qs.Widgets
import qs.Modules.Plugins
import qs.Modules.ControlCenter.Details

// Keep the existing privacy indicator, including camera/screen-sharing warnings.
PluginComponent {
    id: root
    layerNamespacePlugin: "audio-privacy"
    property var attachments: []
    property var micIcons: []
    property int tab: 0
    property string message: ""
    property string requestedInput: ""
    property var inputPanel: null
    property int inputActions: 0

    readonly property var recordings: {
        const rows = [];
        for (const group of Pipewire.linkGroups.values) {
            const input = group.source;
            const stream = group.target;
            if (input?.audio && !input.isStream && !input.isSink && stream?.isStream && !stream.isSink
                    && !PrivacyService.looksLikeSystemVirtualMic(stream)) {
                if (!rows.some(r => r.input === input && r.stream === stream)) rows.push({input: input, stream: stream});
            }
        }
        return rows;
    }
    readonly property var microphones: {
        const inputs = [];
        for (const row of recordings) if (!inputs.includes(row.input)) inputs.push(row.input);
        return inputs.length ? inputs : (AudioService.source ? [AudioService.source] : []);
    }
    readonly property bool muted: microphones.length > 0 && microphones.every(m => !!m.audio?.muted)
    readonly property string selectedInput: AudioService.displayName(AudioService.source) || "Nenhuma entrada disponível"
    readonly property string selectedOutput: AudioService.displayName(AudioService.sink) || "Nenhuma saída disponível"
    readonly property string usedInputs: {
        const names = [];
        for (const row of recordings) {
            const name = AudioService.displayName(row.input) + " · " + AudioService.displayName(row.stream);
            if (!names.includes(name)) names.push(name);
        }
        return names.length ? names.join("\n") : "Nenhuma aplicação a captar áudio";
    }
    PwObjectTracker { objects: root.microphones }

    function toggleMicrophones() {
        const nextMuted = !muted;
        for (const input of microphones) if (input.audio) input.audio.muted = nextMuted;
    }
    function selectInput(name) {
        if (!name || route.running) return;
        requestedInput = name;
        message = "A trocar o microfone e a preservar a saída de som…";
        route.running = true;
    }
    function attachInputActions(item) {
        if (!item) return;
        if (item.itemAt !== undefined && item.model !== undefined && item.count !== undefined
                && !(item.data || []).some(child => child.objectName === "audio-input-watch"))
            inputWatch.createObject(item, {repeater: item});
        // Keep the native selector, pins, volume and layout. Intercept only its
        // device click, before DMS changes the default and Bluetooth profiles.
        if (item.modelData?.name && item.modelData?.audio && !item.modelData.isSink) {
            for (const area of item.children || []) {
                if (area.containsMouse === undefined || !(area.anchors?.rightMargin > 0)) continue;
                if ((area.children || []).some(child => child.objectName === "audio-input-action")) continue;
                inputAction.createObject(area, {deviceRow: item});
                inputActions++;
            }
        }
        for (const child of item.children || []) attachInputActions(child);
    }
    Component {
        id: inputWatch
        Connections {
            objectName: "audio-input-watch"
            required property var repeater
            target: repeater
            function onItemAdded(index, item) { Qt.callLater(() => root.attachInputActions(item)); }
        }
    }
    Component {
        id: inputAction
        MouseArea {
            objectName: "audio-input-action"
            required property var deviceRow
            anchors.fill: parent
            z: 10
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            // Keep intercepting while busy so the underlying native handler
            // cannot start a second, unsynchronised source/profile change.
            onClicked: root.selectInput(deviceRow.modelData?.name)
        }
    }
    function openAudio(indicator) {
        const widget = indicator || attachments[0]?.widget;
        if (!widget || !widget.parentScreen) return false;
        if (widget.positionPopout) {
            if (!widget.positionPopout(audioPopup)) return false;
        } else {
            const screen = widget.parentScreen;
            const edge = widget.axis?.edge;
            const position = edge === "left" ? 2 : (edge === "right" ? 3 : (edge === "bottom" ? 1 : 0));
            const point = widget.visualContent.mapToItem(null, 0, 0);
            const pos = SettingsData.getPopupTriggerPosition(point, screen, widget.barThickness, widget.visualWidth, widget.barSpacing, position, widget.barConfig);
            audioPopup.setTriggerPosition(pos.x, pos.y, pos.width, widget.section, screen, position, widget.barThickness, widget.barSpacing, widget.barConfig);
        }
        message = "";
        audioPopup.toggle();
        return true;
    }
    function connectIndicator(widget) {
        if (!widget || attachments.some(a => a.widget === widget)) return;
        const connection = indicatorConnection.createObject(root, {indicator: widget});
        attachments.push({widget: widget, connection: connection});
        attachments = attachments.slice();
        adjustMicIcons(widget);
    }
    function adjustMicIcons(item) {
        if ((item.name === "mic" || item.name === "mic_off") && !micIcons.includes(item)) {
            item.name = Qt.binding(() => !root.microphones.length || root.muted ? "mic_off" : "mic");
            micIcons.push(item);
        }
        for (const child of item.children || []) adjustMicIcons(child);
        if (item.item) adjustMicIcons(item.item);
    }
    function scan(item, seen) {
        if (!item || typeof item !== "object" || seen.has(item)) return;
        seen.add(item);
        if (item.showMicIcon !== undefined && item.hasActivePrivacy !== undefined && item.activeCount !== undefined)
            connectIndicator(item);
        for (const name of ["children", "data"]) {
            const list = item[name];
            if (list && typeof list !== "function" && typeof list.length === "number")
                for (let i = 0; i < list.length; ++i) scan(list[i], seen);
        }
        for (const child of [item.item, item.contentItem]) scan(child, seen);
    }
    Component {
        id: indicatorConnection
        Connections {
            property var indicator: null
            target: indicator
            function onClicked() { root.openAudio(indicator); }
            function onRightClicked() { root.toggleMicrophones(); }
        }
    }
    Timer {
        interval: 1500
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: {
            root.attachments = root.attachments.filter(a => !!a.widget);
            root.micIcons = root.micIcons.filter(icon => !!icon);
            for (const window of KeyboardFocus.barWindows) root.scan(window.contentItem, new Set());
            for (const attachment of root.attachments) root.adjustMicIcons(attachment.widget);
            root.attachInputActions(root.inputPanel);
        }
    }
    Process {
        id: route
        command: [Quickshell.env("HOME") + "/.local/bin/audio-barra", root.requestedInput]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const result = JSON.parse(text);
                    root.message = result.error || result.warning || "Microfone selecionado. Saída de som preservada.";
                } catch (e) { root.message = "Não foi possível aplicar a entrada."; }
            }
        }
    }
    IpcHandler {
        target: "audio-privacy"
        function open(): string { return root.openAudio(null) ? "ok" : "Indicador de áudio indisponível"; }
        function close(): string { audioPopup.close(); return "ok"; }
        function view(section: string): string { root.tab = section === "output" ? 1 : 0; return "ok"; }
        function select(name: string): string { root.selectInput(name); return "ok"; }
        function status(): string {
            return JSON.stringify({indicators: root.attachments.length, micIcons: root.micIcons.length, selectedInput: root.selectedInput,
                selectedOutput: root.selectedOutput, view: root.tab === 1 ? "output" : "input",
                usedInputs: root.usedInputs, muted: root.muted, recordings: root.recordings.length,
                visible: audioPopup.shouldBeVisible, busy: route.running, inputActions: root.inputActions, message: root.message});
        }
    }
    PluginPopout {
        id: audioPopup
        contentWidth: 570
        pluginContent: Component {
            Item {
                implicitHeight: 600
                Column {
                    id: summary
                    width: parent.width
                    spacing: Theme.spacingS
                    StyledText { text: "Microfone e áudio"; font.pixelSize: Theme.fontSizeLarge; color: Theme.surfaceText }
                    StyledText {
                        width: parent.width
                        text: (root.muted && root.recordings.length ? "Em uso (silenciado): " : "Em uso: ") + root.usedInputs
                        wrapMode: Text.Wrap
                        color: Theme.surfaceText
                    }
                    StyledText {
                        width: parent.width
                        text: root.tab === 1 ? "Saída selecionada: " + root.selectedOutput : "Entrada selecionada: " + root.selectedInput
                        wrapMode: Text.Wrap
                        font.pixelSize: Theme.fontSizeSmall
                        color: Theme.surfaceVariantText
                    }
                    Row {
                        spacing: Theme.spacingS
                        DankButton {
                            text: root.muted ? "Reativar microfone" : (root.recordings.length ? "Silenciar microfone em uso" : "Silenciar microfone")
                            iconName: root.muted ? "mic" : "mic_off"
                            enabled: root.microphones.length > 0
                            onClicked: root.toggleMicrophones()
                        }
                        DankButton {
                            text: "Aplicar entrada às apps"
                            enabled: !!AudioService.source && !route.running
                            onClicked: root.selectInput(AudioService.source.name)
                        }
                    }
                    StyledText {
                        width: parent.width
                        visible: !!root.message
                        text: root.message
                        wrapMode: Text.Wrap
                        color: Theme.surfaceVariantText
                        font.pixelSize: Theme.fontSizeSmall
                    }
                    DankButtonGroup {
                        width: parent.width
                        selectionMode: "single"
                        model: ["Microfones", "Saída de som"]
                        currentIndex: root.tab
                        enabled: !route.running
                        onSelectionChanged: (index, selected) => { if (selected) root.tab = index; }
                    }
                    StyledText {
                        width: parent.width
                        text: "Botão direito no indicador: silenciar ou reativar"
                        color: Theme.surfaceVariantText
                        font.pixelSize: Theme.fontSizeSmall
                    }
                }
                Loader {
                    anchors.top: summary.bottom
                    anchors.topMargin: Theme.spacingS
                    anchors.bottom: parent.bottom
                    width: parent.width
                    enabled: !route.running
                    sourceComponent: root.tab === 0 ? inputs : outputs
                    onLoaded: {
                        root.inputPanel = root.tab === 0 ? item : null;
                        root.inputActions = 0;
                        Qt.callLater(() => root.attachInputActions(root.inputPanel));
                    }
                    Component.onDestruction: root.inputPanel = null
                }
                Component { id: inputs; AudioInputDetail {} }
                Component { id: outputs; AudioOutputDetail {} }
            }
        }
    }
    Component.onDestruction: {
        for (const attachment of attachments) if (attachment.connection) attachment.connection.destroy();
        for (const icon of micIcons) if (icon) icon.name = Qt.binding(() => {
            const audio = AudioService.source?.audio;
            return !audio || audio.muted || audio.volume === 0 ? "mic_off" : "mic";
        });
    }
}
