//@ pragma IconTheme Papirus-Dark
//@ pragma Env QS_NO_RELOAD_POPUP=1
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland

// Vista geral 3D dos workspaces (estilo GNOME + coverflow).
// Abre com SUPER+Tab ou 3 dedos para cima; um painel por ecrã, cada um com os seus workspaces.
ShellRoot {
    id: root

    property bool opened: false
    property bool mapped: false
    property bool armed: false
    property real progress: 0
    property string pendingWindow: ""
    property int pendingWorkspace: 0
    property string lastAction: "loaded"
    property var views: []
    property real rounding: 10
    property real borderSize: 2
    // Perfil Autonomia (comando "perfil"): pré-visualizações sem captura ao vivo.
    property bool poupanca: false
    Component.onCompleted: root.lua("minimized.set_overview(false)")

    FileView {
        path: (Quickshell.env("XDG_STATE_HOME") || Quickshell.env("HOME") + "/.local/state") + "/hypr/perfil"
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: root.poupanca = /^perfil\tautonomia$/m.test(text())
        onLoadFailed: root.poupanca = false
    }

    // Preferências (~/.config/quickshell/spatial.json; botão ⚙ na vista ou "ipc call overview pref").
    // Valores em falta ou de outro tipo ficam no valor por omissão.
    property var prefs: ({})
    readonly property bool hotCorner: typeof prefs.cantoAtivo === "boolean" ? prefs.cantoAtivo : true
    readonly property int hotCornerDelay: typeof prefs.cantoAtraso === "number" ? Math.max(0, Math.min(1000, prefs.cantoAtraso)) : 0
    readonly property var motionPref: prefs.movimentoReduzido === true || prefs.movimentoReduzido === false ? prefs.movimentoReduzido : "auto"
    // "auto": segue o DMS (Definições → Tipografia e movimento → Reduzir movimento, ou animações desligadas).
    readonly property bool reducedMotion: motionPref === "auto"
        ? (root.poupanca || theme.settings.reduceMotion === true || theme.settings.animationSpeed === 0) : motionPref
    readonly property string typeSearch: prefs.procura === "aplicacoes" ? "aplicacoes" : "janelas"
    readonly property bool showHelp: typeof prefs.ajuda === "boolean" ? prefs.ajuda : true
    readonly property string prefsPath: (Quickshell.env("XDG_CONFIG_HOME") || Quickshell.env("HOME") + "/.config") + "/quickshell/spatial.json"

    FileView {
        id: prefsFile
        path: root.prefsPath
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: {
            try {
                const d = JSON.parse(text());
                root.prefs = d && typeof d === "object" && !Array.isArray(d) ? d : {};
            } catch (e) {
                console.warn("spatial: " + root.prefsPath + " inválido:", e);
                root.prefs = {};
            }
        }
        onLoadFailed: root.prefs = {}
    }
    function setPref(key, value) {
        const d = Object.assign({}, prefs);
        d[key] = value;
        prefs = d;
        prefsFile.setText(JSON.stringify(d, null, 2) + "\n");
    }

    readonly property var theme: themeItem
    readonly property var minimized: Hyprland.toplevels.values.filter(t => t.workspace && t.workspace.name === "special:minimized")

    Theme { id: themeItem }

    // Custo da vista e do Alt+Tab: qs -c spatial ipc call overview stats
    QtObject {
        id: statsItem
        property int cards: 0
        property int previews: 0
        property int previewsCreated: 0
        property int cells: 0
        property int cellsCreated: 0
        property int captures: 0
        property double openedAt: 0
        property int armMs: -1
        property string armedBy: ""
    }
    readonly property var stats: statsItem

    NumberAnimation {
        id: anim
        target: root
        property: "progress"
        onFinished: root.settle()
    }

    // Só arranca a animação quando as pré-visualizações do workspace atual têm imagem,
    // para o zoom começar exatamente igual ao ecrã real (cada preview avisa quando fica pronta).
    Timer { id: armTimeout; interval: 160; onTriggered: root.arm() }
    function checkArm() {
        if (opened && mapped && !armed && views.every(v => v.readyNow())) arm();
    }
    Timer { id: refreshDebounce; interval: 80; onTriggered: Hyprland.refreshToplevels() }
    // Limite de recuperação se o destino desaparecer ou outro painel impedir o foco.
    Timer {
        id: exitTimeout; interval: 250
        onTriggered: { root.lastAction = "close-focus-timeout"; root.finishClose(); }
    }

    // Arredondamento e borda reais do Hyprland (o DMS pode alterá-los).
    Process {
        id: decoProc
        running: true
        command: ["sh", "-c", "hyprctl -j getoption decoration:rounding; hyprctl -j getoption general:border_size"]
        stdout: StdioCollector {
            onStreamFinished: {
                const vals = text.split(/\n(?=\{)/).map(s => { try { return JSON.parse(s).int; } catch (e) { return undefined; } });
                if (vals[0] !== undefined) root.rounding = vals[0];
                if (vals[1] !== undefined) root.borderSize = vals[1];
            }
        }
    }

    Connections {
        target: Hyprland
        function onActiveToplevelChanged() { Qt.callLater(root.settle); }
        function onRawEvent(event) {
            if (event.name === "configreloaded") {
                decoProc.running = true;
                root.lua(`minimized.set_overview(${root.opened})`);
            }
            if (event.name === "activespecial" || event.name === "activespecialv2" || event.name === "focusedmonv2")
                Hyprland.refreshMonitors();
            switch (event.name) {
            case "openwindow": case "closewindow": case "movewindowv2": case "changefloatingmode":
            case "fullscreen": case "workspacev2": case "moveworkspacev2": case "pin":
            case "activewindowv2":
                refreshDebounce.restart();
            }
        }
    }

    function open() {
        if (opened) return;
        lua("minimized.set_overview(true)");
        Hyprland.refreshMonitors();
        Hyprland.refreshWorkspaces();
        Hyprland.refreshToplevels();
        anim.stop();
        progress = 0;
        armed = false;
        exitTimeout.stop();
        pendingWindow = "";
        pendingWorkspace = 0;
        lastAction = "open";
        statsItem.openedAt = Date.now();
        opened = true;
        mapped = true;
        // No zoom in reduced-motion mode: show the grid immediately and let
        // snapshots arrive asynchronously instead of waiting for every image.
        if (reducedMotion) arm();
        else { armTimeout.restart(); Qt.callLater(checkArm); }
    }
    function arm() {
        if (!opened || armed) return;
        statsItem.armMs = Date.now() - statsItem.openedAt;
        statsItem.armedBy = reducedMotion ? "reduced-motion" : armTimeout.running ? "ready" : "timeout";
        armed = true;
        armTimeout.stop();
        if (reducedMotion) { anim.stop(); progress = 1; return; }
        animate(1, 400, Easing.OutQuart);
    }
    function close(keepSelection) {
        if (!opened) return;
        const target = pendingWindow ? Hyprland.toplevels.values.find(t => addr(t) === pendingWindow) : null;
        const view = target && target.workspace ? views.find(v => v.hmon === target.workspace.monitor)
                                               : views.find(v => v.focusedMon);
        pendingWorkspace = keepSelection === false ? 0
                         : target && target.workspace && target.workspace.id > 0 ? target.workspace.id
                         : view ? (view.onNew ? view.activeId : view.selId) : 0;
        if (view && pendingWorkspace > 0) { view.onNew = false; view.selId = pendingWorkspace; }
        lua("minimized.set_overview(false)");
        opened = false;
        lastAction = "close";
        if (!armed || reducedMotion) { anim.stop(); progress = 0; settle(); return; }
        animate(0, Math.max(180, 360 * progress), Easing.InOutCubic);
    }
    function animate(to, ms, curve) {
        anim.stop();
        anim.from = progress;
        anim.to = to;
        anim.duration = ms;
        anim.easing.type = curve;
        anim.start();
    }
    function settle() {
        if (opened || progress > 0.001) return;
        if (!mapped) return;
        const target = pendingWindow ? Hyprland.toplevels.values.find(t => addr(t) === pendingWindow) : null;
        const workspace = Hyprland.workspaces.values.find(w => w.id === pendingWorkspace);
        if ((target && Hyprland.activeToplevel !== target)
            || (workspace && workspace.monitor && workspace.monitor.activeWorkspace?.id !== pendingWorkspace)) {
            // A vista ainda cobre o ecrã com o cartão de destino: só a retirar
            // depois de o compositor confirmar o foco, evitando mostrar a origem.
            if (!exitTimeout.running) {
                exitTimeout.start();
                if (target) focusWindow(pendingWindow);
                else {
                    // Confirmar no compositor: o modelo IPC pode estar atrasado.
                    // Repetir o workspace já ativo acionaria workspace_back_and_forth.
                    lua(`local m = hl.get_active_monitor()
                        if not m or not m.active_workspace or m.active_workspace.id ~= ${pendingWorkspace} then
                            hl.dispatch(hl.dsp.focus({ workspace = ${pendingWorkspace} }))
                        end`);
                }
            }
            return;
        }
        finishClose();
    }
    function finishClose() {
        exitTimeout.stop();
        mapped = false;
        armed = false;
        pendingWindow = "";
        pendingWorkspace = 0;
    }
    function toggle() { opened ? close() : open(); }

    // ── Hyprland (config em Lua: os dispatchers são expressões hl.dsp.*) ─────────
    function q(v) { return JSON.stringify(String(v)); }
    function wsArg(ws) { return typeof ws === "number" ? String(ws) : q(ws); }
    function addr(t) { return "0x" + String(t.address).replace(/^0x/, ""); }
    function dispatch(expr) { Hyprland.dispatch(expr); }
    function focusWorkspace(ws) { dispatch(`hl.dsp.focus({ workspace = ${wsArg(ws)} })`); }
    function focusMonitor(name) { dispatch(`hl.dsp.focus({ monitor = ${q(name)} })`); }
    function focusWindow(a) { dispatch(`hl.dsp.focus({ window = ${q("address:" + a)} })`); }
    function closeWindow(a) { dispatch(`hl.dsp.window.close({ window = ${q("address:" + a)} })`); refreshDebounce.restart(); }
    function moveWindow(a, ws) {
        if (ws === "special:minimized") {
            lua(`minimized.send(${q(a)})`, () => refreshDebounce.restart());
            return;
        }
        dispatch(`hl.dsp.window.move({ workspace = ${wsArg(ws)}, follow = false, window = ${q("address:" + a)} })`);
        refreshDebounce.restart();
    }
    function restoreWindow(a, ws, done) {
        const target = Number(ws);
        if (!(target > 0)) return;
        lua(`minimized.restore(${q(a)}, ${target})`, () => {
            refreshDebounce.restart();
            if (done) done();
        });
    }
    function toggleFloat(a) {
        dispatch(`hl.dsp.window.float({ action = "toggle", window = ${q("address:" + a)} })`);
        refreshDebounce.restart();
    }
    // Workspaces dinâmicos: o Lua reutiliza o único vazio disponível e escolhe o número.
    Component {
        id: luaCallComp
        Process {
            id: lp
            property var done: null
            running: true
            stdout: StdioCollector {
                onStreamFinished: {
                    if (lp.done) lp.done(text.trim());
                    lp.destroy();
                }
            }
        }
    }
    function lua(code, done) {
        luaCallComp.createObject(root, { command: ["hyprctl", "repl", code], done: done || null });
    }
    function addWorkspace(monitor, done) {
        lua(`return spatial.add(${q(monitor)})`, out => {
            const id = parseInt(out);
            Hyprland.refreshWorkspaces();
            if (id > 0 && done) done(id);
        });
    }
    function removeWorkspace(id) {
        lua(`return spatial.remove(${Number(id)})`, () => {
            Hyprland.refreshWorkspaces();
            refreshDebounce.restart();
        });
    }
    function newWorkspace(monitor) { addWorkspace(monitor, id => focusWorkspace(id)); }
    function moveToNewWorkspace(a, monitor) { addWorkspace(monitor, id => moveWindow(a, id)); }
    function enterWindow(a) { focusWindow(a); pendingWindow = a; close(); }
    function search(text) {
        close(false);
        Quickshell.execDetached(text ? ["dms", "ipc", "call", "spotlight", "openQuery", text]
                                     : ["dms", "ipc", "call", "spotlight", "open"]);
    }
    // Abre uma janela de qualquer workspace ou ecrã; uma minimizada vem para o workspace atual.
    function openWindow(t) {
        if (!t || !Hyprland.toplevels.values.includes(t)) return;
        const a = addr(t);
        if (t.workspace && t.workspace.name === "special:minimized") {
            const mon = Hyprland.focusedMonitor;
            if (mon && mon.activeWorkspace) restoreWindow(a, mon.activeWorkspace.id, () => enterWindow(a));
            return;
        }
        enterWindow(a);
    }

    // ── Pesquisa de janelas (título, classe, app id e nome da aplicação; sem acentos) ──
    function norm(s) { return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); }
    function appName(t) {
        const o = t.lastIpcObject || {};
        const id = (t.wayland && t.wayland.appId) || o.class || "";
        const entry = id ? DesktopEntries.heuristicLookup(id) : null;
        return (entry && entry.name) || o.class || id;
    }
    function searchWindows(query) {
        const words = norm(query).split(/\s+/).filter(w => w.length);
        if (!words.length) return [];
        const multi = Hyprland.monitors.values.length > 1;
        const out = [];
        for (const t of Hyprland.toplevels.values) {
            const ws = t.workspace;
            if (!ws || !(ws.id > 0 || ws.name === "special:minimized")) continue;
            const o = t.lastIpcObject || {};
            const app = appName(t);
            const hay = norm([t.title, o.class, o.initialClass, t.wayland && t.wayland.appId, app].join(" "));
            if (!words.every(w => hay.includes(w))) continue;
            const minimized = ws.name === "special:minimized";
            const starts = s => norm(s).split(/[\s._-]+/).some(x => x.startsWith(words[0]));
            out.push({
                toplevel: t, title: t.title || app, app: app, minimized: minimized,
                where: minimized ? "minimizada" : "workspace " + (ws.name || ws.id)
                       + (multi && ws.monitor ? " · " + ws.monitor.name : ""),
                rank: starts(app + " " + (o.class || "")) ? 0 : starts(t.title) ? 1 : 2,
                hist: o.focusHistoryID ?? 999
            });
        }
        return out.sort((a, b) => a.rank - b.rank || a.hist - b.hist).slice(0, 8);
    }
    // O Quickshell repete sem pausa uma captura cujo buffer não pode ser criado, e o Hyprland
    // pede um buffer vazio para janelas sem área (ex.: muitas em mosaico) → CPU a 100%.
    function capturable(t) {
        const s = t && t.lastIpcObject && t.lastIpcObject.size;
        return !!(t && t.wayland && s && s[0] >= 4 && s[1] >= 4);
    }
    function iconFor(t) {
        const id = (t && t.wayland && t.wayland.appId) || (t && t.lastIpcObject && t.lastIpcObject.class) || "";
        const entry = id ? DesktopEntries.heuristicLookup(id) : null;
        return Quickshell.iconPath((entry && entry.icon) || id, "application-x-executable");
    }

    Variants {
        model: Quickshell.screens
        OverviewWindow {
            required property var modelData
            screen: modelData
            controller: root
        }
    }

    Variants {
        model: Quickshell.screens
        HotCorner {
            required property var modelData
            screen: modelData
            controller: root
        }
    }
    // ── Alt+Tab ──────────────────────────────────────────────────────────────────
    QtObject {
        id: switcherState
        property bool open: false
        property bool shown: false
        property var items: []
        property int index: 0
        property string monitor: ""
        property bool inMinimized: false
        property bool selectionVisible: false
    }
    readonly property var switcher: switcherState
    // Um Alt+Tab rápido muda logo de janela sem mostrar o painel (como no GNOME).
    Timer { id: switchShow; interval: 110; onTriggered: if (switcherState.open) switcherState.shown = true }
    // Depois da animação de saída, larga as janelas (podem ser fechadas entretanto).
    Timer {
        id: switchClear
        interval: 300
        onTriggered: if (!switcherState.open) { switcherState.items = []; switcherState.index = 0; }
    }

    function switchItems(inMinimized) {
        const hist = t => {
            const o = t.lastIpcObject;
            return o && o.focusHistoryID !== undefined ? o.focusHistoryID : 999;
        };
        return Hyprland.toplevels.values
            .filter(t => t.workspace && (inMinimized ? t.workspace.name === "special:minimized"
                                                      : (t.workspace.id > 0 || t.workspace.name === "special:minimized")))
            .sort((a, b) => hist(a) - hist(b));
    }
    function switchStep(dir) {
        const s = switcherState;
        if (!s.open) {
            if (opened) close(false);
            s.inMinimized = Hyprland.focusedMonitor?.lastIpcObject?.specialWorkspace?.name === "special:minimized";
            const items = switchItems(s.inMinimized);
            if (items.length === 0) return;
            s.items = items;
            s.monitor = Hyprland.focusedMonitor ? Hyprland.focusedMonitor.name : "";
            s.index = items[0] === Hyprland.activeToplevel ? 0 : (dir > 0 ? -1 : 0);
            s.open = true;
            switchShow.restart();
        }
        const n = s.items.length;
        s.index = ((s.index + dir) % n + n) % n;
    }
    function switchReset() {
        switcherState.open = false;
        switcherState.shown = false;
        switchShow.stop();
        switchClear.restart();
    }
    function switchCommit() {
        const s = switcherState;
        if (!s.open) return;
        const t = s.items[s.index];
        switchReset();
        if (!t || !Hyprland.toplevels.values.includes(t)) return;
        const a = addr(t);
        if (t.workspace && t.workspace.name === "special:minimized") {
            const mon = Hyprland.focusedMonitor;
            if (s.inMinimized && mon?.lastIpcObject?.specialWorkspace?.name === "special:minimized") {
                focusWindow(a);
                dispatch("hl.dsp.window.bring_to_top()");
                return;
            }
            if (mon && mon.activeWorkspace) restoreWindow(a, mon.activeWorkspace.id);
            return;
        }
        focusWindow(a);
        dispatch("hl.dsp.window.bring_to_top()");
    }
    Connections {
        target: Hyprland.toplevels
        function onValuesChanged() {
            const s = switcherState;
            if (!s.open) return;
            const live = Hyprland.toplevels.values;
            const cur = s.items[s.index];
            s.items = s.items.filter(t => live.includes(t));
            if (s.items.length === 0) { root.switchReset(); return; }
            const i = s.items.indexOf(cur);
            s.index = i >= 0 ? i : Math.min(s.index, s.items.length - 1);
        }
    }

    Variants {
        model: Quickshell.screens
        Switcher {
            required property var modelData
            screen: modelData
            monName: modelData.name
            controller: root
        }
    }

    GlobalShortcut { appid: "spatial"; name: "switch-next"; description: "Alt+Tab: next window"; onPressed: root.switchStep(1) }
    GlobalShortcut { appid: "spatial"; name: "switch-prev"; description: "Alt+Tab: previous window"; onPressed: root.switchStep(-1) }
    GlobalShortcut { appid: "spatial"; name: "switch-commit"; description: "Alt+Tab: escolher"; onPressed: root.switchCommit() }
    GlobalShortcut { appid: "spatial"; name: "switch-cancel"; description: "Alt+Tab: cancel"; onPressed: root.switchReset() }
    GlobalShortcut { appid: "spatial"; name: "toggle"; description: "Workspace overview"; onPressed: root.toggle() }
    GlobalShortcut { appid: "spatial"; name: "open"; description: "Abrir a vista geral"; onPressed: root.open() }
    GlobalShortcut { appid: "spatial"; name: "close"; description: "Close overview"; onPressed: root.close() }

    IpcHandler {
        target: "overview"
        function toggle(): void { root.toggle(); }
        function open(): void { root.open(); }
        function close(): void { root.close(); }
        function switchNext(): void { root.switchStep(1); }
        function switchPrev(): void { root.switchStep(-1); }
        function switchCommit(): void { root.switchCommit(); }
        function switchCancel(): void { root.switchReset(); }
        function switchState(): string {
            const s = switcherState;
            return JSON.stringify({ open: s.open, shown: s.shown, index: s.index, monitor: s.monitor, inMinimized: s.inMinimized,
                                    selectionVisible: s.shown ? s.selectionVisible : null,
                                    items: s.items.map(t => (t.lastIpcObject && t.lastIpcObject.class) + ":" + root.addr(t)) });
        }
        function isOpen(): bool { return root.opened; }
        // Abre a vista com o texto na pesquisa (janelas e aplicações).
        function procurar(texto: string): void {
            root.open();
            const v = root.views.find(x => x.focusedMon) || root.views[0];
            if (v) v.setQuery(texto);
        }
        // Simula uma tecla na vista do ecrã com foco (ex.: "Down", "Shift+Right", "Shift+F10", "Return").
        function tecla(nome: string): string {
            const v = root.views.find(x => x.focusedMon) || root.views[0];
            if (!root.opened) return "vista fechada";
            return v ? v.testKey(nome) : "sem vista";
        }
        function preferencias(): string {
            return JSON.stringify({ ficheiro: root.prefsPath, cantoAtivo: root.hotCorner, cantoAtraso: root.hotCornerDelay,
                                    movimentoReduzido: root.motionPref, movimentoReduzidoEfetivo: root.reducedMotion,
                                    procura: root.typeSearch, ajuda: root.showHelp });
        }
        // Valor em JSON: pref cantoAtivo false · pref movimentoReduzido '"auto"' · pref cantoAtraso 200
        function pref(chave: string, valor: string): string {
            const validos = ["cantoAtivo", "cantoAtraso", "movimentoReduzido", "procura", "ajuda"];
            if (!validos.includes(chave)) return "chave desconhecida (válidas: " + validos.join(", ") + ")";
            let v;
            try { v = JSON.parse(valor); } catch (e) { v = valor; }
            root.setPref(chave, v);
            return preferencias();
        }
        function stats(): string {
            const s = statsItem;
            return JSON.stringify({ cards: s.cards, previews: s.previews, previewsCreated: s.previewsCreated,
                                    cells: s.cells, cellsCreated: s.cellsCreated, captures: s.captures,
                                    armMs: s.armMs, armedBy: s.armedBy, opened: root.opened, armed: root.armed,
                                    switcher: switcherState.open, poupanca: root.poupanca });
        }
        function state(): string {
            try { return root.stateJson(); } catch (e) { return "error: " + e + "\n" + e.stack; }
        }
    }
    function stateJson() {
        {
            return JSON.stringify({ opened: root.opened, mapped: root.mapped, armed: root.armed,
                progress: root.progress, action: root.lastAction, views: root.views.map(v => v.debugState()) });
        }
    }
}
