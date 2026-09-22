-- Shared palette; applications stay opaque for legibility.
local c = dofile(os.getenv("HOME") .. "/.config/hypr/theme/colors.lua")
local function rgb(value) return "rgb(" .. value:sub(2) .. ")" end
hl.config({
    general = { gaps_in = 4, gaps_out = 8, border_size = 2,
        resize_on_border = true, allow_tearing = false, layout = "dwindle",
        col = { active_border = rgb(c.accent), inactive_border = rgb(c.border) } },
    decoration = { rounding = 10, active_opacity = 1, inactive_opacity = 1,
        shadow = { enabled = true, range = 12, render_power = 3, color = "rgba(080b1299)" },
        blur = { enabled = true, size = 5, passes = 2,
            new_optimizations = true, xray = true,
            noise = 0.008, vibrancy = 0.12 } },
    misc = { disable_hyprland_logo = true, disable_splash_rendering = true,
        force_default_wallpaper = 0, focus_on_activate = true,
        mouse_move_focuses_monitor = false },
})

-- DMS surfaces opt into translucency; normal application windows stay opaque.
hl.layer_rule({ match = { namespace = "^dms:bar$" }, xray = true })
hl.layer_rule({ match = { namespace = "^dms:dankisland$" }, xray = true })
