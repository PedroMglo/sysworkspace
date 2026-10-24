import QtQuick
import QtQuick.Effects
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland

PanelWindow {
    id: ov

    required property var controller
    readonly property var theme: controller.theme
    readonly property var hmon: screen ? Hyprland.monitorFor(screen) : null
    readonly property string monName: screen ? screen.name : ""
    readonly property var monIpc: (hmon && hmon.lastIpcObject) || ({})
    readonly property real mw: screen ? screen.width : 1920
    readonly property real mh: screen ? screen.height : 1080
    readonly property real monX: monIpc.x ?? 0
    readonly property real monY: monIpc.y ?? 0
    readonly property real topInset: (monIpc.reserved && monIpc.reserved[1]) || 0
    readonly property real dpr: screen ? screen.devicePixelRatio : 1
    readonly property bool focusedMon: !!hmon && Hyprland.focusedMonitor === hmon
    readonly property real p: controller.progress
    readonly property var wallpaper: theme.wallpaperFor(monName)
    readonly property Item overlay: content
    readonly property real rounding: controller.rounding
    readonly property real borderSize: controller.borderSize
    readonly property color activeBorder: theme.primary
    readonly property color inactiveBorder: Qt.alpha(theme.outline, 0.6)

    // Workspaces deste ecrã, por ordem. O cartão "+" fica sempre no fim.
    readonly property var spaces: Hyprland.workspaces.values
        .filter(w => w.id > 0 && w.monitor === ov.hmon)
        .sort((a, b) => a.id - b.id)
    readonly property int activeId: hmon && hmon.activeWorkspace ? hmon.activeWorkspace.id : -1
    property int selId: -1
    property bool onNew: false
    property bool selectionExplicit: false
    // Janela escolhida pelo teclado no cartão central (↑↓/Tab); o rato devolve o realce ao hover.
    property string kbAddress: ""
    property point lastPointer: Qt.point(-1, -1)
    property bool carrying: false
    // Pesquisa de janelas: o texto escrito na vista; o último resultado é "procurar nas aplicações".
    property string query: ""
    property int resIndex: 0
    readonly property var results: query && controller.opened ? controller.searchWindows(query) : []
    readonly property int resCur: Math.max(0, Math.min(resIndex, results.length))
    property bool prefsOpen: false
    readonly property int selIndex: {
        if (onNew) return spaces.length;
        const i = spaces.findIndex(w => w.id === selId);
        if (i >= 0) return i;
        return Math.max(0, spaces.findIndex(w => w.id === activeId));
    }

    // Palco do carrossel
    readonly property real stageTop: 84
    readonly property real stageBottom: height - 150
    readonly property real cardScale: Math.max(0.1, Math.min(width * 0.5 / mw, (stageBottom - stageTop) * 0.84 / mh))
    readonly property real stageCenterY: (stageTop + stageBottom) / 2

    visible: controller.mapped
    color: "transparent"
    anchors { top: true; bottom: true; left: true; right: true }
    margins.top: topInset
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "spatial-overview"
    // OnDemand deixa a barra e o canto ativo utilizáveis com a vista aberta; um "pulso" exclusivo
    // recupera o teclado sempre que o Hyprland muda o foco para uma janela.
    property bool grabKeys: false
    WlrLayershell.keyboardFocus: controller.opened && focusedMon
        ? (grabKeys ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.OnDemand) : WlrKeyboardFocus.None
    function regrab() {
        if (!controller.opened || !focusedMon) return;
        grabKeys = true;
        grabRelease.restart();
    }
    Timer { id: grabRelease; interval: 120; onTriggered: ov.grabKeys = false }
    Connections {
        target: Hyprland
        function onRawEvent(event) {
            if (event.name === "activewindowv2" || event.name === "workspacev2" || event.name === "focusedmonv2")
                ov.regrab();
        }
    }

    Component.onCompleted: controller.views = controller.views.concat([ov])
    Component.onDestruction: controller.views = controller.views.filter(v => v !== ov)

    Connections {
        target: ov.controller
        function onOpenedChanged() {
            menu.close();
            ov.cancelDrag();
            ov.kbAddress = "";
            ov.query = "";
            ov.prefsOpen = false;
            ov.lastPointer = Qt.point(-1, -1);
            if (ov.controller.opened) {
                ov.selectionExplicit = false;
                ov.onNew = false;
                ov.selId = ov.activeId;
                keys.forceActiveFocus();
                ov.regrab();
            } else if (ov.onNew) {
                ov.onNew = false;
                ov.selId = ov.activeId;
            }
        }
    }
    onActiveIdChanged: Qt.callLater(syncSelection)
    function syncSelection() {
        // O foco IPC pode estar atrasado ou ser restaurado ao libertar o teclado.
        // Uma escolha explícita pertence à vista até terminar esta abertura.
        if (controller.mapped && (!controller.opened || selectionExplicit)) { controller.settle(); return; }
        onNew = false;
        selId = activeId;
        controller.settle();
    }
    onFocusedMonChanged: if (focusedMon && controller.opened) { keys.forceActiveFocus(); regrab(); }

    function readyNow() {
        for (let i = 0; i < cards.count; i++) {
            const c = cards.itemAt(i);
            if (c && c.isActive && !c.previewsReady()) return false;
        }
        return true;
    }
    function debugState() {
        const list = [];
        for (let i = 0; i < cards.count; i++) {
            const c = cards.itemAt(i);
            if (c && c.present) list.push(c.debugState());
        }
        list.push(newCard.debugState());
        const kb = kbAddress ? targetPreview() : null;
        return { monitor: monName, focused: focusedMon, active: activeId, selected: selIndex, onNew: onNew,
                 spaces: spaces.map(w => w.id), cards: list, chips: strip.debugState(),
                 kb: kbAddress ? { address: kbAddress, window: kb ? kb.ipc.class + ": " + kb.toplevel.title : null } : null,
                 query: query, results: results.map(r => r.app + ": " + r.title), resIndex: query ? resCur : null,
                 menu: menu.isOpen ? menu.cur : null, prefs: prefsOpen };
    }

    // ── Navegação ────────────────────────────────────────────────────────────────
    function select(i) {
        selectionExplicit = true;
        if (!carrying) kbAddress = "";
        i = Math.max(0, Math.min(spaces.length, i));
        if (i >= spaces.length) { onNew = true; return; }
        onNew = false;
        selId = spaces[i].id;
        if (selId !== activeId) controller.focusWorkspace(selId);
    }
    function step(dir) { select(selIndex + dir); }
    function enter(i) {
        if (i === undefined ? onNew : i >= spaces.length) { createWorkspace(); return; }
        if (i !== undefined && i !== selIndex) select(i);
        controller.close();
    }
    // O novo workspace aparece no carrossel e fica selecionado; a vista continua aberta.
    function createWorkspace() {
        controller.addWorkspace(monName, id => {
            selectionExplicit = true;
            onNew = false;
            selId = id;
            controller.focusWorkspace(id);
        });
    }
    readonly property bool canRemove: spaces.length > 1
    function removeWorkspace(id) {
        if (canRemove) controller.removeWorkspace(id);
    }

    property real wheelAcc: 0
    property double lastStep: 0
    function wheel(event) {
        const pd = event.pixelDelta, ad = event.angleDelta;
        const touchpad = pd.x !== 0 || pd.y !== 0;
        const dx = touchpad ? pd.x * 3 : ad.x, dy = touchpad ? pd.y * 3 : ad.y;
        const d = -(Math.abs(dx) > Math.abs(dy) ? dx : dy);
        const now = Date.now();
        if (now - lastStep < 170) { wheelAcc = 0; event.accepted = true; return; }
        wheelAcc += d;
        if (Math.abs(wheelAcc) >= 110) {
            step(wheelAcc > 0 ? 1 : -1);
            wheelAcc = 0;
            lastStep = now;
        }
        event.accepted = true;
    }

    // ── Janelas pelo teclado ─────────────────────────────────────────────────────
    function centralCard() { return onNew ? null : cards.itemAt(selIndex); }
    function windowList() { const c = centralCard(); return c ? c.previewItems() : []; }
    function targetPreview() {
        if (kbAddress) return windowList().find(pv => pv.address === kbAddress) || null;
        return hoveredPreview;
    }
    // Só um movimento real do rato tira o realce ao teclado (cartões a deslizar por baixo
    // de um cursor parado também geram eventos de hover, com a mesma posição).
    function pointerMoved(pt) {
        if (lastPointer.x < 0) { lastPointer = pt; return; }
        if (Math.abs(pt.x - lastPointer.x) + Math.abs(pt.y - lastPointer.y) < 3) return;
        lastPointer = pt;
        if (kbAddress) kbAddress = "";
    }
    // dir: next/prev (ordem de leitura) ou left/right/up/down (a mais próxima nesse sentido).
    function pickWindow(dir) {
        const list = windowList();
        if (!list.length) return false;
        const cur = list.find(pv => pv.address === kbAddress);
        if (!cur) {
            const first = list.find(pv => pv.focused) || (dir === "prev" ? list[list.length - 1] : list[0]);
            kbAddress = first.address;
            return true;
        }
        if (dir === "next" || dir === "prev") {
            const i = list.indexOf(cur) + (dir === "next" ? 1 : -1);
            kbAddress = list[(i + list.length) % list.length].address;
            return true;
        }
        const cx = cur.x + cur.width / 2, cy = cur.y + cur.height / 2;
        let best = null, bestCost = Infinity;
        for (const pv of list) {
            if (pv === cur) continue;
            const dx = pv.x + pv.width / 2 - cx, dy = pv.y + pv.height / 2 - cy;
            const main = dir === "left" ? -dx : dir === "right" ? dx : dir === "up" ? -dy : dy;
            const side = dir === "left" || dir === "right" ? Math.abs(dy) : Math.abs(dx);
            if (main <= 1) continue;
            if (main + 2 * side < bestCost) { bestCost = main + 2 * side; best = pv; }
        }
        if (best) kbAddress = best.address;
        return !!best;
    }
    // Shift+←→: leva a janela para o workspace ao lado (depois do último cria um) e segue-a.
    function carryWindow(pv, dir) {
        const i = selIndex + dir;
        if (!pv || i < 0) return;
        const a = pv.address;
        kbAddress = a;
        if (i >= spaces.length) {
            controller.addWorkspace(monName, id => {
                controller.moveWindow(a, id);
                selectionExplicit = true;
                onNew = false;
                selId = id;
                controller.focusWorkspace(id);
            });
            return;
        }
        controller.moveWindow(a, spaces[i].id);
        carrying = true;
        select(i);
        carrying = false;
    }
    function closeTarget(pv) {
        if (!pv) return;
        if (kbAddress === pv.address) {
            const list = windowList(), i = list.indexOf(pv);
            const next = list[i + 1] || list[i - 1];
            kbAddress = next ? next.address : "";
        }
        controller.closeWindow(pv.address);
    }
    function openMenuFor(pv) {
        if (!pv) {
            if (!pickWindow("next")) return;
            pv = targetPreview();
        }
        kbAddress = pv.address;
        menu.show(pv, pv.mapToItem(overlay, pv.width / 2, pv.height / 2), true);
    }

    function focusOverview() { if (focusedMon && controller.opened) keys.forceActiveFocus(); }
    function key(e) {
        if (e.key === Qt.Key_Comma && (e.modifiers & Qt.ControlModifier)) {
            menu.close();
            prefsOpen = !prefsOpen;
            e.accepted = true;
            return;
        }
        if (prefsOpen) {
            if (e.key === Qt.Key_Escape) prefsOpen = false;
            e.accepted = true;
            return;
        }
        if (menu.visible) {
            menu.keyPressed(e);
            e.accepted = true;
            return;
        }
        if (query) return searchKey(e);
        const shift = e.modifiers & Qt.ShiftModifier;
        const ctrl = e.modifiers & (Qt.ControlModifier | Qt.MetaModifier);
        const t = targetPreview();
        switch (e.key) {
        case Qt.Key_Escape: controller.close(); break;
        case Qt.Key_Left: case Qt.Key_Right: {
            const dir = e.key === Qt.Key_Left ? -1 : 1;
            if (shift) carryWindow(t, dir);
            else if (ctrl || !kbAddress || !pickWindow(dir < 0 ? "left" : "right")) step(dir);
            break;
        }
        case Qt.Key_Up: pickWindow("up"); break;
        case Qt.Key_Down: pickWindow("down"); break;
        case Qt.Key_Tab: pickWindow("next"); break;
        case Qt.Key_Backtab: pickWindow("prev"); break;
        case Qt.Key_PageUp: step(-1); break;
        case Qt.Key_PageDown: step(1); break;
        case Qt.Key_Home: select(0); break;
        case Qt.Key_End: select(spaces.length); break;
        case Qt.Key_Return: case Qt.Key_Enter:
            if (t) controller.enterWindow(t.address); else enter();
            break;
        case Qt.Key_Delete: closeTarget(t); break;
        case Qt.Key_Menu: openMenuFor(t); break;
        case Qt.Key_F10:
            if (!shift) return;
            openMenuFor(t);
            break;
        case Qt.Key_W: case Qt.Key_Q:
            if (ctrl) { closeTarget(t); break; }
            return typed(e);
        default:
            return typed(e);
        }
        e.accepted = true;
    }
    function printable(e) {
        return !!e.text && /^[^\x00-\x1f\x7f]+$/.test(e.text)
            && !(e.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier));
    }
    // Texto escrito na vista procura janelas abertas (com "procurar nas aplicações" no fim);
    // com procura = "aplicacoes" vai logo para o lançador do DMS.
    function typed(e) {
        if (!printable(e) || !/\S/.test(e.text)) return;
        if (controller.typeSearch === "aplicacoes") controller.search(e.text);
        else setQuery(e.text);
        e.accepted = true;
    }
    function setQuery(text) {
        menu.close();
        prefsOpen = false;
        kbAddress = "";
        query = text;
        resIndex = 0;
    }
    function searchKey(e) {
        const n = results.length + 1;
        const ctrl = e.modifiers & (Qt.ControlModifier | Qt.MetaModifier);
        switch (e.key) {
        case Qt.Key_Escape: setQuery(""); break;
        case Qt.Key_Backspace: setQuery(ctrl ? query.replace(/\S+\s*$/, "") : query.slice(0, -1)); break;
        case Qt.Key_Up: case Qt.Key_Backtab: resIndex = (resCur + n - 1) % n; break;
        case Qt.Key_Down: case Qt.Key_Tab: resIndex = (resCur + 1) % n; break;
        case Qt.Key_Return: case Qt.Key_Enter: openResult(resCur); break;
        case Qt.Key_U:
            if (ctrl) { setQuery(""); break; }
            // fallthrough: "u" escrito
        default:
            if (!printable(e)) return;
            query += e.text;
            resIndex = 0;
        }
        e.accepted = true;
    }
    function openResult(i) {
        if (i >= results.length) controller.search(query);
        else controller.openWindow(results[i].toplevel);
    }
    // Diagnóstico (ipc call overview tecla "Shift+Right"): mesma lógica que o teclado real.
    function testKey(name) {
        const parts = String(name).split("+");
        const k = parts.pop();
        let mods = 0;
        for (const m of parts)
            mods |= ({ Shift: Qt.ShiftModifier, Ctrl: Qt.ControlModifier, Alt: Qt.AltModifier, Super: Qt.MetaModifier })[m] || 0;
        const code = k.length === 1 ? Qt["Key_" + k.toUpperCase()] : Qt["Key_" + k];
        if (code === undefined) return "tecla desconhecida: " + k;
        const ev = { key: code, modifiers: mods, text: k.length === 1 ? k : k === "Space" ? " " : "", accepted: false };
        key(ev);
        return JSON.stringify(Object.assign({ aceite: ev.accepted }, debugState(), { cards: undefined, chips: undefined }));
    }
    readonly property string helpText: menu.isOpen ? "↑↓ select  ·  Enter activates  ·  1–9 move to workspace  ·  Esc closes menu"
        : query ? "↑↓ select  ·  Enter opens  ·  Backspace deletes  ·  Esc clears search"
        : kbAddress ? "Enter opens  ·  Arrows/Tab select  ·  Shift+←→ moves window  ·  Del closes  ·  Shift+F10 options  ·  Ctrl+, settings  ·  Esc exits"
        : "Click opens  ·  + creates, × removes workspace  ·  Drag windows to move  ·  Middle click closes  ·  Right click: options  ·  Arrows/Tab select  ·  Type to search  ·  Ctrl+, settings  ·  Esc exits"

    // ── Arrastar janelas entre workspaces ────────────────────────────────────────
    property var dragPreview: null
    property var hoveredPreview: null
    function beginDrag(preview, pt) {
        menu.close();
        dragPreview = preview;
        ghost.toplevel = preview.modelData;
        ghost.address = preview.address;
        const w = Math.min(220, preview.width * preview.card.sc * 0.6);
        ghost.width = w;
        ghost.height = w * preview.height / Math.max(1, preview.width);
        moveDrag(pt);
        ghost.dragging = true;
    }
    function moveDrag(pt) {
        ghost.x = pt.x - ghost.width / 2;
        ghost.y = pt.y - ghost.height - 14;
    }
    function endDrag() {
        if (!ghost.dragging) return;
        ghost.Drag.drop();
        ghost.dragging = false;
        dragPreview = null;
    }
    function cancelDrag() {
        if (!ghost.dragging) return;
        ghost.Drag.cancel();
        ghost.dragging = false;
        dragPreview = null;
    }
    function openMenu(preview, pt) { menu.show(preview, pt, false); }

    Item {
        id: content
        anchors.fill: parent
        opacity: ov.controller.armed ? 1 : 0
        // Com movimento reduzido a vista não faz zoom nem desliza: aparece com um fade curto.
        Behavior on opacity { enabled: ov.controller.reducedMotion; NumberAnimation { duration: 120 } }

        // ── Fundo: papel de parede desfocado e escurecido ────────────────────────
        Item {
            id: backdrop
            anchors.fill: parent
            opacity: ov.p

            Item {
                id: wall
                x: 0; y: -ov.topInset
                width: ov.mw; height: ov.mh
                layer.enabled: ov.controller.mapped && !ov.controller.poupanca
                layer.effect: MultiEffect {
                    blurEnabled: true
                    blurMax: 64
                    blur: 1.0
                    saturation: 0.1
                    autoPaddingEnabled: false
                }
                Rectangle { anchors.fill: parent; color: ov.wallpaper.color }
                Image {
                    anchors.fill: parent
                    source: ov.wallpaper.source
                    sourceSize: Qt.size(ov.mw / 2, ov.mh / 2)
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                }
            }
            Rectangle { anchors.fill: parent; color: Qt.alpha(ov.theme.surface, 0.45) }
            Rectangle {
                anchors.fill: parent
                gradient: Gradient {
                    GradientStop { position: 0.0; color: Qt.alpha(ov.theme.surface, 0.0) }
                    GradientStop { position: 0.75; color: Qt.alpha(ov.theme.surface, 0.15) }
                    GradientStop { position: 1.0; color: Qt.alpha(ov.theme.surface, 0.55) }
                }
            }
            MouseArea {
                anchors.fill: parent
                acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
                onClicked: ov.controller.close()
                onWheel: e => ov.wheel(e)
            }
        }

        Item {
            id: keys
            focus: true
            Keys.onPressed: e => ov.key(e)
        }

        // ── Pesquisa: janelas abertas + "procurar nas aplicações" (lançador do DMS) ─
        Rectangle {
            id: searchPill
            anchors.horizontalCenter: parent.horizontalCenter
            y: 22 - (1 - ov.p) * 30
            opacity: ov.p
            width: Math.min(560, parent.width * 0.42)
            height: 44
            radius: 22
            color: searchHover.containsMouse || ov.query ? Qt.alpha(ov.theme.surfaceHighest, 0.92) : Qt.alpha(ov.theme.surfaceHigh, 0.82)
            border.width: ov.query ? 2 : 1
            border.color: ov.query ? Qt.alpha(ov.theme.primary, 0.7) : Qt.alpha(ov.theme.outline, 0.35)
            Behavior on color { ColorAnimation { duration: 140 } }
            Row {
                anchors.centerIn: parent
                width: Math.min(implicitWidth, parent.width - 40)
                spacing: 10
                Icon { theme: ov.theme; name: "search"; size: 20; color: ov.query ? ov.theme.primary : ov.theme.fgDim; anchors.verticalCenter: parent.verticalCenter }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    width: Math.min(implicitWidth, searchPill.width - 80)
                    elide: Text.ElideLeft
                    text: ov.query || (ov.controller.typeSearch === "aplicacoes" ? "Type to search applications"
                                                                                : "Type to search windows and applications")
                    color: ov.query ? ov.theme.fg : ov.theme.fgDim
                    font.family: ov.theme.font
                    font.pixelSize: 14
                }
                Rectangle {
                    visible: !!ov.query
                    anchors.verticalCenter: parent.verticalCenter
                    width: 2; height: 18
                    color: ov.theme.primary
                    SequentialAnimation on opacity {
                        running: !!ov.query && !ov.controller.reducedMotion
                        loops: Animation.Infinite
                        NumberAnimation { to: 0; duration: 500; easing.type: Easing.InOutQuad }
                        NumberAnimation { to: 1; duration: 500; easing.type: Easing.InOutQuad }
                    }
                }
            }
            MouseArea {
                id: searchHover
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: ov.controller.search(ov.query)
            }
        }

        // Resultados: janelas que correspondem (Enter/clique abre; minimizada vem para aqui).
        Rectangle {
            id: resultsPanel
            z: 15000
            visible: !!ov.query
            anchors.horizontalCenter: searchPill.horizontalCenter
            anchors.top: searchPill.bottom
            anchors.topMargin: 8
            width: searchPill.width
            height: resCol.implicitHeight + 12
            radius: 16
            color: Qt.alpha(ov.theme.surfaceHigh, 0.96)
            border.width: 1
            border.color: Qt.alpha(ov.theme.outline, 0.3)
            MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; onWheel: e => e.accepted = true }
            Column {
                id: resCol
                x: 6; y: 6
                width: parent.width - 12
                Text {
                    visible: ov.results.length === 0
                    width: parent.width
                    leftPadding: 14; topPadding: 8; bottomPadding: 8
                    text: "No open windows match"
                    color: ov.theme.fgDim
                    font.family: ov.theme.font
                    font.pixelSize: 12
                }
                Repeater {
                    model: ov.results.length + 1
                    delegate: Rectangle {
                        id: row
                        required property int index
                        readonly property bool apps: index === ov.results.length
                        readonly property var r: apps ? null : ov.results[index]
                        readonly property bool cur: ov.resCur === index
                        width: resCol.width
                        height: 46
                        radius: 10
                        color: cur ? Qt.alpha(ov.theme.primary, 0.18) : rowArea.containsMouse ? Qt.alpha(ov.theme.fg, 0.06) : "transparent"
                        Row {
                            x: 10
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 12
                            Item {
                                width: 28; height: 28
                                anchors.verticalCenter: parent.verticalCenter
                                Image {
                                    anchors.fill: parent
                                    visible: !row.apps
                                    source: row.r ? ov.controller.iconFor(row.r.toplevel) : ""
                                    sourceSize: Qt.size(56, 56)
                                    asynchronous: true
                                }
                                Icon {
                                    anchors.fill: parent
                                    visible: row.apps
                                    theme: ov.theme; name: "apps"; size: 22; color: ov.theme.primary
                                }
                            }
                            Column {
                                anchors.verticalCenter: parent.verticalCenter
                                width: row.width - 70
                                Text {
                                    width: parent.width
                                    elide: Text.ElideRight
                                    text: row.apps ? "Search for “" + ov.query + "” in applications" : row.r.title
                                    color: ov.theme.fg
                                    font.family: ov.theme.font
                                    font.pixelSize: 13
                                }
                                Text {
                                    visible: !row.apps
                                    width: parent.width
                                    elide: Text.ElideRight
                                    text: row.r ? row.r.app + "  ·  " + row.r.where : ""
                                    color: ov.theme.fgDim
                                    font.family: ov.theme.font
                                    font.pixelSize: 11
                                }
                            }
                        }
                        MouseArea {
                            id: rowArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: ov.openResult(row.index)
                        }
                    }
                }
            }
        }

        // ── Preferências (⚙) ─────────────────────────────────────────────────────
        Rectangle {
            id: prefsButton
            z: 16000
            anchors.right: parent.right
            anchors.rightMargin: 22
            y: searchPill.y
            opacity: ov.p
            width: 44; height: 44; radius: 22
            color: prefsHover.containsMouse || ov.prefsOpen ? Qt.alpha(ov.theme.surfaceHighest, 0.92) : Qt.alpha(ov.theme.surfaceHigh, 0.82)
            border.width: 1
            border.color: Qt.alpha(ov.theme.outline, 0.35)
            Icon { anchors.centerIn: parent; theme: ov.theme; name: "settings"; size: 20; color: ov.prefsOpen ? ov.theme.primary : ov.theme.fgDim }
            MouseArea {
                id: prefsHover
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: { menu.close(); ov.prefsOpen = !ov.prefsOpen; }
            }
        }
        Prefs { z: 15500; view: ov }

        // ── Carrossel 3D ─────────────────────────────────────────────────────────
        // Só os workspaces deste ecrã; o ScriptModel mantém os cartões existentes
        // quando a lista muda (criar/remover workspace não recria os outros).
        Repeater {
            id: cards
            model: ScriptModel { values: ov.spaces }
            delegate: Card {
                required property var modelData
                view: ov
                workspace: modelData
                slot: ov.spaces.indexOf(modelData)
            }
        }
        Card {
            id: newCard
            view: ov
            workspace: null
            slot: ov.spaces.length
        }

        // ── Fila de workspaces + minimizadas ─────────────────────────────────────
        Strip {
            id: strip
            view: ov
            anchors.horizontalCenter: parent.horizontalCenter
            y: parent.height - 128 + (1 - ov.p) * 60
            opacity: ov.p
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 14
            visible: ov.controller.showHelp
            width: Math.min(implicitWidth, parent.width - 40)
            elide: Text.ElideRight
            opacity: ov.p * 0.85
            text: ov.helpText
            color: ov.theme.fgDim
            font.family: ov.theme.font
            font.pixelSize: 12
        }

        // Fantasma da janela a ser arrastada
        Item {
            id: ghost
            z: 10000
            property var toplevel: null
            property string address: ""
            property bool dragging: false
            visible: dragging
            Drag.active: dragging
            Drag.keys: ["spatial-window"]
            Drag.source: ghost
            Drag.hotSpot.x: width / 2
            Drag.hotSpot.y: height + 14
            opacity: 0.92
            RectangularShadow {
                anchors.fill: parent
                radius: 10; blur: 30; offset.y: 10
                color: Qt.rgba(0, 0, 0, 0.5)
            }
            Rectangle {
                anchors.fill: parent
                radius: 10
                color: ov.theme.surfaceHigh
                border.width: 2
                border.color: ov.theme.primary
                clip: true
                ScreencopyView {
                    anchors.fill: parent
                    anchors.margins: 2
                    captureSource: ghost.dragging && ov.controller.capturable(ghost.toplevel) ? ghost.toplevel.wayland : null
                    live: false
                    paintCursor: false
                }
            }
        }

        WindowMenu {
            id: menu
            view: ov
            z: 20000
        }
    }
}
