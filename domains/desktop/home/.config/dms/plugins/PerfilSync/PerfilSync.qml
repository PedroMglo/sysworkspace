import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Services.UPower
import qs.Modules.Plugins

// Always instantiated: the control-center widget alone may be loaded lazily.
PluginComponent {
    id: root
    property bool pending: false
    property int lastExit: -1

    function synchronize() {
        pending = true;
        debounce.restart();
    }
    Connections {
        target: PowerProfiles
        function onProfileChanged() { root.synchronize(); }
    }
    Component.onCompleted: root.synchronize()
    Timer {
        id: debounce
        interval: 200
        onTriggered: {
            if (syncEnergy.running) return;
            root.pending = false;
            syncEnergy.running = true;
        }
    }
    Process {
        id: syncEnergy
        command: [Quickshell.env("HOME") + "/.local/bin/perfil", "sincronizar"]
        onExited: (code, status) => {
            root.lastExit = code;
            if (root.pending) debounce.restart();
        }
    }
    IpcHandler {
        target: "perfil-sync"
        function status(): string {
            return JSON.stringify({lastExit: root.lastExit, running: syncEnergy.running,
                pending: root.pending, energy: PowerProfiles.profile});
        }
    }
}
