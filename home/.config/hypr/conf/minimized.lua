-- Uma única implementação para teclado, botões de janela e vista do rato.
-- As janelas continuam abertas em special:minimized; recuperar traz para aqui.
local M = {}
local name = "special:minimized"
M.overview_open = false
function M.set_overview(open)
    M.overview_open = open
    if M.sync_escape then M.sync_escape() end
end

local function window(address)
    if not address or address == "" then return hl.get_active_window() end
    for _, w in ipairs(hl.get_windows()) do
        if w.address == address then return w end
    end
end

function M.visible()
    local mon = hl.get_active_monitor()
    return mon and mon.active_special_workspace and mon.active_special_workspace.name == name or false
end

function M.hide()
    if M.visible() then hl.dispatch(hl.dsp.workspace.toggle_special("minimized")) end
end

function M.hide_outside()
    if not M.visible() or M.overview_open then return false end
    local p = hl.get_cursor_pos()
    if not p then return false end
    for _, w in ipairs(hl.get_windows()) do
        if w.mapped and not w.hidden and w.workspace and (w.workspace.name == name or w.pinned) then
            local x, y = w.at.x, w.at.y
            -- Inclui a borda e a zona de redimensionamento exterior.
            if p.x >= x - 14 and p.y >= y - 44 and p.x < x + w.size.x + 14 and p.y < y + w.size.y + 14 then
                return false
            end
        end
    end
    M.hide()
    return true
end

function M.toggle()
    hl.dispatch(hl.dsp.workspace.toggle_special("minimized"))
end

function M.list()
    local wins = {}
    for _, w in ipairs(hl.get_windows()) do
        if w.workspace and w.workspace.name == name then wins[#wins + 1] = w end
    end
    table.sort(wins, function(a, b) return (a.focus_history_id or 999) < (b.focus_history_id or 999) end)
    return wins
end

function M.send(address)
    local w = window(address)
    if not w or not w.workspace then return false end
    if w.workspace.name == name then M.hide() return true end
    -- Uma janela fixada não pode continuar a aparecer em todos os workspaces.
    if w.pinned then hl.dispatch(hl.dsp.window.pin({ window = "address:" .. w.address })) end
    hl.dispatch(hl.dsp.window.move({ workspace = name, follow = false, window = "address:" .. w.address }))
    return true
end

function M.restore(address, target)
    local w = window(address)
    if not w or not w.workspace then return false end
    local source = w.workspace.name
    if source ~= name and source ~= "special:terminal" then return false end
    local mon = hl.get_active_monitor()
    target = tonumber(target) or (mon and mon.active_workspace and mon.active_workspace.id)
    if not target or target <= 0 then return false end
    local a = "address:" .. w.address
    -- Fechar primeiro evita que o foco reabra a área especial durante a mudança.
    if mon and mon.active_special_workspace and mon.active_special_workspace.name == source then
        hl.dispatch(hl.dsp.workspace.toggle_special(source:sub(9)))
    end
    hl.dispatch(hl.dsp.window.move({ workspace = target, follow = false, window = a }))
    hl.dispatch(hl.dsp.focus({ window = a }))
    return true
end

function M.toggle_window()
    local w = hl.get_active_window()
    if w and w.workspace and w.workspace.name == name then return M.restore(w.address) end
    return M.send()
end

function M.restore_last()
    local w = hl.get_active_window()
    if w and w.workspace and (w.workspace.name == name or w.workspace.name == "special:terminal") then
        return M.restore(w.address)
    end
    local wins = M.list()
    return wins[1] and M.restore(wins[1].address) or false
end

function M.restore_all()
    local mon = hl.get_active_monitor()
    local target = mon and mon.active_workspace and mon.active_workspace.id
    if not target or target <= 0 then return false end
    local wins = M.list()
    M.hide()
    for _, w in ipairs(wins) do
        hl.dispatch(hl.dsp.window.move({ workspace = target, follow = false, window = "address:" .. w.address }))
    end
    if wins[1] then hl.dispatch(hl.dsp.focus({ window = "address:" .. wins[1].address })) end
    return true
end

return M
