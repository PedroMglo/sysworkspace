-- Native layouts and shared actions. Hyprland 0.56.2; no background process.
local T = {}
local c = dofile(os.getenv("HOME") .. "/.config/hypr/theme/colors.lua")
local function rgb(v) return "rgb(" .. v:sub(2) .. ")" end

hl.config({
    general = { resize_on_border = true, extend_border_grab_area = 10,
        hover_icon_on_border = true, float_gaps = 8,
        snap = { enabled = true, window_gap = 10, monitor_gap = 10, respect_gaps = true } },
    master = { orientation = "center", mfact = 0.55,
        slave_count_for_center_master = 2, center_master_fallback = "left",
        new_status = "slave", new_on_top = false, new_on_active = "none",
        smart_resizing = true, drop_at_cursor = true },
    scrolling = { column_width = 0.5, explicit_column_widths = "0.333, 0.5, 0.667, 1.0",
        follow_focus = true, focus_fit_method = 1, fullscreen_on_one_column = true },
    dwindle = { preserve_split = true, smart_resizing = true,
        use_active_for_splits = true, force_split = 2, smart_split = false,
        default_split_ratio = 1.0, split_width_multiplier = 1.25,
        precise_mouse_move = true },
    group = { auto_group = false, drag_into_group = 2,
        merge_groups_on_drag = true, merge_groups_on_groupbar = true,
        merge_floated_into_tiled_on_groupbar = true,
        group_on_movetoworkspace = false, insert_after_current = true,
        col = { border_active = rgb(c.accent), border_inactive = rgb(c.border),
            border_locked_active = rgb(c.warning), border_locked_inactive = rgb(c.border) },
        groupbar = { enabled = true, stacked = false, disable_when_only = false,
            height = 24, font_size = 12, font_family = "Adwaita Sans",
            render_titles = true, scrolling = true, middle_click_close = true,
            gradients = true, rounding = 6, gradient_rounding = 6,
            indicator_height = 3, gaps_in = 2, gaps_out = 2,
            text_color = rgb(c.background), text_color_inactive = rgb(c.foreground),
            col = { active = rgb(c.accent), inactive = rgb(c.surface_alt),
                locked_active = rgb(c.warning), locked_inactive = rgb(c.surface_alt) } },
    },
})

-- Match visible tiled windows, not floating dialogs or hidden group members.
-- Keep a small border as a focus indicator and a pointer resize target.
hl.workspace_rule({ workspace = "w[tv1]", gaps_out = 2, gaps_in = 0 })
hl.workspace_rule({ workspace = "f[1]", gaps_out = 0, gaps_in = 0 })
hl.window_rule({ name = "tiling-fullscreen-clean",
    match = { float = false, fullscreen_state_internal = 2 }, border_size = 0, rounding = 0 })

-- Infra is the free-arrangement workspace: independent splits and precise drops.
-- Center master remains available for deliberate editor-first workspaces.
T.defaults = { "master", "dwindle", "scrolling", "master", "scrolling",
    "dwindle", "monocle", "dwindle", "dwindle", "dwindle" }

function T.workspace()
    return hl.get_active_special_workspace() or hl.get_active_workspace()
end

-- Official per-layout Lua approach; never spawn hyprctl for a key press.
function T.by_layout(actions, fallback)
    return function()
        local ws = T.workspace()
        if not ws then return end
        local action = actions[ws.tiled_layout] or fallback
        if action then hl.dispatch(action) end
    end
end

function T.resize(x, y)
    return function()
        local w, ws = hl.get_active_window(), T.workspace()
        if not w or not ws then return end
        if not w.floating and x ~= 0 and ws.tiled_layout == "scrolling" then
            hl.dispatch(hl.dsp.layout(x > 0 and "colresize +conf" or "colresize -conf"))
        elseif not w.floating and x ~= 0 and ws.tiled_layout == "master" then
            hl.dispatch(hl.dsp.layout(x > 0 and "mfact +0.05" or "mfact -0.05"))
        else
            hl.dispatch(hl.dsp.window.resize({ x = x, y = y, relative = true }))
        end
    end
end

function T.select(name, orientation, workspace_id)
    assert(name == "master" or name == "scrolling" or name == "dwindle" or name == "monocle")
    local ws = workspace_id and hl.get_workspace(workspace_id) or T.workspace()
    if not ws then return end
    -- Numeric IDs survive the existing dynamic occupancy labels.
    local selector = ws.special and ws.name or tostring(ws.id)
    local rule = { workspace = selector, layout = name }
    if name == "master" then rule.layout_opts = { orientation = orientation or "center" } end
    hl.workspace_rule(rule)
end

function T.binds(bind)
    bind("SUPER + J", T.by_layout({ master = hl.dsp.layout("orientationcycle center left right"),
        dwindle = hl.dsp.layout("togglesplit"), scrolling = hl.dsp.layout("fit all"),
        monocle = hl.dsp.layout("cyclenext") }), { description = "Orientação / encaixar todas as colunas no ecrã" })
    bind("SUPER + SHIFT + J", T.by_layout({ dwindle = hl.dsp.layout("swapsplit"),
        master = hl.dsp.layout("swapnext"), scrolling = hl.dsp.layout("swapcol r"),
        monocle = hl.dsp.layout("cycleprev") }), { description = "Trocar posição no layout" })
    bind("SUPER + SHIFT + M", T.by_layout({ master = hl.dsp.layout("swapwithmaster master"),
        dwindle = hl.dsp.layout("movetoroot"), scrolling = hl.dsp.layout("promote"),
        monocle = hl.dsp.layout("cyclenext") }), { description = "Tornar janela principal / coluna própria" })
    bind("SUPER + SHIFT + G", hl.dsp.window.move({ out_of_group = true }), { description = "Retirar tab do grupo" })
    for _, direction in ipairs({ "left", "right", "up", "down" }) do
        local backward = direction == "left" or direction == "up"
        local x = direction == "left" and -60 or direction == "right" and 60 or 0
        local y = direction == "up" and -60 or direction == "down" and 60 or 0
        bind("SUPER + " .. direction, T.by_layout({
            monocle = hl.dsp.layout(backward and "cycleprev" or "cyclenext"),
        }, hl.dsp.focus({ direction = direction })))
        bind("SUPER + SHIFT + " .. direction, T.by_layout({
            scrolling = x ~= 0 and hl.dsp.layout(backward and "swapcol l" or "swapcol r") or nil,
        }, hl.dsp.window.move({ direction = direction })))
        bind("SUPER + CTRL + " .. direction, T.resize(x, y), { repeating = true,
            description = "Redimensionar / proporção master / largura da coluna" })
        bind("SUPER + ALT + " .. direction, hl.dsp.window.move({ into_or_create_group = direction }),
            { description = "Juntar à janela/grupo nesta direção" })
    end
    for _, item in ipairs({ {"Prior", "prev"}, {"Next", "next"} }) do
        local key, dir = item[1], item[2]
        bind("SUPER + " .. key, function()
            local w = hl.get_active_window()
            if w and w.group then hl.dispatch(hl.dsp.group[dir]())
            else T.by_layout({ master = hl.dsp.layout("cycle" .. dir),
                monocle = hl.dsp.layout("cycle" .. dir),
                scrolling = hl.dsp.layout(dir == "prev" and "focus l" or "focus r"),
            }, hl.dsp.window.cycle_next({ next = dir == "next" }))() end
        end, { description = "Tab anterior/seguinte; sem grupo, janela anterior/seguinte" })
        bind("SUPER + SHIFT + " .. key, hl.dsp.group.move_window({ forward = dir == "next" }),
            { description = "Reordenar tab no grupo" })
    end
end
return T
