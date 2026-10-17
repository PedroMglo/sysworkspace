import QtQuick
import Quickshell
import Quickshell.Io
import qs.Common
import qs.Widgets
import qs.Modules.Plugins
import qs.Modules.ProcessList

// Keep the installed DMS disks view, replacing only its list model.
// The native service still provides the I/O statistics above the list.
PluginComponent {
    id: root
    readonly property string helper: Quickshell.env("HOME") + "/.local/bin/dispositivos-barra"
    property var inventory: ({storage: []})
    property string error: ""
    property bool panelOpen: false
    property bool nativeListReady: false
    popoutWidth: 780

    function size(bytes) {
        if (bytes === null || bytes === undefined) return "—";
        const units = ["B", "KB", "MB", "GB", "TB"];
        const n = bytes > 0 ? Math.min(4, Math.floor(Math.log(bytes) / Math.log(1000))) : 0;
        return (bytes / Math.pow(1000, n)).toLocaleString(Qt.locale(), "f", n > 1 ? 1 : 0) + " " + units[n];
    }
    readonly property var mounts: {
        const rows = [];
        // Display data volumes and unknown main partitions; omit the tiny
        // reserved and Ventoy boot partitions from the capacity overview.
        for (const disk of inventory.storage.filter(d => !d.empty)) {
            for (const v of disk.volumes.filter(v => v.mounts.length || v.size >= 128 * 1024 * 1024)) {
                rows.push({
            mount: disk.name + (v.name !== v.device.split("/").pop() ? " · " + v.name : ""),
            device: v.device + (v.usage ? " · " + root.size(v.usage.free) + " livres" : " · " + v.state),
            fstype: v.fs,
            used: v.usage ? root.size(v.usage.used) + " usados" : "—",
            size: root.size(v.usage ? v.usage.total : v.size),
            percent: v.usage ? v.usage.percent.toFixed(0) + "%" : "—"
                });
            }
        }
        return rows;
    }
    function refresh() { if (!read.running) read.running = true; }
    function menu() { Quickshell.execDetached(["dms", "ipc", "call", "tray", "menu", "udiskie"]); }
    function findList(item) {
        if (item.model !== undefined && item.delegate !== undefined && item.currentIndex !== undefined)
            return item;
        for (const child of item.children || []) {
            const found = findList(child);
            if (found) return found;
        }
        return null;
    }
    function localizeTitles(item) {
        const titles = {"Disk I/O": "Atividade dos discos", "Read:": "Leitura:", "Write:": "Escrita:", "Mount Points": "Discos externos"};
        if (item.text !== undefined && titles[item.text]) item.text = titles[item.text];
        for (const child of item.children || []) localizeTitles(child);
    }
    pillRightClickAction: () => root.menu()
    Process {
        id: read
        command: [root.helper, "list"]
        running: true
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const data = JSON.parse(text);
                    root.error = data.error || "";
                    if (!data.error) root.inventory = data;
                } catch (e) { root.error = "Não foi possível consultar os discos."; }
            }
        }
    }
    Timer {
        interval: 5000
        running: root.panelOpen
        repeat: true
        onTriggered: root.refresh()
    }
    IpcHandler {
        target: "dispositivos-barra"
        function open(): string { root.triggerPopout(); return "ok"; }
        function close(): string { root.closePopout(); return "ok"; }
        function status(): string { return JSON.stringify({nativeList: root.nativeListReady, volumes: root.mounts, error: root.error}); }
    }
    horizontalBarPill: Component {
        DankIcon { name: "usb"; size: root.iconSize; color: Theme.widgetIconColor }
    }
    verticalBarPill: Component {
        DankIcon { name: "usb"; size: root.iconSize; color: Theme.widgetIconColor }
    }
    popoutContent: Component {
        Item {
            id: panel
            property var parentPopout: null
            implicitHeight: Math.min(550, 185 + Math.max(1, root.mounts.length) * 65)
            Connections {
                target: panel.parentPopout
                function onShouldBeVisibleChanged() {
                    root.panelOpen = panel.parentPopout.shouldBeVisible;
                    if (root.panelOpen) root.refresh();
                }
            }
            Component.onCompleted: root.refresh()
            Component.onDestruction: { root.panelOpen = false; root.nativeListReady = false; }
            DisksView {
                id: nativeView
                anchors.fill: parent
                anchors.bottomMargin: 30
                Component.onCompleted: {
                    const list = root.findList(nativeView);
                    root.nativeListReady = !!list;
                    if (list) list.model = Qt.binding(() => root.mounts);
                    root.localizeTitles(nativeView);
                }
            }
            StyledText {
                anchors.bottom: parent.bottom
                width: parent.width
                text: root.error || "Botão direito no ícone: montar, desmontar e remover em segurança"
                wrapMode: Text.Wrap
                color: root.error ? Theme.warning : Theme.surfaceVariantText
                font.pixelSize: Theme.fontSizeSmall
            }
        }
    }
}
