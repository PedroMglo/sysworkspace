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
    property bool petHosted: false
    readonly property string helper: Quickshell.env("HOME") + "/.local/bin/dispositivos-barra"
    property var inventory: ({storage: []})
    property string error: ""
    property string scanError: ""
    property bool panelOpen: false
    property bool nativeListReady: false
    property var nativeList: null
    property string selectedPath: ""
    property string selectedSequence: ""
    property string operationKind: ""
    readonly property var selectedRow: mounts.find(r => r.path === selectedPath && r.diskseq === selectedSequence) || null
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
                    percent: v.usage ? v.usage.percent.toFixed(0) + "%" : "—",
                    path: v.device, diskseq: disk.diskseq,
                    mounted: v.mounts.length > 0, encrypted: v.encrypted
                });
            }
        }
        return rows;
    }
    function refresh() { if (!read.running) read.running = true; }
    function menu() { Quickshell.execDetached(["dms", "ipc", "call", "tray", "menu", "udiskie"]); }
    function selectRow(row) {
        if (!row || operation.running) return;
        selectedPath = row.path;
        selectedSequence = row.diskseq;
        error = "";
    }
    function activateRow(row) {
        if (!row || operation.running) return;
        if (row.mounted) execute("open", row);
        else selectRow(row);
    }
    function execute(action, row) {
        if (!row || operation.running) return;
        error = "";
        operationKind = action;
        operation.command = [helper, action, row.path, "--diskseq", row.diskseq];
        operation.running = true;
    }
    function attachRows() {
        for (const row of nativeList?.contentItem?.children || []) {
            if (!row.modelData?.path || hasInteractor(row)) continue;
            rowInteraction.createObject(row);
        }
    }
    function hasInteractor(row) {
        for (const child of row.children || []) if (child.objectName === "dispositivos-row-action") return true;
        return false;
    }
    function interactiveCount() {
        let count = 0;
        for (const row of nativeList?.contentItem?.children || [])
            if (hasInteractor(row)) count++;
        return count;
    }
    Component {
        id: rowInteraction
        MouseArea {
            id: clickArea
            objectName: "dispositivos-row-action"
            anchors.fill: parent
            z: 10
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            enabled: !operation.running
            onClicked: mouse => {
                if (mouse.button === Qt.RightButton) root.selectRow(parent.modelData);
                else root.activateRow(parent.modelData);
            }
            Component.onCompleted: parent.color = Qt.binding(() => clickArea.containsMouse ? Theme.primaryBackground : Theme.withAlpha(Theme.primaryBackground, 0))
        }
    }
    Connections {
        target: root.nativeList?.contentItem ?? null
        function onChildrenChanged() { Qt.callLater(root.attachRows); }
    }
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
                    root.scanError = data.error || "";
                    if (!data.error) root.inventory = data;
                } catch (e) { root.scanError = "Não foi possível consultar os discos."; }
            }
        }
    }
    Process {
        id: operation
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const result = JSON.parse(text);
                    root.error = result.error || "";
                    if (result.ok && ["open", "mount-open", "inspect"].includes(root.operationKind)) root.closePopout();
                    if (result.ok && root.operationKind === "remove") root.selectedPath = "";
                } catch (e) { root.error = "Não foi possível concluir a operação."; }
            }
        }
        onExited: root.refresh()
    }
    Timer {
        interval: 5000
        running: root.panelOpen && !operation.running
        repeat: true
        onTriggered: root.refresh()
    }
    IpcHandler {
        target: root.petHosted ? "pets-disks" : "dispositivos-barra"
        function open(): string { root.triggerPopout(); return "ok"; }
        function close(): string { root.closePopout(); return "ok"; }
        function select(path: string): string { root.selectRow(root.mounts.find(r => r.path === path)); return "ok"; }
        function activate(path: string): string { root.activateRow(root.mounts.find(r => r.path === path)); return "ok"; }
        function status(): string { return JSON.stringify({nativeList: root.nativeListReady, interactiveRows: root.interactiveCount(), selected: root.selectedPath, busy: operation.running, volumes: root.mounts, error: root.error || root.scanError}); }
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
            implicitHeight: Math.min(650, 185 + Math.max(1, root.mounts.length) * 65 + Math.max(0, footer.implicitHeight - 25))
            Connections {
                target: panel.parentPopout
                function onShouldBeVisibleChanged() {
                    root.panelOpen = panel.parentPopout.shouldBeVisible;
                    if (root.panelOpen) { root.refresh(); Qt.callLater(root.attachRows); }
                    else root.selectedPath = "";
                }
            }
            Component.onCompleted: root.refresh()
            Component.onDestruction: { root.panelOpen = false; root.nativeListReady = false; root.nativeList = null; }
            DisksView {
                id: nativeView
                anchors.fill: parent
                anchors.bottomMargin: footer.height + Theme.spacingS
                Component.onCompleted: {
                    const list = root.findList(nativeView);
                    root.nativeListReady = !!list;
                    if (list) list.model = Qt.binding(() => root.mounts);
                    root.nativeList = list;
                    Qt.callLater(root.attachRows);
                    root.localizeTitles(nativeView);
                }
            }
            Column {
                id: footer
                anchors.bottom: parent.bottom
                width: parent.width
                spacing: Theme.spacingS
                Rectangle {
                    visible: !!root.selectedRow
                    width: parent.width
                    height: actions.implicitHeight + 16
                    radius: Theme.cornerRadius
                    color: Theme.nestedSurface
                    Column {
                        id: actions
                        x: 8; y: 8
                        width: parent.width - 16
                        spacing: Theme.spacingS
                        StyledText {
                            width: parent.width
                            text: root.selectedRow?.mount || ""
                            color: Theme.surfaceText
                            elide: Text.ElideRight
                        }
                        Row {
                            spacing: Theme.spacingS
                            DankButton {
                                visible: !!root.selectedRow?.fstype || !!root.selectedRow?.mounted
                                text: root.selectedRow?.mounted ? "Abrir" : (root.selectedRow?.encrypted ? "Desbloquear e abrir" : "Montar e abrir")
                                iconName: "folder_open"
                                enabled: !operation.running
                                onClicked: root.execute(root.selectedRow?.mounted ? "open" : "mount-open", root.selectedRow)
                            }
                            DankButton {
                                visible: !!root.selectedRow?.mounted
                                text: "Desmontar"
                                enabled: !operation.running
                                onClicked: root.execute("unmount", root.selectedRow)
                            }
                            DankButton {
                                text: "Remover em segurança"
                                iconName: "eject"
                                enabled: !operation.running && !!root.selectedRow?.diskseq
                                onClicked: root.execute("remove", root.selectedRow)
                            }
                            DankButton {
                                visible: !!root.inventory.diskManager
                                text: "Ver no Discos"
                                enabled: !operation.running
                                onClicked: root.execute("inspect", root.selectedRow)
                            }
                            DankButton {
                                iconName: "close"
                                width: 36
                                enabled: !operation.running
                                onClicked: root.selectedPath = ""
                            }
                        }
                    }
                }
                StyledText {
                    width: parent.width
                    text: root.error || root.scanError || (operation.running ? "A concluir a operação…" : "Clique: abrir · Botão direito: ações do dispositivo")
                    wrapMode: Text.Wrap
                    color: root.error || root.scanError ? Theme.warning : Theme.surfaceVariantText
                    font.pixelSize: Theme.fontSizeSmall
                }
            }
        }
    }
}
