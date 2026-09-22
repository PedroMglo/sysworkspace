-- Fedora 44 / Hyprland 0.56.2. See ~/HYPRLAND-SETUP.md.
-- Lua is the native format for this installed release.
-- Window management: ~/.config/hypr/TILING.md.
require("@HOME@/.config/hypr/env")
require("@HOME@/.config/hypr/input")
-- Generic outputs: preferred modes and automatic scale/placement.
hl.monitor({output="", mode="preferred", position="auto", scale="auto"})
require("dms.outputs")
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
