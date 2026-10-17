import QtQuick
import Quickshell
import Quickshell.Io
import qs.Common
import qs.Widgets
import qs.Modules.Plugins

PluginComponent {
    id: root
    property var vault: ({available: false})
    property bool panelOpen: false
    readonly property string helper: Quickshell.env("HOME") + "/.local/bin/keepassxc-barra"
    popoutWidth: 360

    function refresh() { if (!read.running) read.running = true; }
    Process {
        id: read
        command: [root.helper, "status"]
        running: true
        stdout: StdioCollector {
            onStreamFinished: {
                try { root.vault = JSON.parse(text); }
                catch (e) { root.vault = {available: false, error: "Não foi possível consultar o cofre."}; }
            }
        }
    }
    Process {
        id: unlock
        command: [root.helper, "unlock"]
        stdout: StdioCollector {
            onStreamFinished: {
                try { root.vault = JSON.parse(text); }
                catch (e) { root.vault = {available: false, error: "Não foi possível pedir o desbloqueio."}; }
            }
        }
    }
    Timer {
        interval: 5000
        running: root.panelOpen && !unlock.running
        repeat: true
        onTriggered: root.refresh()
    }
    IpcHandler {
        target: "keepass-barra"
        function open(): string { root.triggerPopout(); return "ok"; }
        function status(): string { return JSON.stringify(root.vault); }
    }
    horizontalBarPill: Component {
        DankIcon { name: "key"; size: root.iconSize; color: Theme.widgetIconColor }
    }
    verticalBarPill: Component {
        DankIcon { name: "key"; size: root.iconSize; color: Theme.widgetIconColor }
    }
    popoutContent: Component {
        Column {
            id: panel
            property var parentPopout: null
            property var closePopout: function () {}
            spacing: Theme.spacingM
            Connections {
                target: panel.parentPopout
                function onShouldBeVisibleChanged() {
                    root.panelOpen = panel.parentPopout.shouldBeVisible;
                    if (root.panelOpen) root.refresh();
                }
            }
            Component.onCompleted: root.refresh()
            Component.onDestruction: root.panelOpen = false
            StyledText { text: "KeePassXC"; font.pixelSize: Theme.fontSizeLarge; color: Theme.surfaceText }
            StyledText {
                width: parent.width
                text: root.vault.error || (root.vault.available ? (root.vault.locked ? "Cofre bloqueado" : "Cofre desbloqueado") : "A consultar…")
                wrapMode: Text.Wrap
                color: root.vault.error ? Theme.warning : Theme.surfaceVariantText
            }
            DankButton {
                width: parent.width
                text: "Desbloquear cofre"
                iconName: "lock_open"
                visible: root.vault.available && root.vault.locked === true
                enabled: !unlock.running
                onClicked: { panel.closePopout(); unlock.running = true; }
            }
            DankButton {
                width: parent.width
                text: "Bloquear cofre"
                iconName: "lock"
                visible: root.vault.available && root.vault.locked === false
                onClicked: {
                    Quickshell.execDetached(["keepassxc", "--lock"]);
                    panel.closePopout();
                }
            }
            DankButton {
                width: parent.width
                text: "Abrir aplicação"
                iconName: "open_in_new"
                onClicked: { panel.closePopout(); Quickshell.execDetached(["keepassxc"]); }
            }
            StyledText {
                width: parent.width
                text: "O desbloqueio é pedido pelo próprio KeePassXC, com os fatores de autenticação do cofre."
                wrapMode: Text.Wrap
                font.pixelSize: Theme.fontSizeSmall
                color: Theme.surfaceVariantText
            }
        }
    }
}
