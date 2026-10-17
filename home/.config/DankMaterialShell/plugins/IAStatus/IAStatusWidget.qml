import QtQuick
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
    readonly property var stats: inventory.summary || {}
    property var localModels: []
    readonly property var visibleModels: localModels.filter(m => modelFilter === 0 || (modelFilter === 1 && m.clients.length > 0) || (modelFilter === 2 && m.loaded) || (modelFilter === 3 && !m.loaded))
    readonly property var resources: inventory.resources || {}
    readonly property var activeStates: ["working", "attention", "idle", "running"]
    readonly property var labels: ({working: "A trabalhar", attention: "Precisa de atenção", idle: "À espera",
        running: "Em execução · detalhe indisponível", saved: "Guardada", archived: "Arquivada"})
    readonly property var tree: root.buildTree(inventory.sessions || [], inventory.providers || [], stateFilter, query, openProviders, openSessions)
    readonly property bool quotaWarning: Object.values(quotas.providers || {}).some(p => !p.stale && (p.blocked || (p.windows || []).some(w => w.used >= 85)))
    readonly property string quotaWarningText: Object.entries(quotas.providers || {}).filter(pair => !pair[1].stale && (pair[1].blocked || (pair[1].windows || []).some(w => w.used >= 85))).map(pair => providerName(pair[0]) + ": " + (pair[1].blocked ? "utilização incluída bloqueada" : Math.max(...pair[1].windows.map(w => w.used)).toFixed(1) + "% utilizado")).join(" · ")
    ListModel { id: sessionModel }
    Component.onCompleted: { ready = true; syncSessions(); }
    onTreeChanged: { if (ready) syncSessions(); }
    popoutWidth: 800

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
            const opened = openProviders[provider.id] !== false;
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
    function agentText(row) { return (row.agents_exact ? "" : "≥ ") + row.agents_active + " agentes abertos" + (row.agents_total !== null ? " · " + row.agents_total + " registados" : " · subagentes não publicados"); }
    function toggleProvider(id) { const v = Object.assign({}, openProviders); v[id] = v[id] === false; openProviders = v; }
    function toggleSession(provider, id) { const v = Object.assign({}, openSessions); const k = provider + ":" + id; v[k] = !v[k]; openSessions = v; }
    function refresh() { if (!read.running) read.running = true; }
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
        function status(): string { return JSON.stringify({version: 7, summary: root.stats, stale: root.stale, visible: root.panelOpen, busy: operation.running, rows: root.tree.length, tab: root.tab, filter: root.stateFilter, message: root.message, failed: root.failed, detail: root.detail?.kind || "", confirmation: !!root.confirmation, quota: root.quotas}); }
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
            implicitHeight: 720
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
                spacing: Theme.spacingS
                Row {
                    width: parent.width
                    StyledText { width: parent.width - 120; anchors.verticalCenter: parent.verticalCenter; text: "IA · sessões e consumo"; color: Theme.surfaceText; font.pixelSize: Theme.fontSizeLarge; font.weight: Font.Medium }
                    DankButton { objectName: "refresh"; width: 120; text: read.running || usageRead.running ? "A atualizar…" : "Atualizar"; iconName: "refresh"; enabled: !read.running && !usageRead.running; onClicked: { root.refresh(); root.refreshUsage(true); } }
                }
                Row {
                    width: parent.width
                    spacing: Theme.spacingS
                    Repeater {
                        model: [
                            {value: (root.stats.active_providers || 0) + " / " + (root.stats.installed || 0), label: "providers ativos / instalados"},
                            {value: (root.stats.sessions || 0) + " sessões", label: (root.stats.working || 0) + " agentes a trabalhar"},
                            {value: (root.stats.agents || 0) + " agentes", label: (root.stats.attention || 0) + " precisam de atenção"},
                            {value: root.stats.loaded === null || root.stats.loaded === undefined ? "—" : (root.stats.loaded + " / " + root.stats.models), label: "modelos na memória / em disco"}
                        ]
                        Rectangle {
                            required property var modelData
                            width: (header.width - Theme.spacingS * 3) / 4
                            height: 68
                            radius: Theme.cornerRadius
                            color: Theme.surfaceContainerHigh
                            Column {
                                anchors.fill: parent; anchors.margins: Theme.spacingS; spacing: 3
                                StyledText { text: modelData.value; color: Theme.primary; font.pixelSize: Theme.fontSizeMedium; font.weight: Font.Medium }
                                StyledText { width: parent.width; text: modelData.label; color: Theme.surfaceVariantText; wrapMode: Text.WordWrap; font.pixelSize: Theme.fontSizeSmall }
                            }
                        }
                    }
                }
                DankButtonGroup {
                    width: parent.width
                    selectionMode: "single"
                    model: ["Sessões", "Providers e consumo", "Modelos locais"]
                    currentIndex: root.tab
                    onSelectionChanged: (index, selected) => { if (selected) { root.tab = index; root.detail = null; root.confirmation = null; } }
                }
                DankButton { visible: !!root.detail; objectName: "back"; text: "Voltar à lista"; iconName: "arrow_back"; onClicked: root.detail = null }
                StyledText { width: parent.width; visible: root.quotaWarning; text: "Quota perto do limite · " + root.quotaWarningText; color: Theme.warning; wrapMode: Text.WordWrap; font.pixelSize: Theme.fontSizeSmall }
                DankButtonGroup {
                    visible: root.tab === 0 && !root.detail
                    width: parent.width; selectionMode: "single"; model: ["Todas", "Ativas", "Guardadas", "Arquivadas"]
                    currentIndex: root.stateFilter
                    onSelectionChanged: (index, selected) => { if (selected) root.stateFilter = index; }
                }
                DankTextField {
                    width: parent.width; visible: root.tab === 0 && !root.detail
                    placeholderText: "Pesquisar em todo o histórico: sessão, projeto, modelo…"
                    text: root.query; onTextChanged: root.query = text
                }
                StyledText {
                    width: parent.width; visible: root.stale || !!root.message || root.inventory.notes.length > 0
                    text: (root.stale ? "Dados desatualizados. " : "") + (root.message || root.inventory.notes.join(" "))
                    color: root.failed || root.stale ? Theme.warning : Theme.surfaceVariantText
                    wrapMode: Text.WordWrap; font.pixelSize: Theme.fontSizeSmall; textFormat: Text.PlainText
                }
                Rectangle {
                    width: parent.width; height: visible ? confirmColumn.implicitHeight + Theme.spacingM * 2 : 0
                    visible: !!root.confirmation; radius: Theme.cornerRadius; color: Theme.withAlpha(Theme.warning, 0.12)
                    Column {
                        id: confirmColumn
                        anchors.fill: parent; anchors.margins: Theme.spacingM; spacing: Theme.spacingS
                        StyledText { width: parent.width; text: root.confirmation?.title || ""; color: Theme.surfaceText; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
                        Row {
                            spacing: Theme.spacingS
                            DankButton { objectName: "confirm"; text: "Confirmar"; enabled: !operation.running; onClicked: root.confirm() }
                            DankButton { objectName: "cancel"; text: "Cancelar"; onClicked: root.confirmation = null }
                        }
                    }
                }
            }
            Loader {
                anchors.top: header.bottom; anchors.topMargin: Theme.spacingS
                anchors.bottom: footer.top; anchors.bottomMargin: Theme.spacingS
                width: parent.width
                sourceComponent: root.detail ? details : (root.tab === 1 ? providers : (root.tab === 2 ? models : sessions))
            }
            StyledText {
                id: footer
                anchors.bottom: parent.bottom; width: parent.width
                text: "Monitorização local · ≥ indica contagem mínima · quotas têm a sua própria data de atualização."
                font.pixelSize: Theme.fontSizeSmall; color: Theme.surfaceVariantText; wrapMode: Text.WordWrap
            }
            Component {
                id: sessions
                ListView {
                    id: sessionList
                    clip: true; spacing: Theme.spacingS; model: sessionModel
                    Component.onCompleted: root.listItem = sessionList
                    Component.onDestruction: { if (root.listItem === sessionList) root.listItem = null; }
                    StyledText { anchors.centerIn: parent; visible: sessionList.count === 0; text: "Nenhuma sessão corresponde aos filtros."; color: Theme.surfaceVariantText }
                    delegate: Rectangle {
                        required property string payload
                        readonly property var modelData: JSON.parse(payload)
                        readonly property bool group: modelData.kind === "provider"
                        readonly property var row: modelData.row || {}
                        width: sessionList.width; height: group ? 48 : 146
                        radius: Theme.cornerRadius; color: group ? Theme.surfaceContainerHighest : Theme.surfaceContainerHigh
                        Row {
                            visible: group; anchors.fill: parent; anchors.margins: Theme.spacingS; spacing: Theme.spacingS
                            DankButton { objectName: "tree-" + (modelData.provider?.id || ""); text: modelData.provider?.name || ""; buttonHeight: 34; iconName: modelData.opened ? "expand_more" : "chevron_right"; onClicked: root.toggleProvider(modelData.provider.id) }
                            StyledText { anchors.verticalCenter: parent.verticalCenter; width: Math.max(0, parent.width - 320); text: modelData.count + " registos no filtro"; color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall }
                            DankButton { text: "Definições"; buttonHeight: 34; onClicked: root.request("settings", modelData.provider.id, "", "") }
                        }
                        Column {
                            visible: !group; anchors.fill: parent; anchors.margins: Theme.spacingS; anchors.leftMargin: Theme.spacingS + (modelData.depth || 0) * 16; spacing: 4
                            Row {
                                width: parent.width
                                StyledText { width: parent.width - 210; text: row.name || ""; color: Theme.surfaceText; font.weight: Font.Medium; elide: Text.ElideRight; textFormat: Text.PlainText }
                                StyledText { width: 210; text: root.labels[row.state] || ""; color: root.color(row.state); horizontalAlignment: Text.AlignRight; font.pixelSize: Theme.fontSizeSmall }
                            }
                            StyledText { width: parent.width; text: [row.model, root.agentText(row)].filter(Boolean).join(" · "); color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall; elide: Text.ElideRight; textFormat: Text.PlainText }
                            StyledText { width: parent.width; text: row.cwd || "Pasta não publicada pela ferramenta"; color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall; elide: Text.ElideMiddle; textFormat: Text.PlainText }
                            Row {
                                spacing: Theme.spacingS
                                DankButton { objectName: "open-" + row.id; text: root.activeStates.includes(row.state) ? "Abrir" : "Retomar"; iconName: "open_in_new"; buttonHeight: 34; enabled: !operation.running && !row.archived; onClicked: root.request("open", row.provider, row.id, "") }
                                DankButton { objectName: "settings-" + row.id; text: "Definições"; iconName: "settings"; buttonHeight: 34; enabled: !operation.running; onClicked: root.request("settings", row.provider, row.id, "") }
                                DankButton { objectName: "interrupt-" + row.id; visible: ["working", "attention", "running"].includes(row.state) && (row.provider === "codex" || !!row.process); text: "Interromper"; buttonHeight: 34; enabled: !operation.running; onClicked: root.request("interrupt", row.provider, row.id, "Interromper «" + row.name + "»? A conversa é preservada.") }
                                DankButton { objectName: "archive-" + row.id; visible: row.provider === "codex" && !["working", "attention"].includes(row.state); text: row.archived ? "Restaurar" : "Arquivar"; buttonHeight: 34; enabled: !operation.running; onClicked: root.request(row.archived ? "unarchive" : "archive", row.provider, row.id, (row.archived ? "Restaurar «" : "Arquivar «") + row.name + "»?") }
                            }
                            StyledText {
                                visible: modelData.children > 0; text: (modelData.opened ? "▾ Ocultar " : "▸ Mostrar ") + modelData.children + " subagentes"; color: Theme.primary; font.pixelSize: Theme.fontSizeSmall
                                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.toggleSession(row.provider, row.id) }
                            }
                        }
                    }
                }
            }
            Component {
                id: providers
                DankFlickable {
                    contentHeight: providerColumn.implicitHeight; clip: true
                    Column {
                        id: providerColumn
                        width: parent.width; spacing: Theme.spacingS
                        Repeater {
                            model: root.inventory.providers
                            Rectangle {
                                id: providerCard
                                required property var modelData
                                readonly property var quota: root.quotas.providers[modelData.id] || {}
                                width: providerColumn.width; height: cardColumn.implicitHeight + Theme.spacingM * 2
                                radius: Theme.cornerRadius; color: Theme.surfaceContainerHigh
                                Column {
                                    id: cardColumn
                                    anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: Theme.spacingM; spacing: Theme.spacingS
                                    Row {
                                        width: parent.width
                                        StyledText { width: parent.width - 130; text: modelData.name + (providerCard.quota.plan ? " · " + providerCard.quota.plan : ""); color: Theme.surfaceText; font.weight: Font.Medium }
                                        StyledText { width: 130; text: modelData.installed ? modelData.kind : "Não instalado"; horizontalAlignment: Text.AlignRight; color: modelData.running ? Theme.primary : Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall }
                                    }
                                    StyledText { width: parent.width; text: modelData.active + " sessões abertas · " + (modelData.agents_exact ? "" : "≥ ") + modelData.agents + " agentes" + (modelData.history !== null ? " · " + modelData.history + " no histórico" : ""); color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall; wrapMode: Text.WordWrap }
                                    StyledText { width: parent.width; text: modelData.detail; color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall; wrapMode: Text.WordWrap }
                                    Repeater {
                                        model: providerCard.quota.windows || []
                                        Column {
                                            required property var modelData
                                            width: cardColumn.width; spacing: 4
                                            StyledText { width: parent.width; text: modelData.label + " · " + modelData.used + "% utilizado · " + Math.max(0, 100 - modelData.used) + "% disponível"; color: modelData.used >= 85 ? Theme.warning : Theme.surfaceText; font.pixelSize: Theme.fontSizeSmall; textFormat: Text.PlainText }
                                            Rectangle {
                                                width: parent.width; height: 5; radius: 3; color: Theme.surfaceContainerHighest
                                                Rectangle { width: parent.width * Math.min(1, Math.max(0, modelData.used / 100)); height: parent.height; radius: 3; color: modelData.used >= 85 ? Theme.warning : Theme.primary }
                                            }
                                            StyledText { visible: !!modelData.reset || !modelData.reset_label; text: modelData.reset ? "Renova a " + new Date(modelData.reset * 1000).toLocaleString(Qt.locale("pt_PT"), "ddd d MMM, HH:mm") : "Renovação não publicada"; color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall }
                                            StyledText { visible: !!modelData.reset_label && !modelData.reset; text: "Renovação: " + (modelData.reset_label || ""); color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall }
                                            StyledText { visible: modelData.entitlement !== undefined && modelData.entitlement !== null; text: "Disponível: " + modelData.remaining + " / " + modelData.entitlement + (modelData.additional ? " · utilização adicional permitida" : ""); color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall }
                                        }
                                    }
                                    StyledText { width: parent.width; visible: !!providerCard.quota.blocked || !!providerCard.quota.note; text: providerCard.quota.blocked ? "O provider indica que a utilização incluída está bloqueada." : (providerCard.quota.note || ""); color: providerCard.quota.blocked || providerCard.quota.stale ? Theme.warning : Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall; wrapMode: Text.WordWrap }
                                    StyledText { visible: !!providerCard.quota.account; text: "Conta GitHub CLI: " + (providerCard.quota.account || ""); color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall }
                                    StyledText { visible: !!providerCard.quota.updated; text: (providerCard.quota.stale ? "Último valor disponível: " : "Quota atualizada: ") + new Date((providerCard.quota.updated || 0) * 1000).toLocaleTimeString(Qt.locale(), "HH:mm"); color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall }
                                    StyledText { visible: modelData.id === "ollama"; text: "RAM/GPU dos modelos: " + root.size(root.resources.model_memory) + " · GPU: " + root.size(root.resources.model_vram) + " · sem quota cloud no motor local"; color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall }
                                    Flow {
                                        width: parent.width; spacing: Theme.spacingS
                                        DankButton { objectName: "new-" + modelData.id; visible: !["ollama", "lmstudio"].includes(modelData.id); text: "Nova sessão"; iconName: "add"; buttonHeight: 34; enabled: modelData.installed && !operation.running; onClicked: root.request("new", modelData.id, "", "") }
                                        DankButton { objectName: "settings-provider-" + modelData.id; text: "Definições"; iconName: "settings"; buttonHeight: 34; enabled: !operation.running; onClicked: root.request("settings", modelData.id, "", "") }
                                        DankButton { objectName: "usage-" + modelData.id; visible: ["codex", "claude", "copilot"].includes(modelData.id); text: "Consumo da conta"; buttonHeight: 34; enabled: !operation.running; onClicked: root.request("usage-page", modelData.id, "", "") }
                                        DankButton { objectName: "service-ollama"; visible: modelData.id === "ollama"; text: modelData.available ? "Parar motor" : "Iniciar motor"; buttonHeight: 34; enabled: modelData.installed && !operation.running; onClicked: root.request(modelData.available ? "service-stop" : "service-start", "ollama", "", "Parar o Ollama? Os pedidos em curso serão interrompidos e os modelos saem da memória.") }
                                    }
                                }
                            }
                        }
                    }
                }
            }
            Component {
                id: models
                Column {
                    spacing: Theme.spacingS
                    Row {
                        width: parent.width; spacing: Theme.spacingS
                        Repeater {
                            model: [
                                {value: root.stats.models === null ? "—" : root.localModels.reduce((n, m) => n + m.clients.length, 0), label: "sessões detetadas", icon: "chat"},
                                {value: root.stats.loaded === null ? "—" : root.stats.loaded, label: "modelos na RAM/GPU", icon: "memory"},
                                {value: root.stats.models === null ? "—" : root.localModels.filter(m => !m.loaded).length, label: "modelos só em disco", icon: "hard_drive"}
                            ]
                            Rectangle {
                                required property var modelData
                                width: (parent.width - Theme.spacingS * 2) / 3; height: 54
                                radius: Theme.cornerRadius; color: Theme.surfaceContainerHigh
                                Row {
                                    anchors.centerIn: parent; spacing: Theme.spacingS
                                    DankIcon { name: modelData.icon; color: Theme.primary; size: 22; anchors.verticalCenter: parent.verticalCenter }
                                    Column {
                                        StyledText { text: modelData.value; color: Theme.primary; font.weight: Font.Medium }
                                        StyledText { text: modelData.label; color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall }
                                    }
                                }
                            }
                        }
                    }
                    StyledText { width: parent.width; text: "RAM livre: " + root.size(root.resources.ram_available) + " · modelos na RAM/GPU: " + root.size(root.resources.model_memory) + " (GPU: " + root.size(root.resources.model_vram) + ") · disco: " + root.size(root.resources.disk); color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall; wrapMode: Text.WordWrap }
                    DankButtonGroup {
                        width: parent.width; selectionMode: "single"; model: ["Todos", "Com sessão", "Na memória", "Só em disco"]
                        currentIndex: root.modelFilter
                        onSelectionChanged: (index, selected) => { if (selected) root.modelFilter = index; }
                    }
                    StyledText { width: parent.width; text: "Na memória = pronto para executar. As sessões indicam clientes detetados; o Ollama não publica se está a gerar neste instante."; color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall; wrapMode: Text.WordWrap }
                    ListView {
                        id: modelList
                        width: parent.width; height: parent.height - y
                        model: root.visibleModels; clip: true; spacing: Theme.spacingS
                        Column {
                            anchors.centerIn: parent; spacing: Theme.spacingS; visible: modelList.count === 0
                            StyledText { text: root.stats.models === null ? "Motor local desligado ou indisponível." : "Nenhum modelo corresponde a este filtro."; color: Theme.surfaceVariantText }
                            DankButton { text: "Gerir Ollama"; onClicked: root.request("settings", "ollama", "", "") }
                        }
                        delegate: Rectangle {
                            required property var modelData
                            width: modelList.width; height: modelData.aliases.length ? 152 : 132
                            radius: Theme.cornerRadius; color: Theme.surfaceContainerHigh
                            Column {
                                anchors.fill: parent; anchors.margins: Theme.spacingS; spacing: 5
                                Row {
                                    width: parent.width
                                    StyledText { width: parent.width - 155; text: modelData.name; color: Theme.surfaceText; font.weight: Font.Medium; elide: Text.ElideRight; textFormat: Text.PlainText }
                                    StyledText { width: 155; text: modelData.loaded ? "● Na RAM/GPU" : "○ Só em disco"; color: modelData.loaded ? Theme.primary : Theme.surfaceVariantText; horizontalAlignment: Text.AlignRight; font.pixelSize: Theme.fontSizeSmall }
                                }
                                StyledText { width: parent.width; text: (modelData.clients.length ? modelData.clients.length + " sessões: " + modelData.clients.map(c => root.providerName(c.provider)).join(", ") : "Sem sessões detetadas") + (modelData.embedding && !modelData.chat ? " · Embeddings / vetorização" : " · Conversa"); color: modelData.clients.length ? Theme.primary : Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall; elide: Text.ElideRight; textFormat: Text.PlainText }
                                StyledText { width: parent.width; text: modelData.loaded ? "Memória: " + root.size(modelData.memory) + " · GPU: " + root.size(modelData.vram) + " · ficheiro: " + root.size(modelData.size) : [root.size(modelData.size) + " já descarregados", modelData.parameters, modelData.quantization].filter(Boolean).join(" · "); color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall; elide: Text.ElideRight }
                                StyledText { visible: modelData.aliases.length > 0; width: parent.width; text: "Mesmo modelo, outros nomes: " + modelData.aliases.join(", "); color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall; elide: Text.ElideRight; textFormat: Text.PlainText }
                                Row {
                                    spacing: Theme.spacingS
                                    DankButton { objectName: "chat-" + modelData.name; visible: modelData.chat; text: modelData.clients.length ? "Abrir conversa" : "Conversar"; iconName: "chat"; buttonHeight: 34; enabled: !operation.running; onClicked: root.request("chat", "ollama", modelData.name, "") }
                                    DankButton { objectName: "memory-" + modelData.name; text: modelData.loaded ? "Libertar memória" : "Preparar na memória"; buttonHeight: 34; enabled: !operation.running; onClicked: root.request(modelData.loaded ? "unload" : "load", "ollama", modelData.name, "Libertar «" + modelData.name + "» da RAM/GPU e fechar os terminais de conversa deste modelo? O ficheiro fica em disco.") }
                                    DankButton { objectName: "settings-model-" + modelData.name; text: "Detalhes e opções"; iconName: "settings"; buttonHeight: 34; enabled: !operation.running; onClicked: root.request("model-settings", "ollama", modelData.name, "") }
                                }
                            }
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
                        width: parent.width; spacing: Theme.spacingM
                        StyledText { width: parent.width; text: root.detail?.title || ""; color: Theme.surfaceText; font.pixelSize: Theme.fontSizeLarge; font.weight: Font.Medium; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
                        Repeater {
                            model: root.detail?.fields || []
                            Column {
                                required property var modelData
                                width: detailColumn.width; spacing: 3
                                StyledText { text: modelData.label; color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall }
                                StyledText { width: parent.width; text: modelData.bytes !== undefined ? root.size(modelData.bytes) : modelData.value; color: Theme.surfaceText; wrapMode: Text.WrapAnywhere; textFormat: Text.PlainText }
                            }
                        }
                        Column {
                            visible: root.detail?.kind === "model"; width: parent.width; spacing: Theme.spacingS
                            StyledText { text: "Libertar automaticamente após inatividade"; color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall }
                            DankButtonGroup { width: parent.width; selectionMode: "single"; model: ["5 min", "10 min", "30 min", "1 hora"]; currentIndex: ["5m", "10m", "30m", "1h"].indexOf(root.keepAlive); onSelectionChanged: (index, selected) => { if (selected) root.keepAlive = ["5m", "10m", "30m", "1h"][index]; } }
                            DankButton { objectName: "detail-memory"; text: root.detail?.loaded ? "Libertar memória" : "Preparar na memória"; enabled: !operation.running; onClicked: root.request(root.detail.loaded ? "unload" : "load", "ollama", root.detail.id, "Libertar o modelo da memória e fechar os seus terminais de conversa? O ficheiro permanece em disco.") }
                        }
                        Flow {
                            width: parent.width; spacing: Theme.spacingS
                            DankButton { visible: root.detail?.kind === "session"; text: "Abrir sessão"; buttonHeight: 36; enabled: !operation.running && !root.detail?.archived; onClicked: root.request("open", root.detail.provider, root.detail.id, "") }
                            DankButton { visible: root.detail?.kind === "model" && !!root.detail?.chat; text: "Conversar"; buttonHeight: 36; enabled: !operation.running; onClicked: root.request("chat", "ollama", root.detail.id, "") }
                            DankButton { visible: root.detail?.kind === "provider" && root.detail?.provider === "ollama"; text: root.inventory.providers.find(p => p.id === "ollama")?.available ? "Parar motor local" : "Iniciar motor local"; buttonHeight: 36; enabled: !operation.running; onClicked: root.request(root.inventory.providers.find(p => p.id === "ollama")?.available ? "service-stop" : "service-start", "ollama", "", "Parar o motor? Interrompe os pedidos em curso e retira os modelos da memória.") }
                            DankButton { objectName: "detail-edit"; visible: !!root.detail?.editable; text: "Editar definições do provider"; iconName: "settings"; buttonHeight: 36; enabled: !operation.running; onClicked: root.request("edit-config", root.detail.provider, "", "") }
                            DankButton { objectName: "detail-project"; visible: !!root.detail?.project_config; text: "Definições do projeto"; buttonHeight: 36; enabled: !operation.running; onClicked: root.request("project-config", root.detail.provider, root.detail.id, "") }
                            DankButton { objectName: "detail-folder"; visible: !!root.detail?.cwd; text: "Abrir pasta"; iconName: "folder_open"; buttonHeight: 36; enabled: !operation.running; onClicked: root.request("folder", root.detail.provider, root.detail.id, "") }
                            DankButton { objectName: "detail-usage"; visible: ["codex", "claude", "copilot"].includes(root.detail?.provider); text: "Consumo da conta"; buttonHeight: 36; enabled: !operation.running; onClicked: root.request("usage-page", root.detail.provider, "", "") }
                            DankButton { objectName: "detail-docs"; text: "Documentação"; buttonHeight: 36; enabled: !operation.running; onClicked: root.request("docs", root.detail.provider, "", "") }
                        }
                        StyledText { visible: (root.detail?.clients || root.detail?.children || []).length > 0; text: root.detail?.kind === "model" ? "Sessões detetadas com este modelo" : "Subagentes abertos"; color: Theme.surfaceText; font.weight: Font.Medium }
                        Repeater {
                            model: root.detail?.clients || root.detail?.children || []
                            Row {
                                required property var modelData
                                width: detailColumn.width; spacing: Theme.spacingS
                                StyledText { width: parent.width - 150; anchors.verticalCenter: parent.verticalCenter; text: modelData.name + " · " + (root.labels[modelData.state] || ""); color: Theme.surfaceVariantText; elide: Text.ElideRight; textFormat: Text.PlainText }
                                DankButton { text: "Ver sessão"; buttonHeight: 34; enabled: !operation.running; onClicked: root.request("settings", modelData.provider || root.detail.provider, modelData.id, "") }
                            }
                        }
                        StyledText { visible: !!root.detail?.editable; width: parent.width; text: "As definições abrem no editor gráfico. Os valores por omissão aplicam-se conforme as regras do provider; uma sessão aberta pode ter opções próprias."; color: Theme.surfaceVariantText; font.pixelSize: Theme.fontSizeSmall; wrapMode: Text.WordWrap }
                    }
                }
            }
        }
    }
}
