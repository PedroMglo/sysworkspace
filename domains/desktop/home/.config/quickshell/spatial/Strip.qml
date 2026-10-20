import QtQuick
import QtQuick.Effects
import Quickshell
import Quickshell.Widgets
import Quickshell.Hyprland

// Fila inferior: miniaturas de workspaces, "+" e janelas minimizadas.
Item {
    id: strip

    required property var view
    readonly property var theme: view.theme
    readonly property var controller: view.controller
    readonly property real chipW: 118
    readonly property real chipH: Math.round(chipW * view.mh / view.mw)

    width: inner.width * inner.scale
    height: (chipH + 28) * inner.scale

    function debugState() {
        const list = [];
        for (let i = 0; i < chips.count; i++) {
            const c = chips.itemAt(i);
            const pos = c.mapToItem(view.overlay, c.width / 2, c.height / 2);
            list.push({ ws: c.wsId, center: [Math.round(pos.x), Math.round(pos.y)] });
        }
        const np = newChip.mapToItem(view.overlay, newChip.width / 2, newChip.height / 2);
        list.push({ ws: "+", center: [Math.round(np.x), Math.round(np.y)] });
        return list;
    }

    Item {
    id: inner
    width: row.implicitWidth + 28
    height: strip.chipH + 28
    anchors.horizontalCenter: parent.horizontalCenter
    scale: Math.min(1, (strip.view.width - 80) / Math.max(1, width))
    transformOrigin: Item.Top

    Rectangle {
        anchors.fill: parent
        radius: 22
        color: Qt.alpha(strip.theme.surface, 0.55)
        border.width: 1
        border.color: Qt.alpha(strip.theme.outline, 0.22)
    }

    Row {
        id: row
        spacing: 10
        x: 14
        y: 14

        Repeater {
            id: chips
            model: ScriptModel { values: strip.view.spaces }
            delegate: Item {
                id: chip
                required property var modelData
                required property int index
                readonly property int wsId: modelData.id
                readonly property bool selected: !strip.view.onNew && strip.view.selIndex === index
                readonly property bool current: wsId === strip.view.activeId
                readonly property var wins: modelData.toplevels.values
                width: strip.chipW
                height: strip.chipH

                Rectangle {
                    anchors.fill: parent
                    anchors.margins: -4
                    radius: 14
                    color: "transparent"
                    border.width: chipDrop.containsDrag || chip.selected ? 2.5 : 0
                    border.color: strip.theme.primary
                }
                ClippingRectangle {
                    anchors.fill: parent
                    radius: 10
                    color: strip.view.wallpaper.color
                    Image {
                        anchors.fill: parent
                        source: strip.view.wallpaper.source
                        sourceSize: Qt.size(strip.chipW * 2, strip.chipH * 2)
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                    }
                    Rectangle {
                        anchors.fill: parent
                        color: Qt.alpha(strip.theme.surface, chipArea.containsMouse ? 0.15 : 0.35)
                        Behavior on color { ColorAnimation { duration: 120 } }
                    }
                    Row {
                        anchors.centerIn: parent
                        spacing: -6
                        Repeater {
                            model: chip.wins.slice(0, 4)
                            delegate: IconImage {
                                required property var modelData
                                implicitSize: 30
                                source: strip.controller.iconFor(modelData)
                            }
                        }
                        Text {
                            visible: chip.wins.length > 4
                            anchors.verticalCenter: parent.verticalCenter
                            leftPadding: 8
                            text: "+" + (chip.wins.length - 4)
                            color: strip.theme.fg
                            font.family: strip.theme.font
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                        }
                    }
                }
                Rectangle {
                    anchors.left: parent.left
                    anchors.bottom: parent.bottom
                    anchors.margins: 5
                    width: Math.max(20, num.implicitWidth + 10); height: 20; radius: 10
                    color: chip.current ? strip.theme.primary : Qt.alpha(strip.theme.surfaceHighest, 0.9)
                    Text {
                        id: num
                        anchors.centerIn: parent
                        text: chip.modelData.name || chip.wsId
                        color: chip.current ? strip.theme.fgOnPrimary : strip.theme.fg
                        font.family: strip.theme.font
                        font.pixelSize: 11
                        font.weight: Font.Bold
                    }
                }
                MouseArea {
                    id: chipArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: strip.view.select(chip.index)
                    onDoubleClicked: strip.view.enter(chip.index)
                    onWheel: e => strip.view.wheel(e)
                }
                // × aparece ao passar o rato: remove o workspace (janelas passam para o vizinho).
                Rectangle {
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: -6
                    z: 5
                    width: 22; height: 22; radius: 11
                    visible: strip.view.canRemove && (chipArea.containsMouse || chipRm.containsMouse)
                    color: chipRm.containsMouse ? strip.theme.error : strip.theme.surfaceHighest
                    border.width: 1
                    border.color: Qt.alpha(strip.theme.outline, 0.4)
                    Icon { anchors.centerIn: parent; theme: strip.theme; name: "close"; size: 14
                           color: chipRm.containsMouse ? strip.theme.surface : strip.theme.fg }
                    MouseArea {
                        id: chipRm
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: strip.view.removeWorkspace(chip.wsId)
                    }
                }
                DropArea {
                    id: chipDrop
                    anchors.fill: parent
                    keys: ["spatial-window"]
                    onDropped: drop => {
                        if (drop.source && drop.source.address) strip.controller.moveWindow(drop.source.address, chip.wsId);
                        drop.accept();
                    }
                }
            }
        }

        // Novo workspace
        Item {
            id: newChip
            width: strip.chipH
            height: strip.chipH
            Rectangle {
                anchors.fill: parent
                radius: 12
                color: newDrop.containsDrag || newArea.containsMouse || strip.view.onNew ? Qt.alpha(strip.theme.primary, 0.25) : Qt.alpha(strip.theme.surfaceHigh, 0.7)
                border.width: strip.view.onNew || newDrop.containsDrag ? 2.5 : 1
                border.color: strip.view.onNew || newDrop.containsDrag ? strip.theme.primary : Qt.alpha(strip.theme.outline, 0.4)
                Behavior on color { ColorAnimation { duration: 120 } }
            }
            Icon { anchors.centerIn: parent; theme: strip.theme; name: "add"; size: 30; color: strip.theme.primary }
            MouseArea {
                id: newArea
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: strip.view.createWorkspace()
            }
            DropArea {
                id: newDrop
                anchors.fill: parent
                keys: ["spatial-window"]
                onDropped: drop => {
                    if (drop.source && drop.source.address) strip.controller.moveToNewWorkspace(drop.source.address, strip.view.monName);
                    drop.accept();
                }
            }
        }

        // Minimizadas (SUPER+H)
        Rectangle {
            visible: strip.controller.minimized.length > 0
            width: 1; height: strip.chipH * 0.7
            anchors.verticalCenter: parent.verticalCenter
            color: Qt.alpha(strip.theme.outline, 0.4)
        }
        Repeater {
            model: ScriptModel { values: strip.controller.minimized }
            delegate: Rectangle {
                id: mini
                required property var modelData
                width: strip.chipH; height: strip.chipH; radius: 12
                color: miniArea.containsMouse ? Qt.alpha(strip.theme.primary, 0.22) : Qt.alpha(strip.theme.surfaceHigh, 0.7)
                border.width: 1
                border.color: Qt.alpha(strip.theme.outline, 0.35)
                Behavior on color { ColorAnimation { duration: 120 } }
                IconImage {
                    anchors.centerIn: parent
                    implicitSize: 34
                    source: strip.controller.iconFor(mini.modelData)
                }
                Icon {
                    anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 3
                    theme: strip.theme; name: "minimize"; size: 14; color: strip.theme.fgDim
                }
                MouseArea {
                    id: miniArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    acceptedButtons: Qt.LeftButton | Qt.MiddleButton
                    onClicked: m => {
                        const a = strip.controller.addr(mini.modelData);
                        if (m.button === Qt.MiddleButton) { strip.controller.closeWindow(a); return; }
                        const ws = strip.view.onNew ? strip.view.activeId : (strip.view.spaces[strip.view.selIndex]?.id || strip.view.activeId);
                        strip.controller.restoreWindow(a, ws, () => strip.controller.enterWindow(a));
                    }
                }
                ToolTipLabel { target: miniArea; theme: strip.theme; text: mini.modelData.title || "" }
            }
        }
    }
    }
}
