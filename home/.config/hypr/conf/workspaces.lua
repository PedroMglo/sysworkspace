-- Workspaces dinâmicos (como no GNOME): os normais só existem enquanto têm janelas
-- e desaparecem quando ficam vazios; os criados à mão (ver "Workspaces fixos" abaixo)
-- ficam até os removeres.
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
        local home = (ws.id >= 1 and ws.id <= 5 and homes.a) or (ws.id >= 6 and ws.id <= 10 and homes.b) or nil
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

-- Workspaces fixos: os criados no "+" da vista geral (SUPER + Tab) ou com SUPER + T
-- ficam mesmo vazios, sobrevivem a reinícios e só desaparecem quando os removes
-- (× na vista geral ou SUPER + CTRL + Delete; as janelas passam para o vizinho).
-- A vista geral chama spatial.add/remove via "hyprctl repl".
local STATE = (os.getenv("XDG_STATE_HOME") or (os.getenv("HOME") .. "/.local/state")) .. "/hypr/workspaces-fixos"
local fixed = {}

-- Monitor a que as regras acima prendem o workspace (nil para 11, 12, …).
local function home(id)
    if id >= 1 and id <= 5 then return homes.a end
    if id >= 6 and id <= 10 then return homes.b end
end

local function save()
    local f = io.open(STATE, "w")
    if not f then
        os.execute("mkdir -p '" .. STATE:match("(.*)/") .. "'")
        f = io.open(STATE, "w")
        if not f then return end
    end
    local ids = {}
    for id in pairs(fixed) do ids[#ids + 1] = id end
    table.sort(ids)
    for _, id in ipairs(ids) do f:write(id, "\t", fixed[id].monitor, "\n") end
    f:close()
end

local function pin(id, monitor)
    fixed[id] = {
        monitor = monitor,
        rule = hl.workspace_rule({ workspace = tostring(id), monitor = monitor, persistent = true }),
    }
end

local function ids_on(name)
    local ids = {}
    for _, w in ipairs(hl.get_workspaces()) do
        if w.id > 0 and w.monitor and w.monitor.name == name then ids[#ids + 1] = w.id end
    end
    table.sort(ids)
    return ids
end

spatial = {}

-- Cria um workspace fixo no fim do ecrã indicado (ou no ativo) e devolve o número.
function spatial.add(name)
    local mon = name and hl.get_monitor(name) or hl.get_active_monitor()
    if not mon then return 0 end
    local sel = ecras.seletor(mon)
    local used, top = {}, 0
    for _, w in ipairs(hl.get_workspaces()) do
        if w.id > 0 then used[w.id] = true end
    end
    for _, id in ipairs(ids_on(mon.name)) do top = math.max(top, id) end
    for id in pairs(fixed) do used[id] = true end
    local id = top + 1
    while used[id] or (home(id) and home(id) ~= mon.name) do id = id + 1 end
    pin(id, sel)
    save()
    return id
end

-- Remove um workspace: as janelas passam para o vizinho do mesmo ecrã (o único
-- workspace de um ecrã nunca é removido). Devolve o vizinho, ou 0.
function spatial.remove(id)
    id = tonumber(id)
    if not id then return 0 end
    local ws = hl.get_workspace(id)
    local target = 0
    if ws and ws.monitor then
        local ids = ids_on(ws.monitor.name)
        for i, v in ipairs(ids) do
            if v == id then target = ids[i - 1] or ids[i + 1] or 0 end
        end
        if target == 0 then return 0 end
        for _, w in ipairs(hl.get_workspace_windows(id) or {}) do
            hl.dispatch(hl.dsp.window.move({ workspace = target, follow = false, window = "address:" .. w.address }))
        end
        local active = ws.monitor.active_workspace
        if active and active.id == id then hl.dispatch(hl.dsp.focus({ workspace = target })) end
    end
    if fixed[id] then
        fixed[id].rule:set_enabled(false)
        fixed[id] = nil
        save()
    end
    return target
end

function spatial.list()
    local ids = {}
    for id in pairs(fixed) do ids[#ids + 1] = id end
    table.sort(ids)
    return table.concat(ids, " ")
end

do
    local f = io.open(STATE, "r")
    if f then
        for line in f:lines() do
            local id, monitor = line:match("^(%d+)\t(.+)$")
            if id then pin(tonumber(id), monitor) end
        end
        f:close()
    end
end

-- Terminal suspenso (SUPER + S): cria-se sozinho na primeira utilização.
hl.workspace_rule({
    workspace = "special:terminal",
    on_created_empty = "uwsm app -- wezterm start --class hypr-scratch",
    gaps_out = 48,
})

-- Janelas minimizadas: a área mantém a disposição das janelas e o acesso ao dock.
hl.workspace_rule({ workspace = "special:minimized", gaps_out = 48 })

-- Janela maximizada (SUPER + SHIFT + F) ocupa a área toda.
hl.workspace_rule({ workspace = "f[1]", gaps_out = 0, gaps_in = 0 })
