-- Workspaces stay on the monitor where you create them: no surprise moves.
-- The overview may explicitly bring any workspace to its current screen.
local persistent = {}
for i = 1, 10 do persistent[i] = true end
local state = io.open(os.getenv("HOME") .. "/.config/hypr/workspace-state", "r")
if state then
    for line in state:lines() do
        local id, enabled = line:match("^(%d+) ([01])$")
        if id then persistent[tonumber(id)] = enabled == "1" end
    end
    state:close()
end
local tiling = require("@HOME@/.config/hypr/tiling")
for id, enabled in pairs(persistent) do
    local rule = { workspace = tostring(id), persistent = enabled, layout = tiling.defaults[id] }
    hl.workspace_rule(rule)
end
hl.workspace_rule({ workspace = "special:terminal", gaps_out = 60, layout = "dwindle" })

-- ext/workspaces is native and compatible with Lua; it does not expose window
-- counts. Managed display names provide occupancy without a polling daemon.
local names = { "Código", "Infra", "Documentação", "Dados", "AI", "Comunicação",
    "Multimédia", "Utilitários", "Temporário", "Secundário" }
local pending = nil
local function schedule_labels()
    if pending then return end
    pending = hl.timer(function()
        pending = nil
        for _, workspace in ipairs(hl.get_workspaces()) do
            local id = workspace.id
            if id >= 1 and id <= 10 then
                local occupied = #workspace:get_windows() > 0
                local name = id .. " · " .. names[id] .. (occupied and " ●" or "")
                if workspace.name ~= name then
                    hl.dispatch(hl.dsp.workspace.rename({ workspace = id, name = name }))
                end
            end
        end
    end, { timeout = 80, type = "oneshot" })
end
for _, event in ipairs({ "hyprland.start", "window.open", "window.close", "window.move_to_workspace", "workspace.created", "workspace.active" }) do
    hl.on(event, schedule_labels)
end
-- Do not create timers while parsing: --verify-config has no running event loop.
