import QtQuick
import QtQuick.Controls
import Quickshell
import Quickshell.Wayland

Rectangle {
    id: card
    required property var workspace
    required property var controller
    property bool central: false
    readonly property var theme: controller.colors
    readonly property var windows: workspace.toplevels.values
    readonly property var monitor: workspace.monitor ? workspace.monitor.lastIpcObject : ({width:1920,height:1080,scale:1,x:0,y:0})
    readonly property real logicalWidth: (monitor.width || 1920) / (monitor.scale || 1)
    readonly property real logicalHeight: (monitor.height || 1080) / (monitor.scale || 1)
    radius:theme.radius
    color:theme.background
    border.width:1
    border.color:drop.containsDrag ? theme.success : theme.border
    clip:true
    MouseArea {
        anchors.fill:parent
        onWheel:event=>controller.wheel(event)
        onClicked:card.central?controller.enterWorkspace(card.workspace.id):controller.selectWorkspace(card.workspace.id)
        onDoubleClicked:controller.enterWorkspace(card.workspace.id)
    }
    DropArea {
        id:drop
        anchors.fill:parent
        keys:["hypr-window"]
        onDropped:event => { controller.moveWindow(event.source.address,card.workspace.id);event.acceptProposedAction(); }
    }
    Item {
        id:landscape
        anchors {fill:parent;margins:2}
        readonly property real factor:Math.min(width/card.logicalWidth,height/card.logicalHeight)
        Item {
            id:scene
            anchors.centerIn:parent
            width:card.logicalWidth*landscape.factor;height:card.logicalHeight*landscape.factor
            Image { anchors.fill:parent;source:controller.desktopStyle.wallpaperFor(card.workspace.monitor?.name || controller.screenName);fillMode:Image.PreserveAspectCrop;asynchronous:true }
            Rectangle { anchors.fill:parent;color:Qt.alpha(card.theme.background,.15) }
            Repeater {
                id:windowRepeater
                model:card.windows
                Rectangle {
                    id:thumb
                    required property var modelData
                    readonly property string address:controller.addressOf(modelData)
                    readonly property var geometry:({at:modelData.lastIpcObject.at || [0,0],size:modelData.lastIpcObject.size || [400,300]})
                    readonly property bool chosen:controller.selectedAddress===address
                    readonly property bool previewReady:capture.hasContent
                    readonly property bool menuOpen:windowMenu.opened
                    function menuTargets() {
                        const rows=[];
                        for(let i=0;i<windowMenu.count;i++) {
                            const item=windowMenu.itemAt(i);
                            if(!item || !item.text)continue;
                            const p=item.mapToItem(card,0,0);
                            rows.push({text:item.text,x:p.x,y:p.y,width:item.width,height:item.height});
                        }
                        return rows;
                    }
                    x:Math.max(0,Math.min(scene.width-48,(geometry.at[0]-(card.monitor.x||0))*landscape.factor))
                    y:Math.max(0,Math.min(scene.height-42,(geometry.at[1]-(card.monitor.y||0))*landscape.factor))
                    width:Math.max(48,Math.min(scene.width-x,geometry.size[0]*landscape.factor))
                    height:Math.max(42,Math.min(scene.height-y,geometry.size[1]*landscape.factor))
                    radius:7;color:card.theme.surface_alt;clip:true
                    border {width:chosen?3:1;color:chosen || hit.containsMouse ? card.theme.accent : card.theme.border}
                    ScreencopyView {
                        id:capture
                        anchors.fill:parent;anchors.margins:chosen?3:1
                        captureSource:controller.opened && card.visible ? thumb.modelData.wayland : null
                        live:false;paintCursor:false
                        constraintSize:Qt.size(thumb.width*1.5,thumb.height*1.5)
                    }
                    Timer {
                        interval:66;repeat:true
                        running:controller.opened && card.central && card.visible
                        onTriggered:capture.captureFrame()
                    }
                    Rectangle {
                        anchors {left:parent.left;right:parent.right;bottom:parent.bottom}
                        height:Math.min(32,parent.height);color:Qt.alpha(card.theme.surface,.96)
                        visible:hit.containsMouse || thumb.chosen || !capture.hasContent
                        Row {
                            anchors {left:parent.left;right:parent.right;verticalCenter:parent.verticalCenter;leftMargin:8;rightMargin:8}
                            spacing:8
                            Image {width:18;height:18;source:controller.iconFor(thumb.modelData)}
                            Text {width:Math.max(0,thumb.width-44);text:thumb.modelData.title;elide:Text.ElideRight;color:card.theme.foreground;font {family:card.theme.font;pixelSize:12}}
                        }
                    }
                    MouseArea {
                        id:hit
                        anchors.fill:parent;hoverEnabled:true
                        acceptedButtons:Qt.LeftButton|Qt.RightButton
                        onWheel:event=>controller.wheel(event)
                        property point pressedAt
                        property bool dragging:false
                        property bool wasDragged:false
                        property bool centralAtPress:false
                        onPressed:event => {
                            pressedAt=Qt.point(event.x,event.y);dragging=false;wasDragged=false;
                            centralAtPress=card.central;
                            controller.selectedAddress=thumb.address;
                        }
                        onPositionChanged:event => {
                            if (!pressed || !(pressedButtons & Qt.LeftButton)) return;
                            const p=mapToItem(controller.dragLayer,event.x,event.y);
                            if (!dragging && Math.abs(event.x-pressedAt.x)+Math.abs(event.y-pressedAt.y)>10) {
                                dragging=true;wasDragged=true;controller.beginDrag(thumb.address,thumb.modelData.title,controller.iconFor(thumb.modelData),p.x,p.y);
                            }
                            if (dragging) controller.updateDrag(p.x,p.y);
                        }
                        onReleased:event => { if(dragging){controller.endDrag();dragging=false;} }
                        onCanceled:{controller.cancelDrag();dragging=false;}
                        onDoubleClicked:controller.enterWindow(thumb.address)
                        onClicked:event => {
                            if(wasDragged)return;
                            controller.selectedAddress=thumb.address;
                            if(event.button===Qt.LeftButton) {
                                if(centralAtPress)controller.enterWindow(thumb.address);
                                else controller.selectWorkspace(card.workspace.id);
                            }
                            if(event.button===Qt.RightButton)windowMenu.popup();
                        }
                    }
                    Menu {
                        id:windowMenu
                        palette.window:card.theme.surface
                        palette.windowText:card.theme.foreground
                        palette.text:card.theme.foreground
                        palette.highlight:card.theme.accent
                        font.family:card.theme.font
                        MenuItem {text:"Abrir janela";onTriggered:controller.enterWindow(thumb.address)}
                        MenuItem {text:"Gerir janela · tabs e layout";onTriggered:controller.manageWindow(thumb.address)}
                        MenuItem {text:"Minimizar";onTriggered:controller.minimizeWindow(thumb.address)}
                        MenuSeparator {}
                        Repeater {
                            model:controller.spaces.filter(w=>w.id!==card.workspace.id)
                            MenuItem {required property var modelData;text:"Mover para "+modelData.name.replace(/ ●$/,"");onTriggered:controller.moveWindow(thumb.address,modelData.id)}
                        }
                    }
                }
            }
            Column {
                anchors.centerIn:parent;spacing:12;visible:card.windows.length===0
                Rectangle {
                    anchors.horizontalCenter:parent.horizontalCenter;width:emptyLabel.implicitWidth+40;height:44;radius:card.theme.radius*2;color:Qt.alpha(card.theme.surface,.88)
                    Text {id:emptyLabel;anchors.centerIn:parent;text:"Arrasta uma janela para aqui";color:card.theme.foreground;font {family:card.theme.font;pixelSize:13}}
                }
            }
        }
    }
    function previews() {
        let rows=[];
        for(let i=0;i<windowRepeater.count;i++) {
            const w=windowRepeater.itemAt(i),p=w.mapToItem(card,0,0);
            rows.push({address:w.address,x:p.x,y:p.y,width:w.width,height:w.height,ready:w.previewReady,menu:w.menuOpen?w.menuTargets():[]});
        }
        return rows;
    }
}
