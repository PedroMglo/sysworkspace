-- Only utility windows float. No automatic app-to-workspace rules.
hl.window_rule({ name = "desktop-utilities",
    match = { class = "^(org.pulseaudio.pavucontrol|pavucontrol|blueman-manager|nm-connection-editor|swappy|org.gnome.Calculator|org.gnome.Settings|hyprland-share-picker|xdg-desktop-portal-gtk|protonvpn-app|Proton VPN)$" },
    float = true, size = "900 640", center = true })
hl.window_rule({ name = "desktop-controls", match = { class = "^org.local.Hypr(UX|InputTest|Recording|Settings)$" },
    float = true, center = true })
-- The MX Master thumb button opens this transient menu, not a tiled application.
-- Keep the exact observed app_id separate from the OpenLogi settings window.
hl.window_rule({ name = "openlogi-action-ring", match = { class = "^openlogi-action-ring$" },
    float = true, size = "360 360", no_initial_focus = true, no_anim = true,
    -- OpenLogi 0.8.3's native ring is 360 logical pixels. Move is evaluated
    -- before the size rule, so use that size explicitly in the expressions.
    move = { "max(0,min(cursor_x-180,monitor_w-360))",
        "max(0,min(cursor_y-180,monitor_h-360))" },
    border_size = 0, rounding = 0, no_shadow = true, no_blur = true })
hl.window_rule({ name = "picture-in-picture", match = {
    -- Brave/Wayland's PiP surface has an empty app_id (verified live).
    class = "^(brave-browser|)$",
    title = "^(Picture-in-Picture|Picture in picture|Imagem na imagem)$" },
    float = true, keep_aspect_ratio = true, size = "480 270",
    move = "(monitor_w-window_w-24) (monitor_h-window_h-24)", pin = true })
-- Match the dialog role, never float an entire editor/browser/database app.
hl.window_rule({ name = "modal-dialogs", match = { modal = true }, float = true, center = true })
hl.window_rule({ name = "scratch-terminal", match = { class = "hypr-scratch" },
    workspace = "special:terminal silent", float = true, size = "1000 620", center = true })
hl.window_rule({ name = "fix-xwayland-drags",
    match = { class = "^$", title = "^$", xwayland = true, float = true,
        fullscreen = false, pin = false }, no_focus = true })

-- Reuse the lightweight Docker manager from either bar.
hl.window_rule({ name = "docker-manager", match = { class = "^hypr-docker$" },
    float = true, size = "1150 740", center = true })

-- Display configuration stays independent of the tiled application layout.
hl.window_rule({ name = "display-settings", match = { class = "^nwg-displays$" },
    float = true, size = "1100 740", center = true })
