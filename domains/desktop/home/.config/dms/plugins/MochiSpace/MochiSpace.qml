import QtQuick
import Quickshell
import Quickshell.Io
import qs.Common

// Geometry only, no window titles, application state or screenshots. Bindings
// observe the actual sections, including a growing media title or tray.
Item {
    id: root
    property var pluginService: null
    property string pluginId: "mochiSpace"
    property string lastWritten: ""
    function schedulePublish() { if (!publishLater.running) publishLater.start(); }

    function bodyOf(item, depth) {
        if (!item || depth > 4) return null;
        if (typeof item.sectionRect === "function" && item._leftSection !== undefined) return item;
        for (const child of item.children || []) {
            const body = bodyOf(child, depth + 1);
            if (body) return body;
        }
        return null;
    }
    function islandItems(item, depth) {
        if (!item || depth > 4) return [];
        if (item.leadingInputItem !== undefined) return [item.leadingInputItem, item.trailingInputItem];
        if (item.inputMaskItem !== undefined && item.fittsStripItem !== undefined) return [item.inputMaskItem];
        let result = [];
        for (const child of item.children || []) result = result.concat(islandItems(child, depth + 1));
        return result;
    }
    function rectangle(item, window) {
        // Observe placement changes as well as dimensions. mapToItem alone
        // does not establish dependencies on the ancestors' QML properties.
        let node = item, dependency = 0;
        for (let i = 0; node && i < 12; i++, node = node.parent)
            dependency += node.x + node.y + node.width + node.height + node.scale;
        const point = item.mapToItem(window.contentItem, 0, 0);
        return {x: point.x, y: point.y, w: item.width, h: item.height};
    }

    function publish() {
        const bars = [];
        for (let i = 0; i < observed.count; i++) {
            const value = observed.itemAt(i)?.geometry;
            if (value) bars.push(value);
        }
        const text = JSON.stringify({version: 1, bars: bars});
        if (text !== lastWritten) { lastWritten = text; output.setText(text); }
    }
    FileView {
        id: output
        path: Quickshell.env("XDG_RUNTIME_DIR") + "/coucou-bar-space.json"
    }
    Timer { id: publishLater; interval: 50; onTriggered: root.publish() }
    Repeater {
        id: observed
        model: KeyboardFocus.barWindows
        onItemAdded: root.schedulePublish()
        onItemRemoved: root.schedulePublish()
        delegate: Item {
            required property var modelData
            readonly property var body: root.bodyOf(modelData?.contentItem, 0)
            readonly property var geometry: {
                const screen = modelData.screen;
                if (!screen || !modelData.visible) return null;
                if (modelData.reservedStripThickness !== undefined) {
                    if (modelData.edge !== "top") return null;
                    const items = root.islandItems(modelData.contentItem, 0);
                    if (items.length !== 3) return null;
                    return {x: screen.x, y: screen.y, width: screen.width, height: screen.height,
                        top: 0, bandHeight: modelData.reservedStripThickness,
                        occupied: items.filter(item => item.visible).map(item => root.rectangle(item, modelData))};
                }
                if (!body || body.barPos !== 0 || !body.barRevealed) return null;
                const sections = [body._leftSection, body._centerSection, body._rightSection];
                const occupied = sections.map((section, i) => body.sectionRect(section, i === 1, body._revealProgress));
                return {x: screen.x, y: screen.y, width: screen.width, height: screen.height,
                    top: 0, bandHeight: body.effectiveBarThickness + body.effectiveSpacing,
                    occupied: occupied};
            }
            onGeometryChanged: root.schedulePublish()
        }
    }
    Component.onCompleted: root.schedulePublish()
    Component.onDestruction: output.setText(JSON.stringify({version: 1, bars: []}))
}
