-- Atalhos. A cábula (SUPER + F1) é gerada a partir deste ficheiro pelo "atalhos":
--   "-- ── Nome ──" abre uma categoria e "-- · Nome" um subgrupo;
--   cada hl.bind fica numa só linha e tem description (o teste do repositório verifica).
-- Teclas por código físico (code:N) funcionam igual com os teclados PT e US.
-- Apps são lançadas com "uwsm app --" para ficarem em unidades systemd próprias
-- (terminam de forma limpa ao sair da sessão, sem atrasar o logout).

local function app(cmd) return hl.dsp.exec_cmd("uwsm app -- " .. cmd) end
local function dms(args) return hl.dsp.exec_cmd("dms ipc call " .. args) end

-- Janela sob o cursor (as flutuantes estão por cima das em mosaico).
local function window_under_cursor()
    local p = hl.get_cursor_pos()
    if not p then return nil end
    local tiled = nil
    for _, w in ipairs(hl.get_windows()) do
        if w.visible and w.mapped and not w.hidden then
            local x, y, wd, ht = w.at.x, w.at.y, w.size.x, w.size.y
            if p.x >= x and p.x < x + wd and p.y >= y and p.y < y + ht then
                if w.floating or w.pinned then return w end
                tiled = tiled or w
            end
        end
    end
    return tiled
end

local function close_under_cursor()
    local w = window_under_cursor()
    if w then hl.dispatch(hl.dsp.window.close({ window = "address:" .. w.address })) end
end

-- Alt+Tab com pré-visualizações (Quickshell, ~/.config/quickshell/spatial/Switcher.qml).
-- Enquanto Alt estiver premido: Tab / Shift+Tab / setas mudam a seleção, Esc cancela;
-- ao largar Alt muda para a janela escolhida.
local switch_extra = {}
local switch_watch
local function switch_end(action)
    switch_watch:set_enabled(false)
    for _, b in ipairs(switch_extra) do b:set_enabled(false) end
    hl.dispatch(hl.dsp.global("spatial:switch-" .. action))
end
switch_watch = hl.timer(function()
    if not (hl.is_key_down("Alt_L") or hl.is_key_down("Alt_R")) then switch_end("commit") end
end, { timeout = 15, type = "repeat" })
switch_watch:set_enabled(false)
local function switch_step(dir)
    return function()
        hl.dispatch(hl.dsp.global(dir > 0 and "spatial:switch-next" or "spatial:switch-prev"))
        if not switch_watch:is_enabled() then
            for _, b in ipairs(switch_extra) do b:set_enabled(true) end
            switch_watch:set_enabled(true)
        end
    end
end

-- Workspaces dinâmicos, como no GNOME: avançar no último (com janelas) cria um novo;
-- não dá a volta. Os IDs livres respeitam o ecrã (1–5 externo, 6–10 portátil, 11+ livres).
local function monitor_workspaces()
    local mon = hl.get_active_monitor()
    local ids = {}
    for _, ws in ipairs(hl.get_workspaces()) do
        if not ws.special and ws.id and ws.id > 0 and ws.monitor and ws.monitor.id == mon.id then
            ids[#ids + 1] = ws.id
        end
    end
    table.sort(ids)
    return ids, mon.active_workspace
end

local function step(dir, opts)
    opts = opts or {}
    return function()
        local ids, cur = monitor_workspaces()
        if not cur or not cur.id then return end
        local target
        if dir > 0 then
            for _, id in ipairs(ids) do
                if id > cur.id then target = id break end
            end
            local worth_new = opts.move and cur.windows > 1 or (not opts.move and cur.windows > 0)
            if not target and opts.create and worth_new then target = "r+1" end
        else
            for i = #ids, 1, -1 do
                if ids[i] < cur.id then target = ids[i] break end
            end
        end
        if not target then return end
        if opts.move then
            hl.dispatch(hl.dsp.window.move({ workspace = target }))
        else
            hl.dispatch(hl.dsp.focus({ workspace = target }))
        end
    end
end

-- Fecha todas as janelas do workspace atual (as apps podem pedir para guardar).
local function close_workspace()
    local cur = hl.get_active_workspace()
    if not cur then return end
    for _, w in ipairs(hl.get_windows()) do
        if w.workspace and w.workspace.id == cur.id then
            hl.dispatch(hl.dsp.window.close({ window = "address:" .. w.address }))
        end
    end
end

-- Workspaces dinâmicos (conf/workspaces.lua): reutilizar o vazio, levar a janela, remover.
local function new_workspace()
    local id = spatial.add()
    if id > 0 then hl.dispatch(hl.dsp.focus({ workspace = id })) end
end

local function move_to_new_workspace()
    local id = spatial.add()
    if id > 0 then hl.dispatch(hl.dsp.window.move({ workspace = id })) end
end

local function remove_workspace()
    local cur = hl.get_active_workspace()
    if cur then spatial.remove(cur.id) end
end

minimized = require("conf.minimized")

local function switch_cancel()
    switch_end("cancel")
end

-- ── Aplicações e pesquisa ────────────────────────────────────────────────────
hl.bind("SUPER + Return", app("wezterm start --always-new-process"), { description = "Abrir um terminal" })
hl.bind("SUPER + E", app("dolphin --new-window"), { description = "Abrir o gestor de ficheiros" })
hl.bind("SUPER + SHIFT + E", app("wezterm start --always-new-process -- yazi"), { description = "Abrir o gestor de ficheiros no terminal" })
hl.bind("SUPER + B", app("brave-browser"), { description = "Abrir o navegador" })
hl.bind("XF86Calculator", app("gnome-calculator"), { description = "Abrir a calculadora" })
hl.bind("SUPER + Space", dms("spotlight toggle"), { description = "Lançador / pesquisa" })
-- Coucou is an opt-in integration: no keys are reserved unless it was installed.
local coucou_installed = package.searchpath("conf.coucou-voice", package.path) ~= nil
if coucou_installed then require("conf.coucou-voice") end
hl.bind("SUPER + R", dms("spotlight toggle"), { description = "Lançador / pesquisa" })
hl.bind("SUPER + O", dms("spotlight toggleQuery 'pj '"), { description = "Projetos (editor, sessão, docs, ações)" })
hl.bind("SUPER + C", dms("clipboard toggle"), { description = "Histórico da área de transferência" })
hl.bind("SUPER + SHIFT + K", dms("color-picker toggle"), { description = "Conta-gotas de cor" })
hl.bind("CTRL + SHIFT + Escape", dms("processlist focusOrToggle"), { description = "Monitor de processos" })
hl.bind("SUPER + F1", hl.dsp.exec_cmd("atalhos"), { description = "Mostrar atalhos" })
hl.bind("SUPER + SHIFT + code:20", hl.dsp.exec_cmd("atalhos"), { description = "Mostrar a cábula de atalhos" })

-- ── Sessão e sistema ─────────────────────────────────────────────────────────
hl.bind("SUPER + A", dms("control-center toggle"), { description = "Centro de controlo (rede, som, VPN, perfis)" })
hl.bind("SUPER + N", dms("notifications toggle"), { description = "Notificações" })
hl.bind("SUPER + SHIFT + N", dms("notifications toggleDoNotDisturb"), { description = "Não incomodar" })
hl.bind("SUPER + comma", dms("settings focusOrToggle"), { description = "Definições do DMS" })
hl.bind("SUPER + SHIFT + W", dms("dankdash wallpaper"), { description = "Escolher papel de parede" })
hl.bind("SUPER + SHIFT + Space", hl.dsp.exec_cmd("hyprctl switchxkblayout all next"), { description = "Alternar teclado PT / US" })
hl.bind("SUPER + L", dms("lock lock"), { description = "Bloquear o ecrã" })
hl.bind("SUPER + Escape", dms("powermenu toggle"), { description = "Sair / suspender / reiniciar / desligar" })

-- ── Janelas ──────────────────────────────────────────────────────────────────
hl.bind("SUPER + Q", hl.dsp.window.close(), { description = "Fechar janela" })
hl.bind("ALT + F4", hl.dsp.window.close(), { description = "Fechar janela" })
hl.bind("SUPER + SHIFT + Q", hl.dsp.window.kill(), { description = "Forçar o fecho (app bloqueada)" })
hl.bind("SUPER + mouse:274", close_under_cursor, { description = "Fechar a janela sob o cursor" })
hl.bind("SUPER + F", hl.dsp.window.fullscreen({ mode = "fullscreen", action = "toggle" }), { description = "Ecrã inteiro" })
hl.bind("SUPER + SHIFT + F", hl.dsp.window.fullscreen({ mode = "maximized", action = "toggle" }), { description = "Maximizar" })
hl.bind("SUPER + V", hl.dsp.window.float({ action = "toggle" }), { description = "Alternar entre janela livre e janela em mosaico" })
hl.bind("SUPER + SHIFT + V", hl.dsp.window.pin(), { description = "Manter a janela flutuante visível em todos os workspaces" })
hl.bind("SUPER + J", hl.dsp.layout("togglesplit"), { description = "Rodar divisão (horizontal/vertical)" })
hl.bind("SUPER + SHIFT + J", hl.dsp.layout("swapsplit"), { description = "Trocar os lados da divisão" })

-- · Minimizar e área suspensa
hl.bind("SUPER + H", minimized.toggle_window, { description = "Minimizar a janela; dentro da área, recuperá-la para o workspace atual" })
hl.bind("SUPER + SHIFT + H", minimized.toggle, { description = "Entrar ou sair da área de janelas minimizadas" })
hl.bind("SUPER + CTRL + H", minimized.restore_last, { description = "Recuperar a janela da área aberta ou a última janela minimizada" })
hl.bind("SUPER + CTRL + SHIFT + H", minimized.restore_all, { description = "Recuperar todas as janelas minimizadas para o workspace atual" })
local minimized_escape
minimized_escape = hl.bind("Escape", minimized.hide, { description = "Sair da área de minimizadas, mantendo as janelas guardadas" })
local function sync_minimized_escape()
    local active = minimized.visible() and not minimized.overview_open
    minimized_escape:set_enabled(active)
end
minimized.sync_escape = sync_minimized_escape
hl.on("workspace.special_active", sync_minimized_escape)
hl.on("monitor.focused", sync_minimized_escape)
sync_minimized_escape()
hl.bind("SUPER + S", hl.dsp.workspace.toggle_special("terminal"), { description = "Mostrar/esconder a área suspensa" })
hl.bind("SUPER + CTRL + S", hl.dsp.window.move({ workspace = "special:terminal", follow = false }), { description = "Guardar a janela na área suspensa" })

-- · Foco, posição e tamanho
hl.bind("SUPER + left", hl.dsp.focus({ direction = "left" }), { description = "Focar à esquerda" })
hl.bind("SUPER + right", hl.dsp.focus({ direction = "right" }), { description = "Focar à direita" })
hl.bind("SUPER + up", hl.dsp.focus({ direction = "up" }), { description = "Focar acima" })
hl.bind("SUPER + down", hl.dsp.focus({ direction = "down" }), { description = "Focar abaixo" })
hl.bind("SUPER + SHIFT + left", hl.dsp.window.move({ direction = "left" }), { description = "Mover janela para a esquerda" })
hl.bind("SUPER + SHIFT + right", hl.dsp.window.move({ direction = "right" }), { description = "Mover janela para a direita" })
hl.bind("SUPER + SHIFT + up", hl.dsp.window.move({ direction = "up" }), { description = "Mover janela para cima" })
hl.bind("SUPER + SHIFT + down", hl.dsp.window.move({ direction = "down" }), { description = "Mover janela para baixo" })
hl.bind("SUPER + CTRL + left", hl.dsp.window.resize({ x = -60, y = 0, relative = true }), { repeating = true, description = "Diminuir a largura da janela" })
hl.bind("SUPER + CTRL + right", hl.dsp.window.resize({ x = 60, y = 0, relative = true }), { repeating = true, description = "Aumentar a largura da janela" })
hl.bind("SUPER + CTRL + up", hl.dsp.window.resize({ x = 0, y = -60, relative = true }), { repeating = true, description = "Diminuir a altura da janela" })
hl.bind("SUPER + CTRL + down", hl.dsp.window.resize({ x = 0, y = 60, relative = true }), { repeating = true, description = "Aumentar a altura da janela" })

-- · Grupos (separadores)
hl.bind("SUPER + G", hl.dsp.group.toggle(), { description = "Criar/desfazer grupo com separadores" })
hl.bind("SUPER + SHIFT + G", hl.dsp.window.move({ out_of_group = true }), { description = "Retirar janela do grupo" })
hl.bind("SUPER + ALT + left", hl.dsp.window.move({ into_or_create_group = "left" }), { description = "Juntar ao grupo à esquerda" })
hl.bind("SUPER + ALT + right", hl.dsp.window.move({ into_or_create_group = "right" }), { description = "Juntar ao grupo à direita" })
hl.bind("SUPER + ALT + up", hl.dsp.window.move({ into_or_create_group = "up" }), { description = "Juntar ao grupo acima" })
hl.bind("SUPER + ALT + down", hl.dsp.window.move({ into_or_create_group = "down" }), { description = "Juntar ao grupo abaixo" })
hl.bind("SUPER + ALT + Prior", hl.dsp.group.prev(), { description = "Separador anterior do grupo" })
hl.bind("SUPER + ALT + Next", hl.dsp.group.next(), { description = "Separador seguinte do grupo" })

-- · Rato
hl.bind("SUPER + mouse:272", hl.dsp.window.drag(), { mouse = true, description = "Arrastar janela" })
hl.bind("SUPER + mouse:273", hl.dsp.window.resize(), { mouse = true, description = "Redimensionar janela" })

-- ── Vista geral e Alt+Tab ────────────────────────────────────────────────────
hl.bind("SUPER + Tab", hl.dsp.global("spatial:toggle"), { description = "Vista geral 3D dos workspaces" })
hl.bind("ALT + Tab", switch_step(1), { description = "Alternar entre janelas abertas" })
hl.bind("ALT + SHIFT + Tab", switch_step(-1), { description = "Alternar janelas, para trás" })
-- Só ativos enquanto o Alt+Tab está aberto.
switch_extra = {
    hl.bind("ALT + right", switch_step(1), { description = "Selecionar a janela seguinte" }),
    hl.bind("ALT + left", switch_step(-1), { description = "Selecionar a janela anterior" }),
    hl.bind("ALT + Escape", switch_cancel, { description = "Cancelar a troca de janela" }),
}
for _, b in ipairs(switch_extra) do b:set_enabled(false) end

-- Coucou: o portal anuncia ações, mas o Hyprland precisa das teclas explícitas.
-- O dispatcher global encaminha pressão e libertação para o push-to-talk.
if coucou_installed then
    -- A libertação de V pode perder-se no dispatcher Lua de Hyprland 0.56.2
    -- quando Ctrl/Alt são largados antes. O fallback só fica armado pelo atalho;
    -- V normal continua a chegar às aplicações e nunca abre o microfone.
    local coucou_hold = false
    local coucou_release_timer
    local function coucou_dictate()
        coucou_hold = true
        hl.dispatch(hl.dsp.global("fr.louisraille.coucou:flowDictate"))
    end
    local function coucou_release()
        if not coucou_hold then return end
        coucou_hold = false
        -- Fora da chamada de bind: não armar releasePending no próprio fallback.
        coucou_release_timer = hl.timer(function()
            coucou_release_timer = nil
            hl.dispatch(hl.dsp.global("fr.louisraille.coucou:flowRelease"))
        end, { timeout = 1, type = "oneshot" })
    end
    hl.bind("CTRL + ALT + V", coucou_dictate, { description = "Coucou: hold to dictate" })
    hl.bind("V", coucou_release, { release = true, ignore_mods = true, non_consuming = true, transparent = true, description = "Coucou: complete dictation key release" })
    hl.bind("CTRL + ALT + C", hl.dsp.global("fr.louisraille.coucou:voiceTalk"), { description = "Coucou: talk to Mochi" })
    hl.bind("CTRL + ALT + Return", hl.dsp.global("fr.louisraille.coucou:flowFinish"), { description = "Coucou: finish dictation" })
    hl.bind("CTRL + ALT + Escape", hl.dsp.global("fr.louisraille.coucou:flowCancel"), { description = "Coucou: cancel dictation" })
    hl.bind("CTRL + ALT + Space", hl.dsp.global("fr.louisraille.coucou:openChat"), { description = "Coucou: open chat" })
    hl.bind("CTRL + ALT + A", hl.dsp.global("fr.louisraille.coucou:goToAlert"), { description = "Coucou: pending question" })
    hl.bind("CTRL + ALT + T", hl.dsp.global("fr.louisraille.coucou:jumpToTerminal"), { description = "Coucou: agent terminal" })
    hl.bind("CTRL + ALT + Right", hl.dsp.global("fr.louisraille.coucou:nextPill"), { description = "Coucou: next integration" })
    hl.bind("CTRL + ALT + Left", hl.dsp.global("fr.louisraille.coucou:prevPill"), { description = "Coucou: previous integration" })
    hl.bind("CTRL + ALT + S", hl.dsp.global("fr.louisraille.coucou:muteToggle"), { description = "Coucou: mute sounds" })
    hl.bind("CTRL + ALT + D", hl.dsp.global("fr.louisraille.coucou:desktopToggle"), { description = "Coucou: move Mochi" })
    hl.bind("CTRL + ALT + G", hl.dsp.global("fr.louisraille.coucou:wardrobeToggle"), { description = "Coucou: wardrobe" })
end

-- ── Workspaces ───────────────────────────────────────────────────────────────
-- · Por número
-- Teclas físicas da fila de números (code:10..19) para funcionar com PT e US.
hl.bind("SUPER + code:10", hl.dsp.focus({ workspace = 1 }), { description = "Ir para o workspace 1" })
hl.bind("SUPER + code:11", hl.dsp.focus({ workspace = 2 }), { description = "Ir para o workspace 2" })
hl.bind("SUPER + code:12", hl.dsp.focus({ workspace = 3 }), { description = "Ir para o workspace 3" })
hl.bind("SUPER + code:13", hl.dsp.focus({ workspace = 4 }), { description = "Ir para o workspace 4" })
hl.bind("SUPER + code:14", hl.dsp.focus({ workspace = 5 }), { description = "Ir para o workspace 5" })
hl.bind("SUPER + code:15", hl.dsp.focus({ workspace = 6 }), { description = "Ir para o workspace 6" })
hl.bind("SUPER + code:16", hl.dsp.focus({ workspace = 7 }), { description = "Ir para o workspace 7" })
hl.bind("SUPER + code:17", hl.dsp.focus({ workspace = 8 }), { description = "Ir para o workspace 8" })
hl.bind("SUPER + code:18", hl.dsp.focus({ workspace = 9 }), { description = "Ir para o workspace 9" })
hl.bind("SUPER + code:19", hl.dsp.focus({ workspace = 10 }), { description = "Ir para o workspace 10" })
hl.bind("SUPER + SHIFT + code:10", hl.dsp.window.move({ workspace = 1, follow = false }), { description = "Enviar janela para o workspace 1" })
hl.bind("SUPER + SHIFT + code:11", hl.dsp.window.move({ workspace = 2, follow = false }), { description = "Enviar janela para o workspace 2" })
hl.bind("SUPER + SHIFT + code:12", hl.dsp.window.move({ workspace = 3, follow = false }), { description = "Enviar janela para o workspace 3" })
hl.bind("SUPER + SHIFT + code:13", hl.dsp.window.move({ workspace = 4, follow = false }), { description = "Enviar janela para o workspace 4" })
hl.bind("SUPER + SHIFT + code:14", hl.dsp.window.move({ workspace = 5, follow = false }), { description = "Enviar janela para o workspace 5" })
hl.bind("SUPER + SHIFT + code:15", hl.dsp.window.move({ workspace = 6, follow = false }), { description = "Enviar janela para o workspace 6" })
hl.bind("SUPER + SHIFT + code:16", hl.dsp.window.move({ workspace = 7, follow = false }), { description = "Enviar janela para o workspace 7" })
hl.bind("SUPER + SHIFT + code:17", hl.dsp.window.move({ workspace = 8, follow = false }), { description = "Enviar janela para o workspace 8" })
hl.bind("SUPER + SHIFT + code:18", hl.dsp.window.move({ workspace = 9, follow = false }), { description = "Enviar janela para o workspace 9" })
hl.bind("SUPER + SHIFT + code:19", hl.dsp.window.move({ workspace = 10, follow = false }), { description = "Enviar janela para o workspace 10" })
hl.bind("SUPER + CTRL + code:10", hl.dsp.window.move({ workspace = 1 }), { description = "Levar janela para o workspace 1 (e seguir)" })
hl.bind("SUPER + CTRL + code:11", hl.dsp.window.move({ workspace = 2 }), { description = "Levar janela para o workspace 2 (e seguir)" })
hl.bind("SUPER + CTRL + code:12", hl.dsp.window.move({ workspace = 3 }), { description = "Levar janela para o workspace 3 (e seguir)" })
hl.bind("SUPER + CTRL + code:13", hl.dsp.window.move({ workspace = 4 }), { description = "Levar janela para o workspace 4 (e seguir)" })
hl.bind("SUPER + CTRL + code:14", hl.dsp.window.move({ workspace = 5 }), { description = "Levar janela para o workspace 5 (e seguir)" })
hl.bind("SUPER + CTRL + code:15", hl.dsp.window.move({ workspace = 6 }), { description = "Levar janela para o workspace 6 (e seguir)" })
hl.bind("SUPER + CTRL + code:16", hl.dsp.window.move({ workspace = 7 }), { description = "Levar janela para o workspace 7 (e seguir)" })
hl.bind("SUPER + CTRL + code:17", hl.dsp.window.move({ workspace = 8 }), { description = "Levar janela para o workspace 8 (e seguir)" })
hl.bind("SUPER + CTRL + code:18", hl.dsp.window.move({ workspace = 9 }), { description = "Levar janela para o workspace 9 (e seguir)" })
hl.bind("SUPER + CTRL + code:19", hl.dsp.window.move({ workspace = 10 }), { description = "Levar janela para o workspace 10 (e seguir)" })

-- · Navegar
hl.bind("SUPER + Prior", step(-1), { description = "Workspace anterior (neste ecrã)" })
hl.bind("SUPER + Next", step(1, { create = true }), { description = "Workspace seguinte (no último cria um novo)" })
hl.bind("SUPER + SHIFT + Prior", step(-1, { move = true }), { description = "Levar janela para o workspace anterior" })
hl.bind("SUPER + SHIFT + Next", step(1, { move = true, create = true }), { description = "Levar janela para o workspace seguinte (ou um novo)" })
hl.bind("SUPER + mouse_down", step(1), { description = "Workspace seguinte (roda do rato)" })
hl.bind("SUPER + mouse_up", step(-1), { description = "Workspace anterior (roda do rato)" })
-- code:49 é a tecla à esquerda do 1 (\ no PT, ` no US); o PT não tem a tecla "grave".
hl.bind("SUPER + code:49", hl.dsp.focus({ workspace = "previous" }), { description = "Voltar ao workspace anterior" })

-- · Criar e remover
hl.bind("SUPER + T", new_workspace, { description = "Abrir o workspace vazio disponível" })
hl.bind("SUPER + SHIFT + T", move_to_new_workspace, { description = "Levar janela para um workspace novo" })
hl.bind("SUPER + CTRL + Delete", remove_workspace, { description = "Remover o workspace atual (as janelas passam para o vizinho)" })
hl.bind("SUPER + CTRL + Q", close_workspace, { description = "Fechar o workspace (todas as janelas dele)" })

-- ── Capturas e gravação ──────────────────────────────────────────────────────
hl.bind("Print", hl.dsp.exec_cmd("dms screenshot region"), { description = "Captura de uma área" })
hl.bind("SUPER + SHIFT + S", hl.dsp.exec_cmd("dms screenshot region"), { description = "Capturar uma área do ecrã" })
hl.bind("SHIFT + Print", hl.dsp.exec_cmd("dms screenshot full"), { description = "Captura do ecrã" })
hl.bind("SUPER + CTRL + SHIFT + S", hl.dsp.exec_cmd("dms screenshot full"), { description = "Capturar o ecrã atual inteiro" })
hl.bind("ALT + Print", hl.dsp.exec_cmd("dms screenshot window"), { description = "Captura da janela" })
hl.bind("SUPER + ALT + SHIFT + S", hl.dsp.exec_cmd("dms screenshot window"), { description = "Capturar apenas a janela focada" })
hl.bind("CTRL + Print", hl.dsp.exec_cmd("dms screenshot all"), { description = "Captura de todos os ecrãs" })
hl.bind("SUPER + CTRL + ALT + SHIFT + S", hl.dsp.exec_cmd("dms screenshot all"), { description = "Capturar todos os ecrãs numa imagem" })
hl.bind("SUPER + Print", hl.dsp.exec_cmd("sh -c 'dms screenshot region --stdout --no-file --no-notify | swappy -f -'"), { description = "Captura de área com anotações" })
hl.bind("SUPER + SHIFT + A", hl.dsp.exec_cmd("sh -c 'dms screenshot region --stdout --no-file --no-notify | swappy -f -'"), { description = "Capturar uma área e acrescentar anotações" })
hl.bind("SUPER + SHIFT + R", hl.dsp.exec_cmd("screenrec toggle"), { description = "Iniciar ou parar a gravação do ecrã" })
hl.bind("SUPER + SHIFT + ALT + R", hl.dsp.exec_cmd("screenrec toggle --som"), { description = "Gravar com o som do sistema / parar" })

-- ── Multimédia ───────────────────────────────────────────────────────────────
-- Funcionam também com o ecrã bloqueado.
hl.bind("XF86AudioRaiseVolume", dms("audio increment 5"), { locked = true, repeating = true, description = "Volume +" })
hl.bind("XF86AudioLowerVolume", dms("audio decrement 5"), { locked = true, repeating = true, description = "Volume −" })
hl.bind("XF86AudioMute", dms("audio mute"), { locked = true, description = "Silenciar" })
hl.bind("XF86AudioMicMute", dms("audio micmute"), { locked = true, description = "Silenciar o microfone" })
hl.bind("XF86MonBrightnessUp", dms("brightness increment 5 ''"), { locked = true, repeating = true, description = "Brilho +" })
hl.bind("XF86MonBrightnessDown", dms("brightness decrement 5 ''"), { locked = true, repeating = true, description = "Brilho −" })
hl.bind("XF86AudioPlay", dms("mpris playPause"), { locked = true, description = "Reproduzir / pausar" })
hl.bind("XF86AudioPause", dms("mpris playPause"), { locked = true, description = "Reproduzir / pausar" })
hl.bind("XF86AudioNext", dms("mpris next"), { locked = true, description = "Faixa seguinte" })
hl.bind("XF86AudioPrev", dms("mpris previous"), { locked = true, description = "Faixa anterior" })
hl.bind("XF86ScreenSaver", dms("lock lock"), { locked = true, description = "Bloquear o ecrã" })
