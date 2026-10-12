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
            if (ov.controller.opened) {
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
    function syncSelection() { onNew = false; selId = activeId; }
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
        return { monitor: monName, focused: focusedMon, active: activeId, selected: selIndex, onNew: onNew,
                 spaces: spaces.map(w => w.id), cards: list, chips: strip.debugState() };
    }

    // ── Navegação ────────────────────────────────────────────────────────────────
    function select(i) {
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
        controller.newWorkspace(monName);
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

    function key(e) {
        if (menu.visible) {
            if (e.key === Qt.Key_Escape) { menu.close(); e.accepted = true; }
            return;
        }
        switch (e.key) {
        case Qt.Key_Escape: controller.close(); break;
        case Qt.Key_Left: case Qt.Key_Up: case Qt.Key_Backtab: step(-1); break;
        case Qt.Key_Right: case Qt.Key_Down: case Qt.Key_Tab: step(1); break;
        case Qt.Key_Home: select(0); break;
        case Qt.Key_End: select(spaces.length); break;
        case Qt.Key_Return: case Qt.Key_Enter:
            if (hoveredPreview) controller.enterWindow(hoveredPreview.address); else enter();
            break;
        case Qt.Key_Delete:
            if (hoveredPreview) controller.closeWindow(hoveredPreview.address);
            break;
        case Qt.Key_W: case Qt.Key_Q:
            if (e.modifiers & (Qt.ControlModifier | Qt.MetaModifier)) {
                if (hoveredPreview) controller.closeWindow(hoveredPreview.address);
                break;
            }
            return key2(e);
        default:
            return key2(e);
        }
        e.accepted = true;
    }
    // Texto escrito na vista geral vai para a pesquisa do lançador (como no GNOME).
    function key2(e) {
        if (e.text && /\S/.test(e.text) && !(e.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier))) {
            controller.search(e.text);
            e.accepted = true;
        }
    }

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
    function openMenu(preview, pt) { menu.show(preview, pt); }

    Item {
        id: content
        anchors.fill: parent
        opacity: ov.controller.armed ? 1 : 0

        // ── Fundo: papel de parede desfocado e escurecido ────────────────────────
        Item {
            id: backdrop
            anchors.fill: parent
            opacity: ov.p

            Item {
                id: wall
                x: 0; y: -ov.topInset
                width: ov.mw; height: ov.mh
                layer.enabled: ov.controller.mapped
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

        // ── Pesquisa (passa para o lançador do DMS) ──────────────────────────────
        Rectangle {
            id: searchPill
            anchors.horizontalCenter: parent.horizontalCenter
            y: 22 - (1 - ov.p) * 30
            opacity: ov.p
            width: Math.min(560, parent.width * 0.42)
            height: 44
            radius: 22
            color: searchHover.containsMouse ? Qt.alpha(ov.theme.surfaceHighest, 0.92) : Qt.alpha(ov.theme.surfaceHigh, 0.82)
            border.width: 1
            border.color: Qt.alpha(ov.theme.outline, 0.35)
            Behavior on color { ColorAnimation { duration: 140 } }
            Row {
                anchors.centerIn: parent
                spacing: 10
                Icon { theme: ov.theme; name: "search"; size: 20; color: ov.theme.fgDim; anchors.verticalCenter: parent.verticalCenter }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Escreve para procurar aplicações"
                    color: ov.theme.fgDim
                    font.family: ov.theme.font
                    font.pixelSize: 14
                }
            }
            MouseArea {
                id: searchHover
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: ov.controller.search("")
            }
        }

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
            opacity: ov.p * 0.85
            text: "Clique entra  ·  + cria workspace, × remove  ·  Arrasta janelas entre workspaces  ·  Clique do meio ou Ctrl+W fecha  ·  Botão direito: opções  ·  Roda/setas navegam  ·  Escreve para procurar  ·  Esc sai"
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
