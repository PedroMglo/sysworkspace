-- Default for newly connected displays; saved choices come from nwg-displays.
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = "auto" })
dofile(os.getenv("HOME") .. "/.config/hypr/displays/monitors.lua")
