import QtQuick
import QtQuick.Effects
import Quickshell
import Quickshell.Wayland
import Quickshell.Widgets
import Quickshell.Hyprland

// Alt+Tab com pré-visualizações ao vivo (como o seletor do GNOME).
// O Hyprland (conf/binds.lua) envia next/prev enquanto Alt está premido e commit quando é largado.
PanelWindow {
    id: sw

    required property var controller
    property string monName: ""
    readonly property var st: controller.switcher
    readonly property var theme: controller.theme
    readonly property bool here: st.shown && monName !== "" && st.monitor === monName
    readonly property var items: st.items
    readonly property real maxW: (screen ? screen.width : 1440) * 0.92
    readonly property real pad: 10
    readonly property real gap: 6
    // Miniaturas encolhem quando há muitas janelas até um mínimo confortável;
    // a partir daí a fila desliza e a seleção fica sempre à vista.
    readonly property real baseH: Math.min(170, (screen ? screen.height : 900) * 0.2)
    readonly property real minH: Math.min(baseH, 110)
    readonly property real totalAspect: {
        let total = 0;
        for (const t of items) total += aspect(t);
        return total;
    }
    readonly property real thumbH: {
        const avail = maxW - 2 * 18 - items.length * (2 * pad + gap);
        return Math.max(minH, Math.min(baseH, avail / Math.max(0.5, totalAspect)));
    }
    readonly property real rowW: thumbH * totalAspect + items.length * (2 * pad + gap) - gap
    readonly property real listW: Math.max(0, Math.min(maxW - 36, rowW))
    readonly property bool selVisible: {
        const it = list.currentItem;
        if (!it) return false;
        const x0 = it.x - list.contentX;
        return x0 >= -1 && x0 + it.width <= list.width + 1;
    }
    Binding { target: sw.st; property: "selectionVisible"; value: sw.selVisible; when: sw.here }
    function aspect(t) {
        const s = t && t.lastIpcObject && t.lastIpcObject.size;
        return s && s[1] > 0 ? Math.max(0.62, Math.min(1.9, s[0] / s[1])) : 1.4;
    }

    visible: here || fade.running
    color: "transparent"
    implicitWidth: listW + 36 + 80
    implicitHeight: thumbH + 2 * pad + 96
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "spatial-switcher"
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
    BackgroundEffect.blurRegion: here ? blurRegion : null

    Region {
        id: blurRegion
        item: panel
        radius: panel.radius
    }

    Item {
        id: panelWrap
        anchors.centerIn: parent
        width: sw.listW + 36
        height: sw.thumbH + 2 * sw.pad + 52
        opacity: sw.here ? 1 : 0
        scale: sw.here || sw.controller.reducedMotion ? 1 : 0.94
        Behavior on opacity { NumberAnimation { id: fade; duration: sw.here ? 150 : 110; easing.type: Easing.OutCubic } }
        Behavior on scale { NumberAnimation { duration: 170; easing.type: Easing.OutCubic } }

        RectangularShadow {
            anchors.fill: panel
            radius: panel.radius
            blur: 36
            offset.y: 8
            color: Qt.rgba(0, 0, 0, 0.45)
        }
        Rectangle {
            id: panel
            anchors.fill: parent
            radius: 26
            color: Qt.alpha(sw.theme.surface, 0.78)
            border.width: 1
            border.color: Qt.alpha(sw.theme.outlineVariant, 0.8)
        }

        ScriptModel { id: itemsModel; values: sw.items }
        ListView {
            id: list
            x: 18
            y: 14
            width: sw.listW
            height: sw.thumbH + 2 * sw.pad
            orientation: ListView.Horizontal
            spacing: sw.gap
            clip: true
            interactive: sw.rowW > width + 1
            boundsBehavior: Flickable.StopAtBounds
            // Só o ecrã onde o painel aparece cria células (e só as que cabem na vista).
            model: sw.visible ? itemsModel : null
            currentIndex: sw.st.index
            highlight: Item {}
            highlightFollowsCurrentItem: true
            highlightRangeMode: ListView.ApplyRange
            preferredHighlightBegin: Math.min(width / 3, 2 * sw.thumbH)
            preferredHighlightEnd: width - Math.min(width / 3, 2 * sw.thumbH)
            highlightMoveDuration: 160
            highlightResizeDuration: 0
            delegate: Item {
                id: cell
                required property var modelData
                required property int index
                readonly property bool selected: sw.st.index === index
                readonly property bool capturing: !!cap.captureSource
                onCapturingChanged: sw.controller.stats.captures += capturing ? 1 : -1
                Component.onCompleted: { sw.controller.stats.cells++; sw.controller.stats.cellsCreated++; }
                Component.onDestruction: {
                    if (!sw.controller) return;
                    sw.controller.stats.cells--;
                    if (capturing) sw.controller.stats.captures--;
                }
                readonly property real tw: sw.thumbH * sw.aspect(modelData)
                width: tw + 2 * sw.pad
                height: sw.thumbH + 2 * sw.pad

                Rectangle {
                    anchors.fill: parent
                    radius: 18
                    color: cell.selected ? Qt.alpha(sw.theme.primary, 0.16)
                         : hover.containsMouse ? Qt.alpha(sw.theme.fg, 0.06) : "transparent"
                    border.width: cell.selected ? 2 : 0
                    border.color: sw.theme.primary
                    Behavior on color { ColorAnimation { duration: 110 } }
                }
                ClippingRectangle {
                    id: thumb
                    x: sw.pad; y: sw.pad
                    width: cell.tw; height: sw.thumbH
                    radius: 10
                    color: Qt.alpha(sw.theme.surfaceHighest, 0.6)
                    ScreencopyView {
                        id: cap
                        anchors.fill: parent
                        captureSource: sw.visible && sw.controller.capturable(cell.modelData) ? cell.modelData.wayland : null
                        // Só a selecionada atualiza ao vivo (nenhuma no perfil Autonomia).
                        live: cell.selected && !sw.controller.poupanca
                        paintCursor: false
                    }
                    IconImage {
                        anchors.centerIn: parent
                        visible: !cap.hasContent
                        implicitSize: Math.min(64, sw.thumbH * 0.45)
                        source: sw.controller.iconFor(cell.modelData)
                    }
                }
                IconImage {
                    anchors.horizontalCenter: thumb.horizontalCenter
                    anchors.verticalCenter: thumb.bottom
                    anchors.verticalCenterOffset: -4
                    implicitSize: Math.max(28, Math.min(44, sw.thumbH * 0.28))
                    source: sw.controller.iconFor(cell.modelData)
                    visible: cap.hasContent
                }
                MouseArea {
                    id: hover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    property point origin: Qt.point(-1, -1)
                    // Só segue o rato depois de ele se mexer (o painel pode abrir por baixo do cursor).
                    onPositionChanged: m => {
                        const g = mapToItem(null, m.x, m.y);
                        if (origin.x < 0) { origin = g; return; }
                        if (Math.abs(g.x - origin.x) + Math.abs(g.y - origin.y) > 4) sw.st.index = cell.index;
                    }
                    onExited: origin = Qt.point(-1, -1)
                    onClicked: { sw.st.index = cell.index; sw.controller.switchCommit(); }
                }
            }
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 12
            width: parent.width - 48
            horizontalAlignment: Text.AlignHCenter
            elide: Text.ElideRight
            color: sw.theme.fg
            font.family: sw.theme.font
            font.pixelSize: 14
            font.weight: Font.Medium
            readonly property var cur: sw.items[sw.st.index]
            text: cur ? (cur.title || (cur.lastIpcObject && cur.lastIpcObject.class) || "") : ""
        }
    }
}
