import QtQuick
import QtQuick.Effects
import Quickshell
import Quickshell.Widgets
import Quickshell.Wayland
import Quickshell.Hyprland

// Pré-visualização ao vivo de uma janela, na posição real dentro do workspace.
Item {
    id: pv

    required property var toplevel
    required property var card

    readonly property var view: card.view
    readonly property var controller: card.controller
    readonly property var theme: card.theme
    readonly property var ipc: toplevel.lastIpcObject || ({})
    readonly property string address: controller.addr(toplevel)
    readonly property bool focused: Hyprland.activeToplevel === toplevel
    readonly property real px: card.px
    // Rato e teclado: o realce do rato só conta enquanto não houver uma janela escolhida
    // pelo teclado (↑↓/Tab); mexer o rato devolve-lhe o realce.
    readonly property bool hovered: mouse.containsMouse && card.interactive && view.kbAddress === ""
    readonly property bool kbSelected: card.central && card.controller.opened && view.kbAddress === address
    readonly property bool highlighted: hovered || kbSelected
    readonly property bool dragged: view.dragPreview === pv
    readonly property bool ready: !capture.captureSource || capture.hasContent || !capture.visible
    readonly property real rounding: view.rounding
    readonly property real borderSize: view.borderSize

    onHoveredChanged: {
        if (hovered) view.hoveredPreview = pv;
        else if (view.hoveredPreview === pv) view.hoveredPreview = null;
    }
    onReadyChanged: if (ready) Qt.callLater(controller.checkArm)
    readonly property bool capturing: !!capture.captureSource
    onCapturingChanged: controller.stats.captures += capturing ? 1 : -1
    Component.onCompleted: { controller.stats.previews++; controller.stats.previewsCreated++; }
    Component.onDestruction: {
        if (controller) controller.stats.previews--;
        if (controller && capturing) controller.stats.captures--;
        if (view && view.hoveredPreview === pv) view.hoveredPreview = null;
    }
    opacity: dragged ? 0.3 : 1
    Behavior on opacity { NumberAnimation { duration: 150 } }
    x: (ipc.at ? ipc.at[0] : 0) - view.monX
    y: (ipc.at ? ipc.at[1] : 0) - view.monY
    width: ipc.size ? ipc.size[0] : 0
    height: ipc.size ? ipc.size[1] : 0

    // Borda e sombra como no Hyprland (em p=0 tem de coincidir com o ecrã real).
    RectangularShadow {
        anchors.fill: parent
        radius: pv.rounding
        blur: (pv.highlighted ? 34 : 18) * pv.px
        offset.y: 4 * pv.px
        color: Qt.rgba(0, 0, 0, pv.highlighted ? 0.55 : 0.32)
        visible: !pv.ipc.fullscreen && !pv.controller.poupanca
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: -pv.borderSize
        radius: pv.rounding + pv.borderSize
        visible: pv.borderSize > 0 && !pv.ipc.fullscreen
        color: pv.highlighted ? pv.theme.primary : pv.focused ? pv.view.activeBorder : pv.view.inactiveBorder
        Behavior on color { ColorAnimation { duration: 140 } }
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: -pv.borderSize - 4 * pv.px
        radius: pv.rounding + pv.borderSize + 4 * pv.px
        color: "transparent"
        border.width: 3 * pv.px
        border.color: pv.theme.primary
        opacity: pv.highlighted ? 0.7 : 0
        Behavior on opacity { NumberAnimation { duration: 140 } }
    }

    ClippingRectangle {
        anchors.fill: parent
        radius: pv.ipc.fullscreen ? 0 : pv.rounding
        color: pv.theme.surfaceHigh

        IconImage {
            anchors.centerIn: parent
            implicitSize: Math.min(parent.width, parent.height) * 0.3
            source: pv.controller.iconFor(pv.toplevel)
            visible: !capture.hasContent
        }
        ScreencopyView {
            id: capture
            anchors.fill: parent
            visible: pv.card.shown
            captureSource: pv.controller.mapped && pv.card.shown && pv.controller.capturable(pv.toplevel) ? pv.toplevel.wayland : null
            live: pv.card.central && !pv.controller.poupanca
            paintCursor: false
        }
        Rectangle {
            anchors.fill: parent
            color: pv.theme.primary
            opacity: pv.highlighted ? 0.06 : 0
            Behavior on opacity { NumberAnimation { duration: 140 } }
        }
    }

    // Título + ícone (ao passar o rato)
    Rectangle {
        id: pill
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 18 * pv.px
        width: Math.min(parent.width - 24 * pv.px, title.implicitWidth + 60 * pv.px)
        height: 40 * pv.px
        radius: height / 2
        color: Qt.alpha(pv.theme.surfaceHighest, 0.94)
        border.width: 1 * pv.px
        border.color: Qt.alpha(pv.theme.outline, 0.3)
        opacity: pv.highlighted && !pv.dragged ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 140 } }
        Row {
            id: pillRow
            anchors.centerIn: parent
            spacing: 10 * pv.px
            IconImage {
                anchors.verticalCenter: parent.verticalCenter
                implicitSize: 22 * pv.px
                source: pv.controller.iconFor(pv.toplevel)
            }
            Text {
                id: title
                anchors.verticalCenter: parent.verticalCenter
                width: pill.width - 60 * pv.px
                text: pv.toplevel.title || pv.ipc.class || ""
                elide: Text.ElideRight
                color: pv.theme.fg
                font.family: pv.theme.font
                font.pixelSize: 15 * pv.px
                font.weight: Font.Medium
            }
        }
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        enabled: pv.card.interactive
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
        cursorShape: pv.dragged ? Qt.ClosedHandCursor : Qt.PointingHandCursor
        property point pressPos
        property bool moved: false

        onPressed: m => { pressPos = Qt.point(m.x, m.y); moved = false; }
        onPositionChanged: m => {
            const pt = mapToItem(pv.view.overlay, m.x, m.y);
            pv.view.pointerMoved(pt);
            if (!(m.buttons & Qt.LeftButton)) return;
            if (!moved && Math.hypot((m.x - pressPos.x) / pv.px, (m.y - pressPos.y) / pv.px) > 8) {
                moved = true;
                pv.view.beginDrag(pv, pt);
            } else if (moved) {
                pv.view.moveDrag(pt);
            }
        }
        onReleased: m => {
            if (moved) { pv.view.endDrag(); moved = false; return; }
            if (m.button === Qt.LeftButton) pv.controller.enterWindow(pv.address);
            else if (m.button === Qt.MiddleButton) pv.controller.closeWindow(pv.address);
            else if (m.button === Qt.RightButton) pv.view.openMenu(pv, mapToItem(pv.view.overlay, m.x, m.y));
        }
        onCanceled: { if (moved) pv.view.cancelDrag(); moved = false; }
        onWheel: e => pv.view.wheel(e)
    }

    // Botão fechar
    Rectangle {
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: -13 * pv.px
        width: 28 * pv.px; height: width; radius: width / 2
        color: closeArea.containsMouse ? pv.theme.error : Qt.alpha(pv.theme.surfaceHighest, 0.94)
        border.width: 1 * pv.px
        border.color: Qt.alpha(pv.theme.outline, 0.3)
        opacity: pv.highlighted && !pv.dragged || closeArea.containsMouse ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 140 } }
        Behavior on color { ColorAnimation { duration: 120 } }
        Icon {
            anchors.centerIn: parent
            theme: pv.theme
            name: "close"
            size: 17 * pv.px
            color: closeArea.containsMouse ? pv.theme.surface : pv.theme.fg
        }
        MouseArea {
            id: closeArea
            anchors.fill: parent
            enabled: pv.card.interactive
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: pv.controller.closeWindow(pv.address)
        }
    }
}
