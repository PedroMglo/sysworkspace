import QtQuick
import Quickshell
import Quickshell.Io

// Cores, fonte e papel de parede vindos do DankMaterialShell (seguem o tema dinâmico).
Scope {
    id: theme

    property var palette: ({})
    property var session: ({})
    property var settings: ({})

    readonly property bool light: session.isLightMode === true
    readonly property var c: (palette.colors && palette.colors[light ? "light" : "dark"]) || ({})

    readonly property color primary: c.primary || "#b8c3ff"
    readonly property color fgOnPrimary: c.on_primary || "#202c61"
    readonly property color primaryContainer: c.primary_container || "#374379"
    readonly property color fgPrimaryContainer: c.on_primary_container || "#dde1ff"
    readonly property color surface: c.surface || "#121318"
    readonly property color surfaceHigh: c.surface_container_high || "#1f1f25"
    readonly property color surfaceHighest: c.surface_container_highest || "#34343a"
    readonly property color fg: c.on_surface || "#e3e1e9"
    readonly property color fgDim: c.on_surface_variant || "#c6c5d0"
    readonly property color outline: c.outline || "#90909a"
    readonly property color outlineVariant: c.outline_variant || "#45464f"
    readonly property color error: c.error || "#ffb4ab"

    readonly property string font: settings.fontFamily || "Inter Variable"
    readonly property string iconFont: icons.name || "Material Symbols Rounded"
    readonly property real radius: settings.cornerRadius ?? 12

    // { source, color }: o DMS também aceita cores sólidas ("#rrggbb") como fundo.
    function wallpaperFor(screenName) {
        const perMonitor = session.perMonitorWallpaper === true ? (session.monitorWallpapers || {})[screenName] : "";
        const byMode = light ? session.wallpaperPathLight : session.wallpaperPathDark;
        const path = perMonitor || byMode || session.wallpaperPath || "";
        if (path.startsWith("#"))
            return { source: "", color: path };
        return { source: path ? "file://" + path : "", color: surface };
    }

    FontLoader {
        id: icons
        source: "file:///usr/share/quickshell/dms/DankCommon/assets/fonts/material-design-icons/variablefont/MaterialSymbolsRounded%5BFILL,GRAD,opsz,wght%5D.ttf"
    }

    FileView {
        path: Quickshell.env("HOME") + "/.cache/DankMaterialShell/dms-colors.json"
        watchChanges: true
        onFileChanged: reload()
        onLoaded: { try { theme.palette = JSON.parse(text()); } catch (e) { console.warn("spatial: palette", e); } }
    }
    FileView {
        path: Quickshell.env("HOME") + "/.local/state/DankMaterialShell/session.json"
        watchChanges: true
        onFileChanged: reload()
        onLoaded: { try { theme.session = JSON.parse(text()); } catch (e) { console.warn("spatial: session", e); } }
    }
    FileView {
        path: Quickshell.env("HOME") + "/.config/DankMaterialShell/settings.json"
        watchChanges: true
        onFileChanged: reload()
        onLoaded: { try { theme.settings = JSON.parse(text()); } catch (e) { console.warn("spatial: settings", e); } }
    }
}
