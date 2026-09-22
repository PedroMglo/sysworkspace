import QtQuick
import Quickshell
import qs.Common
import qs.Widgets
import qs.Modules.Plugins

PluginComponent {
    id: root

    function openUdiskieMenu() {
        Quickshell.execDetached(["dms", "ipc", "call", "tray", "menu", "udiskie"]);
    }

    pillClickAction: () => root.openUdiskieMenu()
    pillRightClickAction: () => root.openUdiskieMenu()

    horizontalBarPill: Component {
        DankIcon {
            name: "usb"
            size: root.iconSize
            color: Theme.widgetIconColor
        }
    }

    verticalBarPill: Component {
        DankIcon {
            name: "usb"
            size: root.iconSize
            color: Theme.widgetIconColor
        }
    }
}
