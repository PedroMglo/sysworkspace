-- Plugins locais, compilados por ~/.local/bin/hypr-plugins-build antes de a sessão arrancar
-- (drop-in do UWSM). Se um .so não existir (build falhou), a sessão arranca sem ele.
--
--   hypr-desktop: o botão "minimizar" das apps envia a janela para special:minimized
--                 (como SUPER + H); quando a app pede foco volta ao workspace atual.
--                 Marca com a tag "csd" as janelas que desenham a sua própria barra.
--   hyprbars:     barra de título (arrastar, duplo clique = maximizar, minimizar /
--                 maximizar / fechar) nas janelas que não têm barra própria (Qt como o
--                 KeePassXC, WezTerm, mpv, ...). O Hyprland força decorações do servidor
--                 mas não as desenha: sem isto essas janelas não tinham barra nenhuma.
--
-- IMPORTANTE: hl.plugin.load é declarativo. Tem de ser chamado em TODAS as avaliações da
-- config: o Hyprland compara a lista declarada com a anterior e carrega/descarrega/recarrega.
-- Declarar condicionalmente (ex.: "só se ainda não estiver carregado") cria um ciclo
-- carregar/descarregar infinito que rebenta a stack e atira a sessão para o safe mode.
local dir = os.getenv("HOME") .. "/.local/lib/hyprland/"

local function exists(path)
    local f = io.open(path, "r")
    if f then f:close() end
    return f ~= nil
end

-- Desligar um plugin sem mexer no repositório (ex.: depois de um upgrade que o parta):
-- escrever o nome numa linha de ~/.config/hypr/plugins.off ("hyprbars", "hypr-desktop") e
-- fazer hyprctl reload. É lido em todas as avaliações, por isso a lista continua declarativa.
local off = {}
local list = io.open(os.getenv("HOME") .. "/.config/hypr/plugins.off", "r")
if list then
    for line in list:lines() do
        local name = line:match("^%s*([%w._-]+)")
        if name then off[name] = true end
    end
    list:close()
end

for _, so in ipairs({ "libhypr-desktop.so", "hyprbars.so" }) do
    local name = so:gsub("^lib", ""):gsub("%.so$", "")
    if not off[name] and exists(dir .. so) then hl.plugin.load(dir .. so) end
end

-- Na 1.ª avaliação o hyprbars ainda não está carregado (o Hyprland carrega e reavalia).
if not (hl.plugin and hl.plugin.hyprbars) then return end

-- Cores do tema dinâmico do DMS (matugen). O DMS faz reload ao mudar de wallpaper/tema.
local function dms_colors()
    local f = io.open(os.getenv("HOME") .. "/.cache/DankMaterialShell/dms-colors.json", "r")
    if not f then return {} end
    local json = f:read("a")
    f:close()
    local mode = json:match('"mode"%s*:%s*"(%a+)"') or "dark"
    local section = json:match('"' .. mode .. '"%s*:%s*(%b{})') or json
    local c = {}
    for k, v in section:gmatch('"([%w_]+)"%s*:%s*"#(%x%x%x%x%x%x)"') do c[k] = v end
    return c
end
local c = dms_colors()
local bar = c.surface_container_high or "1f1f25"
local text = c.on_surface or "e3e1e9"
local muted = c.outline or "90909a"

hl.config({
    plugin = {
        hyprbars = {
            bar_height = 30,
            bar_color = "rgb(" .. bar .. ")",
            col = { text = "rgb(" .. text .. ")" },
            bar_text_font = "Adwaita Sans",
            bar_text_size = 11,
            bar_text_weight = "semibold",
            bar_text_align = "center",
            bar_padding = 10,
            bar_button_padding = 8,
            bar_part_of_window = true,
            bar_precedence_over_border = true,
            inactive_button_color = "rgba(" .. muted .. "40)",
            on_double_click = [[hyprctl dispatch 'hl.dsp.window.fullscreen({ mode = "maximized", action = "toggle" })']],
        },
    },
})

-- Botões da direita para a esquerda: fechar, maximizar, minimizar (como no GNOME).
local btn_bg = "rgba(" .. text .. "1f)"
local btn_fg = "rgb(" .. text .. ")"
hl.plugin.hyprbars.add_button({
    bg_color = btn_bg, fg_color = btn_fg, size = 18, icon = "󰅖",
    action = [[hyprctl dispatch 'hl.dsp.window.close()']],
})
hl.plugin.hyprbars.add_button({
    bg_color = btn_bg, fg_color = btn_fg, size = 18, icon = "󰖯",
    action = [[hyprctl dispatch 'hl.dsp.window.fullscreen({ mode = "maximized", action = "toggle" })']],
})
hl.plugin.hyprbars.add_button({
    bg_color = btn_bg, fg_color = btn_fg, size = 18, icon = "󰖰",
    action = [[hyprctl eval 'minimized.send()']], -- conf/minimized.lua
})

-- Sem barra nas janelas que já desenham a sua (tag do hypr-desktop) e nas que não devem ter.
hl.window_rule({ name = "hyprbars-csd", match = { tag = "csd" }, ["hyprbars:no_bar"] = true })
hl.window_rule({
    name = "hyprbars-off",
    match = { class = "^(openlogi-action-ring|hypr-scratch|xdg-desktop-portal-gtk|hyprland-share-picker)$" },
    ["hyprbars:no_bar"] = true,
})
hl.window_rule({ name = "hyprbars-pip", match = { title = "^(Picture-in-Picture|Picture in picture|Imagem na imagem)$" }, ["hyprbars:no_bar"] = true })
