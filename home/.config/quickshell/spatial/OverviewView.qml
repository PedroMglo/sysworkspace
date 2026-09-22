import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import Quickshell.Wayland

PanelWindow {
    id: panel
    required property var controller
    readonly property var theme: controller.colors
    readonly property var desktop: controller.desktopStyle
    screen: Quickshell.screens.find(s => s.name === controller.screenName) || Quickshell.screens[0]
    anchors { top: true; bottom: true; left: true; right: true }
    margins.top: Hyprland.monitors.values.find(m => m.name === controller.screenName)?.lastIpcObject?.reserved?.[1] || 42
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Top
    WlrLayershell.namespace: "hypr-work-overview"
    WlrLayershell.keyboardFocus: controller.opened ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    color: "transparent"

    // Keep the existing bar visible. Everything below it belongs to the overview.
    Item {
        id: backdrop
        anchors.fill: parent
        opacity: controller.reveal
        Image {
            anchors.fill: parent
            source: desktop.wallpaperFor(controller.screenName)
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
        }
        Rectangle { anchors.fill: parent; color: Qt.alpha(theme.background, .68) }
        MouseArea { anchors.fill: parent; onClicked: controller.close("background"); onWheel: event => controller.wheel(event) }
    }
    Item {
        id: page
        anchors { fill: parent; leftMargin: 28; rightMargin: 28; topMargin: 24; bottomMargin: 24 }
        opacity: controller.reveal
        transform: Translate { y: (1-controller.reveal)*16 }
        enabled: controller.opened
        focus: true
        Component.onCompleted: { controller.dragLayer=page; controller.dragItem=ghost; forceActiveFocus(); }
        Component.onDestruction: { controller.dragItem=null; controller.dragLayer=null; }
        Keys.onEscapePressed: controller.close("escape")
        Keys.onLeftPressed: controller.step(-1)
        Keys.onRightPressed: controller.step(1)
        Keys.onReturnPressed: controller.selectedWindow ? controller.enterWindow(controller.selectedAddress) : controller.enterWorkspace(controller.selectedId)
        WheelHandler { orientation: Qt.Horizontal; onWheel: event => controller.wheel(event) }
        WheelHandler { orientation: Qt.Vertical; onWheel: event => controller.wheel(event) }

        RowLayout {
            id: header
            anchors { top: parent.top; horizontalCenter: parent.horizontalCenter }
            width: Math.min(parent.width, 880); height: 48; spacing: 12
            TextField {
                id: search
                Layout.fillWidth: true
                implicitHeight: 46
                placeholderText: "Procurar aplicações…"
                color: theme.foreground; placeholderTextColor: theme.muted
                font { family: theme.font; pixelSize: 14 }
                leftPadding: 18; rightPadding: 18
                background: Rectangle {
                    radius: theme.radius*2
                    color: Qt.alpha(theme.surface, .96)
                    border.color: search.activeFocus ? theme.accent : theme.border
                }
                Keys.onEscapePressed: { if (text) { text=""; page.forceActiveFocus(); } else controller.close("escape"); }
                onAccepted: { if (appResults.count) controller.launch(appResults.model[0]); }
            }
            ActionButton { id: createButton; theme: panel.theme; text: "+"; implicitWidth: 46; implicitHeight: 46; hint: "Novo workspace"; onClicked: controller.manageWorkspace("create") }
            ActionButton { id: leaveButton; theme: panel.theme; text: "×"; implicitWidth: 46; implicitHeight: 46; hint: "Fechar · Super / Esc"; onClicked: controller.close("close") }
        }
        Rectangle {
            id: resultsPopup
            z: 200
            anchors { top: header.bottom; horizontalCenter: header.horizontalCenter; topMargin: 8 }
            width: header.width; height: appResults.height + 12
            visible: search.text.length > 0
            radius: theme.radius; color: theme.surface; border.color: theme.border
            ListView {
                id: appResults
                anchors { left: parent.left; right: parent.right; top: parent.top; margins: 6 }
                height: count ? Math.min(count, 6)*52 : 52
                clip: true
                model: search.text.length ? DesktopEntries.applications.values.filter(e => (e.name+" "+e.genericName).toLowerCase().includes(search.text.toLowerCase())).slice(0,8) : []
                Text { anchors.centerIn: parent; visible: !appResults.count; text: "Nenhuma aplicação encontrada"; color: theme.muted; font.family: theme.font }
                delegate: Rectangle {
                    required property var modelData
                    width: appResults.width; height: 52; radius: theme.radius
                    color: appHit.containsMouse ? theme.surface_alt : "transparent"
                    RowLayout {
                        anchors { fill: parent; margins: 12 } spacing: 12
                        Image { Layout.preferredWidth: 28; Layout.preferredHeight: 28; source: Quickshell.iconPath(modelData.icon) }
                        Text { Layout.fillWidth: true; text: modelData.name; elide: Text.ElideRight; color: theme.foreground; font { family: theme.font; pixelSize: 14 } }
                    }
                    MouseArea { id: appHit; anchors.fill: parent; hoverEnabled: true; onClicked: controller.launch(modelData) }
                }
            }
        }

        Item {
            id: stage
            anchors { left: parent.left; right: parent.right; top: header.bottom; bottom: workspaceStrip.top; topMargin: 28; bottomMargin: 38 }
            clip: true
            readonly property var selectedMonitor: controller.selectedSpace?.monitor?.lastIpcObject
            readonly property real aspect: selectedMonitor ? selectedMonitor.height/selectedMonitor.width : .5625
            readonly property real faceWidth: Math.max(200, Math.min(2200, width*.72, (height-72)/aspect))
            readonly property real faceHeight: faceWidth*aspect
            Repeater {
                id: workspaceRepeater
                model: controller.spaces
                Item {
                    id: face
                    required property var modelData
                    required property int index
                    property real offset: index-controller.selectedIndex
                    readonly property bool central: index === controller.selectedIndex
                    Behavior on offset { NumberAnimation { duration: 230; easing.type: Easing.OutCubic } }
                    width: stage.faceWidth; height: stage.faceHeight
                    x: stage.width/2-width/2 + offset*(width*.86+36)
                    y: (stage.height-height)/2 + Math.min(Math.abs(offset),2)*12
                    z: 50-Math.abs(offset)*10
                    scale: Math.max(.72, 1-Math.abs(offset)*.14)
                    opacity: Math.max(0, 1-Math.abs(offset)*.24)
                    visible: Math.abs(offset)<2.1
                    transform: Matrix4x4 {
                        matrix: {
                            const angle=Math.max(-18,Math.min(18,-face.offset*18))*Math.PI/180;
                            const c=Math.cos(angle),k=Math.sin(angle)/6000,cx=face.width/2,cy=face.height/2;
                            return Qt.matrix4x4(c+cx*k,0,0,cx*(1-c)-cx*cx*k,
                                cy*k,1,0,-cy*cx*k,0,0,1,0,k,0,0,1-cx*k);
                        }
                    }
                    Rectangle { anchors { fill: card; margins: -3 } radius: theme.radius+5; color: "transparent"; border { width: face.central ? 2 : 0; color: theme.accent } }
                    WorkspaceCard {
                        id: card
                        anchors.fill: parent
                        workspace: face.modelData; controller: panel.controller; central: face.central
                    }
                    RowLayout {
                        anchors { horizontalCenter: parent.horizontalCenter; top: parent.bottom; topMargin: 12 }
                        spacing: 10
                        Text { text: face.modelData.name.replace(/ ●$/, ""); color: theme.foreground; font { family: theme.font; pixelSize: 14; weight: Font.Medium } }
                        Text { text: card.windows.length + (card.windows.length===1 ? " janela" : " janelas"); color: theme.muted; font { family: theme.font; pixelSize: 12 } }
                        ActionButton { theme: panel.theme; text: "×"; implicitWidth: 26; implicitHeight: 26; visible: face.central && !card.windows.length; hint: "Remover workspace vazio"; onClicked: controller.manageWorkspace("remove",face.modelData.id) }
                    }
                    function previews() { return card.previews(); }
                }
            }
            ActionButton { theme: panel.theme; text: "‹"; implicitWidth: 42; implicitHeight: 50; anchors { left: parent.left; verticalCenter: parent.verticalCenter } z: 100; hint: "Workspace anterior"; visible: controller.spaces.length>1; onClicked: controller.step(-1) }
            ActionButton { theme: panel.theme; text: "›"; implicitWidth: 42; implicitHeight: 50; anchors { right: parent.right; verticalCenter: parent.verticalCenter } z: 100; hint: "Workspace seguinte"; visible: controller.spaces.length>1; onClicked: controller.step(1) }
        }

        Flickable {
            id: workspaceStrip
            anchors { horizontalCenter: parent.horizontalCenter; bottom: minimizedRow.top; bottomMargin: 18 }
            width: Math.min(parent.width, strip.implicitWidth); height: 48
            contentWidth: strip.implicitWidth; contentHeight: 48
            clip: true; flickableDirection: Flickable.HorizontalFlick
            Row {
                id: strip
                spacing: 8
                Repeater {
                    id: stripRepeater
                    model: controller.spaces
                    Rectangle {
                        id: chip
                        required property var modelData
                        width: 150; height: 44; radius: theme.radius*2
                        color: chipDrop.containsDrag ? theme.accent : controller.selectedId===modelData.id ? theme.surface_alt : Qt.alpha(theme.surface, .94)
                        border.color: controller.selectedId===modelData.id ? theme.accent : theme.border
                        RowLayout {
                            anchors { fill: parent; leftMargin: 14; rightMargin: 14 } spacing: 8
                            Rectangle { width: 6; height: 6; radius: 3; color: controller.selectedId===chip.modelData.id ? theme.accent : theme.muted }
                            Text { Layout.fillWidth: true; text: chip.modelData.name.replace(/ ●$/, ""); elide: Text.ElideRight; color: chipDrop.containsDrag ? theme.onAccent : theme.foreground; font { family: theme.font; pixelSize: 12 } }
                        }
                        MouseArea { anchors.fill: parent; onClicked: { controller.selectWorkspace(chip.modelData.id); page.forceActiveFocus(); } onDoubleClicked: controller.enterWorkspace(chip.modelData.id) }
                        DropArea { id: chipDrop; anchors.fill: parent; keys: ["hypr-window"]; onDropped: event => { controller.moveWindow(event.source.address,chip.modelData.id); event.acceptProposedAction(); } }
                    }
                }
            }
            Connections {
                target: controller
                function onSelectedIdChanged() { const x=controller.selectedIndex*158; if(x<workspaceStrip.contentX) workspaceStrip.contentX=x; else if(x+150>workspaceStrip.contentX+workspaceStrip.width) workspaceStrip.contentX=x+150-workspaceStrip.width; }
            }
        }
        Row {
            id: minimizedRow
            anchors { horizontalCenter: parent.horizontalCenter; bottom: footer.top; bottomMargin: controller.minimized.length ? 12 : 0 }
            height: controller.minimized.length ? 38 : 0; spacing: 8
            visible: controller.minimized.length>0
            Repeater { id:restoreRepeater; model: controller.minimized; ActionButton { required property var modelData; theme: panel.theme; text: (modelData.wayland?.appId || "Janela").split('.').pop()+" ↥"; hint: modelData.title; onClicked: controller.restoreWindow(controller.addressOf(modelData)) } }
        }
        Text {
            id: footer
            anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom }
            width: Math.min(parent.width, 900); horizontalAlignment: Text.AlignHCenter
            text: controller.message || "← →  Workspaces     ·     Arrastar para mover     ·     Clique direito para organizar     ·     Super / Esc  Fechar"
            color: controller.message ? theme.accent : theme.muted
            wrapMode: Text.WordWrap; font { family: theme.font; pixelSize: 12 }
        }
        Rectangle {
            id: ghost
            z: 1000; width: 220; height: 48; radius: theme.radius
            color: theme.surface_alt; border.color: theme.accent
            property string address: ""
            property string title: ""
            property string icon: ""
            property bool dragging: false
            visible: dragging
            Drag.active: dragging; Drag.source: ghost; Drag.keys: ["hypr-window"]
            Drag.hotSpot.x: 90; Drag.hotSpot.y: 24; Drag.supportedActions: Qt.MoveAction
            RowLayout {
                anchors { fill: parent; margins: 10 } spacing: 8
                Image { Layout.preferredWidth: 28; Layout.preferredHeight: 28; source: ghost.icon }
                Text { Layout.fillWidth: true; text: ghost.title; elide: Text.ElideRight; color: theme.foreground; font { family: theme.font; pixelSize: 12 } }
            }
        }
    }
    IpcHandler {
        target: "overview-view"
        function inspect(): string {
            let cards=[],chips=[],minimized=[];
            function rect(item) { const p=item.mapToItem(panel.contentItem,0,0); return {x:p.x,y:p.y+panel.margins.top,width:item.width,height:item.height}; }
            for(let i=0;i<workspaceRepeater.count;i++) {
                const c=workspaceRepeater.itemAt(i);
                cards.push(Object.assign({id:c.modelData.id,central:c.central,visible:c.visible,windows:c.previews()},rect(c)));
            }
            for(let i=0;i<stripRepeater.count;i++) { const c=stripRepeater.itemAt(i); chips.push(Object.assign({id:c.modelData.id},rect(c))); }
            for(let i=0;i<restoreRepeater.count;i++) { const c=restoreRepeater.itemAt(i); minimized.push(Object.assign({address:controller.addressOf(c.modelData)},rect(c))); }
            return JSON.stringify({screen:controller.screenName,selected:controller.selectedId,cards:cards,chips:chips,minimized:minimized,create:rect(createButton),done:rect(leaveButton),search:rect(search),accent:theme.accent,wallpaper:desktop.wallpaperFor(controller.screenName)});
        }
    }
}
