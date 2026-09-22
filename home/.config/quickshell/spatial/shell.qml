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
    property string selectedAddress:""
    property string lastAction:"loaded"
    property string message:""
    property var dragLayer:null
    property var dragItem:null
    property var actionQueue:[]
    property string actionError:""
    DesktopStyle { id: style }
    readonly property var desktopStyle: style
    readonly property var colors: style.colors
    property real reveal: opened ? 1 : 0
    Behavior on reveal { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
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
    function close(reason) {cancelDrag();lastAction=reason||"close";opened=false;}
    function toggle() {
        if(opened){close("toggle");return;}
        Hyprland.refreshMonitors();Hyprland.refreshWorkspaces();Hyprland.refreshToplevels();
        screenName=Hyprland.focusedMonitor?Hyprland.focusedMonitor.name:Quickshell.screens[0].name;
        selectedId=Hyprland.focusedWorkspace?Hyprland.focusedWorkspace.id:(spaces[0]?spaces[0].id:1);
        selectedAddress="";message="";lastAction="opened";opened=true;
    }
    function selectWorkspace(id) {selectedId=id;selectedAddress="";lastAction="selected-workspace";}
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
    property string pendingFocus:""
    Timer {id:enterDelay;interval:180;onTriggered:{Hyprland.dispatch(root.pendingFocus);root.pendingFocus="";}}
    function enterWorkspace(id) {pendingFocus="hl.dsp.focus({workspace="+id+"})";close("enter-workspace");enterDelay.restart();}
    function enterWindow(address) {pendingFocus="hl.dsp.focus({window="+JSON.stringify("address:"+address)+"})";close("enter-window");enterDelay.restart();}
    function manageWindow(address) {
        close("manage-window");
        Quickshell.execDetached([Quickshell.env("HOME")+"/bin/hypr-ux","window",address]);
    }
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
            if(code!==0)root.setMessage(root.actionError||"Não foi possível concluir a ação.");
            if(code===0 && actionProcess.command[0].endsWith("hypr-workspaces") && actionProcess.command[1]==="create")root.selectedId=Number(actionOutput.text.trim());
            refreshDelay.restart();Qt.callLater(()=>root.runNext());
        }
    }
    Timer {id:refreshDelay;interval:160;onTriggered:{Hyprland.refreshWorkspaces();Hyprland.refreshToplevels();}}
    function minimizeWindow(address) {
        enqueue([Quickshell.env("HOME")+"/bin/hypr-window-state","minimize",address]);
        selectedAddress="";lastAction="minimize";setMessage("Janela minimizada · disponível na barra inferior.");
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
        if(selectedSpace)Hyprland.dispatch("hl.dsp.focus({workspace="+selectedSpace.id+"})");
        const command=entry.runInTerminal?["wezterm","start","--always-new-process","--"].concat(entry.command):entry.command;
        close("launch");
        Quickshell.execDetached({command:[Quickshell.env("HOME")+"/bin/hypr-launch"].concat(command),workingDirectory:entry.workingDirectory||Quickshell.env("HOME")});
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
        function restoreLast():void{if(root.minimized.length)root.restoreWindow(root.addressOf(root.minimized[root.minimized.length-1]));}
        function state():string{return JSON.stringify({opened:root.opened,selected:root.selectedSpace?root.selectedSpace.id:0,selectedAddress:root.selectedAddress,minimized:root.minimized.map(w=>root.addressOf(w)),action:root.lastAction,wheel:root.lastWheel});}
    }
    LazyLoader {
        active: root.opened || root.reveal > 0
        OverviewView { controller: root }
    }
}
