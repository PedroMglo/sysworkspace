import QtQuick
import QtQuick.Effects
import Quickshell.Widgets

// Menu do botão direito (ou Shift+F10 / tecla Menu) sobre uma janela.
// Teclado: ↑↓ escolhem, Enter ativa, 1–9 movem para esse workspace, Esc fecha.
Item {
    id: menu

    required property var view
    readonly property var theme: view.theme
    readonly property var controller: view.controller
    property var preview: null
    readonly property var ipc: preview ? preview.ipc : ({})
    readonly property bool isOpen: preview !== null
    property int cur: -1
    readonly property var entries: [eOpen, eFloat, eMin, eNew, eClose]

    anchors.fill: parent
    visible: isOpen

    function show(pv, pt, keyboard) {
        preview = pv;
        cur = keyboard ? 0 : -1;
        box.x = Math.max(12, Math.min(pt.x, width - box.width - 12));
        box.y = Math.max(12, Math.min(pt.y, height - box.height - 12));
    }
    function close() { preview = null; cur = -1; }
    function keyPressed(e) {
        const n = entries.length;
        switch (e.key) {
        case Qt.Key_Escape: close(); return true;
        case Qt.Key_Up: case Qt.Key_Backtab: cur = cur < 0 ? n - 1 : (cur + n - 1) % n; return true;
        case Qt.Key_Down: case Qt.Key_Tab: cur = (cur + 1) % n; return true;
        case Qt.Key_Home: cur = 0; return true;
        case Qt.Key_End: cur = n - 1; return true;
        case Qt.Key_Return: case Qt.Key_Enter: case Qt.Key_Space:
            if (cur >= 0) entries[cur].activated();
            return true;
        }
        const ws = view.spaces.find(w => e.text && (String(w.name) === e.text || String(w.id) === e.text));
        if (ws && preview && preview.card.wsId !== ws.id) {
            run(a => controller.moveWindow(a, ws.id));
            return true;
        }
        return false;
    }
    function run(fn) { const pv = preview; close(); if (pv) fn(pv.address); }

    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.AllButtons
        onPressed: menu.close()
        onWheel: menu.close()
    }

    RectangularShadow {
        anchors.fill: box
        radius: box.radius
        blur: 28
        offset.y: 8
        color: Qt.rgba(0, 0, 0, 0.45)
    }
    Rectangle {
        id: box
        width: 260
        height: col.implicitHeight + 16
        radius: 16
        color: menu.theme.surfaceHigh
        border.width: 1
        border.color: Qt.alpha(menu.theme.outline, 0.25)
        scale: menu.isOpen || menu.controller.reducedMotion ? 1 : 0.92
        transformOrigin: Item.TopLeft
        Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }

        Column {
            id: col
            x: 8; y: 8
            width: parent.width - 16
            spacing: 2

            Row {
                width: parent.width
                height: 40
                spacing: 10
                leftPadding: 10
                IconImage {
                    anchors.verticalCenter: parent.verticalCenter
                    implicitSize: 22
                    source: menu.preview ? menu.controller.iconFor(menu.preview.toplevel) : ""
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 52
                    elide: Text.ElideRight
                    text: menu.preview ? (menu.preview.toplevel.title || menu.ipc.class || "") : ""
                    color: menu.theme.fgDim
                    font.family: menu.theme.font
                    font.pixelSize: 12
                }
            }
            Rectangle { width: parent.width; height: 1; color: Qt.alpha(menu.theme.outline, 0.2) }

            MenuEntry {
                id: eOpen
                theme: menu.theme; icon: "open_in_new"; label: "Abrir"; current: menu.cur === 0
                onActivated: menu.run(a => menu.controller.enterWindow(a))
            }
            MenuEntry {
                id: eFloat
                theme: menu.theme
                current: menu.cur === 1
                icon: menu.ipc.floating ? "grid_view" : "picture_in_picture"
                label: menu.ipc.floating ? "Encaixar na grelha" : "Tornar flutuante"
                onActivated: menu.run(a => menu.controller.toggleFloat(a))
            }
            MenuEntry {
                id: eMin
                theme: menu.theme; icon: "minimize"; label: "Minimizar"; current: menu.cur === 2
                onActivated: menu.run(a => menu.controller.moveWindow(a, "special:minimized"))
            }
            MenuEntry {
                id: eNew
                theme: menu.theme; icon: "add_to_photos"; label: "Mover para novo workspace"; current: menu.cur === 3
                onActivated: menu.run(a => menu.controller.moveToNewWorkspace(a, menu.view.monName))
            }

            Text {
                leftPadding: 12; topPadding: 6; bottomPadding: 4
                text: "Mover para o workspace (tecla 1–9)"
                color: menu.theme.fgDim
                font.family: menu.theme.font
                font.pixelSize: 11
            }
            Flow {
                width: parent.width
                leftPadding: 8; rightPadding: 8; bottomPadding: 4
                spacing: 6
                Repeater {
                    model: menu.view.spaces
                    delegate: Rectangle {
                        id: wsBtn
                        required property var modelData
                        readonly property bool here: menu.preview && menu.preview.card.wsId === modelData.id
                        width: 34; height: 30; radius: 10
                        color: here ? Qt.alpha(menu.theme.primary, 0.3) : wsArea.containsMouse ? Qt.alpha(menu.theme.primary, 0.18) : Qt.alpha(menu.theme.surfaceHighest, 0.8)
                        Text {
                            anchors.centerIn: parent
                            text: wsBtn.modelData.name || wsBtn.modelData.id
                            color: menu.theme.fg
                            font.family: menu.theme.font
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                        }
                        MouseArea {
                            id: wsArea
                            anchors.fill: parent
                            enabled: !wsBtn.here
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: menu.run(a => menu.controller.moveWindow(a, wsBtn.modelData.id))
                        }
                    }
                }
            }
            Rectangle { width: parent.width; height: 1; color: Qt.alpha(menu.theme.outline, 0.2) }
            MenuEntry {
                id: eClose
                theme: menu.theme; icon: "close"; label: "Fechar janela"; danger: true; current: menu.cur === 4
                onActivated: menu.run(a => menu.controller.closeWindow(a))
            }
        }
    }
}
