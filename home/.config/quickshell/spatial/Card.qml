import QtQuick
import QtQuick.Effects
import Quickshell
import Quickshell.Widgets
import Quickshell.Hyprland

// Um workspace no carrossel 3D (ou o cartão "+" quando workspace é null).
// O item tem o tamanho real do monitor e é posicionado só com transformações,
// por isso em progress = 0 coincide pixel a pixel com o ecrã verdadeiro.
Item {
    id: root

    required property var view
    required property var workspace
    required property int slot

    readonly property var controller: view.controller
    readonly property var theme: view.theme
    readonly property bool isNew: workspace === null
    readonly property bool present: slot >= 0
    readonly property int wsId: workspace ? workspace.id : -1
    readonly property bool isActive: !isNew && present && wsId === view.activeId
    readonly property bool central: present && Math.abs(o) < 0.5
    readonly property real p: view.p

    // O zoom de saída parte já do destino, mesmo que o carrossel ainda deslize.
    property real carouselOffset: slot - view.selIndex
    readonly property real o: controller.opened ? carouselOffset : slot - view.selIndex
    Behavior on carouselOffset {
        enabled: root.controller.opened && root.controller.armed && root.present && !root.controller.reducedMotion
        NumberAnimation { duration: 460; easing.type: Easing.OutQuint }
    }
    readonly property real a: Math.abs(o)
    readonly property real sgn: o < 0 ? -1 : 1
    readonly property real near: Math.min(a, 1)
    readonly property real far: Math.max(a - 1, 0)

    // Geometria: ecrã real (p=0) → carrossel (p=1).
    readonly property real k: view.cardScale
    readonly property real carW: view.mw * k
    readonly property real deskCx: view.mw / 2 + o * (view.mw + 80)
    readonly property real deskCy: view.mh / 2 - view.topInset
    readonly property real carCx: view.width / 2 + sgn * (near * carW * 0.71 + far * carW * 0.1)
    readonly property real carCy: view.stageCenterY
    readonly property real carS: k * (1 - 0.22 * near - 0.07 * far)
    readonly property real cx: deskCx + (carCx - deskCx) * p
    readonly property real cy: deskCy + (carCy - deskCy) * p
    readonly property real sc: 1 + (carS - 1) * p
    readonly property real angle: -sgn * near * 56 * p
    readonly property real px: 1 / Math.max(sc, 0.05)       // 1 px visual em coordenadas do cartão

    readonly property bool shown: present && controller.mapped && a < 3.6 && (p > 0.001 || a < 0.5)
    readonly property bool interactive: central && p > 0.96 && controller.opened

    // Previews só existem onde podem ser vistas: com a vista fechada, apenas o workspace
    // ativo (para o zoom de abertura começar já com imagem); aberta, os cartões no palco.
    readonly property bool loaded: !isNew && present && !!workspace && (isActive || controller.mapped && a < 3.6)
    // Janelas deste workspace; a ordem de empilhamento vai para o z de cada preview,
    // para que mudar o foco não recrie os delegates.
    readonly property var windows: !loaded ? [] : workspace.toplevels.values
        .filter(t => { const o = t.lastIpcObject || {}; return o.at && o.size && o.mapped !== false && o.hidden !== true; })

    function zOf(t) {
        const o = t.lastIpcObject || {};
        return (o.fullscreen ? 3000 : 0) + (o.pinned ? 2000 : 0) + (o.floating ? 1000 : 0) + (500 - (o.focusHistoryID ?? 400));
    }
    // Pré-visualizações por ordem de leitura (linhas de cima para baixo, depois da esquerda
    // para a direita): ordem do Tab na vista.
    function previewItems() {
        const list = [];
        for (let i = 0; i < previews.count; i++) {
            const pv = previews.itemAt(i);
            if (pv && pv.width > 0) list.push(pv);
        }
        return list.sort((a, b) => Math.abs(a.y - b.y) > 40 ? a.y - b.y : a.x - b.x);
    }
    function previewsReady() {
        for (let i = 0; i < previews.count; i++) {
            const pv = previews.itemAt(i);
            if (pv && !pv.ready) return false;
        }
        return true;
    }
    function debugState() {
        const pos = mapToItem(view.overlay, 0, 0);
        const end = mapToItem(view.overlay, width, height);
        return { ws: isNew ? "+" : wsId, o: Math.round(o * 100) / 100, central: central,
                 rect: [Math.round(pos.x), Math.round(pos.y), Math.round(end.x), Math.round(end.y)],
                 windows: windows.map(t => (t.lastIpcObject || {}).class) };
    }

    Component.onCompleted: controller.stats.cards++
    Component.onDestruction: if (controller) controller.stats.cards--

    visible: shown
    width: view.mw
    height: view.mh
    z: 100 - a * 10 + (dropArea.containsDrag ? 5 : 0)
    opacity: p < 0.001 ? 1 : Math.max(0, Math.min(1, 3.3 - a))

    transform: [
        Scale { xScale: root.sc; yScale: root.sc },
        Translate { x: root.cx - root.view.mw * root.sc / 2; y: root.cy - root.view.mh * root.sc / 2 },
        Matrix4x4 {
            // Rotação em Y à volta do centro do cartão, com perspetiva.
            readonly property real r: root.angle * Math.PI / 180
            readonly property real c: Math.cos(r)
            readonly property real kk: Math.sin(r) / (1.9 * root.view.mw * root.sc)
            readonly property real x0: root.cx
            readonly property real y0: root.cy
            matrix: Qt.matrix4x4(c + x0 * kk, 0, 0, x0 * (1 - c) - x0 * x0 * kk,
                                 y0 * kk,     1, 0, -y0 * x0 * kk,
                                 0,           0, 1, 0,
                                 kk,          0, 0, 1 - x0 * kk)
        }
    ]

    // Sombra
    RectangularShadow {
        anchors.fill: body
        visible: root.p > 0.02 && !root.controller.poupanca
        opacity: root.p
        radius: body.radius
        blur: 46 * root.px
        spread: 0
        offset.y: 14 * root.px
        color: Qt.rgba(0, 0, 0, 0.55)
    }

    ClippingRectangle {
        id: body
        anchors.fill: parent
        radius: 16 * root.px * root.p
        color: root.isNew ? Qt.alpha(root.theme.surfaceHigh, 0.55) : root.view.wallpaper.color

        Image {
            anchors.fill: parent
            visible: !root.isNew
            source: root.view.wallpaper.source
            sourceSize: Qt.size(root.view.mw * root.view.dpr / 2, root.view.mh * root.view.dpr / 2)
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            smooth: true
        }

        // Fundo: clique entra (cartão central) ou seleciona (laterais).
        MouseArea {
            anchors.fill: parent
            enabled: root.present && root.p > 0.5 && root.controller.opened
            hoverEnabled: true
            acceptedButtons: Qt.LeftButton | Qt.MiddleButton
            cursorShape: Qt.PointingHandCursor
            onClicked: mouse => {
                if (mouse.button !== Qt.LeftButton) return;
                if (root.isNew) root.view.createWorkspace();
                else if (root.central) root.view.enter(root.slot);
                else root.view.select(root.slot);
            }
            onDoubleClicked: mouse => { if (mouse.button === Qt.LeftButton && !root.central && !root.isNew) root.view.enter(root.slot); }
            onWheel: e => root.view.wheel(e)
        }

        Repeater {
            id: previews
            model: ScriptModel { values: root.windows }
            delegate: WindowPreview {
                required property var modelData
                toplevel: modelData
                card: root
                z: highlighted ? 10000 : root.zOf(modelData)
            }
        }

        // Cartão "+"
        Column {
            visible: root.isNew
            anchors.centerIn: parent
            spacing: 18 * root.px
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                width: 110 * root.px; height: width; radius: width / 2
                color: Qt.alpha(root.theme.primary, root.central ? 0.22 : 0.12)
                Icon {
                    anchors.centerIn: parent
                    theme: root.theme
                    name: "add"
                    size: 64 * root.px
                    color: root.theme.primary
                }
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "New workspace"
                color: root.theme.fg
                font.family: root.theme.font
                font.pixelSize: 26 * root.px
                font.weight: Font.Medium
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "Click to create or drop a window here"
                color: root.theme.fgDim
                font.family: root.theme.font
                font.pixelSize: 17 * root.px
            }
        }
    }

    // Contorno: realce do selecionado, alvo de arrastar ou cartão "+".
    Rectangle {
        anchors.fill: body
        anchors.margins: -border.width
        radius: body.radius + border.width
        color: "transparent"
        visible: root.p > 0.02 && !root.controller.poupanca
        border.width: (dropArea.containsDrag || root.central ? 3 : 1.5) * root.px
        border.color: dropArea.containsDrag ? root.theme.primary
                     : root.central ? Qt.alpha(root.theme.primary, root.p)
                     : Qt.alpha(root.theme.outline, 0.35 * root.p)
        Behavior on border.color { ColorAnimation { duration: 160 } }
    }

    // Nome por cima do cartão
    Row {
        anchors.horizontalCenter: body.horizontalCenter
        anchors.bottom: body.top
        anchors.bottomMargin: 12 * root.px
        spacing: 8 * root.px
        visible: root.p > 0.02 && !root.controller.poupanca && root.a < 1.5
        opacity: root.p * (1 - Math.min(root.a, 1) * 0.55)
        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            visible: root.isActive
            width: 8 * root.px; height: width; radius: width / 2
            color: root.theme.primary
        }
        Text {
            text: root.isNew ? "Novo" : "Workspace " + (root.workspace.name || root.wsId)
            color: root.theme.fg
            font.family: root.theme.font
            font.pixelSize: 15 * root.px
            font.weight: root.central ? Font.DemiBold : Font.Normal
        }
        Text {
            visible: !root.isNew
            text: root.windows.length === 0 ? "· empty" : "· " + root.windows.length + (root.windows.length === 1 ? " window" : " windows")
            color: root.theme.fgDim
            font.family: root.theme.font
            font.pixelSize: 15 * root.px
        }
        // Remover o workspace (as janelas passam para o vizinho).
        Rectangle {
            visible: !root.isNew && root.view.canRemove
            anchors.verticalCenter: parent.verticalCenter
            width: 26 * root.px; height: width; radius: width / 2
            color: rmArea.containsMouse ? root.theme.error : Qt.alpha(root.theme.surfaceHighest, 0.85)
            Behavior on color { ColorAnimation { duration: 120 } }
            Icon {
                anchors.centerIn: parent
                theme: root.theme
                name: "close"
                size: 17 * root.px
                color: rmArea.containsMouse ? root.theme.surface : root.theme.fg
            }
            MouseArea {
                id: rmArea
                anchors.fill: parent
                anchors.margins: -4 * root.px
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                enabled: root.controller.opened && root.p > 0.5
                onClicked: root.view.removeWorkspace(root.wsId)
            }
        }
    }

    DropArea {
        id: dropArea
        anchors.fill: body
        keys: ["spatial-window"]
        enabled: root.present && root.controller.opened
        onDropped: drop => {
            const src = drop.source;
            if (!src || !src.address) return;
            if (root.isNew) root.controller.moveToNewWorkspace(src.address, root.view.monName);
            else if (!root.workspace.toplevels.values.some(t => root.controller.addr(t) === src.address)) root.controller.moveWindow(src.address, root.wsId);
            drop.accept();
        }
    }
}
