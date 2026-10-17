import QtQuick
import Quickshell.Io
import qs.Common
import qs.Services
import qs.Modules.Plugins

// Temporary read-only probe. Export control metadata, never field contents,
// clipboard entries, device names, accounts, location or authentication data.
PluginComponent {
    id: root

    function walk(item, seen, rows) {
        if (!item || typeof item !== "object" || seen.has(item))
            return;
        seen.add(item);
        if (item.settingKey || item.sourceComponent !== undefined && item.active) {
            const row = {section: item.settingKey, visible: item.visible,
                enabled: item.enabled, status: item.status, active: item.active,
                hasItem: !!item.item};
            if (typeof item.minimum === "number" && typeof item.maximum === "number") {
                row.rangeValid = item.minimum <= item.maximum;
                if (typeof item.value === "number")
                    row.valueInRange = isFinite(item.value) && item.value >= item.minimum && item.value <= item.maximum;
            }
            rows.push(row);
        }
        for (const name of ["children", "data"]) {
            const children = item[name];
            if (children && typeof children.length === "number")
                for (let i = 0; i < children.length; i++)
                    root.walk(children[i], seen, rows);
        }
        for (const child of [item.item, item.contentItem, item.contentLoader?.item])
            root.walk(child, seen, rows);
    }

    IpcHandler {
        target: "sysworkspace-settings-audit"

        function release(): string {
            // Remove only this probe's lifecycle entry through DMS itself. A file
            // rewrite can otherwise be replaced by a later in-memory settings save.
            const next = Object.assign({}, SettingsData.pluginSettings);
            delete next.sysworkspaceSettingsAudit;
            SettingsData.pluginSettings = next;
            SettingsData.savePluginSettings();
            return "RELEASED";
        }

        function state(): string {
            const modal = PopoutService.settingsModal;
            const rows = [];
            if (modal)
                root.walk(modal.contentItem || modal, new Set(), rows);
            const tabs = [];
            if (modal?.sidebar)
                for (const category of SettingsTabs.structure)
                    for (const item of category.children || [category])
                        if (item.tabIndex !== undefined)
                            tabs.push({id:item.id, index:item.tabIndex, visible:modal.sidebar.isItemVisible(item)});
            const conditions = {};
            for (const key of Object.keys(SettingsSearchService.conditionMap))
                conditions[key] = SettingsSearchService.conditionMap[key]();
            return JSON.stringify({open:!!modal?.visible, index:modal?.currentTabIndex,
                tabs, rows, conditions, connected:DMSService.isConnected,
                apiVersion:DMSService.apiVersion});
        }
    }
}
