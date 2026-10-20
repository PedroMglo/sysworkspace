import QtQuick
import Quickshell.Io
import qs.Modules.Plugins

PluginComponent {
    id: root
    property var popoutService: null
    property var adjustedSources: []

    function visit(item, seen) {
        if (!item || typeof item !== "object" || seen.has(item))
            return;
        seen.add(item);
        const source = item.notificationModel;
        if (source?.notificationConnections && !adjustedSources.includes(source)) {
            source.notificationConnections.enabled = false;
            source.currentWrapper = null;
            source.controller.completeNotification();
            source.clearDisplayFields();
            adjustedSources.push(source);
        }
        for (const name of ["children", "data"]) {
            const list = item[name];
            if (list && typeof list !== "function" && typeof list.length === "number")
                for (let i = 0; i < list.length; ++i)
                    visit(list[i], seen);
        }
        visit(item.contentItem, seen);
    }

    Timer {
        interval: 500
        running: true
        repeat: true
        onTriggered: {
            for (const host of root.popoutService?.dankIslandRouter?.hosts() || [])
                root.visit(host, new Set());
        }
    }

    IpcHandler {
        target: "relogio-visivel"
        function status(): string {
            return JSON.stringify({sources: root.adjustedSources.length,
                screens: (root.popoutService?.dankIslandRouter?.hosts() || []).map(host => ({
                    screen: host.screen?.name,
                    activity: host.islandController.activeActivity,
                    badge: host.islandController.homeNotificationBadge,
                    unread: host.islandController.unreadNotificationCount
                }))});
        }
    }

    Component.onDestruction: {
        for (const source of adjustedSources) {
            if (source?.notificationConnections)
                source.notificationConnections.enabled = true;
        }
    }
}
