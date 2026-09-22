-- GNOME: pt, us; 500 ms delay / 30 ms repeat interval.
hl.config({ input = {
    kb_layout = "pt,us", kb_options = "",
    repeat_delay = 500, repeat_rate = 33, follow_mouse = 0,
    touchpad = { natural_scroll = true, tap_to_click = true,
        clickfinger_behavior = true, disable_while_typing = true },
} })
hl.gesture({ fingers = 3, direction = "horizontal", action = "workspace" })
hl.gesture({ fingers = 3, direction = "up", action = function()
    hl.exec_cmd("@HOME@/bin/hypr-overview")
end })
-- Keep touch and stylus mapped to their physical screen. No device is disabled.
hl.device({ name = "elan9008:00-04f3:4359", output = "eDP-1" })
hl.device({ name = "elan9008:00-04f3:4359-stylus", output = "eDP-1" })
