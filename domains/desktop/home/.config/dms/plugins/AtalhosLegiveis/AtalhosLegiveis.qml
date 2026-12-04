import QtQuick
import Quickshell.Io
import qs.Modules.Plugins

// DMS 2: descriptions wrap in the reviewed KeybindsContent patch installed by
// dms-session-local. Keep the existing plugin/status endpoint without walking
// the shell object tree or running a polling timer.
PluginComponent {
    id: root
    property var popoutService: null
    readonly property var modalLoader: root.popoutService?.keybindsModalLoader ?? null

    IpcHandler {
        target: "atalhos-legiveis"
        function status(): string {
            return JSON.stringify({rows: 0, nativeLayout: true,
                hasModal: !!root.modalLoader?.item,
                visible: !!root.modalLoader?.item?.shouldBeVisible});
        }
    }
}
