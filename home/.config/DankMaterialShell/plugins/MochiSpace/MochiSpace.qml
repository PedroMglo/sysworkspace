import QtQuick
import Quickshell
import Quickshell.Io
import qs.Common
import qs.Services

// Geometry and the public values already displayed by the system centre.
// No notification bodies, cover URLs, coordinates, account data or screenshots.
Item {
    id: root
    property var pluginService: null
    property string pluginId: "mochiSpace"
    property string lastWritten: ""
    property bool weatherHeld: false
    function schedulePublish() { if (!publishLater.running) publishLater.start(); }

    function releaseWeather() {
        if (root.weatherHeld) WeatherService.removeRef();
        root.weatherHeld = false;
    }
    // An inert native spacer lets DMS truncate long titles before the Coucou
    // island on small screens. Include space for the trailing native privacy
    // indicators (up to three icons). It draws nothing and is not occupied.
    function isMochiLane(widgets) {
        if (!Array.isArray(widgets) || widgets.length !== 1) return false;
        const item = widgets[0];
        return item && typeof item === "object" && Object.keys(item).length === 3
            && item.id === "spacer" && item.enabled === true && (item.size === 612 || item.size === 452);
    }
    function barSections(body) {
        return [body._leftSection, body._centerSection, body._rightSection]
            .map((section, i) => i === 1 && root.isMochiLane(body.barConfig?.centerWidgets)
                ? null : body.sectionRect(section, i === 1, body._revealProgress))
            .filter(rect => rect !== null);
    }
    // Reviewed host migration only. Preserve every unrelated bar/user setting.
    function setFusion(barId, enabled) {
        if (typeof enabled !== "boolean" || !/^[A-Za-z0-9_-]{1,64}$/.test(barId)) return "FUSION_INVALID";
        const bar = SettingsData.getBarConfig(barId);
        if (!bar || String(bar.id) !== barId) return "FUSION_NOT_FOUND";
        const nativeWidgets = ["music", "clock", "weather"];
        // Keep the native widget pills/blocks. Only the canvas between them is
        // transparent; Coucou supplies the central island instead of the clock.
        const fused = {island: false, centerWidgets: [{id: "spacer", enabled: true, size: 612}], noBackground: false, transparency: 0};
        const native = {island: true, centerWidgets: nativeWidgets, noBackground: false, transparency: 1};
        const desired = enabled ? fused : native;
        const previous = enabled ? native : fused;
        function matches(expected) {
            return bar.island === expected.island && bar.noBackground === expected.noBackground
                && JSON.stringify(bar.centerWidgets) === JSON.stringify(expected.centerWidgets)
                && (bar.transparency ?? 1) === expected.transparency;
        }
        if (matches(desired)) return "FUSION_UNCHANGED";
        // Upgrade either earlier migration while preserving all other settings.
        // noBackground:true removed the original individual islands/blocks.
        if (matches({island: false, centerWidgets: [], noBackground: true, transparency: 1})
            || matches({island: false, centerWidgets: [], noBackground: true, transparency: 0})
            || matches({island: false, centerWidgets: [], noBackground: false, transparency: 0})
            || matches({island: false, centerWidgets: [{id: "spacer", enabled: true, size: 452}], noBackground: false, transparency: 0})) {
            const patch = {};
            for (const key of Object.keys(desired))
                if (JSON.stringify(bar[key] ?? (key === "transparency" ? 1 : null)) !== JSON.stringify(desired[key]))
                    patch[key] = desired[key];
            SettingsData.updateBarConfig(barId, patch);
            return "FUSION_REQUESTED";
        }
        if (!matches(previous)) return "FUSION_CONFLICT";
        SettingsData.updateBarConfig(barId, desired);
        return "FUSION_REQUESTED";
    }
    function systemStatus() {
        // Keep the native weather service alive only while Coucou consumes it.
        if (SettingsData.weatherEnabled) {
            if (!root.weatherHeld) { WeatherService.addRef(); root.weatherHeld = true; }
            weatherLease.restart();
        } else root.releaseWeather();
        const player = MprisController.activePlayer;
        const weather = WeatherService.weather;
        const fahrenheit = SettingsData.useFahrenheit;
        const temperature = weather ? (fahrenheit ? weather.tempF : weather.temp) : null;
        return {
            version: 1, bridgeVersion: "1.5.0", available: true, updatedAt: Date.now(),
            media: player ? {
                title: String(MprisController.stableTitle || MprisController.displayTrackTitle(player) || "").slice(0, 512),
                artist: String(MprisController.stableArtist || player.trackArtist || "").slice(0, 512),
                playing: player.isPlaying === true
            } : null,
            weather: SettingsData.weatherEnabled && weather?.available && typeof temperature === "number" && Number.isFinite(temperature) ? {
                label: String(WeatherService.getWeatherCondition(weather.wCode) || "").slice(0, 128),
                temperature: temperature, unit: fahrenheit ? "°F" : "°C"
            } : null,
            notifications: NotificationService.unreadCount
        };
    }
    Timer { id: weatherLease; interval: 20000; onTriggered: root.releaseWeather() }
    IpcHandler {
        target: "pets-system"
        function status(): string { return JSON.stringify(root.systemStatus()); }
        function fusion(barId: string, enabled: bool): string { return root.setFusion(barId, enabled); }
    }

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
                const occupied = root.barSections(body);
                return {x: screen.x, y: screen.y, width: screen.width, height: screen.height,
                    top: 0, bandHeight: body.effectiveBarThickness + body.effectiveSpacing,
                    occupied: occupied};
            }
            onGeometryChanged: root.schedulePublish()
        }
    }
    Component.onCompleted: root.schedulePublish()
    Component.onDestruction: {
        root.releaseWeather();
        output.setText(JSON.stringify({version: 1, bars: []}));
    }
}
