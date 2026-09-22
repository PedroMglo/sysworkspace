import QtQuick
import QtQuick.Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

PanelWindow {
    id: dock
    required property var controller
    required property var modelData
    screen:modelData
    visible:controller.minimized.length>0 && !controller.opened
    anchors {bottom:true}
    implicitWidth:Math.min(screen.width-48,Math.max(280,controller.minimized.length*186+48))
    implicitHeight:104
    exclusionMode:ExclusionMode.Ignore
    WlrLayershell.layer:WlrLayer.Overlay
    WlrLayershell.namespace:"hypr-minimized-dock"
    WlrLayershell.keyboardFocus:WlrKeyboardFocus.None
    color:"transparent"
    IpcHandler {
        target:"minimized-"+dock.screen.name
        function inspect():string {return JSON.stringify({visible:dock.visible,revealed:dock.revealed,width:dock.width,height:dock.height,screen:dock.screen.name,count:controller.minimized.length});}
    }
    property bool revealed:false
    onVisibleChanged:if(!visible)revealed=false
    mask:Region {item:hitbox}
    Timer {id:hideDelay;interval:450;onTriggered:dock.revealed=false}
    Item {
        id:hitbox
        x:0;y:dock.revealed?0:dock.height-4
        width:dock.width;height:dock.revealed?dock.height:4
        HoverHandler {
            onHoveredChanged: {
                if(hovered){hideDelay.stop();dock.revealed=true;}
                else hideDelay.restart();
            }
        }
    }
    Rectangle {
        id:surface
        x:4;y:dock.revealed?8:dock.height+4
        width:parent.width-8;height:84
        radius:18;color:"#f01b2636";border.color:"#586b82";border.width:1
        Behavior on y {NumberAnimation {duration:170;easing.type:Easing.OutCubic}}
        Row {
            id:items
            anchors {left:parent.left;right:parent.right;verticalCenter:parent.verticalCenter;margins:14}
            spacing:8
            Repeater {
                model:controller.minimized
                Rectangle {
                    required property var modelData
                    width:Math.min(178,(surface.width-28-Math.max(0,controller.minimized.length-1)*8)/Math.max(1,controller.minimized.length));height:60;radius:12
                    color:hit.containsMouse?controller.colors.surface_alt:"transparent"
                    Image {id:icon;anchors {left:parent.left;verticalCenter:parent.verticalCenter;leftMargin:10}
width:32;height:32;source:controller.iconFor(modelData)}
                    Column {
                        anchors {left:icon.right;right:parent.right;verticalCenter:parent.verticalCenter;leftMargin:10;rightMargin:6}
                        spacing:4
                        Text {width:parent.width;text:modelData.title;elide:Text.ElideRight;color:controller.colors.foreground;font {family:"Adwaita Sans";pixelSize:12;weight:Font.Medium}}
                        Text {text:"Restaurar";color:controller.colors.muted;font.pixelSize:10}
                    }
                    MouseArea {id:hit;anchors.fill:parent;hoverEnabled:true;onClicked:controller.restoreWindow(controller.addressOf(modelData));onEntered:hideDelay.stop()}
                    ToolTip.visible:hit.containsMouse
                    ToolTip.text:modelData.title
                    ToolTip.delay:500
                }
            }
        }
    }
}
