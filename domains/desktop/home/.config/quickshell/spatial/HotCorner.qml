import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Hyprland

// Canto ativo (como no GNOME): levar o rato ao canto superior esquerdo abre/fecha a vista.
// Desliga-se com ecrã inteiro e nos cantos que encostam a outro monitor. Preferências
// cantoAtivo e cantoAtraso (ms que o rato tem de ficar no canto) em spatial.json.
PanelWindow {
    id: corner

    required property var controller
    readonly property var hmon: screen ? Hyprland.monitorFor(screen) : null
    readonly property var mon: (hmon && hmon.lastIpcObject) || ({})
    readonly property bool fullscreen: !!(hmon && hmon.activeWorkspace && hmon.activeWorkspace.lastIpcObject
                                          && hmon.activeWorkspace.lastIpcObject.hasfullscreen)
    readonly property bool trueCorner: {
        const x = mon.x ?? 0, y = mon.y ?? 0;
        return !Hyprland.monitors.values.some(m => {
            const o = m.lastIpcObject || {};
            if (m === corner.hmon || o.x === undefined) return false;
            const w = o.width / (o.scale || 1), h = o.height / (o.scale || 1);
            const t = (o.transform ?? 0) % 2 === 1;
            const mw = t ? h : w, mh = t ? w : h;
            const inside = (px, py) => px >= o.x && px < o.x + mw && py >= o.y && py < o.y + mh;
            return inside(x - 1, y) || inside(x, y - 1) || inside(x - 1, y - 1);
        });
    }
    property bool armed: true

    visible: controller.hotCorner && trueCorner && !fullscreen
    color: "transparent"
    anchors { top: true; left: true }
    implicitWidth: 2
    implicitHeight: 2
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "spatial-hotcorner"
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.None

    // Só volta a armar quando o cursor sai mesmo do canto: o Hyprland reenvia enter/leave
    // quando outras superfícies mapeiam, e isso não pode abrir/fechar a vista sozinho.
    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        onEntered: {
            if (!corner.armed) return;
            if (corner.controller.hotCornerDelay > 0) delay.restart();
            else corner.fire();
        }
        onExited: {
            delay.stop();
            if (!corner.armed) verify.restart();
        }
    }
    function fire() {
        if (!armed) return;
        armed = false;
        if (!controller.opened) controller.focusMonitor(screen.name);
        controller.toggle();
    }
    Timer { id: delay; interval: corner.controller.hotCornerDelay; onTriggered: corner.fire() }
    Timer {
        id: verify
        interval: 200
        repeat: true
        onTriggered: {
            if (corner.armed || !corner.visible) { stop(); corner.armed = true; return; }
            if (!cursor.running) cursor.running = true;
        }
    }
    Process {
        id: cursor
        command: ["hyprctl", "cursorpos", "-j"]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const c = JSON.parse(text);
                    if (c.x - (corner.mon.x ?? 0) > 6 || c.y - (corner.mon.y ?? 0) > 6) {
                        corner.armed = true;
                        verify.stop();
                    }
                } catch (e) {}
            }
        }
    }
}
