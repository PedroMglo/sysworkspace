//@ pragma IconTheme Papirus-Dark
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import Quickshell.Wayland

ShellRoot {
    id:root
    property bool opened:false
    property string screenName:""
    property int selectedId:1
    property int carouselId:1
    readonly property int carouselIndex:Math.max(0,spaces.findIndex(w=>w.id===carouselId))
    onSelectedIdChanged:if(!cardClickDelay.running)carouselId=selectedId
    Timer {
        id:cardClickDelay
        interval:Qt.styleHints.mouseDoubleClickInterval+30
        onTriggered:root.carouselId=root.selectedId
    }
    property string selectedAddress:""
    property string lastAction:"loaded"
    property var lastEntry:({})
    property int lastExitCode:0
    property string message:""
    property var dragLayer:null
    property var dragItem:null
    property var actionQueue:[]
    property string actionError:""
    property var colors:({background:"#111824",surface:"#1d2a3b",surface_alt:"#2b3c51",foreground:"#edf3fb",muted:"#a6b6c9",border:"#3c5069",accent:"#a9c8ec",success:"#9ec9b1",error:"#e8a5a9"})
    readonly property var spaces:Hyprland.workspaces.values.filter(w=>w.id>0).sort((a,b)=>a.id-b.id)
    readonly property int selectedIndex:Math.max(0,spaces.findIndex(w=>w.id===selectedId))
    readonly property var selectedSpace:spaces[selectedIndex] || null
    readonly property var selectedWindow:Hyprland.toplevels.values.find(w=>addressOf(w)===selectedAddress) || null
    readonly property var minimized:Hyprland.toplevels.values.filter(w=>w.workspace && w.workspace.name==="special:minimized")
    property var lastWheel:({x:0,y:0})
    property real lastScroll:0
    property real scrollAmount:0
    function addressOf(w) {return w ? "0x"+w.address.replace(/^0x/,"") : "";}
    function iconFor(w) {
        const entry=DesktopEntries.heuristicLookup(w && w.wayland?w.wayland.appId:"");
        return Quickshell.iconPath(entry?entry.icon:"application-x-executable");
    }
    function setMessage(text) {message=text;messageTimer.restart();}
    Timer {id:messageTimer;interval:3500;onTriggered:root.message=""}
    function close(reason) {cardClickDelay.stop();cancelDrag();lastAction=reason||"close";opened=false;}
    function toggle() {
        if(opened){close("toggle");return;}
        Hyprland.refreshMonitors();Hyprland.refreshWorkspaces();Hyprland.refreshToplevels();
        screenName=Hyprland.focusedMonitor?Hyprland.focusedMonitor.name:Quickshell.screens[0].name;
        selectedId=Hyprland.focusedWorkspace?Hyprland.focusedWorkspace.id:(spaces[0]?spaces[0].id:1);
        carouselId=selectedId;
        selectedAddress="";message="";lastAction="opened";opened=true;
    }
    function selectWorkspace(id) {cardClickDelay.stop();selectedId=id;carouselId=id;selectedAddress="";lastAction="selected-workspace";}
    function selectCardWorkspace(id) {
        // Preserve the clicked surface until Qt can distinguish one click from
        // two. Moving it immediately makes the second click hit a different card.
        if(id!==selectedId) {
            cardClickDelay.restart();selectedId=id;selectedAddress="";
        }
        lastAction="selected-workspace";
    }
    function step(direction) {
        if(!spaces.length)return;
        const i=(selectedIndex+direction+spaces.length)%spaces.length;
        selectWorkspace(spaces[i].id);
    }
    function wheel(event) {
        const now=Date.now();
        if(now-lastScroll>400)scrollAmount=0;
        lastWheel={x:event.angleDelta.x,y:event.angleDelta.y};
        const delta=-event.angleDelta.x || -event.angleDelta.y;
        scrollAmount+=delta;
        if(Math.abs(scrollAmount)>=60 && now-lastScroll>160) {
            step(scrollAmount>0?1:-1);scrollAmount=0;lastScroll=now;
        }
        event.accepted=true;
    }
    function enter(kind,target) {
        const command=[Quickshell.env("HOME")+"/bin/hypr-workspace-enter",kind,String(target),screenName];
        lastEntry={kind:kind,target:target,screen:screenName};
        close("enter-"+kind);
        enqueue(command);
    }
    function enterWorkspace(id) {enter("workspace",id);}
    function enterWindow(address) {enter("window",address);}
    function enqueue(command) {const q=actionQueue.slice();q.push(command);actionQueue=q;runNext();}
    function runNext() {
        if(actionProcess.running || !actionQueue.length)return;
        const q=actionQueue.slice();actionProcess.command=q.shift();actionQueue=q;actionError="";actionProcess.running=true;
    }
    Process {
        id:actionProcess
        stdout:StdioCollector {id:actionOutput}
        stderr:StdioCollector {onStreamFinished:root.actionError=text.trim();}
        onExited:(code,status)=>{
            root.lastExitCode=code;
            if(code!==0)root.setMessage(root.actionError||"Não foi possível concluir a ação.");
            if(code===0 && actionProcess.command[0].endsWith("hypr-workspaces") && actionProcess.command[1]==="create")root.selectedId=Number(actionOutput.text.trim());
            refreshDelay.restart();Qt.callLater(()=>root.runNext());
        }
    }
    Timer {id:refreshDelay;interval:160;onTriggered:{Hyprland.refreshWorkspaces();Hyprland.refreshToplevels();}}
    function minimizeWindow(address) {
        enqueue([Quickshell.env("HOME")+"/bin/hypr-window-state","minimize",address]);
        selectedAddress="";lastAction="minimize";setMessage("Minimizada · restaura em MINIMIZADAS abaixo, ou fecha a vista para usar a barra inferior.");
    }
    function restoreWindow(address) {
        const cmd=[Quickshell.env("HOME")+"/bin/hypr-window-state","restore",address];
        if(opened)cmd.push(String(selectedSpace.id),"--no-focus");
        enqueue(cmd);lastAction="restore";
    }
    function moveWindow(address,id) {
        enqueue([Quickshell.env("HOME")+"/bin/hypr-window-state","move",address,String(id)]);
        selectedAddress="";lastAction="move";setMessage("Janela enviada para o workspace "+id+".");
    }
    function manageWorkspace(action,id) {
        const cmd=[Quickshell.env("HOME")+"/bin/hypr-workspaces",action];
        if(id!==undefined)cmd.push(String(id));
        enqueue(cmd);lastAction="workspace-"+action;
    }
    function launch(entry) {
        const workspace=selectedSpace?selectedSpace.id:0;
        // Release the opaque overlay and its exclusive keyboard focus first.
        close("launch");
        if(workspace)Hyprland.dispatch("hl.dsp.focus({workspace="+workspace+"})");
        if(entry.runInTerminal)Quickshell.execDetached({command:["wezterm","start","--always-new-process","--"].concat(entry.command),workingDirectory:entry.workingDirectory});
        else entry.execute();
    }
    function beginDrag(address,title,icon,x,y) {
        if(!dragItem)return;
        dragItem.address=address;dragItem.title=title;dragItem.icon=icon;dragItem.x=x-90;dragItem.y=y-24;dragItem.dragging=true;
    }
    function updateDrag(x,y){if(dragItem){dragItem.x=x-90;dragItem.y=y-24;}}
    function endDrag(){if(dragItem){dragItem.Drag.drop();dragItem.dragging=false;}}
    function cancelDrag(){if(dragItem){dragItem.Drag.cancel();dragItem.dragging=false;}}
    Connections {
        target:Hyprland
        function onRawEvent(event) {
            if(event.name==="minimize") {
                const parts=event.data.split(",");
                if(parts[1]==="1")root.minimizeWindow("0x"+parts[0].replace(/^0x/,""));
            }
        }
    }
    IpcHandler {
        target:"overview"
        function toggle():void{root.toggle();}
        function close():void{root.close("ipc");}
        function visible():bool{return root.opened;}
        function lastAction():string{return root.lastAction;}
        function next():void{if(!root.opened)root.toggle();root.step(1);}
        function previous():void{if(!root.opened)root.toggle();root.step(-1);}
        function restoreLast():void{root.enqueue([Quickshell.env("HOME")+"/bin/hypr-window-state","restore-last"]);}
        function state():string{return JSON.stringify({opened:root.opened,screen:root.screenName,entry:root.lastEntry,exitCode:root.lastExitCode,error:root.actionError,selected:root.selectedSpace?root.selectedSpace.id:0,selectedAddress:root.selectedAddress,minimized:root.minimized.map(w=>root.addressOf(w)),action:root.lastAction,wheel:root.lastWheel});}
    }
    Variants {model:Quickshell.screens;MinimizedDock {controller:root}}
    LazyLoader {
        active:root.opened
        PanelWindow {
            id:panel
            visible:root.opened
            screen:Quickshell.screens.find(s=>s.name===root.screenName)||Quickshell.screens[0]
            anchors{top:true;bottom:true;left:true;right:true}
            exclusionMode:ExclusionMode.Ignore
            WlrLayershell.layer:WlrLayer.Overlay
            WlrLayershell.namespace:"hypr-work-overview"
            WlrLayershell.keyboardFocus:root.opened?WlrKeyboardFocus.Exclusive:WlrKeyboardFocus.None
            color:"#101722"
            Rectangle {
                anchors.fill:parent
                gradient:Gradient {GradientStop{position:0;color:"#1b2b43"} GradientStop{position:.6;color:"#111a29"} GradientStop{position:1;color:"#090f19"}}
            }
            Item {
                id:page
                anchors.fill:parent
                anchors.margins:32
                focus:true
                Component.onCompleted:{root.dragLayer=page;root.dragItem=ghost;forceActiveFocus();}
                Component.onDestruction:{root.dragItem=null;root.dragLayer=null;}
                Keys.onEscapePressed:root.close("escape")
                Keys.onLeftPressed:root.step(-1)
                Keys.onRightPressed:root.step(1)
                Keys.onReturnPressed:root.selectedWindow?root.enterWindow(root.selectedAddress):root.enterWorkspace(root.selectedSpace.id)
                WheelHandler {orientation:Qt.Horizontal;onWheel:event=>root.wheel(event);}
                WheelHandler {orientation:Qt.Vertical;onWheel:event=>root.wheel(event);}
                RowLayout {
                    id:header
                    anchors{left:parent.left;right:parent.right;top:parent.top}
                    height:48;spacing:14
                    Column {
                        spacing:4
                        Text{text:"ESPAÇOS DE TRABALHO";color:"#90abc9";font {family:"Adwaita Sans";pixelSize:10;letterSpacing:3;weight:Font.DemiBold}}
                        Text{text:root.selectedSpace?root.selectedSpace.name.replace(/ ●$/,""):"O teu trabalho";color:root.colors.foreground;font{family:"Adwaita Sans";pixelSize:24;weight:Font.DemiBold}}
                    }
                    Item{Layout.fillWidth:true}
                    TextField {
                        id:search
                        Layout.preferredWidth:Math.min(360,page.width*.27)
                        implicitHeight:40
                        placeholderText:"Procurar aplicações…";color:root.colors.foreground;placeholderTextColor:root.colors.muted
                        font{family:"Adwaita Sans";pixelSize:13}
leftPadding:15
                        background:Rectangle{radius:12;color:"#162335";border.color:search.activeFocus?root.colors.accent:"#3c5069"}
                        Keys.onEscapePressed:{text="";page.forceActiveFocus();}
                        onAccepted:{if(appResults.count){const entry=appResults.model[0];text="";root.launch(entry);}}
                    }
                    ActionButton {id:createButton;theme:root.colors;text:"+ Workspace";onClicked:root.manageWorkspace("create")}
                    ActionButton {id:leaveButton;theme:root.colors;text:"Entrar neste ecrã";primary:true;hint:"Abrir o workspace selecionado neste ecrã · Enter";onClicked:root.enterWorkspace(root.selectedSpace.id)}
                    ActionButton {theme:root.colors;text:"×";hint:"Fechar sem mudar de workspace · Esc";onClicked:root.close("close")}
                }
                ListView {
                    id:appResults
                    z:150
                    anchors{top:header.bottom;right:parent.right;rightMargin:260;topMargin:10}
                    width:420;height:Math.min(count,6)*52;clip:true
                    visible:search.text.length>0
                    model:search.text.length?DesktopEntries.applications.values.filter(e=>(e.name+" "+e.genericName).toLowerCase().includes(search.text.toLowerCase())).slice(0,8):[]
                    delegate:Rectangle {
                        required property var modelData
                        width:appResults.width;height:52;color:appHit.containsMouse?root.colors.surface_alt:root.colors.surface
                        Row {anchors{left:parent.left;verticalCenter:parent.verticalCenter;leftMargin:14}
spacing:12
                            Image{width:28;height:28;source:Quickshell.iconPath(modelData.icon)}
                            Text{text:modelData.name;color:root.colors.foreground;font.pixelSize:14}
                        }
                        MouseArea{id:appHit;anchors.fill:parent;hoverEnabled:true;onClicked:{const entry=modelData;search.text="";root.launch(entry);}}
                    }
                }
                Item {
                    id:stage
                    anchors{left:parent.left;right:parent.right;top:header.bottom;bottom:controls.top;topMargin:24;bottomMargin:18}
                    clip:true
                    readonly property real faceWidth:Math.min(1560,width*.62)
                    readonly property real faceHeight:Math.min(height-64,faceWidth*.56+72)
                    Rectangle {
                        anchors{horizontalCenter:parent.horizontalCenter;bottom:parent.bottom;bottomMargin:8}
                        width:stage.faceWidth*.9;height:22;radius:width/2;color:"#55000000"
                    }
                    Repeater {
                        id:workspaceRepeater
                        model:root.spaces
                        WorkspaceCard {
                            id:face
                            required property var modelData
                            required property int index
                            workspace:modelData;controller:root;central:index===root.selectedIndex
                            property real offset:index-root.carouselIndex
                            Behavior on offset {NumberAnimation{duration:260;easing.type:Easing.OutCubic}}
                            width:stage.faceWidth;height:stage.faceHeight
                            x:stage.width/2-width/2+offset*stage.faceWidth*.67
                            y:(stage.height-height)/2+Math.min(Math.abs(offset),2)*14
                            z:50-Math.abs(offset)*10
                            scale:Math.max(.6,1-Math.abs(offset)*.15)
                            opacity:Math.max(0,1-Math.abs(offset)*.28)
                            visible:Math.abs(offset)<2.6
                            // A long camera distance keeps adjacent faces behind the
                            // focused face even on the ultrawide monitor.
                            transform:Matrix4x4 {
                                matrix: {
                                    const angle=Math.max(-55,Math.min(55,-face.offset*48))*Math.PI/180;
                                    const c=Math.cos(angle),k=Math.sin(angle)/4000,cx=face.width/2,cy=face.height/2;
                                    return Qt.matrix4x4(c+cx*k,0,0,cx*(1-c)-cx*cx*k,
                                                        cy*k,1,0,-cy*cx*k,
                                                        0,0,1,0,
                                                        k,0,0,1-cx*k);
                                }
                            }
                        }
                    }
                    ActionButton {theme:root.colors;text:"‹";implicitWidth:44;implicitHeight:52;anchors{left:parent.left;verticalCenter:parent.verticalCenter}
z:80;hint:"Workspace anterior · roda lateral";onClicked:root.step(-1)}
                    ActionButton {theme:root.colors;text:"›";implicitWidth:44;implicitHeight:52;anchors{right:parent.right;verticalCenter:parent.verticalCenter}
z:80;hint:"Workspace seguinte · roda lateral";onClicked:root.step(1)}
                }
                Rectangle {
                    id:controls
                    anchors{horizontalCenter:parent.horizontalCenter;bottom:workspaceStrip.top;bottomMargin:16}
                    width:Math.min(parent.width,1100);height:66;radius:15;color:"#df1a2739";border.color:"#354960"
                    RowLayout {
                        anchors.fill:parent;anchors.margins:12;spacing:10
                        Image{Layout.preferredWidth:28;Layout.preferredHeight:28;source:root.selectedWindow?root.iconFor(root.selectedWindow):Quickshell.iconPath("view-grid-symbolic")}
                        Text{Layout.fillWidth:true;text:root.selectedWindow?root.selectedWindow.title:"Seleciona uma janela para a organizar";elide:Text.ElideRight;color:root.colors.foreground;font{family:"Adwaita Sans";pixelSize:13}}
                        ActionButton{id:minimizeButton;theme:root.colors;text:"−  Minimizar";enabled:root.selectedWindow!==null;onClicked:root.minimizeWindow(root.selectedAddress)}
                        ComboBox {
                            id:destination
                            implicitWidth:164;implicitHeight:38
                            model:root.spaces.map(w=>({label:w.name.replace(/ ●$/,""),id:w.id}))
                            textRole:"label";valueRole:"id"
                            displayText:"Mover para…";enabled:root.selectedWindow!==null
                            onActivated:index=>{root.moveWindow(root.selectedAddress,model[index].id);page.forceActiveFocus();}
                            contentItem:Text{text:destination.displayText;color:root.colors.foreground;font.pixelSize:13;verticalAlignment:Text.AlignVCenter;leftPadding:12}
                            background:Rectangle{radius:10;color:root.colors.surface;border.color:root.colors.border}
                        }
                        ActionButton{id:enterButton;theme:root.colors;text:"Abrir janela ↗";primary:true;enabled:root.selectedWindow!==null;hint:"Abrir esta janela e o seu workspace neste ecrã";onClicked:root.enterWindow(root.selectedAddress)}
                    }
                }
                Flickable {
                    id:workspaceStrip
                    anchors{horizontalCenter:parent.horizontalCenter;bottom:minimizedRow.top;bottomMargin:14}
                    width:Math.min(parent.width,strip.implicitWidth);height:60
                    contentWidth:strip.implicitWidth;contentHeight:60;clip:true
                    flickableDirection:Flickable.HorizontalFlick
                    Row {
                        id:strip;spacing:8
                        Repeater {
                            id:stripRepeater
                            model:root.spaces
                            Rectangle {
                                id:chip
                                required property var modelData
                                width:124;height:56;radius:11
                                color:chipDrop.containsDrag?"#385e53":root.selectedId===modelData.id?"#344d6b":"#172334"
                                border.color:root.selectedId===modelData.id?root.colors.accent:"#314257"
                                Column{anchors{left:parent.left;right:parent.right;verticalCenter:parent.verticalCenter;margins:12}
spacing:4
                                    Text{width:parent.width;text:chip.modelData.name.replace(/ ●$/,"");elide:Text.ElideRight;color:root.colors.foreground;font{pixelSize:12;weight:Font.Medium}}
                                    Text{text:chip.modelData.toplevels.values.length+" janelas";color:root.colors.muted;font.pixelSize:10}
                                }
                                MouseArea{anchors.fill:parent;onClicked:{root.selectWorkspace(chip.modelData.id);page.forceActiveFocus();}onDoubleClicked:root.enterWorkspace(chip.modelData.id)}
                                DropArea{id:chipDrop;anchors.fill:parent;keys:["hypr-window"];onDropped:event=>{root.moveWindow(event.source.address,chip.modelData.id);event.acceptProposedAction();}}
                            }
                        }
                    }
                    Connections {
                        target:root
                        function onSelectedIdChanged(){const x=root.selectedIndex*132;if(x<workspaceStrip.contentX)workspaceStrip.contentX=x;else if(x+124>workspaceStrip.contentX+workspaceStrip.width)workspaceStrip.contentX=x+124-workspaceStrip.width;}
                    }
                }
                Row {
                    id:minimizedRow
                    anchors{horizontalCenter:parent.horizontalCenter;bottom:footer.top;bottomMargin:10}
                    height:root.minimized.length?36:0;spacing:8
                    visible:root.minimized.length>0
                    Text{anchors.verticalCenter:parent.verticalCenter;text:"MINIMIZADAS";color:root.colors.muted;font{pixelSize:10;letterSpacing:1.5}}
                    Repeater{model:root.minimized;ActionButton{required property var modelData;theme:root.colors;text:(modelData.wayland?modelData.wayland.appId:"Janela").split('.').pop()+"  ↥";hint:modelData.title;onClicked:root.restoreWindow(root.addressOf(modelData));}}
                }
                Text {
                    id:footer
                    anchors{horizontalCenter:parent.horizontalCenter;bottom:parent.bottom}
                    height:20
                    text:root.message || "Roda lateral: navegar   ·   Arrasta janelas entre espaços   ·   Duplo clique: entrar   ·   Esc: fechar"
                    color:root.message?root.colors.accent:"#8198b3";font{family:"Adwaita Sans";pixelSize:12}
                }
                Rectangle {
                    id:ghost
                    z:1000;width:180;height:48;radius:12;color:"#e639506e";border.color:root.colors.accent
                    property string address:""
                    property string title:""
                    property string icon:""
                    property bool dragging:false
                    visible:dragging
                    Drag.active:dragging
                    Drag.source:ghost
                    Drag.keys:["hypr-window"]
                    Drag.hotSpot.x:90;Drag.hotSpot.y:24
                    Drag.supportedActions:Qt.MoveAction
                    Row{anchors{fill:parent;margins:10}
spacing:8
                        Image{width:28;height:28;source:ghost.icon}
                        Text{width:126;text:ghost.title;elide:Text.ElideRight;color:root.colors.foreground;anchors.verticalCenter:parent.verticalCenter;font.pixelSize:12}
                    }
                }
            }
            IpcHandler {
                target:"overview-view"
                function inspect():string {
                    let cards=[],chips=[];
                    for(let i=0;i<workspaceRepeater.count;i++) {
                        const c=workspaceRepeater.itemAt(i),p=c.mapToItem(panel.contentItem,0,0);
                        const h=c.mapToItem(panel.contentItem,c.width/2,35);
                        cards.push({header:{x:h.x,y:h.y},id:c.workspace.id,x:p.x,y:p.y,width:c.width,height:c.height,central:c.central,visible:c.visible,windows:c.previews()});
                    }
                    for(let i=0;i<stripRepeater.count;i++){const c=stripRepeater.itemAt(i),p=c.mapToItem(panel.contentItem,0,0);chips.push({id:c.modelData.id,x:p.x,y:p.y,width:c.width,height:c.height});}
                    function rect(item){const p=item.mapToItem(panel.contentItem,0,0);return{x:p.x,y:p.y,width:item.width,height:item.height};}
                    return JSON.stringify({screen:root.screenName,selected:root.selectedSpace?root.selectedSpace.id:0,cards:cards,chips:chips,search:rect(search),minimize:rect(minimizeButton),enter:rect(enterButton),create:rect(createButton),done:rect(leaveButton)});
                }
            }
        }
    }
}
