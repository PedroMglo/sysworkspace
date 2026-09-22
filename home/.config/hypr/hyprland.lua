-- Fedora 44 / Hyprland 0.56.2. See ~/HYPRLAND-SETUP.md.
-- Lua is the native format for this installed release.
-- Window management: ~/.config/hypr/TILING.md.
require("@HOME@/.config/hypr/env")
require("@HOME@/.config/hypr/input")
-- The saved external-only profile disables eDP-1. If the AOC is unplugged,
-- loading that profile leaves Hyprland with no usable screen at login.
-- DRM connector numbers change when the dock is reconnected. Check all
-- external connectors instead of assuming a particular card/DP number.
local function external_connected()
local external_probe = io.popen([[for connector in /sys/class/drm/card*-*/status; do
    case "$connector" in *-eDP-*|*-LVDS-*|*-DSI-*) continue ;; esac
    [ -r "$connector" ] || continue
    read -r status < "$connector"
    if [ "$status" = connected ]; then printf connected; break; fi
done]])
local connected = external_probe and external_probe:read("*a") == "connected"
if external_probe then external_probe:close() end
return connected
end
if external_connected() then
    hl.monitor({ output = "", mode = "preferred", position = "auto", scale = "auto" })
    require("dms.outputs")
else
    hl.monitor({ output = "", mode = "preferred", position = "auto", scale = "auto" })
    hl.monitor({ output = "desc:Samsung Display Corp. ATNA33AA08-0", mode = "preferred", position = "0x0", scale = 2 })
end
-- Restore the panel after unplugging the dock even with DMS auto profiles off.
-- Wait until DRM has finished removing the connector before changing outputs.
local monitor_recovery = nil
hl.on("monitor.removed", function()
    if monitor_recovery then return end
    monitor_recovery = hl.timer(function()
        monitor_recovery = nil
        if not external_connected() then
            hl.monitor({ output = "eDP-1", mode = "preferred", position = "0x0", scale = 2 })
        end
    end, { timeout = 800, type = "oneshot" })
end)
require("@HOME@/.config/hypr/appearance")
require("@HOME@/.config/hypr/animations")
local preferences = os.getenv("HOME") .. "/.config/hypr/desktop-preferences.lua"
local preferences_file = io.open(preferences, "r")
if preferences_file then preferences_file:close(); dofile(preferences) end
require("@HOME@/.config/hypr/tiling")
require("@HOME@/.config/hypr/workspaces")
dofile(os.getenv("HOME") .. "/.config/hypr/displays/workspaces.lua")
require("@HOME@/.config/hypr/windowrules")
require("dms.windowrules")
require("@HOME@/.config/hypr/keybinds")
require("@HOME@/.config/hypr/autostart")
