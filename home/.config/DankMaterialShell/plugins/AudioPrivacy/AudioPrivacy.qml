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
    function openAudio(indicator) {
        const widget = indicator || attachments[0]?.widget;
        if (!widget) return;
        const screen = widget.parentScreen;
        const edge = widget.axis?.edge;
        const position = edge === "left" ? 2 : (edge === "right" ? 3 : (edge === "bottom" ? 1 : 0));
        const point = widget.visualContent.mapToItem(null, 0, 0);
        const pos = SettingsData.getPopupTriggerPosition(point, screen, widget.barThickness, widget.visualWidth, widget.barSpacing, position, widget.barConfig);
        audioPopup.setTriggerPosition(pos.x, pos.y, pos.width, widget.section, screen, position, widget.barThickness, widget.barSpacing, widget.barConfig);
        message = "";
        audioPopup.toggle();
    }
    function connectIndicator(widget) {
        if (attachments.some(a => a.widget === widget)) return;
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
            for (const window of KeyboardFocus.barWindows) root.scan(window.contentItem, new Set());
            for (const attachment of root.attachments) root.adjustMicIcons(attachment.widget);
        }
    }
    Process {
        id: route
        command: [Quickshell.env("HOME") + "/.local/bin/audio-barra", AudioService.source?.name || ""]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const result = JSON.parse(text);
                    root.message = result.error || (result.moved ? "Entrada aplicada às aplicações em uso." : "As aplicações já usam esta entrada.");
                } catch (e) { root.message = "Não foi possível aplicar a entrada."; }
            }
        }
    }
    IpcHandler {
        target: "audio-privacy"
        function open(): string { root.openAudio(null); return "ok"; }
        function close(): string { audioPopup.close(); return "ok"; }
        function view(section: string): string { root.tab = section === "output" ? 1 : 0; return "ok"; }
        function status(): string {
            return JSON.stringify({indicators: root.attachments.length, micIcons: root.micIcons.length, selectedInput: root.selectedInput,
                usedInputs: root.usedInputs, muted: root.muted, recordings: root.recordings.length,
                visible: audioPopup.shouldBeVisible});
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
                        text: "Entrada selecionada: " + root.selectedInput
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
                            onClicked: route.running = true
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
                    sourceComponent: root.tab === 0 ? inputs : outputs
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
