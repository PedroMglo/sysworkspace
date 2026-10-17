import QtQuick
import Quickshell
import "./SettingsSpec.js" as SettingsSpec
import "./SettingsStore.js" as SettingsStore
import "./SessionSpec.js" as SessionSpec
import "./SessionStore.js" as SessionStore
import "./SpecUtil.js" as Util

ShellRoot {
    function exercise(spec, store, versionKey) {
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
            const input = {}; input[key] = sample;
            const first = {}; first[versionKey] = 18;
            store.parse(first, input);
            const serialized = JSON.parse(JSON.stringify(store.toJson(first)));
            const second = {}; second[versionKey] = 18;
            store.parse(second, serialized);
            if (!Util.isDefault(first[key], second[key])) failures.push(key);
            tested++;
        }
        return {tested, skipped, failures};
    }
    Timer {
        running: true
        interval: 10
        onTriggered: {
            console.warn("SYSWORKSPACE_STORE_RESULT", JSON.stringify({
                settings:exercise(SettingsSpec.SPEC, SettingsStore, "settingsConfigVersion"),
                session:exercise(SessionSpec.SPEC, SessionStore, "sessionConfigVersion")
            }));
            Qt.quit();
        }
    }
}
