import QtQuick
import QtQuick.Controls
import Quickshell
import Quickshell.Io
import qs.Common
import qs.Widgets
import qs.Modules.Plugins

PluginComponent {
    id: root
    layerNamespacePlugin: "ia-status"
    readonly property string helper: Quickshell.env("HOME") + "/.local/bin/ia-barra"
    property var inventory: ({providers: [], sessions: [], models: [], summary: {}, resources: {}, notes: []})
    property var quotas: ({providers: {}})
    property int tab: 0
    property int stateFilter: 1
    property int modelFilter: 0
    property string query: ""
    property string keepAlive: "10m"
    property bool panelOpen: false
    property string message: ""
    property bool failed: false
    property bool stale: true
    property var confirmation: null
    property var detail: null
    property var listItem: null
    property var panelItem: null
    property var openProviders: ({})
    property var openSessions: ({})
    property bool gotResult: false
    property bool ready: false
    property string lastAction: ""
    property bool showOtherProviders: false
    property var treeSessions: []
    property var treeProviders: []
    readonly property var stats: inventory.summary || {}
    property var localModels: []
    readonly property var visibleModels: localModels.filter(m => modelFilter === 0 || (modelFilter === 1 && m.clients.length > 0) || (modelFilter === 2 && m.loaded) || (modelFilter === 3 && !m.loaded))
    readonly property var resources: inventory.resources || {}
    readonly property var activeStates: ["working", "attention", "idle", "running"]
    readonly property var labels: ({working: "A trabalhar", attention: "Precisa de atenção", idle: "À espera",
        running: "Em execução · detalhe indisponível", saved: "Guardada", archived: "Arquivada"})
    readonly property var tree: root.buildTree(treeSessions, treeProviders, stateFilter, query, openProviders, openSessions)
    readonly property bool quotaWarning: Object.values(quotas.providers || {}).some(p => !p.stale && (p.blocked || (p.windows || []).some(w => w.used >= 85)))
    readonly property string quotaWarningText: Object.entries(quotas.providers || {}).filter(pair => !pair[1].stale && (pair[1].blocked || (pair[1].windows || []).some(w => w.used >= 85))).map(pair => providerName(pair[0]) + ": " + (pair[1].blocked ? "utilização incluída bloqueada" : Math.max(...pair[1].windows.map(w => w.used)).toFixed(1) + "% utilizado")).join(" · ")
    ListModel { id: sessionModel }
    Component.onCompleted: { ready = true; syncSessions(); }
    onTreeChanged: { if (ready) syncSessions(); }
    popoutWidth: 760

    // Keep ancestors when a descendant matches; render each identity once even if metadata cycles.
    function buildTree(sessions, providers, state, query, openProviders, openSessions) {
        const result = [];
        const needle = query.trim().toLowerCase();
        for (const provider of providers) {
            const rows = sessions.filter(s => s.provider === provider.id);
            const byId = new Map(rows.map(s => [s.id, s]));
            const children = new Map();
            for (const row of rows) {
                if (!children.has(row.parent)) children.set(row.parent, []);
                children.get(row.parent).push(row);
            }
            function matches(row) {
                const active = ["working", "attention", "idle", "running"].includes(row.state);
                const status = state === 0 || (state === 1 && active) || (state === 2 && row.state === "saved") || (state === 3 && row.state === "archived");
                const text = [row.name, row.id, row.cwd, row.model, provider.name].join(" ").toLowerCase();
                return status && (!needle || text.includes(needle));
            }
            const relevant = new Set();
            for (const row of rows.filter(matches)) {
                let item = row;
                const seen = new Set();
                while (item && !seen.has(item.id)) {
                    seen.add(item.id);
                    relevant.add(item.id);
                    item = byId.get(item.parent);
                }
            }
            if (!relevant.size) continue;
            const opened = !!needle || openProviders[provider.id] !== false;
            result.push({kind: "provider", provider: provider, count: rows.filter(matches).length, opened: opened});
            if (!opened) continue;
            const visited = new Set();
            function visit(row, depth) {
                if (visited.has(row.id) || !relevant.has(row.id)) return;
                visited.add(row.id);
                const descendants = (children.get(row.id) || []).filter(s => relevant.has(s.id) && s.id !== row.id);
                const expanded = !!needle || openSessions[provider.id + ":" + row.id] === true;
                result.push({kind: "session", row: row, depth: Math.min(depth, 6), children: descendants.length, opened: expanded, context: !matches(row)});
                if (expanded) for (const child of descendants) visit(child, depth + 1);
            }
            for (const row of rows) if (!row.parent || !byId.has(row.parent) || row.parent === row.id) visit(row, 0);
            // Corrupt cycles must remain discoverable, without duplicating collapsed descendants.
            for (const row of rows) {
                if (visited.has(row.id) || !relevant.has(row.id)) continue;
                const seen = new Set();
                let parent = row;
                while (parent && !seen.has(parent.id)) { seen.add(parent.id); parent = byId.get(parent.parent); }
                if (parent) visit(row, 0);
            }
        }
        return result;
    }

    function providerName(id) { return inventory.providers.find(p => p.id === id)?.name || id; }
    function uniqueModels(models) {
        const result = new Map();
        for (const model of models) {
            const key = model.digest || model.name;
            if (result.has(key)) result.get(key).aliases.push(model.name);
            else result.set(key, Object.assign({}, model, {aliases: [], clients: model.clients || []}));
        }
        return Array.from(result.values()).sort((a, b) => Number(b.clients.length > 0) - Number(a.clients.length > 0) || Number(b.loaded) - Number(a.loaded) || a.name.localeCompare(b.name));
    }
    function syncSessions() {
        for (let i = 0; i < tree.length; i++) {
            const entry = tree[i];
            const key = entry.kind === "provider" ? "provider:" + entry.provider.id : entry.row.provider + ":" + entry.row.id;
            let found = i;
            while (found < sessionModel.count && sessionModel.get(found).key !== key) found++;
            if (found === sessionModel.count) sessionModel.insert(i, {key: key, payload: JSON.stringify(entry)});
            else {
                if (found !== i) sessionModel.move(found, i, 1);
                const payload = JSON.stringify(entry);
                if (sessionModel.get(i).payload !== payload) sessionModel.setProperty(i, "payload", payload);
            }
        }
        if (sessionModel.count > tree.length) sessionModel.remove(tree.length, sessionModel.count - tree.length);
    }
    function color(state) { return state === "attention" ? Theme.warning : (state === "working" ? Theme.primary : Theme.surfaceVariantText); }
    function size(bytes) {
        if (bytes === null || bytes === undefined) return "—";
        if (!bytes) return "0 B";
        const units = ["B", "KiB", "MiB", "GiB", "TiB"];
        const i = Math.min(4, Math.floor(Math.log(bytes) / Math.log(1024)));
        return (bytes / Math.pow(1024, i)).toFixed(i > 1 ? 1 : 0) + " " + units[i];
    }
    function agentText(row) { return (row.agents_exact ? "" : "≥ ") + row.agents_active + (row.agents_active === 1 ? " agente aberto" : " agentes abertos") + (row.agents_total !== null ? " · " + row.agents_total + (row.agents_total === 1 ? " registado" : " registados") : " · subagentes não publicados"); }
    function renewal(window) {
        if (window.reset) return "Renova " + new Date(window.reset * 1000).toLocaleString(Qt.locale("pt_PT"), "d MMM, HH:mm");
        if (!window.reset_label) return "Renovação não publicada";
        const date = new Date(window.reset_label);
        return "Renova " + (isNaN(date.getTime()) ? window.reset_label : date.toLocaleDateString(Qt.locale("pt_PT"), "d MMM yyyy"));
    }
    function toggleProvider(id) { const v = Object.assign({}, openProviders); v[id] = v[id] === false; openProviders = v; }
    function toggleSession(provider, id) { const v = Object.assign({}, openSessions); const k = provider + ":" + id; v[k] = !v[k]; openSessions = v; }
    function refresh() { if (!read.running && !operation.running) read.running = true; }
    function refreshUsage(force) { if (!usageRead.running) { usageRead.command = [helper, force ? "usage-refresh" : "usage"]; usageRead.running = true; } }
    function request(action, provider, id, title) {
        if (operation.running) return;
        if (["interrupt", "archive", "unarchive", "unload", "service-stop"].includes(action)) {
            confirmation = {action: action, provider: provider, id: id || "", title: title};
            return;
        }
        execute(action, provider, id);
    }
    function execute(action, provider, id) {
        confirmation = null;
        failed = false;
        gotResult = false;
        lastAction = action;
        message = action === "load" ? "A preparar o modelo na RAM/GPU…" : "A aplicar…";
        operation.command = [helper, action, provider, id || "", "--keep-alive", keepAlive];
        operation.running = true;
    }
    function confirm() { const c = confirmation; if (c) execute(c.action, c.provider, c.id); }
    function clickControl(item, name) {
        if (!item) return false;
        if (item.objectName === name && item.visible && item.enabled && typeof item.clicked === "function") { item.clicked(); return true; }
        for (const child of item.children || []) if (clickControl(child, name)) return true;
        return false;
    }
    Timer { interval: root.panelOpen ? 5000 : 15000; repeat: true; running: true; onTriggered: root.refresh() }
    Timer { interval: root.panelOpen ? 60000 : 180000; repeat: true; running: true; onTriggered: root.refreshUsage(false) }
    Process {
        id: read
        command: [root.helper, "list"]
        running: true
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const value = JSON.parse(text);
                    if (value.error) { root.stale = true; return; }
                    const y = root.listItem?.contentY || 0;
                    const modelsChanged = JSON.stringify(root.inventory.models) !== JSON.stringify(value.models);
                    for (const key of ["providers", "models"]) {
                        if (JSON.stringify(root.inventory[key]) === JSON.stringify(value[key])) value[key] = root.inventory[key];
                    }
                    root.inventory = value;
                    if (JSON.stringify(root.treeSessions) !== JSON.stringify(value.sessions)) root.treeSessions = value.sessions;
                    if (JSON.stringify(root.treeProviders) !== JSON.stringify(value.providers)) root.treeProviders = value.providers;
                    if (modelsChanged) root.localModels = root.uniqueModels(value.models);
                    root.stale = false;
                    Qt.callLater(() => { if (root.listItem) root.listItem.contentY = Math.max(0, Math.min(y, root.listItem.contentHeight - root.listItem.height)); });
                } catch (e) { root.stale = true; }
            }
        }
    }
    Process {
        id: usageRead
        command: [root.helper, "usage"]
        running: true
        stdout: StdioCollector { onStreamFinished: { try { const value = JSON.parse(text); if (!value.error) root.quotas = value; } catch (e) {} } }
    }
    Process {
        id: operation
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const value = JSON.parse(text);
                    root.gotResult = true;
                    root.failed = !!value.error;
                    root.message = value.error || value.message || "";
                    if (value.detail) root.detail = value.detail;
                } catch (e) { root.failed = true; root.message = "A operação não devolveu um resultado válido. Atualiza o painel."; }
            }
        }
        stderr: StdioCollector {}
        onExited: (exitCode, exitStatus) => {
            Qt.callLater(() => {
                if (!root.gotResult) { root.failed = true; root.message = "Não foi possível executar a ação (código " + exitCode + "). Atualiza o painel."; }
                root.refresh();
                if (["load", "unload"].includes(root.lastAction) && root.detail?.kind === "model" && !root.failed) root.detail = null;
            });
        }
    }
    IpcHandler {
        target: "ia-barra"
        function open(): string { if (!root.panelOpen) root.triggerPopout(); return "ok"; }
        function close(): string { root.closePopout(); return "ok"; }
        function view(section: string): string { root.detail = null; root.tab = ({sessions: 0, providers: 1, models: 2, history: 0})[section] ?? 0; if (section === "history") root.stateFilter = 0; return "ok"; }
        function filter(state: string, search: string): string { root.stateFilter = ({all: 0, active: 1, saved: 2, archived: 3})[state] ?? 0; root.query = search; return "ok"; }
        function activate(action: string, provider: string, identifier: string): string { root.request(action, provider, identifier, "Confirmar esta operação?"); return "ok"; }
        function confirm(): string { root.confirm(); return "ok"; }
        function cancel(): string { root.confirmation = null; return "ok"; }
        function click(control: string): string { return root.clickControl(root.panelItem, control) ? "ok" : "Controlo indisponível"; }
        function modelFilter(state: string): string { root.modelFilter = ({all: 0, sessions: 1, memory: 2, disk: 3})[state] ?? 0; return "ok"; }
        function status(): string { return JSON.stringify({version: 9, summary: root.stats, stale: root.stale, visible: root.panelOpen, busy: operation.running, rows: root.tree.length, tab: root.tab, filter: root.stateFilter, modelFilter: root.modelFilter, message: root.message, failed: root.failed, detail: root.detail?.kind || "", confirmation: !!root.confirmation, quota: root.quotas}); }
    }
    component SmallButton: Rectangle {
        id: button
        property string text: ""
        property string iconName: ""
        property string tooltipText: ""
        property bool selected: false
        property bool accent: false
        signal clicked()
        width: buttonRow.implicitWidth + 18
        height: 28
        radius: 6
        color: selected ? Theme.withAlpha(Theme.primary, 0.12) : (buttonMouse.containsMouse ? Theme.withAlpha(Theme.surfaceText, 0.07) : "transparent")
        border.width: activeFocus ? 1 : 0
        border.color: Theme.primary
        opacity: enabled ? 1 : 0.4
        activeFocusOnTab: enabled
        Accessible.role: Accessible.Button
        Accessible.name: text || tooltipText
        Keys.onReturnPressed: { if (enabled) clicked(); }
        Keys.onEnterPressed: { if (enabled) clicked(); }
        Keys.onSpacePressed: { if (enabled) clicked(); }
        Row {
            id: buttonRow
            anchors.centerIn: parent
            spacing: 5
            DankIcon { visible: !!button.iconName; name: button.iconName; size: 16; color: button.selected || button.accent ? Theme.primary : Theme.surfaceVariantText; anchors.verticalCenter: parent.verticalCenter }
            StyledText { visible: !!button.text; text: button.text; font.pixelSize: 12; font.weight: button.selected ? Font.Medium : Font.Normal; color: button.selected || button.accent ? Theme.primary : Theme.surfaceVariantText; anchors.verticalCenter: parent.verticalCenter }
        }
        DankTooltipV2 { id: buttonTip }
        Timer { id: tipDelay; interval: 500; onTriggered: { if (button.tooltipText) buttonTip.show(button.tooltipText, button, 0, 0, "bottom"); } }
        MouseArea {
            id: buttonMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onEntered: tipDelay.start()
            onExited: { tipDelay.stop(); buttonTip.hide(); }
            onClicked: { buttonTip.hide(); button.clicked(); }
        }
    }
    component IconButton: DankActionButton {
        buttonSize: 28
        iconSize: 17
        opacity: enabled ? 1 : 0.35
        Accessible.role: Accessible.Button
        Accessible.name: tooltipText || iconName
    }
    component Divider: Rectangle {
        width: parent.width
        height: 1
        color: Theme.withAlpha(Theme.surfaceText, 0.08)
    }
    component QuotaBlock: Column {
        id: block
        property var quota: ({})
        property bool expanded: false
        spacing: 6
        Flow {
            width: parent.width
            spacing: 16
            Repeater {
                model: block.quota.windows || []
                Column {
                    id: windowBlock
                    required property var modelData
                    width: (parent.width - ((block.quota.windows || []).length > 1 ? 16 : 0)) / Math.min(2, (block.quota.windows || []).length)
                    spacing: 4
                    Row {
                        width: parent.width
                        StyledText { width: parent.width - 62; text: windowBlock.modelData.label; color: Theme.surfaceVariantText; font.pixelSize: 12; elide: Text.ElideRight; textFormat: Text.PlainText }
                        StyledText { width: 62; text: Number(windowBlock.modelData.used).toFixed(1) + "%"; color: windowBlock.modelData.used >= 85 ? Theme.warning : Theme.surfaceText; font.pixelSize: 12; font.weight: Font.Medium; horizontalAlignment: Text.AlignRight }
                    }
                    Rectangle {
                        width: parent.width; height: 4; radius: 2; color: Theme.withAlpha(Theme.surfaceText, 0.08)
                        Rectangle { width: parent.width * Math.min(1, Math.max(0, windowBlock.modelData.used / 100)); height: parent.height; radius: 2; color: windowBlock.modelData.used >= 85 ? Theme.warning : Theme.primary }
                    }
                    StyledText {
                        width: parent.width
                        text: root.renewal(windowBlock.modelData)
                        color: Theme.surfaceVariantText; font.pixelSize: 12; elide: Text.ElideRight
                    }
                    StyledText {
                        visible: windowBlock.modelData.entitlement !== undefined && windowBlock.modelData.entitlement !== null
                        width: parent.width
                        text: windowBlock.modelData.remaining + " / " + windowBlock.modelData.entitlement + " disponíveis" + (windowBlock.modelData.additional ? " · extras permitidos" : "")
                        color: Theme.surfaceVariantText; font.pixelSize: 12; wrapMode: Text.WordWrap
                    }
                }
            }
        }
        StyledText {
            width: parent.width; visible: !!block.quota.blocked || (!!block.quota.note && (block.expanded || !(block.quota.windows || []).length))
            text: block.quota.blocked ? "Utilização incluída bloqueada pelo provider." : (block.quota.note || "")
            color: block.quota.blocked || block.quota.stale ? Theme.warning : Theme.surfaceVariantText; font.pixelSize: 12; wrapMode: Text.WordWrap
        }
        StyledText {
            width: parent.width; visible: !!block.quota.updated || (block.expanded && !!block.quota.account)
            text: [(block.expanded && block.quota.account ? "Conta: " + block.quota.account : ""), (block.quota.updated ? (block.quota.stale ? "Desatualizado · " : "Atualizado às ") + new Date(block.quota.updated * 1000).toLocaleTimeString(Qt.locale(), "HH:mm") : "")].filter(Boolean).join(" · ")
            color: block.quota.stale ? Theme.warning : Theme.surfaceVariantText; font.pixelSize: 12; wrapMode: Text.WordWrap
        }
    }
    horizontalBarPill: Component {
        Row {
            spacing: 5
            DankIcon { anchors.verticalCenter: parent.verticalCenter; name: root.stats.attention || root.quotaWarning ? "priority_high" : "smart_toy"; size: root.iconSize; color: root.stale || root.stats.attention || root.quotaWarning ? Theme.warning : (root.stats.working ? Theme.primary : Theme.widgetIconColor) }
            StyledText { anchors.verticalCenter: parent.verticalCenter; text: "IA " + (root.stale ? "…" : (root.stats.agents || 0)); color: Theme.surfaceText; font.pixelSize: Theme.fontSizeMedium }
        }
    }
    verticalBarPill: Component { DankIcon { name: root.quotaWarning ? "priority_high" : "smart_toy"; size: root.iconSize; color: Theme.widgetIconColor } }
    popoutContent: Component {
        Item {
            id: panel
            property var parentPopout: null
            implicitHeight: root.detail || root.tab !== 0 ? 650 : Math.max(340, Math.min(650,
                header.implicitHeight + feedback.implicitHeight + footer.height + 28
                + root.tree.reduce((height, entry) => height + (entry.kind === "provider" ? 38 : 80), 0)))
            Connections {
                target: panel.parentPopout
                function onShouldBeVisibleChanged() {
                    root.panelOpen = panel.parentPopout.shouldBeVisible;
                    if (root.panelOpen) { root.refresh(); root.refreshUsage(false); }
                    else root.confirmation = null;
                }
            }
            Component.onCompleted: { root.panelOpen = true; root.panelItem = panel; root.refresh(); }
            Component.onDestruction: { root.panelOpen = false; root.panelItem = null; root.listItem = null; }
            Column {
                id: header
                width: parent.width
                spacing: 10
                Row {
                    width: parent.width
                    Column {
                        width: parent.width - 38
                        spacing: 5
                        StyledText { text: "Inteligência artificial"; color: Theme.surfaceText; font.pixelSize: 18; font.weight: Font.Medium }
                        StyledText {
                            text: (root.stats.active_providers || 0) + " / " + (root.stats.installed || 0) + " providers ativos   ·   " + (root.stats.sessions || 0) + " sessões   ·   " + (root.stats.agents || 0) + " agentes" + (root.stats.attention ? "   ·   " + root.stats.attention + " a pedir atenção" : "")
                            color: Theme.surfaceVariantText; font.pixelSize: 12
                        }
                    }
                    IconButton { objectName: "refresh"; iconName: "refresh"; tooltipText: read.running || usageRead.running ? "A atualizar…" : "Atualizar inventário e quotas"; enabled: !read.running && !usageRead.running; onClicked: { root.refresh(); root.refreshUsage(true); } }
                }
                Item {
                    width: parent.width; height: 37
                    Divider { anchors.bottom: parent.bottom }
                    Row {
                        spacing: 14
                        Repeater {
                            model: ["Sessões", "Providers", "Modelos locais"]
                            SmallButton {
                                required property string modelData
                                required property int index
                                objectName: "tab-" + index
                                text: modelData
                                height: 37; radius: 0; accent: root.tab === index
                                onClicked: { root.tab = index; root.detail = null; root.confirmation = null; root.message = ""; }
                                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 2; radius: 1; visible: root.tab === index; color: Theme.primary }
                            }
                        }
                    }
                }
                Row {
                    visible: !root.detail && root.tab === 0
                    width: parent.width; spacing: 12
                    Row {
                        id: sessionFilters
                        spacing: 2
                        Repeater {
                            model: ["Todas", "Ativas", "Guardadas", "Arquivadas"]
                            SmallButton {
                                required property string modelData
                                required property int index
                                objectName: "filter-" + index
                                text: modelData; selected: root.stateFilter === index
                                onClicked: root.stateFilter = index
                            }
                        }
                    }
                    DankTextField {
                        id: sessionSearch
                        objectName: "session-search"
                        width: parent.width - sessionFilters.width - parent.spacing; height: 30
                        cornerRadius: 6; topPadding: 3; bottomPadding: 3; font.pixelSize: 12
                        leftIconName: "search"; leftIconSize: 16; showClearButton: true
                        placeholderText: "Pesquisar sessão, projeto, modelo…"
                        text: root.query; onTextChanged: root.query = text
                        Accessible.name: "Pesquisar sessões"
                    }
                }
                Row {
                    visible: !!root.detail; width: parent.width; spacing: 8
                    SmallButton { objectName: "back"; text: "Voltar"; iconName: "arrow_back"; onClicked: root.detail = null }
                    StyledText { width: parent.width - 100; anchors.verticalCenter: parent.verticalCenter; text: root.detail?.title || ""; color: Theme.surfaceText; font.pixelSize: 14; font.weight: Font.Medium; wrapMode: Text.WrapAnywhere; textFormat: Text.PlainText }
                }
            }
            Loader {
                anchors.top: header.bottom; anchors.topMargin: 10
                anchors.bottom: feedback.top; anchors.bottomMargin: 8
                width: parent.width
                sourceComponent: root.detail ? details : (root.tab === 1 ? providers : (root.tab === 2 ? models : sessions))
            }
            Column {
                id: feedback
                anchors.bottom: footer.top; anchors.bottomMargin: 6
                width: parent.width; spacing: 6
                Rectangle {
                    visible: !!root.message
                    width: parent.width; height: visible ? messageLabel.implicitHeight + 12 : 0; radius: 6
                    color: Theme.withAlpha(root.failed ? Theme.warning : Theme.primary, 0.07)
                    StyledText {
                        id: messageLabel
                        anchors.left: parent.left; anchors.right: dismissMessage.left; anchors.top: parent.top; anchors.margins: 6
                        text: root.message; color: root.failed ? Theme.warning : Theme.surfaceVariantText
                        wrapMode: Text.WrapAnywhere; font.pixelSize: 12; textFormat: Text.PlainText
                    }
                    IconButton { id: dismissMessage; anchors.right: parent.right; anchors.top: parent.top; iconName: "close"; tooltipText: "Dispensar mensagem"; enabled: !operation.running; onClicked: root.message = "" }
                }
                Rectangle {
                    width: parent.width; height: visible ? confirmColumn.implicitHeight + 20 : 0
                    visible: !!root.confirmation; radius: 8; color: Theme.withAlpha(Theme.warning, 0.10)
                    Column {
                        id: confirmColumn
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 10; spacing: 8
                        StyledText { width: parent.width; text: root.confirmation?.title || ""; color: Theme.surfaceText; font.pixelSize: 12; wrapMode: Text.WrapAnywhere; textFormat: Text.PlainText }
                        Row {
                            spacing: 6
                            SmallButton { objectName: "confirm"; text: "Confirmar"; selected: true; enabled: !operation.running; onClicked: root.confirm() }
                            SmallButton { objectName: "cancel"; text: "Cancelar"; onClicked: root.confirmation = null }
                        }
                    }
                }
            }
            Row {
                id: footer
                anchors.bottom: parent.bottom; width: parent.width; height: 24; spacing: 6
                DankIcon { anchors.verticalCenter: parent.verticalCenter; name: root.stale || root.quotaWarning ? "info" : "sync"; size: 14; color: root.stale || root.quotaWarning ? Theme.warning : Theme.surfaceVariantText }
                StyledText {
                    width: parent.width - 50; anchors.verticalCenter: parent.verticalCenter
                    text: root.stale ? "Dados desatualizados · tenta atualizar" : (root.quotaWarning ? root.quotaWarningText : "Atualização automática · " + (root.stats.working || 0) + " agentes a trabalhar")
                    color: root.stale || root.quotaWarning ? Theme.warning : Theme.surfaceVariantText; font.pixelSize: 12; elide: Text.ElideRight
                    MouseArea { anchors.fill: parent; enabled: root.quotaWarning; cursorShape: Qt.PointingHandCursor; onClicked: { root.detail = null; root.tab = 1; } }
                }
                IconButton { iconName: "help_outline"; buttonSize: 24; iconSize: 15; tooltipText: "≥ indica contagem mínima. As quotas têm a sua própria atualização. Os clientes locais detetados podem estar à espera de input.\n" + (root.inventory.notes || []).join("\n") }
            }
            Component {
                id: sessions
                ListView {
                    id: sessionList
                    clip: true; spacing: 2; model: sessionModel
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: DankScrollbar { targetFlickable: sessionList; opacity: _shouldShow ? 1 : 0.35 }
                    Component.onCompleted: root.listItem = sessionList
                    Component.onDestruction: { if (root.listItem === sessionList) root.listItem = null; }
                    StyledText { anchors.centerIn: parent; visible: sessionList.count === 0; text: "Nenhuma sessão corresponde aos filtros."; color: Theme.surfaceVariantText; font.pixelSize: 14 }
                    delegate: Item {
                        id: sessionEntry
                        required property string payload
                        readonly property var modelData: JSON.parse(payload)
                        readonly property bool group: modelData.kind === "provider"
                        readonly property var row: modelData.row || {}
                        readonly property int indent: 8 + (modelData.depth || 0) * 18
                        width: sessionList.width; height: group ? 36 : 78
                        Rectangle {
                            anchors.fill: parent; radius: 6
                            color: sessionEntry.group ? Theme.withAlpha(Theme.surfaceText, 0.035) : (sessionHover.containsMouse ? Theme.withAlpha(Theme.surfaceText, 0.045) : "transparent")
                        }
                        Row {
                            visible: sessionEntry.group
                            anchors.left: parent.left; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; anchors.leftMargin: 2; anchors.rightMargin: 4; spacing: 6
                            SmallButton { objectName: "tree-" + (sessionEntry.modelData.provider?.id || ""); text: sessionEntry.modelData.provider?.name || ""; iconName: sessionEntry.modelData.opened ? "expand_more" : "chevron_right"; onClicked: root.toggleProvider(sessionEntry.modelData.provider.id) }
                            StyledText { width: parent.width - 210; anchors.verticalCenter: parent.verticalCenter; text: sessionEntry.modelData.count + (sessionEntry.modelData.count === 1 ? " sessão" : " sessões"); color: Theme.surfaceVariantText; font.pixelSize: 12 }
                        }
                        IconButton { visible: sessionEntry.group; anchors.right: parent.right; anchors.rightMargin: 4; anchors.verticalCenter: parent.verticalCenter; iconName: "settings"; tooltipText: "Definições de " + (sessionEntry.modelData.provider?.name || ""); onClicked: root.request("settings", sessionEntry.modelData.provider.id, "", "") }
                        MouseArea {
                            id: sessionHover
                            visible: !sessionEntry.group
                            x: sessionEntry.indent + 23; width: sessionActions.x - x - 8; height: parent.height
                            hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: root.request("settings", sessionEntry.row.provider, sessionEntry.row.id, "")
                        }
                        Rectangle { visible: !sessionEntry.group && (sessionEntry.modelData.depth || 0) > 0; x: sessionEntry.indent - 5; y: 0; width: 1; height: parent.height; color: Theme.withAlpha(Theme.surfaceText, 0.13) }
                        IconButton {
                            visible: !sessionEntry.group && sessionEntry.modelData.children > 0
                            x: sessionEntry.indent - 4; y: 5; buttonSize: 24; iconSize: 16
                            iconName: sessionEntry.modelData.opened ? "expand_more" : "chevron_right"
                            tooltipText: sessionEntry.modelData.children + " subagentes · " + (sessionEntry.modelData.opened ? "recolher" : "expandir")
                            onClicked: root.toggleSession(sessionEntry.row.provider, sessionEntry.row.id)
                        }
                        Rectangle { visible: !sessionEntry.group && !sessionEntry.modelData.children; x: sessionEntry.indent + 6; y: 17; width: 6; height: 6; radius: 3; color: root.color(sessionEntry.row.state) }
                        Column {
                            visible: !sessionEntry.group
                            x: sessionEntry.indent + 23; y: 7; width: sessionActions.x - x - 12; spacing: 4
                            Row {
                                width: parent.width; spacing: 8
                                StyledText { width: parent.width - stateLabel.width - 8; text: sessionEntry.row.name || ""; color: sessionEntry.modelData.context ? Theme.surfaceVariantText : Theme.surfaceText; font.pixelSize: 14; font.weight: Font.Medium; elide: Text.ElideRight; textFormat: Text.PlainText }
                                StyledText { id: stateLabel; text: root.labels[sessionEntry.row.state] || ""; color: root.color(sessionEntry.row.state); font.pixelSize: 12 }
                            }
                            StyledText { width: parent.width; text: [sessionEntry.row.model, root.agentText(sessionEntry.row)].filter(Boolean).join(" · "); color: Theme.surfaceVariantText; font.pixelSize: 12; elide: Text.ElideRight; textFormat: Text.PlainText }
                            StyledText { width: parent.width; text: sessionEntry.row.cwd || "Projeto não publicado"; color: Theme.surfaceVariantText; font.pixelSize: 12; elide: Text.ElideMiddle; textFormat: Text.PlainText }
                        }
                        Row {
                            id: sessionActions
                            visible: !sessionEntry.group
                            anchors.right: parent.right; anchors.rightMargin: 4; anchors.verticalCenter: parent.verticalCenter; spacing: 2
                            SmallButton { objectName: "open-" + sessionEntry.row.id; text: root.activeStates.includes(sessionEntry.row.state) ? "Abrir" : "Retomar"; accent: true; enabled: !operation.running && !sessionEntry.row.archived; onClicked: root.request("open", sessionEntry.row.provider, sessionEntry.row.id, "") }
                            IconButton { objectName: "interrupt-" + sessionEntry.row.id; visible: ["working", "attention", "running"].includes(sessionEntry.row.state) && (sessionEntry.row.provider === "codex" || !!sessionEntry.row.process); iconName: "stop_circle"; tooltipText: "Interromper turno"; enabled: !operation.running; onClicked: root.request("interrupt", sessionEntry.row.provider, sessionEntry.row.id, "Interromper «" + sessionEntry.row.name + "»? A conversa é preservada.") }
                            IconButton { objectName: "archive-" + sessionEntry.row.id; visible: sessionEntry.row.provider === "codex" && !["working", "attention"].includes(sessionEntry.row.state); iconName: sessionEntry.row.archived ? "unarchive" : "archive"; tooltipText: sessionEntry.row.archived ? "Restaurar sessão" : "Arquivar sessão"; enabled: !operation.running; onClicked: root.request(sessionEntry.row.archived ? "unarchive" : "archive", sessionEntry.row.provider, sessionEntry.row.id, (sessionEntry.row.archived ? "Restaurar «" : "Arquivar «") + sessionEntry.row.name + "»?") }
                            IconButton { objectName: "settings-" + sessionEntry.row.id; iconName: "more_horiz"; tooltipText: "Detalhes e definições da sessão"; enabled: !operation.running; onClicked: root.request("settings", sessionEntry.row.provider, sessionEntry.row.id, "") }
                        }
                        Divider { visible: !sessionEntry.group; anchors.bottom: parent.bottom; x: sessionEntry.indent + 23; width: parent.width - x - 4 }
                    }
                }
            }
            Component {
                id: providers
                DankFlickable {
                    contentHeight: providerColumn.implicitHeight; clip: true
                    Column {
                        id: providerColumn
                        width: parent.width; spacing: 8
                        Repeater {
                            model: root.inventory.providers.filter(p => p.installed || root.showOtherProviders)
                            Rectangle {
                                id: providerCard
                                required property var modelData
                                readonly property var quota: root.quotas.providers[modelData.id] || {}
                                width: providerColumn.width; height: providerContents.implicitHeight + 24
                                radius: 8; color: Theme.withAlpha(Theme.surfaceText, 0.035)
                                Column {
                                    id: providerContents
                                    anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 12; spacing: 10
                                    Item {
                                        width: parent.width; height: 36
                                        Column {
                                            width: parent.width - providerActions.width - 12; spacing: 5
                                            Row {
                                                spacing: 7
                                                Rectangle { width: 6; height: 6; radius: 3; color: providerCard.modelData.running ? Theme.primary : Theme.surfaceVariantText; anchors.verticalCenter: parent.verticalCenter }
                                                StyledText { text: providerCard.modelData.name; color: Theme.surfaceText; font.pixelSize: 14; font.weight: Font.Medium }
                                                StyledText { text: (providerCard.quota.plan || providerCard.modelData.kind) + " · " + (providerCard.modelData.running ? "ativo" : (providerCard.modelData.installed ? "instalado" : "não instalado")); color: Theme.surfaceVariantText; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter }
                                            }
                                            StyledText {
                                                width: parent.width
                                                text: providerCard.modelData.active + " sessões · " + (providerCard.modelData.agents_exact ? "" : "≥ ") + providerCard.modelData.agents + " agentes" + (providerCard.modelData.history !== null ? " · " + providerCard.modelData.history + " no histórico" : "")
                                                color: Theme.surfaceVariantText; font.pixelSize: 12; elide: Text.ElideRight
                                            }
                                        }
                                        Row {
                                            id: providerActions
                                            anchors.right: parent.right; spacing: 3
                                            SmallButton { objectName: "new-" + providerCard.modelData.id; visible: !["ollama", "lmstudio"].includes(providerCard.modelData.id); text: "Nova sessão"; iconName: "add"; accent: true; enabled: providerCard.modelData.installed && !operation.running; onClicked: root.request("new", providerCard.modelData.id, "", "") }
                                            IconButton { objectName: "usage-" + providerCard.modelData.id; visible: ["codex", "claude", "copilot"].includes(providerCard.modelData.id); iconName: "open_in_new"; tooltipText: "Consumo da conta no browser"; enabled: !operation.running; onClicked: root.request("usage-page", providerCard.modelData.id, "", "") }
                                            SmallButton { objectName: "service-ollama"; visible: providerCard.modelData.id === "ollama"; text: providerCard.modelData.available ? "Parar motor" : "Iniciar motor"; iconName: "power_settings_new"; enabled: providerCard.modelData.installed && !operation.running; onClicked: root.request(providerCard.modelData.available ? "service-stop" : "service-start", "ollama", "", "Parar o Ollama? Os pedidos em curso serão interrompidos e os modelos saem da memória.") }
                                            IconButton { objectName: "settings-provider-" + providerCard.modelData.id; iconName: "settings"; tooltipText: "Definições de " + providerCard.modelData.name; enabled: !operation.running; onClicked: root.request("settings", providerCard.modelData.id, "", "") }
                                        }
                                    }
                                    QuotaBlock { width: parent.width; quota: providerCard.quota; visible: !!quota.note || !!quota.blocked || !!quota.updated || (quota.windows || []).length > 0 }
                                    StyledText {
                                        visible: providerCard.modelData.id === "ollama"; width: parent.width
                                        text: (root.stats.loaded ?? "—") + " modelos na memória · " + root.size(root.resources.model_memory) + " RAM/GPU · " + root.size(root.resources.model_vram) + " na GPU · sem quota cloud"
                                        color: Theme.surfaceVariantText; font.pixelSize: 12; wrapMode: Text.WordWrap
                                    }
                                    StyledText { visible: !providerCard.modelData.installed || (!providerCard.quota.note && !(providerCard.quota.windows || []).length && providerCard.modelData.id !== "ollama"); width: parent.width; text: providerCard.modelData.detail; color: Theme.surfaceVariantText; font.pixelSize: 12; wrapMode: Text.WordWrap }
                                }
                            }
                        }
                        SmallButton {
                            objectName: "other-providers"
                            visible: root.inventory.providers.some(p => !p.installed)
                            text: root.showOtherProviders ? "Ocultar providers não instalados" : "Outros providers (" + root.inventory.providers.filter(p => !p.installed).length + ")"
                            iconName: root.showOtherProviders ? "expand_less" : "expand_more"
                            onClicked: root.showOtherProviders = !root.showOtherProviders
                        }
                    }
                }
            }
            Component {
                id: models
                Item {
                    Column {
                        id: modelToolbar
                        width: parent.width; spacing: 9
                        Row {
                            spacing: 2
                            Repeater {
                                model: ["Todos · " + (root.stats.models ?? "—"), "Com sessão · " + (root.stats.models === null ? "—" : root.localModels.filter(m => m.clients.length > 0).length), "Na memória · " + (root.stats.loaded ?? "—"), "Só em disco · " + (root.stats.models === null ? "—" : root.localModels.filter(m => !m.loaded).length)]
                                SmallButton {
                                    required property string modelData
                                    required property int index
                                    objectName: "model-filter-" + index
                                    text: modelData; selected: root.modelFilter === index
                                    onClicked: root.modelFilter = index
                                }
                            }
                        }
                        Row {
                            width: parent.width; spacing: 6
                            StyledText {
                                width: parent.width - 30; anchors.verticalCenter: parent.verticalCenter
                                text: (root.stats.loaded ?? "—") + " na memória · " + root.size(root.resources.model_memory) + " (GPU " + root.size(root.resources.model_vram) + ")   ·   " + root.size(root.resources.disk) + " em modelos   ·   RAM disponível " + root.size(root.resources.ram_available)
                                color: Theme.surfaceVariantText; font.pixelSize: 12; elide: Text.ElideRight
                            }
                            IconButton { buttonSize: 24; iconSize: 15; iconName: "info_outline"; tooltipText: "Na memória: pronto para executar. Só em disco: instalado, carrega ao conversar.\nSessões: clientes detetados; não indica se o modelo está a gerar agora.\nTamanho lógico dos modelos: nomes alternativos contam uma vez, mas modelos distintos podem partilhar ficheiros.\nRAM disponível inclui memória recuperável pelo sistema." }
                        }
                        Divider {}
                    }
                    ListView {
                        id: modelList
                        anchors.top: modelToolbar.bottom; anchors.topMargin: 4; anchors.bottom: parent.bottom
                        width: parent.width; model: root.visibleModels; clip: true; spacing: 0
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: DankScrollbar { targetFlickable: modelList; opacity: _shouldShow ? 1 : 0.35 }
                        Column {
                            anchors.centerIn: parent; spacing: 8; visible: modelList.count === 0
                            StyledText { text: root.stats.models === null ? "Motor local desligado ou indisponível." : "Nenhum modelo corresponde a este filtro."; color: Theme.surfaceVariantText; font.pixelSize: 14 }
                            SmallButton { text: "Gerir Ollama"; iconName: "settings"; onClicked: root.request("settings", "ollama", "", "") }
                        }
                        delegate: Item {
                            id: modelEntry
                            required property var modelData
                            width: modelList.width; height: 84
                            Rectangle { anchors.fill: parent; radius: 6; color: modelHover.containsMouse ? Theme.withAlpha(Theme.surfaceText, 0.045) : "transparent" }
                            MouseArea { id: modelHover; x: 0; width: modelActions.x - 8; height: parent.height; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.request("model-settings", "ollama", modelEntry.modelData.name, "") }
                            Rectangle { x: 8; y: 18; width: 6; height: 6; radius: 3; color: modelEntry.modelData.loaded ? Theme.primary : Theme.withAlpha(Theme.surfaceText, 0.3) }
                            Column {
                                x: 25; y: 9; width: modelActions.x - x - 10; spacing: 5
                                Row {
                                    width: parent.width; spacing: 8
                                    StyledText { width: parent.width - residency.width - 8; text: modelEntry.modelData.name; color: Theme.surfaceText; font.pixelSize: 14; font.weight: Font.Medium; elide: Text.ElideRight; textFormat: Text.PlainText }
                                    StyledText { id: residency; text: modelEntry.modelData.loaded ? "Na RAM/GPU" : "Só em disco"; color: modelEntry.modelData.loaded ? Theme.primary : Theme.surfaceVariantText; font.pixelSize: 12 }
                                }
                                StyledText {
                                    width: parent.width
                                    text: (modelEntry.modelData.clients.length ? modelEntry.modelData.clients.length + " sessões · " + modelEntry.modelData.clients.map(c => root.providerName(c.provider)).join(", ") : "Sem sessões detetadas") + (modelEntry.modelData.capabilities_known === false ? " · Capacidades indisponíveis" : (modelEntry.modelData.embedding && !modelEntry.modelData.chat ? " · Embeddings" : ""))
                                    color: modelEntry.modelData.clients.length ? Theme.primary : Theme.surfaceVariantText; font.pixelSize: 12; elide: Text.ElideRight; textFormat: Text.PlainText
                                }
                                StyledText {
                                    width: parent.width
                                    text: (modelEntry.modelData.loaded ? root.size(modelEntry.modelData.memory) + " na memória · GPU " + root.size(modelEntry.modelData.vram) + " · " : "") + root.size(modelEntry.modelData.size) + " em disco" + (modelEntry.modelData.aliases.length ? " · +" + modelEntry.modelData.aliases.length + (modelEntry.modelData.aliases.length === 1 ? " nome" : " nomes") : "")
                                    color: Theme.surfaceVariantText; font.pixelSize: 12; elide: Text.ElideRight
                                }
                            }
                            Row {
                                id: modelActions
                                anchors.right: parent.right; anchors.rightMargin: 4; anchors.verticalCenter: parent.verticalCenter; spacing: 3
                                SmallButton { objectName: "chat-" + modelEntry.modelData.name; visible: modelEntry.modelData.chat; text: modelEntry.modelData.clients.length ? "Abrir" : "Conversar"; iconName: "chat_bubble_outline"; accent: true; enabled: !operation.running; onClicked: root.request("chat", "ollama", modelEntry.modelData.name, "") }
                                SmallButton { objectName: "memory-" + modelEntry.modelData.name; text: modelEntry.modelData.loaded ? "Libertar" : "Preparar"; iconName: modelEntry.modelData.loaded ? "eject" : "memory"; tooltipText: modelEntry.modelData.loaded ? "Libertar memória e fechar conversas deste modelo" : "Preparar na memória · já está instalado"; accent: modelEntry.modelData.loaded; enabled: !operation.running; onClicked: root.request(modelEntry.modelData.loaded ? "unload" : "load", "ollama", modelEntry.modelData.name, "Libertar «" + modelEntry.modelData.name + "» da RAM/GPU e fechar os terminais de conversa deste modelo? O ficheiro fica em disco.") }
                                IconButton { objectName: "settings-model-" + modelEntry.modelData.name; iconName: "more_horiz"; tooltipText: "Detalhes e opções do modelo"; enabled: !operation.running; onClicked: root.request("model-settings", "ollama", modelEntry.modelData.name, "") }
                            }
                            Divider { anchors.bottom: parent.bottom; x: 25; width: parent.width - x - 4 }
                        }
                    }
                }
            }
            Component {
                id: details
                DankFlickable {
                    contentHeight: detailColumn.implicitHeight; clip: true
                    Column {
                        id: detailColumn
                        width: parent.width; spacing: 12
                        Flow {
                            width: parent.width; spacing: 6
                            SmallButton { visible: root.detail?.kind === "session"; text: "Abrir sessão"; iconName: "open_in_new"; accent: true; enabled: !operation.running && !root.detail?.archived; onClicked: root.request("open", root.detail.provider, root.detail.id, "") }
                            SmallButton { visible: root.detail?.kind === "model" && !!root.detail?.chat; text: "Conversar"; iconName: "chat_bubble_outline"; accent: true; enabled: !operation.running; onClicked: root.request("chat", "ollama", root.detail.id, "") }
                            SmallButton { visible: root.detail?.kind === "provider" && root.detail?.provider === "ollama"; text: root.inventory.providers.find(p => p.id === "ollama")?.available ? "Parar motor" : "Iniciar motor"; iconName: "power_settings_new"; enabled: !operation.running; onClicked: root.request(root.inventory.providers.find(p => p.id === "ollama")?.available ? "service-stop" : "service-start", "ollama", "", "Parar o motor? Interrompe os pedidos em curso e retira os modelos da memória.") }
                            SmallButton { objectName: "detail-edit"; visible: !!root.detail?.editable; text: "Editar definições"; iconName: "edit"; enabled: !operation.running; onClicked: root.request("edit-config", root.detail.provider, "", "") }
                            SmallButton { objectName: "detail-project"; visible: !!root.detail?.project_config; text: "Projeto"; iconName: "tune"; tooltipText: "Editar definições do projeto"; enabled: !operation.running; onClicked: root.request("project-config", root.detail.provider, root.detail.id, "") }
                            SmallButton { objectName: "detail-folder"; visible: !!root.detail?.cwd; text: "Pasta"; iconName: "folder_open"; enabled: !operation.running; onClicked: root.request("folder", root.detail.provider, root.detail.id, "") }
                            SmallButton { objectName: "detail-usage"; visible: ["codex", "claude", "copilot"].includes(root.detail?.provider); text: "Consumo da conta"; iconName: "open_in_new"; enabled: !operation.running; onClicked: root.request("usage-page", root.detail.provider, "", "") }
                            SmallButton { objectName: "detail-docs"; text: "Documentação"; iconName: "help_outline"; enabled: !operation.running; onClicked: root.request("docs", root.detail.provider, "", "") }
                        }
                        Divider {}
                        Column {
                            visible: root.detail?.kind === "model"; width: parent.width; spacing: 8
                            Row {
                                spacing: 8
                                SmallButton { objectName: "detail-memory"; text: root.detail?.loaded ? "Libertar memória" : "Preparar na memória"; iconName: "memory"; selected: true; enabled: !operation.running; onClicked: root.request(root.detail.loaded ? "unload" : "load", "ollama", root.detail.id, "Libertar o modelo da memória e fechar os seus terminais de conversa? O ficheiro permanece em disco.") }
                                StyledText { anchors.verticalCenter: parent.verticalCenter; text: root.detail?.loaded ? "Pronto a executar" : "Já instalado · carrega ao conversar"; color: Theme.surfaceVariantText; font.pixelSize: 12 }
                            }
                            Row {
                                spacing: 6
                                StyledText { text: "Libertar após inatividade"; color: Theme.surfaceVariantText; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter }
                                Repeater {
                                    model: ["5 min", "10 min", "30 min", "1 hora"]
                                    SmallButton {
                                        required property string modelData
                                        required property int index
                                        text: modelData; selected: ["5m", "10m", "30m", "1h"][index] === root.keepAlive
                                        onClicked: root.keepAlive = ["5m", "10m", "30m", "1h"][index]
                                    }
                                }
                            }
                        }
                        QuotaBlock { width: parent.width; visible: root.detail?.kind === "provider" && !!root.quotas.providers[root.detail?.provider]; quota: root.quotas.providers[root.detail?.provider] || {}; expanded: true }
                        Column {
                            width: parent.width; spacing: 0
                            Repeater {
                                model: root.detail?.fields || []
                                Column {
                                    id: fieldRow
                                    required property var modelData
                                    width: detailColumn.width; spacing: 8
                                    Row {
                                        width: parent.width; spacing: 16
                                        topPadding: 9; bottomPadding: 9
                                        StyledText { width: 170; text: fieldRow.modelData.label; color: Theme.surfaceVariantText; font.pixelSize: 12; wrapMode: Text.WordWrap }
                                        StyledText { width: parent.width - 186; text: fieldRow.modelData.bytes !== undefined ? root.size(fieldRow.modelData.bytes) : fieldRow.modelData.value; color: Theme.surfaceText; font.pixelSize: 12; wrapMode: Text.WrapAnywhere; textFormat: Text.PlainText }
                                    }
                                    Divider {}
                                }
                            }
                        }
                        StyledText {
                            visible: root.detail?.kind === "model" && (root.localModels.find(m => m.name === root.detail?.id)?.aliases || []).length > 0
                            width: parent.width; text: "Outros nomes: " + (root.localModels.find(m => m.name === root.detail?.id)?.aliases || []).join(", ")
                            color: Theme.surfaceVariantText; font.pixelSize: 12; wrapMode: Text.WrapAnywhere; textFormat: Text.PlainText
                        }
                        StyledText { visible: (root.detail?.clients || root.detail?.children || []).length > 0; text: root.detail?.kind === "model" ? "Sessões com este modelo" : "Subagentes abertos"; color: Theme.surfaceText; font.pixelSize: 14; font.weight: Font.Medium }
                        Repeater {
                            model: root.detail?.clients || root.detail?.children || []
                            Row {
                                required property var modelData
                                width: detailColumn.width; spacing: 8
                                StyledText { width: parent.width - 110; anchors.verticalCenter: parent.verticalCenter; text: modelData.name + " · " + (root.labels[modelData.state] || ""); color: Theme.surfaceVariantText; font.pixelSize: 12; elide: Text.ElideRight; textFormat: Text.PlainText }
                                SmallButton { text: "Ver sessão"; iconName: "chevron_right"; enabled: !operation.running; onClicked: root.request("settings", modelData.provider || root.detail.provider, modelData.id, "") }
                            }
                        }
                        StyledText { visible: !!root.detail?.editable; width: parent.width; text: "As definições abrem no editor. Sessões já abertas podem ter opções próprias."; color: Theme.surfaceVariantText; font.pixelSize: 12; wrapMode: Text.WordWrap }
                    }
                }
            }
        }
    }
}
