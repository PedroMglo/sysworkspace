import QtQuick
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
    radius:18
    gradient:Gradient { GradientStop {position:0;color:"#263447"} GradientStop {position:1;color:"#121b28"} }
    border.width:central ? 2 : 1
    border.color:drop.containsDrag ? theme.success : central ? theme.accent : "#4a5b70"
    clip:true
    MouseArea {
        anchors.fill:parent
        onWheel:event=>controller.wheel(event)
        onClicked:controller.selectCardWorkspace(card.workspace.id)
        onDoubleClicked:controller.enterWorkspace(card.workspace.id)
    }
    DropArea {
        id:drop
        anchors.fill:parent
        keys:["hypr-window"]
        onDropped:event => { controller.moveWindow(event.source.address,card.workspace.id);event.acceptProposedAction(); }
    }
    Row {
        anchors {left:parent.left;top:parent.top;margins:20}
        spacing:12
        Rectangle {
            width:30;height:30;radius:9;color:central ? theme.accent : theme.surface_alt
            Text {anchors.centerIn:parent;text:card.workspace.id;color:central?"#101722":theme.foreground;font {pixelSize:13;weight:Font.Bold}}
        }
        Column {
            spacing:2
            Text {text:card.workspace.name.replace(/^\d+ · /,"").replace(/ ●$/,"");color:theme.foreground;font {family:"Adwaita Sans";pixelSize:16;weight:Font.DemiBold}}
            Text {text:card.windows.length+" janela"+(card.windows.length===1?"":"s")+" · "+(card.workspace.monitor?card.workspace.monitor.name:"");color:theme.muted;font.pixelSize:11}
        }
    }
    ActionButton {
        anchors {right:parent.right;top:parent.top;margins:16}
        visible:central
        theme:card.theme;text:"×";danger:true
        enabled:card.windows.length===0
        hint:enabled?"Remover workspace vazio":"Move as janelas antes de remover"
        onClicked:controller.manageWorkspace("remove",card.workspace.id)
    }
    Item {
        id:landscape
        anchors {left:parent.left;right:parent.right;top:parent.top;bottom:parent.bottom;leftMargin:18;rightMargin:18;topMargin:72;bottomMargin:20}
        readonly property real factor:Math.min(width/card.logicalWidth,height/card.logicalHeight)
        Item {
            id:scene
            anchors.centerIn:parent
            width:card.logicalWidth*landscape.factor;height:card.logicalHeight*landscape.factor
            Rectangle {
                anchors.fill:parent;radius:10
                gradient:Gradient {GradientStop{position:0;color:"#19273b"} GradientStop{position:1;color:"#0e1521"}}
            }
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
                    x:Math.max(0,Math.min(scene.width-48,(geometry.at[0]-(card.monitor.x||0))*landscape.factor))
                    y:Math.max(0,Math.min(scene.height-42,(geometry.at[1]-(card.monitor.y||0))*landscape.factor))
                    width:Math.max(48,Math.min(scene.width-x,geometry.size[0]*landscape.factor))
                    height:Math.max(42,Math.min(scene.height-y,geometry.size[1]*landscape.factor))
                    radius:7;color:card.theme.surface_alt;clip:true
                    border {width:chosen?3:1;color:chosen || hit.containsMouse ? card.theme.accent : "#58687c"}
                    ScreencopyView {
                        id:capture
                        anchors.fill:parent;anchors.margins:chosen?3:1
                        captureSource:thumb.modelData.wayland
                        live:false;paintCursor:false
                        constraintSize:Qt.size(thumb.width*1.5,thumb.height*1.5)
                    }
                    Rectangle {
                        anchors {left:parent.left;right:parent.right;bottom:parent.bottom}
                        height:Math.min(32,parent.height);color:"#e61a2534"
                        Row {
                            anchors {left:parent.left;right:parent.right;verticalCenter:parent.verticalCenter;leftMargin:8;rightMargin:8}
                            spacing:8
                            Image {width:18;height:18;source:controller.iconFor(thumb.modelData)}
                            Text {width:Math.max(0,thumb.width-44);text:thumb.modelData.title;elide:Text.ElideRight;color:card.theme.foreground;font {family:"Adwaita Sans";pixelSize:12}}
                        }
                    }
                    MouseArea {
                        id:hit
                        anchors.fill:parent;hoverEnabled:true
                        acceptedButtons:Qt.LeftButton|Qt.RightButton
                        onWheel:event=>controller.wheel(event)
                        property point pressedAt
                        property bool dragging:false
                        property bool moved:false
                        onPressed:event => {
                            pressedAt=Qt.point(event.x,event.y);dragging=false;moved=false;
                            controller.selectedAddress=thumb.address;
                        }
                        onPositionChanged:event => {
                            if (!pressed || !(pressedButtons & Qt.LeftButton)) return;
                            const p=mapToItem(controller.dragLayer,event.x,event.y);
                            if (!dragging && Math.abs(event.x-pressedAt.x)+Math.abs(event.y-pressedAt.y)>10) {
                                dragging=true;moved=true;controller.beginDrag(thumb.address,thumb.modelData.title,controller.iconFor(thumb.modelData),p.x,p.y);
                            }
                            if (dragging) controller.updateDrag(p.x,p.y);
                        }
                        onReleased:event => { if(dragging){controller.endDrag();dragging=false;} }
                        onCanceled:{controller.cancelDrag();dragging=false;}
                        onDoubleClicked:controller.enterWindow(thumb.address)
                        onClicked:event => {
                            if(moved)return;
                            controller.selectCardWorkspace(card.workspace.id);
                            controller.selectedAddress=thumb.address;
                            if(event.button===Qt.RightButton)controller.setMessage("Usa os controlos abaixo para mover ou minimizar esta janela.");
                        }
                    }
                }
            }
            Column {
                anchors.centerIn:parent;spacing:12;visible:card.windows.length===0
                Text {anchors.horizontalCenter:parent.horizontalCenter;text:"◇";color:"#6d89a8";font.pixelSize:54}
                Text {anchors.horizontalCenter:parent.horizontalCenter;text:"Espaço para começar";color:card.theme.muted;font {family:"Adwaita Sans";pixelSize:18}}
                Text {anchors.horizontalCenter:parent.horizontalCenter;text:"Arrasta uma janela para aqui";color:"#74859b";font.pixelSize:12}
            }
        }
    }
    function previews() {
        let rows=[];
        for(let i=0;i<windowRepeater.count;i++) {
            const w=windowRepeater.itemAt(i),p=w.mapToItem(card,0,0);
            rows.push({address:w.address,x:p.x,y:p.y,width:w.width,height:w.height,ready:w.previewReady});
        }
        return rows;
    }
}
