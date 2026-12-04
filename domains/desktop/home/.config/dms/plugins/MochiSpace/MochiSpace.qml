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
    property var fusionIntent: null
    property bool fusionLoaded: false
    property string leaseOwner: ""
    property var retiredLeaseOwners: []
    // Explicit URL also supports adding this component to an already running
    // QML engine whose local directory type list was cached before installation.
    readonly property var systemControls: systemLoader.item
    Loader { id: systemLoader; source: Qt.resolvedUrl("./MochiSystem.qml") + "?revision=" + Date.now() }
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
    function loadFusionIntent() {
        if (root.fusionLoaded) return;
        const saved = PluginService.loadPluginData(root.pluginId, "fusionIntentV1", null);
        const valid = saved && saved.version === 1 && typeof saved.barId === "string"
            && /^[A-Za-z0-9_-]{1,64}$/.test(saved.barId)
            && typeof saved.center === "boolean" && typeof saved.system === "boolean"
            && Object.keys(saved).length === 4;
        root.fusionIntent = valid ? {version: 1, barId: saved.barId, center: saved.center, system: saved.system}
            : {version: 1, barId: "", center: false, system: false};
        root.fusionLoaded = true;
    }
    function rememberFusion(barId, scope, enabled) {
        const value = Object.assign({}, root.fusionIntent, {barId: barId});
        value[scope] = enabled;
        if (JSON.stringify(value) === JSON.stringify(root.fusionIntent)) return;
        root.fusionIntent = value;
        PluginService.savePluginData(root.pluginId, "fusionIntentV1", value);
    }
    function fusionTargetAllowed(barId) {
        root.loadFusionIntent();
        const value = root.fusionIntent;
        return value.barId === barId || (!value.center && !value.system);
    }
    function setFusion(barId, enabled) {
        if (!root.fusionTargetAllowed(barId)) return "FUSION_CONFLICT";
        const result = root.applyFusion(barId, enabled);
        if (result === "FUSION_REQUESTED" || result === "FUSION_UNCHANGED") {
            root.rememberFusion(barId, "center", enabled);
            if (enabled && !fusionLease.running) fusionLease.start();
        }
        return result;
    }
    function applyFusion(barId, enabled) {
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
            || matches({island: false, centerWidgets: [{id: "spacer", enabled: true, size: 452}], noBackground: false, transparency: 0})
            || matches({island: false, centerWidgets: nativeWidgets, noBackground: false, transparency: 0})) {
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
    // Retiring the control-centre entry requires complete controls in Coucou's
    // own UI. Opening native popouts is not sufficient. App tray, peripherals,
    // clipboard, notifications, battery and other indicators remain on the bar.
    function setSystemFusion(barId, enabled) {
        if (!root.fusionTargetAllowed(barId)) return "SYSTEM_FUSION_CONFLICT";
        const result = root.applySystemFusion(barId, enabled);
        if (result === "SYSTEM_FUSION_REQUESTED" || result === "SYSTEM_FUSION_UNCHANGED") {
            root.rememberFusion(barId, "system", enabled);
            if (enabled && !fusionLease.running) fusionLease.start();
        }
        return result;
    }
    function applySystemFusion(barId, enabled) {
        if (typeof enabled !== "boolean" || !/^[A-Za-z0-9_-]{1,64}$/.test(barId)) return "SYSTEM_FUSION_INVALID";
        const bar = SettingsData.getBarConfig(barId);
        if (!bar || String(bar.id) !== barId) return "SYSTEM_FUSION_NOT_FOUND";
        const original = ["gravacao", "systemTray", "udiskieMenu", {id: "clipboard", enabled: true},
            {id: "notificationButton", enabled: true}, {id: "battery", enabled: true}, {id: "controlCenterButton", enabled: true}];
        const withoutControl = original.filter(widget =>
            (typeof widget === "string" ? widget : widget.id) !== "controlCenterButton");
        const desired = enabled ? withoutControl : original;
        const previous = enabled ? original : withoutControl;
        if (enabled) {
            const status = systemControls ? systemControls.status() : null;
            // The current shortcut-only bridge deliberately has no such proof.
            if (!status || status.ownUiComplete !== true)
                return "SYSTEM_FUSION_UNAVAILABLE";
        }
        if (JSON.stringify(bar.rightWidgets) === JSON.stringify(desired)) return "SYSTEM_FUSION_UNCHANGED";
        // Recover the former all-widget removal, while leaving custom lists alone.
        const legacyEmpty = !enabled && Array.isArray(bar.rightWidgets) && bar.rightWidgets.length === 0;
        if (!legacyEmpty && JSON.stringify(bar.rightWidgets) !== JSON.stringify(previous)) return "SYSTEM_FUSION_CONFLICT";
        SettingsData.updateBarConfig(barId, {rightWidgets: desired});
        return "SYSTEM_FUSION_REQUESTED";
    }
    // A status/readiness diagnostic never claims the desktop. Only a live,
    // authorised Coucou control surface renews this lease. The intent survives
    // fallback so the next launch can reclaim the reviewed layouts.
    function restoreNativeFusion() {
        root.loadFusionIntent();
        const value = root.fusionIntent;
        if (value.center) {
            const bar = SettingsData.getBarConfig(value.barId);
            const nativeWidgets = ["music", "clock", "weather"];
            const blocks = bar && bar.island === false && bar.noBackground === false && bar.transparency === 0;
            if (blocks && root.isMochiLane(bar.centerWidgets)) {
                // Restore the clock without changing the user's native blocks.
                SettingsData.updateBarConfig(value.barId, {centerWidgets: nativeWidgets});
            } else if (!blocks || JSON.stringify(bar.centerWidgets) !== JSON.stringify(nativeWidgets)) {
                root.rememberFusion(value.barId, "center", false);
            }
        }
        if (value.system) {
            const result = root.applySystemFusion(value.barId, false);
            if (result !== "SYSTEM_FUSION_REQUESTED" && result !== "SYSTEM_FUSION_UNCHANGED")
                root.rememberFusion(value.barId, "system", false);
        }
        root.releaseWeather();
    }
    function validLeaseOwner(owner) {
        return typeof owner === "string" && owner.length <= 96 && /^coucou-[0-9]+-[0-9]+$/.test(owner);
    }
    function renewFusionLease(owner) {
        if (!root.validLeaseOwner(owner) || root.retiredLeaseOwners.includes(owner))
            return JSON.stringify({version: 1, available: false});
        root.loadFusionIntent();
        if (root.leaseOwner && root.leaseOwner !== owner)
            root.retiredLeaseOwners = root.retiredLeaseOwners.concat([root.leaseOwner]).slice(-16);
        root.leaseOwner = owner;
        fusionLease.restart();
        const value = root.fusionIntent;
        if (value.center) {
            const result = root.applyFusion(value.barId, true);
            if (result !== "FUSION_REQUESTED" && result !== "FUSION_UNCHANGED")
                root.rememberFusion(value.barId, "center", false);
        }
        if (value.system) {
            const result = root.applySystemFusion(value.barId, true);
            if (result !== "SYSTEM_FUSION_REQUESTED" && result !== "SYSTEM_FUSION_UNCHANGED" && result !== "SYSTEM_FUSION_UNAVAILABLE")
                root.rememberFusion(value.barId, "system", false);
        }
        return JSON.stringify(root.systemStatus());
    }
    function releaseFusionLease(owner) {
        if (!root.validLeaseOwner(owner)) return "PETS_SYSTEM_LEASE_INVALID";
        root.retiredLeaseOwners = root.retiredLeaseOwners.concat([owner]).slice(-16);
        if (root.leaseOwner && root.leaseOwner !== owner) return "PETS_SYSTEM_LEASE_STALE";
        root.leaseOwner = "";
        fusionLease.stop();
        root.restoreNativeFusion();
        return "PETS_SYSTEM_LEASE_RELEASED";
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
        return Object.assign({
            version: 1, bridgeVersion: "2.1.0", available: true, updatedAt: Date.now(),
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
        }, systemControls ? systemControls.status() : {});
    }
    // Public endpoint metadata only. The Coucou transport authenticates the peer.
    function backendEnvironment() {
        const socket = Quickshell.env("DMS_SOCKET");
        return {schemaVersion: 1, dmsSocket: typeof socket === "string" ? socket : ""};
    }
    Timer { id: weatherLease; interval: 20000; onTriggered: root.releaseWeather() }
    Timer { id: fusionLease; interval: 20000; onTriggered: root.restoreNativeFusion() }
    IpcHandler {
        target: "pets-system"
        function backendEnvironment(): string { return JSON.stringify(root.backendEnvironment()); }
        function status(): string { return JSON.stringify(root.systemStatus()); }
        function readiness(): string {
            const error = systemLoader.status === Loader.Error
                ? Qt.createComponent(systemLoader.source, Component.PreferSynchronous).errorString().slice(0, 2048) : "";
            root.loadFusionIntent();
            return JSON.stringify({bridgeVersion: "2.1.2", ownUiComplete: systemControls?.status()?.ownUiComplete === true,
                ready: systemControls !== null, loaderStatus: systemLoader.status, error: error,
                leaseActive: fusionLease.running, centerDesired: root.fusionIntent.center, systemDesired: root.fusionIntent.system});
        }
        function lease(owner: string): string { return root.renewFusionLease(owner); }
        function release(owner: string): string { return root.releaseFusionLease(owner); }
        function fusion(barId: string, enabled: bool): string { return root.setFusion(barId, enabled); }
        function systemFusion(barId: string, enabled: bool): string { return root.setSystemFusion(barId, enabled); }
        function open(panel: string): string { return systemControls ? systemControls.open(panel) : "PETS_SYSTEM_UNAVAILABLE"; }
        function quickSettings(): string { return systemControls ? systemControls.toggleQuickSettings() : "PETS_SYSTEM_UNAVAILABLE"; }
        function close(): string { return systemControls ? systemControls.close() : "PETS_SYSTEM_UNAVAILABLE"; }
        function tray(id: string, action: string): string { return systemControls ? systemControls.trayAction(id, action) : "PETS_SYSTEM_UNAVAILABLE"; }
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
    Component.onCompleted: {
        root.loadFusionIntent();
        if (root.fusionIntent.center || root.fusionIntent.system) fusionLease.start();
        root.schedulePublish();
    }
    Component.onDestruction: {
        root.restoreNativeFusion();
        root.releaseWeather();
        output.setText(JSON.stringify({version: 1, bars: []}));
    }
}
