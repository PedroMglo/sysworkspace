hl.config({
    input = {
        kb_layout = "pt,us",
        repeat_delay = 500,
        repeat_rate = 33,
        -- Clique para focar (como no GNOME); o scroll vai para a janela sob o cursor.
        follow_mouse = 2,
        float_switch_override_focus = 0,
        touchpad = {
            natural_scroll = true,
            tap_to_click = true,
            clickfinger_behavior = true,
            disable_while_typing = true,
        },
    },
    gestures = {
        workspace_swipe_create_new = true,
        workspace_swipe_cancel_ratio = 0.3,
    },
})

-- Touchpad: 3 dedos na horizontal mudam de workspace (para lá do último cria um novo);
-- para cima abre a vista geral 3D (~/.config/quickshell/spatial), para baixo fecha-a.
hl.gesture({ fingers = 3, direction = "horizontal", action = "workspace" })
hl.gesture({ fingers = 3, direction = "up", action = function()
    hl.dispatch(hl.dsp.global("spatial:open"))
end })
hl.gesture({ fingers = 3, direction = "down", action = function()
    hl.dispatch(hl.dsp.global("spatial:close"))
end })

-- Ecrã tátil e caneta ficam presos ao ecrã do portátil.
hl.device({ name = "elan9008:00-04f3:4359", output = "eDP-1" })
hl.device({ name = "elan9008:00-04f3:4359-stylus", output = "eDP-1" })
