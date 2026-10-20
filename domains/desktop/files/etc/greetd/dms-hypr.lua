-- Sessão Hyprland mínima do greeter DMS (greetd, utilizador "greeter").
-- Passada via "-C" (garantido por /usr/local/sbin/dms-greeter-ensure-config).
hl.env("DMS_RUN_GREETER", "1")

hl.config({
    input = {
        kb_layout = "pt,us",
        repeat_delay = 500,
        repeat_rate = 33,
        touchpad = { natural_scroll = true, tap_to_click = true },
    },
    misc = {
        disable_hyprland_logo = true,
        disable_splash_rendering = true,
        force_default_wallpaper = 0,
        mouse_move_enables_dpms = true,
        key_press_enables_dpms = true,
    },
    ecosystem = {
        no_update_news = true,
        no_donation_nag = true,
    },
})

hl.monitor({ output = "", mode = "preferred", position = "auto", scale = "auto" })
hl.monitor({ output = "eDP-1", mode = "2880x1800@60", position = "0x270", scale = 2 })
hl.monitor({ output = "desc:AOC AG456UCZD ATYR49A000058", mode = "3440x1440@240", position = "1440x0", scale = 1 })
