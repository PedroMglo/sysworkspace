-- Workspaces dinâmicos: os vazios desaparecem, exceto um disponível para uso rápido.
-- O "+" e SUPER + T reutilizam esse vazio em vez de acumular workspaces fixos.
-- Atalhos diretos: 1–5 abrem no monitor "externo", 6–10 no "interno" (papéis em
-- conf/monitors.lua); os extra (11, 12, …) nascem no ecrã onde estás. Com um só ecrã
-- ativo fica tudo nele; quando o outro volta, os seus workspaces regressam a ele.
local homes = { a = nil, b = nil }  -- conectores dos ecrãs de 1–5 e de 6–10
local home_rules = {}

local function compute_homes()
    local p = ecras.papeis()
    local ext = p.externo and p.externo.name
    local int = p.interno and p.interno.name
    -- Antes de os monitores existirem (arranque), usa o que o sysfs diz.
    if not ext and not int then int = ecras.interno() end
    return ext or int, int or ext
end

local function apply_home_rules()
    local a, b = compute_homes()
    if a == homes.a and b == homes.b and #home_rules > 0 then return false end
    homes.a, homes.b = a, b
    for _, r in ipairs(home_rules) do r:set_enabled(false) end
    home_rules = {}
    for i = 1, 10 do
        home_rules[i] = hl.workspace_rule({
            workspace = tostring(i),
            monitor = (i <= 5 and a or b) or "",
            default = (i == 1 or i == 6),
        })
    end
    return true
end

local function restore_workspaces()
    for _, ws in ipairs(hl.get_workspaces()) do
        -- Hyprland 0.57: workspaces especiais e nomeados não têm ID numérico.
        local id = ws.id
        local home = id and ((id >= 1 and id <= 5 and homes.a) or (id >= 6 and id <= 10 and homes.b)) or nil
        if home and ws.monitor and ws.monitor.name ~= home and hl.get_monitor(home) then
            hl.dispatch(hl.dsp.workspace.move({ workspace = tostring(ws.id), monitor = home }))
        end
    end
end

apply_home_rules()
ecras.ao_mudar[#ecras.ao_mudar + 1] = function()
    apply_home_rules()
    restore_workspaces()
end

-- Retira a persistência antiga também aos workspaces já existentes no reload.
-- A única exceção é a regra específica do vazio reservado, criada abaixo.
hl.workspace_rule({ workspace = "r[1-2147483647]", persistent = false })
local spare_id, spare_monitor, spare_rule
local pending
local removed_id

-- Não reler workspaces-fixos: os antigos IDs/monitores não são recriados no login.
-- O ficheiro antigo fica local para permitir rollback da configuração anterior.
local function home(id)
    if id >= 1 and id <= 5 then return homes.a end
    if id >= 6 and id <= 10 then return homes.b end
end

local function spaces()
    local list = {}
    for _, ws in ipairs(hl.get_workspaces()) do
        if ws.id and ws.id > 0 and not ws.special and ws.monitor and hl.get_monitor(ws.monitor.name) then
            list[#list + 1] = ws
        end
    end
    table.sort(list, function(a, b) return a.id < b.id end)
    return list
end

local function next_id(mon)
    local used, top = {}, 0
    for _, ws in ipairs(spaces()) do
        used[ws.id] = true
        if ws.monitor.name == mon.name then top = math.max(top, ws.id) end
    end
    local id = top + 1
    while used[id] or (home(id) and home(id) ~= mon.name) do id = id + 1 end
    return id
end

local function reserve(id, mon)
    if spare_id == id and spare_monitor == mon.name then return id end
    if spare_rule then spare_rule:set_enabled(false) end
    spare_id, spare_monitor = id, mon.name
    spare_rule = hl.workspace_rule({ workspace = tostring(id), monitor = ecras.seletor(mon), persistent = true })
    return id
end

local function schedule()
    if pending then return end
    pending = hl.timer(function()
        pending = nil
        spatial.cleanup()
    end, { timeout = 160, type = "oneshot" })
end

spatial = {}

function spatial.cleanup()
    local mon = hl.get_active_monitor()
    if not mon then return 0 end
    local excluded = removed_id
    removed_id = nil
    local empty, current, previous
    for _, ws in ipairs(spaces()) do
        if ws.windows == 0 and ws.id ~= excluded then
            empty = empty or ws
            if ws.id == spare_id then previous = ws end
            if mon.active_workspace and ws.id == mon.active_workspace.id then current = ws end
        end
    end
    -- Preserva o vazio onde o utilizador está; depois, o vazio já reservado.
    local keep = current or previous or empty
    if keep then return reserve(keep.id, keep.monitor) end
    -- A regra persistente pode ainda estar à espera do refresh do Hyprland.
    if spare_id and spare_monitor == mon.name and not hl.get_workspace(spare_id) then return spare_id end
    return reserve(next_id(mon), mon)
end

-- Reutiliza um vazio no ecrã pedido ou cria a única reserva nesse ecrã.
function spatial.add(name)
    local mon = name and hl.get_monitor(name) or hl.get_active_monitor()
    if not mon then return 0 end
    for _, ws in ipairs(spaces()) do
        if ws.monitor.name == mon.name and ws.windows == 0 and ws.id ~= removed_id then
            local id = reserve(ws.id, mon)
            schedule()
            return id
        end
    end
    if spare_id and spare_monitor == mon.name and not hl.get_workspace(spare_id) then return spare_id end
    local id = reserve(next_id(mon), mon)
    schedule()
    return id
end

-- Remoção explícita: só esta ação move janelas para um vizinho do mesmo ecrã.
function spatial.remove(id)
    id = tonumber(id)
    if not id then return 0 end
    local ws = hl.get_workspace(id)
    local target = 0
    if ws and ws.monitor then
        local ids = {}
        for _, other in ipairs(spaces()) do
            if other.monitor.name == ws.monitor.name then ids[#ids + 1] = other.id end
        end
        for i, value in ipairs(ids) do
            if value == id then target = ids[i - 1] or ids[i + 1] or 0 end
        end
        if target == 0 then return 0 end
        for _, w in ipairs(hl.get_workspace_windows(id) or {}) do
            hl.dispatch(hl.dsp.window.move({ workspace = target, follow = false, window = "address:" .. w.address }))
        end
        local active = ws.monitor.active_workspace
        if active and active.id == id then hl.dispatch(hl.dsp.focus({ workspace = target })) end
    end
    if spare_id == id then
        spare_rule:set_enabled(false)
        spare_id, spare_monitor, spare_rule = nil, nil, nil
    end
    removed_id = id
    schedule()
    return target
end

function spatial.list() return spare_id and tostring(spare_id) or "" end

-- Agrupar eventos evita atuar a meio da mudança de workspace ou fecho da janela.
-- Sem polling, IPC externo ou callbacks a guardar referências a janelas destruídas.
for _, event in ipairs({ "window.open", "window.close", "window.move_to_workspace",
        "workspace.active", "workspace.created", "workspace.removed", "workspace.move_to_monitor",
        "monitor.added", "monitor.removed", "monitor.focused", "config.reloaded" }) do
    hl.on(event, schedule)
end
ecras.ao_mudar[#ecras.ao_mudar + 1] = schedule
schedule()

-- Terminal suspenso (SUPER + S): cria-se sozinho na primeira utilização.
hl.workspace_rule({
    workspace = "special:terminal",
    gaps_out = 48,
})
hl.on("workspace.created", function(ws)
    if ws.addressable_name == "special:terminal" and ws.is_empty then
        hl.exec_cmd("uwsm app -- wezterm start --class hypr-scratch", { workspace = "special:terminal silent" })
    end
end)

-- Janelas minimizadas: a área mantém a disposição das janelas e o acesso ao dock.
hl.workspace_rule({ workspace = "special:minimized", gaps_out = 48 })

-- Janela maximizada (SUPER + SHIFT + F) ocupa a área toda.
hl.workspace_rule({ workspace = "f[1]", gaps_out = 0, gaps_in = 0 })
