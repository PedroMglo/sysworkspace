-- Perfis (comando "perfil", Centro de Controlo → Perfis). Aqui só o aspeto, relido em cada
-- recarga; a energia (power-profiles-daemon), o "não incomodar" e a inibição do bloqueio
-- são aplicados pelo comando "perfil".
--   equilibrado   aspeto normal, energia equilibrada
--   autonomia     sem blur nem sombras, animações curtas sem molas, energia poupada,
--                 vista geral e Alt+Tab sem captura ao vivo (quickshell/spatial)
--   desempenho    aspeto normal, energia em desempenho
--   apresentacao  aspeto normal, "não incomodar" e sem bloqueio automático; numa sessão
--                 nova volta ao perfil anterior
local STATE = (os.getenv("XDG_STATE_HOME") or (os.getenv("HOME") .. "/.local/state")) .. "/hypr/perfil"

local atual = "equilibrado"
do
    local f = io.open(STATE, "r")
    if f then
        atual = (f:read("*a") or ""):match("perfil\t(%a+)") or atual
        f:close()
    end
end

if atual == "autonomia" then
    hl.config({
        decoration = {
            blur = { enabled = false },
            shadow = { enabled = false },
        },
    })
    hl.animation({ leaf = "windowsIn", enabled = true, speed = 2.5, bezier = "quint", style = "popin 90%" })
    hl.animation({ leaf = "windowsMove", enabled = true, speed = 2.5, bezier = "quint" })
    hl.animation({ leaf = "windowsOut", enabled = true, speed = 1.5, bezier = "out", style = "popin 90%" })
    hl.animation({ leaf = "border", enabled = false })
    hl.animation({ leaf = "fadeIn", enabled = true, speed = 2, bezier = "quint" })
    hl.animation({ leaf = "fadeSwitch", enabled = true, speed = 2, bezier = "quint" })
    hl.animation({ leaf = "fadeDim", enabled = true, speed = 2, bezier = "quint" })
    hl.animation({ leaf = "workspaces", enabled = true, speed = 2.5, bezier = "quint", style = "slide" })
    hl.animation({ leaf = "specialWorkspace", enabled = true, speed = 2.5, bezier = "quint", style = "slidevert" })
end
