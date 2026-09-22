import QtQuick
import Quickshell
import Quickshell.Io

Item {
    id: style
    visible: false
    property var settings: ({})
    property var session: ({})
    property var palette: ({})
    readonly property string fontFamily: settings.fontFamily || "Noto Sans"
    readonly property real radius: settings.cornerRadius ?? 10
    readonly property var colors: {
        const c = palette.colors?.[session.isLightMode ? "light" : "dark"] || {};
        return {background:c.background || "#141218", surface:c.surface_container_low || "#1d1b20",
            surface_alt:c.surface_container_highest || "#2b292f", foreground:c.on_surface || "#e6e0e9",
            muted:c.on_surface_variant || "#cac4cf", border:c.outline_variant || "#49454e",
            accent:c.primary || "#d0bcff", onAccent:c.on_primary || "#381e72",
            success:c.tertiary || "#ccc2dc", error:c.error || "#f2b8b5", font:fontFamily, radius:radius};
    }
    function wallpaperFor(name) {
        const screen = Quickshell.screens.find(s => s.name === name);
        const monitors = session.monitorWallpapers || {};
        const path = (session.perMonitorWallpaper ? (monitors[name] || monitors[screen?.model]) : "") || session.wallpaperPath || "";
        return path ? "file://" + path : "";
    }
    FileView {
        path: Quickshell.env("HOME") + "/.config/DankMaterialShell/settings.json"
        watchChanges: true
        onFileChanged: reload()
        onLoaded: { try { style.settings = JSON.parse(text()); } catch(e) { console.warn("Overview settings:", e); } }
    }
    FileView {
        path: Quickshell.env("HOME") + "/.local/state/DankMaterialShell/session.json"
        watchChanges: true
        onFileChanged: reload()
        onLoaded: { try { style.session = JSON.parse(text()); } catch(e) { console.warn("Overview session:", e); } }
    }
    FileView {
        path: Quickshell.env("HOME") + "/.cache/DankMaterialShell/dms-colors.json"
        watchChanges: true
        onFileChanged: reload()
        onLoaded: { try { style.palette = JSON.parse(text()); } catch(e) { console.warn("Overview palette:", e); } }
    }
}
