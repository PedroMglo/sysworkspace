-- Ecrãs: lógica genérica por papéis. Os dados deste portátil estão em conf/ecras.lua
-- (o perfil portable troca-os por valores genéricos). O DMS não gere outputs.
--   interno  painel do portátil (eDP/LVDS/DSI), detetado em /sys/class/drm
--   externo  o primeiro monitor externo ligado (os "conhecidos" primeiro)
-- Modos (CLI "ecras", Centro de Controlo → Perfis, SUPER + P):
--   auto     interno + externos; com a tampa fechada, só os externos
--   externo  só os externos
--   interno  só o painel do portátil
--   espelho  os externos mostram o painel do portátil
-- Nunca fica tudo apagado: sem externo, ou com a tampa fechada, cai para o que houver.
-- O modo dura a sessão (sobrevive a recargas) e volta a auto quando se liga ou desliga
-- um monitor. O refresh escolhido para cada monitor fica guardado entre sessões.
-- Workspaces 1–5 vivem no externo e 6–10 no interno (conf/workspaces.lua segue os papéis).

local dados = require("conf.ecras")

local HOME = os.getenv("HOME") or ""
local STATE_DIR = (os.getenv("XDG_STATE_HOME") or (HOME .. "/.local/state")) .. "/hypr"
local REFRESH_FILE = STATE_DIR .. "/ecras-refresh"
-- Pasta da instância do Hyprland: desaparece com a sessão, sobrevive a recargas.
local SESSION_FILE = (os.getenv("XDG_RUNTIME_DIR") or "/tmp") .. "/hypr/"
    .. (os.getenv("HYPRLAND_INSTANCE_SIGNATURE") or "sem-instancia") .. "/ecras"
local MODOS = { auto = true, externo = true, interno = true, espelho = true }

local function read_file(path)
    local f = io.open(path, "r")
    if not f then return nil end
    local text = f:read("*a")
    f:close()
    return text
end

local function write_file(path, text)
    local f = io.open(path, "w")
    if not f then
        os.execute("mkdir -p '" .. path:match("(.*)/") .. "'")
        f = io.open(path, "w")
        if not f then return end
    end
    f:write(text)
    f:close()
end

local function lid_closed()
    return (read_file("/proc/acpi/button/lid/LID/state") or ""):find("closed", 1, true) ~= nil
end

-- Conectores ligados. "usavel" = a placa está em AQ_DRM_DEVICES (o Hyprland só abre essas;
-- um HDMI da NVIDIA ligado depois do arranque só funciona numa sessão nova).
local function scan()
    local p = io.popen([[
allowed=""
IFS=:
for d in $AQ_DRM_DEVICES; do allowed="$allowed $(basename "$(readlink -f "$d")")"; done
unset IFS
for s in /sys/class/drm/card*-*/status; do
    c=${s%/status}; c=${c##*/}; card=${c%%-*}; name=${c#*-}
    case "$name" in Writeback-*) continue ;; eDP-*|LVDS-*|DSI-*) kind=interno ;; *) kind=externo ;; esac
    read -r v < "$s" 2>/dev/null; [ "$v" = connected ] || continue
    use=1
    if [ -n "$allowed" ]; then case " $allowed " in *" $card "*) ;; *) use=0 ;; esac; fi
    echo "$kind $name $card $use"
done]])
    local out = { interno = nil, externos = {}, indisponiveis = {} }
    if not p then return out end
    for line in p:lines() do
        local kind, name, card, use = line:match("^(%S+) (%S+) (%S+) (%d)$")
        if kind and use == "0" then
            out.indisponiveis[#out.indisponiveis + 1] = name .. " (" .. card .. ")"
        elseif kind == "interno" then
            out.interno = out.interno or name
        elseif kind then
            out.externos[#out.externos + 1] = name
        end
    end
    p:close()
    table.sort(out.externos)
    return out
end

local function conhecido(desc)
    for i, c in ipairs(dados.conhecidos or {}) do
        if desc and desc:find(c.desc, 1, true) then return c, i end
    end
end

local st = {
    modo = "auto",
    efetivo = "auto",
    painel = nil,
    con = scan(),
    tocados = {},  -- seletores com regra própria (para os repor ao mudar de modo)
    refresh = {},  -- seletor -> modo "LxA@Hz" escolhido
}

do
    for line in (read_file(SESSION_FILE) or ""):gmatch("[^\n]+") do
        local k, v = line:match("^(%S+)\t(.+)$")
        if k == "modo" and MODOS[v] then st.modo = v end
        if k == "tocado" then st.tocados[v] = true end
    end
    for line in (read_file(REFRESH_FILE) or ""):gmatch("[^\n]+") do
        local sel, mode = line:match("^(.-)\t(%d+x%d+@[%d.]+)$")
        if sel then st.refresh[sel] = mode end
    end
end

local function save_session()
    local lines = { "modo\t" .. st.modo }
    for sel in pairs(st.tocados) do lines[#lines + 1] = "tocado\t" .. sel end
    write_file(SESSION_FILE, table.concat(lines, "\n") .. "\n")
end

local function save_refresh()
    local lines = {}
    for sel, mode in pairs(st.refresh) do lines[#lines + 1] = sel .. "\t" .. mode end
    table.sort(lines)
    write_file(REFRESH_FILE, table.concat(lines, "\n") .. (#lines > 0 and "\n" or ""))
end

-- Seletor estável de um monitor: o conector do interno, a descrição dos conhecidos
-- (o nome DP-N muda com a dock) e o conector dos outros.
local function selector(m)
    if m.name == st.con.interno then return m.name end
    local c = conhecido(m.description)
    if c then return "desc:" .. c.desc end
    return m.name
end

local function base_spec(sel)
    local spec
    if sel == st.con.interno then
        spec = dados.interno
    else
        spec = conhecido(sel:match("^desc:(.+)$"))
    end
    spec = spec or { mode = "preferred", position = "auto", scale = "auto" }
    return {
        output = sel,
        mode = st.refresh[sel] or spec.mode,
        position = spec.position,
        scale = spec.scale,
    }
end

-- Regra completa (as regras do mesmo output juntam-se: disabled e mirror são sempre explícitos).
local function rule(sel, disabled, mirror)
    local spec = base_spec(sel)
    spec.disabled = disabled
    spec.mirror = mirror or ""
    hl.monitor(spec)
    st.tocados[sel] = true
end

hl.monitor({ output = "", mode = "preferred", position = "auto", scale = "auto" })
for _, c in ipairs(dados.conhecidos or {}) do
    hl.monitor({ output = "desc:" .. c.desc, mode = st.refresh["desc:" .. c.desc] or c.mode,
                 position = c.position, scale = c.scale })
end

ecras = { ao_mudar = {} }

local changed_timer = nil
local function changed_later()
    if changed_timer then return end
    changed_timer = hl.timer(function()
        changed_timer = nil
        for _, fn in ipairs(ecras.ao_mudar) do fn() end
    end, { timeout = 800, type = "oneshot" })
end

local function apply(lid)
    st.con = scan()
    if lid == nil then lid = lid_closed() end
    local interno = st.con.interno
    local has_ext = #st.con.externos > 0
    local efetivo = st.modo
    if not has_ext or not interno then efetivo = "auto" end
    if (efetivo == "interno" or efetivo == "espelho") and lid then efetivo = "auto" end
    st.efetivo = efetivo
    local painel = interno ~= nil and not (has_ext and (lid or efetivo == "externo"))

    if interno then rule(interno, not painel) end
    local externos = {}
    for _, m in ipairs(hl.get_monitors()) do
        if m.name ~= interno then externos[selector(m)] = true end
    end
    for sel in pairs(st.tocados) do
        if sel ~= interno then externos[sel] = true end
    end
    for sel in pairs(externos) do
        rule(sel, efetivo == "interno", efetivo == "espelho" and interno or "")
    end

    for _, name in ipairs(dados.toque or {}) do
        hl.device({ name = name, output = interno or "", enabled = painel })
    end
    save_session()
    local mudou = st.painel ~= painel
    st.painel = painel
    changed_later()
    return mudou
end

-- ── Ecrãs e perfis ───────────────────────────────────────────────────────────
local function lid_close() apply(true) end
local function lid_open() apply(false) end
hl.bind("switch:on:Lid Switch", lid_close, { locked = true, description = "Com monitor externo: usar só o externo" })
hl.bind("switch:off:Lid Switch", lid_open, { locked = true, description = "Voltar a ligar o ecrã do portátil" })

local function notify(msg)
    hl.exec_cmd("notify-send -a Ecrãs -i video-display -t 2500 Ecrãs '" .. msg .. "'")
end

local function cycle_displays()
    st.con = scan()
    if #st.con.externos == 0 then
        st.modo = "auto"
        apply()
        notify("Sem monitor externo: o ecrã do portátil fica ligado.")
        return
    end
    local seguinte = { auto = "interno", interno = "externo", externo = "auto", espelho = "interno" }
    st.modo = seguinte[st.efetivo] or "auto"
    if st.modo == "interno" and (not st.con.interno or lid_closed()) then st.modo = "externo" end
    apply()
    local mensagens = {
        interno = "Só o ecrã do portátil.",
        externo = "Só o monitor externo.",
        auto = "Portátil e monitor externo.",
    }
    notify(mensagens[st.efetivo])
end
hl.bind("SUPER + P", cycle_displays, { description = "Alternar ecrãs: ambos → só portátil → só externo → ambos" })
hl.bind("SUPER + SHIFT + P", hl.dsp.exec_cmd("perfil alternar"), { description = "Alternar perfil: Autonomia / Equilibrado (resto no Centro de Controlo)" })

-- Hotplug (dock, cabo): esperar que o DRM estabilize. Ligar/desligar um monitor volta a auto.
local pending = nil
local function on_hotplug()
    if pending then return end
    pending = hl.timer(function()
        pending = nil
        local before = table.concat(st.con.externos, " ")
        local now = table.concat(scan().externos, " ")
        if now ~= before then st.modo = "auto" end
        apply()
    end, { timeout = 700, type = "oneshot" })
end
hl.on("monitor.added", on_hotplug)
hl.on("monitor.removed", on_hotplug)

-- ── API (CLI "ecras", plugin Perfis, conf/workspaces.lua) ─────────────────────

-- Papéis atuais entre os monitores ativos: { interno = HL.Monitor|nil, externo = HL.Monitor|nil }.
function ecras.papeis()
    local out, rank = {}, nil
    for _, m in ipairs(hl.get_monitors()) do
        if m.name == st.con.interno then
            out.interno = m
        else
            local _, i = conhecido(m.description)
            i = i or 1000
            if not out.externo or i < rank or (i == rank and m.name < out.externo.name) then
                out.externo, rank = m, i
            end
        end
    end
    return out
end

-- Conector do painel interno (mesmo apagado) ou nil.
function ecras.interno()
    return st.con.interno
end

ecras.seletor = selector

local function json(v)
    local t = type(v)
    if t == "table" then
        if next(v) == nil or v[1] ~= nil then
            local parts = {}
            for _, x in ipairs(v) do parts[#parts + 1] = json(x) end
            return "[" .. table.concat(parts, ",") .. "]"
        end
        local keys, parts = {}, {}
        for k in pairs(v) do keys[#keys + 1] = k end
        table.sort(keys)
        for _, k in ipairs(keys) do parts[#parts + 1] = json(tostring(k)) .. ":" .. json(v[k]) end
        return "{" .. table.concat(parts, ",") .. "}"
    elseif t == "string" then
        return '"' .. v:gsub('[%c"\\]', function(c)
            return string.format("\\u%04x", c:byte())
        end) .. '"'
    elseif t == "number" or t == "boolean" then
        return tostring(v)
    end
    return "null"
end

local function hz(x)
    local r = math.floor(x + 0.5)
    if math.abs(x - r) < 0.05 then return r end
    return math.floor(x * 1000 + 0.5) / 1000
end

function ecras.estado()
    local papeis = ecras.papeis()
    local monitores = {}
    for _, m in ipairs(hl.get_monitors()) do
        local rates, seen = {}, {}
        for _, mode in ipairs(m.available_modes or {}) do
            local r = hz(mode.refresh_rate)
            if mode.width == m.width and mode.height == m.height and not seen[r] then
                seen[r] = true
                rates[#rates + 1] = r
            end
        end
        table.sort(rates, function(a, b) return a > b end)
        local sel = selector(m)
        local c = conhecido(m.description)
        monitores[#monitores + 1] = {
            nome = m.name,
            descricao = m.description,
            rotulo = c and c.nome or (m.name == st.con.interno and "Portátil" or m.description),
            papel = (papeis.interno and papeis.interno.name == m.name) and "interno"
                or ((papeis.externo and papeis.externo.name == m.name) and "externo" or "outro"),
            modo = string.format("%dx%d@%s", m.width, m.height, hz(m.refresh_rate)),
            refresh = hz(m.refresh_rate),
            refresh_disponiveis = rates,
            refresh_escolhido = st.refresh[sel] ~= nil,
        }
    end
    return json({
        modo = st.modo,
        efetivo = st.efetivo,
        tampa = lid_closed() and "fechada" or "aberta",
        interno = st.con.interno or false,
        painel = st.painel or false,
        externos_ligados = st.con.externos,
        indisponiveis = st.con.indisponiveis,
        monitores = monitores,
    })
end

-- Muda o modo e devolve "ok" ou o erro.
function ecras.modo(modo)
    if not MODOS[modo] then return "modo desconhecido: " .. tostring(modo) end
    st.modo = modo
    apply()
    return "ok"
end

-- Escolhe o refresh (Hz) de um monitor ativo; 0 volta ao valor de conf/ecras.lua.
function ecras.refresh(nome, valor)
    local m = hl.get_monitor(nome)
    if not m then return "monitor inexistente: " .. tostring(nome) end
    local sel = selector(m)
    valor = tonumber(valor) or 0
    if valor <= 0 then
        st.refresh[sel] = nil
    else
        local best = nil
        for _, mode in ipairs(m.available_modes or {}) do
            if mode.width == m.width and mode.height == m.height
                and (not best or math.abs(mode.refresh_rate - valor) < math.abs(best - valor)) then
                best = mode.refresh_rate
            end
        end
        if not best then return "sem modos para " .. nome end
        st.refresh[sel] = string.format("%dx%d@%s", m.width, m.height, hz(best))
    end
    save_refresh()
    apply()
    return "ok"
end

apply()
