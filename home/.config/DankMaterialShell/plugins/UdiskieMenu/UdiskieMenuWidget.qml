import QtQuick
import Quickshell
import Quickshell.Io
import qs.Common
import qs.Widgets
import qs.Modules.Plugins

PluginComponent {
    id: root

    readonly property string helper: Quickshell.env("HOME") + "/.local/bin/dispositivos-barra"
    property var inventory: ({storage: [], usb: []})
    property string error: ""
    property bool panelOpen: false
    property bool showUsb: false
    readonly property var disks: inventory.storage.filter(d => !d.empty)
    readonly property var readers: inventory.storage.filter(d => d.empty)
    popoutWidth: 540

    function refresh() {
        if (!read.running) read.running = true;
    }
    function size(bytes) {
        if (!bytes) return "0 B";
        const units = ["B", "KB", "MB", "GB", "TB"];
        const n = Math.min(4, Math.floor(Math.log(bytes) / Math.log(1000)));
        return (bytes / Math.pow(1000, n)).toLocaleString(Qt.locale(), "f", n > 1 ? 1 : 0) + " " + units[n];
    }
    function action(verb, device) {
        if (operation.running) return;
        error = "";
        operation.command = [helper, verb, device];
        operation.running = true;
    }
    Process {
        id: read
        command: [root.helper, "list"]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const data = JSON.parse(text);
                    if (data.error) root.error = data.error;
                    if (!data.error) root.inventory = data;
                } catch (e) { root.error = "Não foi possível atualizar os dispositivos."; }
            }
        }
    }
    Process {
        id: operation
        stdout: StdioCollector {
            onStreamFinished: {
                try { root.error = JSON.parse(text).error || ""; }
                catch (e) { root.error = "Não foi possível concluir a operação."; }
            }
        }
        onExited: root.refresh()
    }
    Timer {
        interval: 5000
        repeat: true
        running: root.panelOpen && !operation.running
        onTriggered: root.refresh()
    }
    IpcHandler {
        target: "dispositivos-barra"
        function open(): string { root.triggerPopout(); return "ok"; }
        function status(): string { return JSON.stringify({disks: root.disks.length, readers: root.readers.length, usb: root.inventory.usb.length, error: root.error}); }
    }

    horizontalBarPill: Component {
        DankIcon {
            name: "usb"
            size: root.iconSize
            color: Theme.widgetIconColor
        }
    }

    verticalBarPill: Component {
        DankIcon {
            name: "usb"
            size: root.iconSize
            color: Theme.widgetIconColor
        }
    }

    popoutContent: Component {
        Item {
            id: panel
            property var parentPopout: null
            implicitHeight: Math.min(650, contents.implicitHeight + 8)
            Connections {
                target: panel.parentPopout
                function onShouldBeVisibleChanged() {
                    root.panelOpen = panel.parentPopout.shouldBeVisible;
                    if (root.panelOpen) root.refresh();
                }
            }
            Component.onCompleted: root.refresh()
            Component.onDestruction: root.panelOpen = false
            DankFlickable {
                anchors.fill: parent
                contentHeight: contents.implicitHeight
                clip: true
                Column {
                    id: contents
                    width: parent.width
                    spacing: Theme.spacingM
                    Row {
                        width: parent.width
                        StyledText {
                            width: parent.width - 110
                            text: "Discos e periféricos"
                            font.pixelSize: Theme.fontSizeLarge
                            color: Theme.surfaceText
                        }
                        DankButton { text: "Atualizar"; enabled: !read.running; onClicked: root.refresh() }
                    }
                    DankButtonGroup {
                        width: parent.width
                        selectionMode: "single"
                        model: ["Discos (" + root.disks.length + ")", "Periféricos USB (" + root.inventory.usb.length + ")"]
                        currentIndex: root.showUsb ? 1 : 0
                        onSelectionChanged: (index, selected) => { if (selected) root.showUsb = index === 1; }
                    }
                    StyledText {
                        text: "Desliza para ver todos os dispositivos e partições"
                        color: Theme.surfaceVariantText
                        font.pixelSize: Theme.fontSizeSmall
                    }
                    StyledText {
                        width: parent.width
                        visible: !!root.error
                        text: root.error
                        wrapMode: Text.Wrap
                        color: Theme.warning
                    }
                    StyledText {
                        visible: !root.showUsb && root.disks.length === 0 && !read.running
                        text: "Nenhum disco externo ligado"
                        color: Theme.surfaceVariantText
                    }
                    Repeater {
                        model: root.showUsb ? [] : root.disks
                        Rectangle {
                            id: card
                            required property var modelData
                            width: contents.width
                            height: diskContents.implicitHeight + 24
                            radius: Theme.cornerRadius
                            color: Theme.surfaceContainerHigh
                            Column {
                                id: diskContents
                                x: 12; y: 12
                                width: parent.width - 24
                                spacing: Theme.spacingS
                                StyledText {
                                    width: parent.width
                                    text: card.modelData.name + " · " + root.size(card.modelData.size)
                                    wrapMode: Text.Wrap
                                    font.weight: Font.Medium
                                    color: Theme.surfaceText
                                }
                                StyledText { text: card.modelData.device; color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall }
                                Repeater {
                                    model: card.modelData.volumes
                                    Column {
                                        id: volume
                                        required property var modelData
                                        width: diskContents.width
                                        spacing: 4
                                        StyledText {
                                            width: parent.width
                                            text: volume.modelData.name + " · " + root.size(volume.modelData.size) + (volume.modelData.fs ? " · " + volume.modelData.fs : "")
                                            wrapMode: Text.Wrap
                                            color: Theme.surfaceText
                                        }
                                        StyledText {
                                            width: parent.width
                                            text: volume.modelData.state + (volume.modelData.mounts.length ? "\n" + volume.modelData.mounts.join("\n") : "")
                                            wrapMode: Text.Wrap
                                            font.pixelSize: Theme.fontSizeSmall
                                            color: Theme.surfaceVariantText
                                        }
                                        Row {
                                            spacing: 8
                                            visible: !!volume.modelData.fs
                                            DankButton {
                                                text: volume.modelData.mounts.length ? "Abrir" : (volume.modelData.encrypted ? "Desbloquear" : "Montar")
                                                enabled: !operation.running
                                                onClicked: root.action(volume.modelData.mounts.length ? "open" : (volume.modelData.encrypted ? "unlock" : "mount"), volume.modelData.device)
                                            }
                                            DankButton {
                                                visible: volume.modelData.mounts.length > 0
                                                text: "Desmontar"
                                                enabled: !operation.running
                                                onClicked: root.action("unmount", volume.modelData.device)
                                            }
                                        }
                                    }
                                }
                                DankButton {
                                    text: "Remover em segurança"
                                    iconName: "eject"
                                    enabled: !operation.running
                                    onClicked: root.action("remove", card.modelData.device)
                                }
                            }
                        }
                    }
                    StyledText {
                        width: parent.width
                        visible: !root.showUsb && root.readers.length > 0
                        text: "Leitores sem cartão: " + root.readers.map(d => d.device).join(", ")
                        wrapMode: Text.Wrap
                        color: Theme.surfaceVariantText
                        font.pixelSize: Theme.fontSizeSmall
                    }
                    Repeater {
                        model: root.showUsb ? root.inventory.usb : []
                        Column {
                            required property var modelData
                            width: contents.width
                            StyledText { width: parent.width; text: parent.modelData.name; wrapMode: Text.Wrap; color: Theme.surfaceText }
                            StyledText { text: "USB " + parent.modelData.port + " · " + parent.modelData.id; color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall }
                        }
                    }
                }
            }
        }
    }
}
