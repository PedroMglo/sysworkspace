-- Regras de janelas. Por omissão tudo fica em mosaico; só utilitários e diálogos flutuam.

-- Diálogos e janelas modais: flutuantes e centrados.
hl.window_rule({ name = "modal-dialogs", match = { modal = true }, float = true, center = true })

-- Utilitários pequenos: flutuam com o tamanho natural.
hl.window_rule({
    name = "float-small",
    match = { class = "^(org.gnome.Calculator|com.yubico.yubioath|org.gnome.FileRoller|swappy|hyprland-share-picker|proton.vpn.app.gtk|org.gnome.Characters|nwg-look|org.kde.kdialog|kdialog)$" },
    float = true,
    center = true,
})

-- Painéis de definições: flutuam com um tamanho confortável.
hl.window_rule({
    name = "float-panels",
    match = { class = "^(org.pulseaudio.pavucontrol|com.saivert.pwvucontrol|blueman-manager|nm-connection-editor|solaar|protonvpn-app|xdg-desktop-portal-gtk|org.openlogi.openlogi)$" },
    float = true,
    center = true,
    size = "min(960,monitor_w*0.85) min(680,monitor_h*0.8)",
})

-- Coucou: o hub é uma janela normal; a ilha usa layer-shell.
hl.window_rule({
    name = "coucou-hub",
    match = { class = "^coucou$" },
    float = true,
    center = true,
    size = "min(1100,monitor_w*0.9) min(760,monitor_h*0.85)",
})

-- Abrir/Guardar: espaço útil sem ocupar mais de metade de um ultrawide.
-- Os limites relativos continuam a respeitar ecrãs pequenos/escala elevada.
hl.window_rule({
    name = "portal-ficheiros",
    match = { class = "^(org.freedesktop.impl.portal.desktop.kde|xdg-desktop-portal-kde)$" },
    float = true,
    center = true,
    size = "min(1100,monitor_w*0.8) min(760,monitor_h*0.75)",
})

-- Progresso de cópias do Dolphin/KIO (sem Plasma não há kuiserver): flutua num canto,
-- sem roubar o foco. O título começa "Progress Dialog" e passa a "N% of …".
hl.window_rule({
    name = "kio-progresso",
    match = { class = "^org.kde.dolphin$", initial_title = "^Progress Dialog$" },
    float = true,
    no_initial_focus = true,
    move = "(monitor_w-window_w-24) (monitor_h-window_h-24)",
})

-- Mapa da Rede (comando "rede" no wezterm): janela flutuante grande e centrada.
hl.window_rule({ name = "mapa-rede", match = { class = "^rede$" }, float = true, center = true, size = "monitor_w*0.8 monitor_h*0.85" })

-- Anel de ações do botão do polegar (OpenLogi): sem foco, sem decorações, junto ao cursor.
hl.window_rule({
    name = "openlogi-action-ring",
    match = { class = "^openlogi-action-ring$" },
    float = true,
    size = "360 360",
    no_initial_focus = true,
    no_anim = true,
    move = { "max(0,min(cursor_x-180,monitor_w-360))", "max(0,min(cursor_y-180,monitor_h-360))" },
    border_size = 0,
    rounding = 0,
    no_shadow = true,
    no_blur = true,
})

-- Picture-in-Picture (Brave): canto inferior direito, sempre visível.
hl.window_rule({
    name = "picture-in-picture",
    match = { class = "^(brave-browser|)$", title = "^(Picture-in-Picture|Picture in picture|Imagem na imagem)$" },
    float = true,
    pin = true,
    keep_aspect_ratio = true,
    size = "480 270",
    move = "(monitor_w-window_w-24) (monitor_h-window_h-24)",
})

-- Terminal suspenso.
hl.window_rule({
    name = "scratch-terminal",
    match = { class = "^hypr-scratch$" },
    workspace = "special:terminal silent",
})

-- Não deixar o ecrã bloquear/desligar com vídeo ou jogos em ecrã inteiro.
hl.window_rule({ name = "idle-fullscreen", match = { class = ".*" }, idle_inhibit = "fullscreen" })

-- Ecrã inteiro: sem borda nem cantos.
hl.window_rule({
    name = "fullscreen-clean",
    match = { float = false, fullscreen_state_internal = 2 },
    border_size = 0,
    rounding = 0,
})

-- Correção upstream para arrastar em apps XWayland.
hl.window_rule({
    name = "fix-xwayland-drags",
    match = { class = "^$", title = "^$", xwayland = true, float = true, fullscreen = false, pin = false },
    no_focus = true,
})

-- Vista geral 3D (Quickshell, ~/.config/quickshell/spatial): anima-se sozinha.
hl.layer_rule({ match = { namespace = "^spatial-(overview|switcher|hotcorner)$" }, no_anim = true })
