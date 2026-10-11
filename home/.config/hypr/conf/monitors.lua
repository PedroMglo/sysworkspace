-- Monitores (fonte única; o DMS não gere outputs nesta configuração).
--   tampa aberta                 -> portátil + monitor externo
--   tampa fechada + externo      -> só o externo
--   sem externo                  -> só o portátil (com a tampa fechada o logind suspende)
-- SUPER + P liga/desliga o ecrã do portátil enquanto houver um monitor externo.
-- Workspaces 1–5 pertencem ao monitor externo e 6–10 ao portátil; quando um ecrã
-- volta, os seus workspaces regressam a ele.

local LAPTOP = "eDP-1"
local AOC_DESC = "AOC AG456UCZD ATYR49A000058"
-- "disabled = false" é obrigatório: as regras do mesmo output herdam o campo.
local LAPTOP_ON = { output = LAPTOP, mode = "2880x1800@60", position = "0x270", scale = 2, disabled = false }
local LAPTOP_OFF = { output = LAPTOP, disabled = true }

hl.monitor({ output = "", mode = "preferred", position = "auto", scale = "auto" })
hl.monitor({ output = "desc:" .. AOC_DESC, mode = "3440x1440@240", position = "1440x0", scale = 1 })

local function lid_closed()
    local f = io.open("/proc/acpi/button/lid/LID/state", "r")
    if not f then return false end
    local state = f:read("*a") or ""
    f:close()
    return state:find("closed", 1, true) ~= nil
end

-- Os nomes DRM mudam com a dock (MST), por isso verifica todos os conectores externos.
local function external_connected()
    local p = io.popen([[for s in /sys/class/drm/card*-*/status; do
        case "$s" in *-eDP-*|*-LVDS-*|*-DSI-*|*-Writeback-*) continue ;; esac
        read -r v < "$s" 2>/dev/null && [ "$v" = connected ] && { echo yes; break; }
    done]])
    if not p then return false end
    local out = p:read("*a") or ""
    p:close()
    return out:find("yes", 1, true) ~= nil
end

local function restore_workspaces()
    local laptop, aoc = nil, nil
    for _, m in ipairs(hl.get_monitors()) do
        if m.name == LAPTOP then laptop = m.name end
        if m.description and m.description:find(AOC_DESC, 1, true) then aoc = m.name end
    end
    for _, ws in ipairs(hl.get_workspaces()) do
        local home = (ws.id >= 1 and ws.id <= 5 and aoc) or (ws.id >= 6 and ws.id <= 10 and laptop) or nil
        if home and ws.monitor and ws.monitor.name ~= home then
            hl.dispatch(hl.dsp.workspace.move({ workspace = tostring(ws.id), monitor = home }))
        end
    end
end

local function restore_later()
    hl.timer(restore_workspaces, { timeout = 800, type = "oneshot" })
end

local state = { lid = lid_closed(), forced_off = false, panel_on = nil }

local function apply(lid)
    if lid ~= nil then state.lid = lid else state.lid = lid_closed() end
    local external = external_connected()
    if not external then state.forced_off = false end
    local on = not (external and (state.lid or state.forced_off))
    if state.panel_on ~= on then
        local first = state.panel_on == nil
        state.panel_on = on
        hl.monitor(on and LAPTOP_ON or LAPTOP_OFF)
        if on and not first then restore_later() end
    end
    return on, external
end

apply()

local function lid_close() apply(true) end
local function lid_open() apply(false) end
hl.bind("switch:on:Lid Switch", lid_close, { locked = true, description = "Tampa fechada: usar só o monitor externo" })
hl.bind("switch:off:Lid Switch", lid_open, { locked = true, description = "Tampa aberta: ligar o ecrã do portátil" })

-- Hotplug (dock, cabo): esperar que o DRM estabilize antes de decidir.
local pending = nil
local function on_hotplug()
    if pending then return end
    pending = hl.timer(function()
        pending = nil
        apply()
        restore_later()
    end, { timeout = 700, type = "oneshot" })
end
hl.on("monitor.added", on_hotplug)
hl.on("monitor.removed", on_hotplug)

local function toggle_panel()
    state.forced_off = not state.forced_off
    local on, external = apply()
    local msg = not external and "Sem monitor externo: o ecrã do portátil fica ligado."
        or (on and "Ecrã do portátil ligado." or "Ecrã do portátil desligado.")
    hl.exec_cmd("notify-send -a Monitores -i video-display -t 2500 Monitores '" .. msg .. "'")
end
hl.bind("SUPER + P", toggle_panel, { description = "Ligar/desligar o ecrã do portátil (com monitor externo)" })
