import QtQuick
import Quickshell
import "file:///usr/share/quickshell/dms/Common/settings/SettingsSpec.js" as SettingsSpec
import "file:///usr/share/quickshell/dms/Common/settings/SettingsStore.js" as SettingsStore
import "file:///usr/share/quickshell/dms/Common/settings/SessionSpec.js" as SessionSpec
import "file:///usr/share/quickshell/dms/Common/settings/SessionStore.js" as SessionStore
import "file://@UTIL@" as Util

ShellRoot {
    function exercise(spec, store, versionKey, version) {
        const failures = [];
        let tested = 0;
        const skipped = [];
        for (const key of Object.keys(spec)) {
            if (spec[key].persist === false || key === "pluginSettings") {
                skipped.push(key);
                continue;
            }
            const original = spec[key].def;
            let sample = Util.cloneDef(original);
            if (typeof sample === "boolean") sample = !sample;
            else if (typeof sample === "number") sample = sample === 0 ? 0.5 : sample / 2;
            else if (typeof sample === "string") sample = "audit-value";
            else if (Array.isArray(sample)) sample = [{id:"audit"}];
            else if (sample !== null && typeof sample === "object") sample = {audit:true};
            const input = {configVersion: version}; input[key] = sample;
            const first = {}; first[versionKey] = version;
            store.parse(first, input);
            const serialized = JSON.parse(JSON.stringify(store.toJson(first, new Set([key]))));
            const second = {}; second[versionKey] = version;
            store.parse(second, serialized);
            if (!Util.isDefault(first[key], second[key])) failures.push(key);
            tested++;
        }
        return {tested, skipped, failures};
    }
    function managed(spec, store, versionKey, version, desired) {
        const failures = [];
        const first = {}; first[versionKey] = version;
        const unsupported = desired.keys.filter(key => !spec[key]);
        store.parse(first, desired.values);
        const serialized = store.toJson(first, new Set(desired.keys));
        const second = {}; second[versionKey] = version;
        store.parse(second, serialized);
        for (const key of desired.keys) {
            if (key in desired.values && (!Util.isDefault(desired.values[key], first[key]) || !Util.isDefault(first[key], second[key])))
                failures.push(key);
        }
        return {tested: desired.keys.length, version, failures: failures.concat(unsupported),
            initialVersion: desired.values.configVersion ?? null};
    }
    Timer {
        running: true
        interval: 10
        onTriggered: {
            try {
                const desired = JSON.parse(@DESIRED@);
                console.warn("SYSWORKSPACE_STORE_RESULT", JSON.stringify({
                    settings:exercise(SettingsSpec.SPEC, SettingsStore, "settingsConfigVersion", @SETTINGS_VERSION@),
                    session:exercise(SessionSpec.SPEC, SessionStore, "sessionConfigVersion", @SESSION_VERSION@),
                    managedSettings:managed(SettingsSpec.SPEC, SettingsStore, "settingsConfigVersion", @SETTINGS_VERSION@, desired.settings),
                    managedSession:managed(SessionSpec.SPEC, SessionStore, "sessionConfigVersion", @SESSION_VERSION@, desired.session)
                }));
            } catch (error) { console.warn("SYSWORKSPACE_STORE_ERROR", String(error)); }
            Qt.quit();
        }
    }
}
