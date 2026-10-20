-- Aspeto e comportamento geral. Gaps, borda e arredondamento finais vêm de
-- dms/layout.lua (Definições do DMS > Compositor), carregado depois deste ficheiro.

hl.config({
    general = {
        layout = "dwindle",
        gaps_in = 4,
        gaps_out = 8,
        border_size = 2,
        resize_on_border = true,
        extend_border_grab_area = 12,
        hover_icon_on_border = true,
        allow_tearing = false,
        snap = { enabled = true, window_gap = 10, monitor_gap = 10, respect_gaps = true },
    },

    decoration = {
        rounding = 10,
        rounding_power = 2.5,
        dim_special = 0.3,
        shadow = {
            enabled = true,
            range = 22,
            render_power = 3,
            offset = { 0, 5 },
            color = "rgba(00000070)",
            color_inactive = "rgba(00000038)",
        },
        blur = {
            enabled = true,
            size = 6,
            passes = 2,
            new_optimizations = true,
            noise = 0.01,
            vibrancy = 0.17,
            popups = true,
            -- Fundo desfocado atrás do scratchpad (SUPER+S).
            special = true,
        },
    },

    dwindle = {
        preserve_split = true,
        smart_resizing = true,
        force_split = 2,
        use_active_for_splits = true,
        precise_mouse_move = true,
        special_scale_factor = 0.94,
    },

    group = {
        auto_group = false,
        drag_into_group = 2,
        insert_after_current = true,
        groupbar = {
            height = 22,
            font_size = 12,
            font_family = "Adwaita Sans",
            gradients = true,
            rounding = 6,
            gradient_rounding = 6,
            indicator_height = 0,
            middle_click_close = true,
            gaps_in = 2,
            gaps_out = 2,
        },
    },

    misc = {
        disable_hyprland_logo = true,
        disable_splash_rendering = true,
        force_default_wallpaper = 0,
        focus_on_activate = true,
        -- Acordar os ecrãs com rato/teclado (evita o "ecrã preto" após bloqueio/DPMS).
        mouse_move_enables_dpms = true,
        key_press_enables_dpms = true,
        -- Se o DMS reiniciar com o ecrã bloqueado, permite voltar a bloquear em vez de crashar.
        allow_session_lock_restore = true,
        -- Janela que não responde: diálogo "Esperar / Terminar" (hyprland-guiutils).
        enable_anr_dialog = true,
        anr_missed_pings = 6,
        animate_manual_resizes = false,
        animate_mouse_windowdragging = false,
        -- VRR só em jogos em ecrã inteiro (evita flicker no ambiente de trabalho).
        vrr = 3,
    },

    render = {
        -- Scanout direto automático para jogos/vídeo em ecrã inteiro (menos latência e consumo).
        direct_scanout = 2,
    },

    binds = {
        workspace_back_and_forth = true,
        allow_workspace_cycles = true,
        hide_special_on_workspace_change = true,
        movefocus_cycles_fullscreen = false,
    },

    cursor = {
        no_warps = false,
        warp_on_change_workspace = 0,
        hide_on_key_press = true,
    },

    ecosystem = {
        no_update_news = true,
        no_donation_nag = true,
    },
})

-- Animações fluidas: molas físicas leves (~3% overshoot) nas janelas,
-- desaceleração suave (easeOutQuint) nos workspaces e transições.
hl.curve("spring", { type = "spring", mass = 1, stiffness = 260, dampening = 24 })
hl.curve("springSoft", { type = "spring", mass = 1, stiffness = 200, dampening = 24 })
hl.curve("quint", { type = "bezier", points = { { 0.23, 1 }, { 0.32, 1 } } })
hl.curve("out", { type = "bezier", points = { { 0.4, 0 }, { 0.9, 0.3 } } })
hl.animation({ leaf = "global", enabled = true, speed = 4, bezier = "quint" })
hl.animation({ leaf = "border", enabled = true, speed = 4, bezier = "quint" })
hl.animation({ leaf = "windowsIn", enabled = true, speed = 4, spring = "spring", style = "popin 85%" })
hl.animation({ leaf = "windowsMove", enabled = true, speed = 4, spring = "springSoft" })
hl.animation({ leaf = "windowsOut", enabled = true, speed = 1.6, bezier = "out", style = "popin 88%" })
hl.animation({ leaf = "fadeIn", enabled = true, speed = 2.5, bezier = "quint" })
hl.animation({ leaf = "fadeOut", enabled = true, speed = 1.6, bezier = "out" })
hl.animation({ leaf = "fadeSwitch", enabled = true, speed = 3, bezier = "quint" })
hl.animation({ leaf = "fadeDim", enabled = true, speed = 3, bezier = "quint" })
hl.animation({ leaf = "layersIn", enabled = true, speed = 2.5, bezier = "quint", style = "fade" })
hl.animation({ leaf = "layersOut", enabled = true, speed = 1.6, bezier = "out", style = "fade" })
hl.animation({ leaf = "workspaces", enabled = true, speed = 3.8, bezier = "quint", style = "slide" })
hl.animation({ leaf = "specialWorkspace", enabled = true, speed = 3.8, bezier = "quint", style = "slidevert" })
hl.animation({ leaf = "zoomFactor", enabled = true, speed = 3, bezier = "quint" })
