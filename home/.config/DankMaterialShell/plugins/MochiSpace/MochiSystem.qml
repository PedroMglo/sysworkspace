import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Services.SystemTray
import qs.Common
import qs.Services
import qs.Widgets
import qs.Modules.DankBar
import qs.Modules.DankBar.Widgets as NativeWidgets
import "../Gravacao" as CaptureTools

// Native controls stay owned by DMS. The webview receives display values and
// opaque tray handles, never DBus addresses, clipboard contents or shell text.
Item {
    id: root
    property var targetScreen: Quickshell.screens[0] ?? null
    property string trayNonce: String(Date.now()) + "-" + String(Math.floor(Math.random() * 1000000000))
    property int traySerial: 0
    property var trayHandles: new Map()
    property var disks: null
    property var ownedControl: null
    property var ownedBattery: null
    property bool ownedClipboard: false

    function createDisks() {
        const component = PluginService.pluginWidgetComponents.udiskieMenu;
        if (!component || root.disks) return;
        root.disks = component.createObject(diskHost, {
            petHosted: true, pluginId: "udiskieMenu", pluginService: PluginService,
            axis: toolboxAxis, parentScreen: Qt.binding(() => root.targetScreen),
            barConfig: {noBackground: false, widgetPadding: 8, useOverlayLayer: true}
        });
    }
    Connections {
        target: PluginService
        function onPluginLoaded(id) { if (id === "udiskieMenu") root.createDisks(); }
        function onPluginUnloaded(id) {
            if (id === "udiskieMenu" && root.disks) { root.disks.destroy(); root.disks = null; }
        }
    }
    Component.onCompleted: Qt.callLater(root.createDisks)

    function selectScreen() {
        const focused = CompositorService.getFocusedScreen();
        root.targetScreen = Quickshell.screens.find(s => s.name === focused?.name) ?? Quickshell.screens[0] ?? null;
        return root.targetScreen !== null;
    }
    function trayEntries() {
        const live = Array.from(SystemTray.items.values || []);
        for (const item of root.trayHandles.keys())
            if (!live.includes(item)) root.trayHandles.delete(item);
        return live.slice(0, 32).map(item => {
            if (!root.trayHandles.has(item)) root.trayHandles.set(item, "tray-" + root.trayNonce + "-" + (++root.traySerial));
            return {id: root.trayHandles.get(item),
                label: String(item.tooltipTitle || item.id || "Aplicação").slice(0, 64),
                hasMenu: item.hasMenu === true, onlyMenu: item.onlyMenu === true};
        });
    }
    function status() {
        const networkAvailable = NetworkService.networkAvailable === true;
        const wifiAvailable = networkAvailable && NetworkService.wifiAvailable === true;
        const bluetoothAvailable = BluetoothService.available === true;
        const batteryPresent = BatteryService.batteryAvailable === true;
        const audio = AudioService.sink?.audio;
        return {
            network: {available: networkAvailable,
                enabled: wifiAvailable ? NetworkService.wifiEnabled === true : null,
                connected: networkAvailable ? (NetworkService.wifiConnected === true
                    || NetworkService.ethernetConnected === true || NetworkService.cellularConnected === true) : null,
                ssid: NetworkService.wifiConnected ? String(NetworkService.currentWifiSSID || "").slice(0, 128) : null,
                signal: NetworkService.wifiConnected ? NetworkService.wifiSignalStrength : null,
                ethernet: networkAvailable ? NetworkService.ethernetConnected === true : null},
            bluetooth: {available: bluetoothAvailable,
                enabled: bluetoothAvailable ? BluetoothService.enabled === true : null,
                connectedNames: Array.from(BluetoothService.devices?.values || [])
                    .filter(d => d.connected).slice(0, 8).map(d => String(d.name || "Dispositivo").slice(0, 64))},
            battery: {present: batteryPresent,
                percent: BatteryService.hasBatteryReading ? BatteryService.batteryLevel : null,
                charging: batteryPresent ? BatteryService.isCharging === true : null,
                plugged: batteryPresent ? BatteryService.isPluggedIn === true : null},
            audio: {available: audio !== null && audio !== undefined,
                volume: audio ? Math.round(audio.volume * 100) : null,
                muted: audio ? audio.muted === true : null,
                device: AudioService.sink ? String(AudioService.sink.description || AudioService.sink.name || "").slice(0, 96) : null,
                micMuted: AudioService.source?.audio ? AudioService.source.audio.muted === true : null},
            recording: {available: capture.pronto, active: capture.pronto ? capture.gravando : null, label: "Gravação de ecrã"},
            clipboard: {available: ClipboardService.clipboardAvailable === true},
            disks: {available: root.disks !== null},
            tray: root.trayEntries()
        };
    }
    function positionPanel(panel) {
        panel.triggerScreen = root.targetScreen;
        if (typeof panel.setTriggerPosition === "function") {
            const config = Object.assign({}, SettingsData.getBarConfig("default"), {useOverlayLayer: true});
            const position = SettingsData.getPopupTriggerPosition(
                Qt.point(Math.max(0, (root.targetScreen.width - 432) / 2), 0), root.targetScreen, 44, 432, 4, 0, config);
            panel.setTriggerPosition(position.x, position.y, position.width,
                "center", root.targetScreen, 0, 44, 4, config);
        }
    }
    function openQuickSettings() {
        // The native IPC requires a controlCenterButtonRef, which disappears
        // when the old right-side widgets are retired. Own the entry point,
        // while retaining the complete native control-centre component.
        const loader = PopoutService.controlCenterLoader;
        if (!loader) return "PETS_SYSTEM_UNAVAILABLE";
        loader.active = true;
        const panel = loader.item;
        if (!panel) return "PETS_SYSTEM_UNAVAILABLE";
        root.positionPanel(panel);
        panel.open();
        root.ownedControl = {panel: panel, section: panel.expandedSection, index: panel.expandedWidgetIndex};
        return panel.shouldBeVisible ? "PETS_SYSTEM_OPEN_SUCCESS" : "PETS_SYSTEM_OPEN_FAILED";
    }
    function toggleQuickSettings() {
        const panel = PopoutService.controlCenterLoader?.item;
        if (panel?.shouldBeVisible) {
            panel.close();
            root.ownedControl = null;
            return "PETS_SYSTEM_CLOSE_SUCCESS";
        }
        if (!root.selectScreen()) return "PETS_SYSTEM_UNAVAILABLE";
        return root.openQuickSettings();
    }
    function openControl(section) {
        const widgetId = section === "network" ? "wifi" : section;
        const widgets = SettingsData.controlCenterWidgets || [];
        const index = widgets.findIndex(widget => widget.id === widgetId && widget.enabled !== false);
        if (index < 0) return "PETS_SYSTEM_UNAVAILABLE";
        const loader = PopoutService.controlCenterLoader;
        if (!loader) return "PETS_SYSTEM_UNAVAILABLE";
        loader.active = true;
        const panel = loader.item;
        if (!panel) return "PETS_SYSTEM_UNAVAILABLE";
        root.positionPanel(panel);
        // Opening the native control centre calls collapseAll synchronously.
        // Expand afterwards, including the widget index required by its grid.
        panel.open();
        panel.expandedWidgetData = widgets[index];
        panel.expandedWidgetIndex = index;
        panel.expandedSection = widgetId;
        root.ownedControl = {panel: panel, section: widgetId, index: index};
        return panel.shouldBeVisible && panel.expandedSection === widgetId && panel.expandedWidgetIndex === index
            ? "PETS_SYSTEM_OPEN_SUCCESS" : "PETS_SYSTEM_OPEN_FAILED";
    }
    function open(panel) {
        if (!["quick-settings", "wifi", "bluetooth", "battery", "audio", "clipboard", "disks", "recording", "tray"].includes(panel))
            return "PETS_SYSTEM_INVALID";
        if (!root.selectScreen()) return "PETS_SYSTEM_UNAVAILABLE";
        if (panel === "quick-settings") return root.openQuickSettings();
        if (panel === "wifi") return root.openControl("network");
        if (panel === "bluetooth") return root.openControl("bluetooth");
        if (panel === "battery") {
            const loader = PopoutService.batteryPopoutLoader;
            if (!loader) return "PETS_SYSTEM_UNAVAILABLE";
            loader.active = true;
            if (!loader.item) return "PETS_SYSTEM_UNAVAILABLE";
            root.positionPanel(loader.item);
            loader.item.open();
            root.ownedBattery = loader.item;
            return loader.item.shouldBeVisible ? "PETS_SYSTEM_OPEN_SUCCESS" : "PETS_SYSTEM_OPEN_FAILED";
        }
        if (panel === "audio") return root.openControl("audioOutput");
        if (panel === "recording") return root.openControl("plugin_gravacao");
        if (panel === "clipboard") {
            const clipboard = PopoutService.clipboardHistoryModal;
            if (!clipboard) return "PETS_SYSTEM_UNAVAILABLE";
            clipboard.show();
            root.ownedClipboard = true;
            return "PETS_SYSTEM_OPEN_SUCCESS";
        }
        toolbox.visible = true;
        if (panel === "disks") {
            if (!root.disks) return "PETS_SYSTEM_UNAVAILABLE";
            root.disks.closePopout(); root.disks.triggerPopout();
        }
        return "PETS_SYSTEM_OPEN_SUCCESS";
    }
    function close() {
        const control = root.ownedControl;
        if (control?.panel?.shouldBeVisible && control.panel.expandedSection === control.section
            && control.panel.expandedWidgetIndex === control.index) control.panel.close();
        root.ownedControl = null;
        if (root.ownedBattery?.shouldBeVisible) root.ownedBattery.close();
        root.ownedBattery = null;
        if (root.ownedClipboard && PopoutService.clipboardHistoryModal) PopoutService.clipboardHistoryModal.hide();
        root.ownedClipboard = false;
        if (root.disks) root.disks.closePopout();
        if (nativeTray.currentTrayMenu) nativeTray.currentTrayMenu.close();
        toolbox.visible = false;
        return "PETS_SYSTEM_CLOSE_SUCCESS";
    }
    function trayAction(id, action) {
        if (id.length > 96 || !/^tray-[0-9]+-[0-9]+-[0-9]+$/.test(id) || !["activate", "menu"].includes(action))
            return "PETS_SYSTEM_TRAY_INVALID";
        const live = Array.from(SystemTray.items.values || []);
        const item = live.find(item => root.trayHandles.get(item) === id);
        if (!item) return "PETS_SYSTEM_TRAY_GONE";
        if (!root.selectScreen()) return "PETS_SYSTEM_UNAVAILABLE";
        if (action === "activate" && !item.onlyMenu) {
            item.activate();
            return "PETS_SYSTEM_TRAY_SUCCESS";
        }
        if (!item.hasMenu) return "PETS_SYSTEM_TRAY_NO_MENU";
        toolbox.visible = true;
        nativeTray.showForTrayItem(item, nativeTray, root.targetScreen, false, false, toolboxAxis);
        return nativeTray.currentTrayMenu?.showMenu === true ? "PETS_SYSTEM_TRAY_SUCCESS" : "PETS_SYSTEM_TRAY_FAILED";
    }

    PanelWindow {
        id: toolbox
        screen: root.targetScreen
        visible: false
        color: "transparent"
        // Native bar widgets map positions in a screen-wide window. Keep that
        // coordinate origin while only the small central surface accepts input.
        implicitWidth: screen?.width ?? 1440
        implicitHeight: 64
        anchors.top: true
        margins.top: 56
        exclusiveZone: 0
        WlrLayershell.namespace: "coucou-system-tools"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: KeyboardFocus.keyboardFocus(toolbox.visible, null)
        mask: Region { item: toolboxSurface }
        AxisContext { id: toolboxAxis; edge: "top" }
        Rectangle {
            id: toolboxSurface
            // Requests may open a native menu in the same event that shows
            // this window. Use the known screen geometry before anchor/Row
            // polish, so mapToItem already has a central screen-local origin.
            x: Math.round(((root.targetScreen?.width ?? 1440) - width) / 2)
            width: Math.min(600, Math.max(240, (root.targetScreen?.width ?? 1440) - 16))
            height: parent.height
            color: Theme.surfaceContainer
            radius: Theme.cornerRadius
            Row {
                x: Math.round((parent.width - implicitWidth) / 2)
                y: Math.round((parent.height - implicitHeight) / 2)
                spacing: 8
                NativeWidgets.SystemTrayBar {
                    id: nativeTray
                    axis: toolboxAxis
                    section: "center"
                    parentWindow: toolbox
                    parentScreen: root.targetScreen
                    sectionAvailablePrimarySize: Math.max(120, toolboxSurface.width - 180)
                    barConfig: ({noBackground: false, widgetPadding: 8, widgetTransparency: 1, useOverlayLayer: true})
                    widgetData: ({trayAutoOverflow: true, trayMaxVisibleItems: 16})
                }
                Item {
                    id: diskHost
                    width: root.disks?.width ?? 0
                    height: 48
                }
                CaptureTools.GravacaoWidget {
                    id: capture
                    pluginId: "gravacao"
                    pluginService: PluginService
                    axis: toolboxAxis
                    parentScreen: root.targetScreen
                    barConfig: ({noBackground: false, widgetPadding: 8, useOverlayLayer: true})
                }
                Rectangle {
                    width: 36; height: 48; color: "transparent"
                    Accessible.role: Accessible.Button
                    Accessible.name: "Fechar ferramentas do sistema"
                    Text { anchors.centerIn: parent; text: "×"; color: Theme.surfaceText; font.pixelSize: 24 }
                    MouseArea { anchors.fill: parent; onClicked: toolbox.visible = false }
                }
            }
            Keys.onEscapePressed: toolbox.visible = false
            focus: toolbox.visible
        }
        // Let a native tray menu keep its own focus/dismissal while it is open.
        DankFocusGrab {
            windows: [toolbox].concat(KeyboardFocus.barWindows)
            wanted: KeyboardFocus.wantsGrab(toolbox.visible && !nativeTray.currentTrayMenu?.showMenu, null)
            onCleared: toolbox.visible = false
        }
    }
}
