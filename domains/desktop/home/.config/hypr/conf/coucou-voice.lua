-- Super sozinha alterna a sessão de voz do fork. O bind de libertação passa
-- pelo compositor (não funciona no bloqueio/inibição). O observador só guarda
-- códigos das teclas atualmente premidas, nunca texto nem histórico.
local held = {}
local candidate = nil
local super_left, super_right = 133, 134 -- keycodes XKB, evdev + 8

hl.on("input.keyboard.key", function(code, _, state)
    if state == 1 then
        local repeated = held[code]
        held[code] = true
        if repeated then return end
        local alone = true
        for other in pairs(held) do
            if other ~= code then alone = false break end
        end
        if alone and (code == super_left or code == super_right) then
            candidate = code
        else
            candidate = nil
        end
    else
        held[code] = nil
        -- A libertação da Super deixa o candidato para o bind normal decidir.
        if code ~= candidate then candidate = nil end
    end
end)

local function toggle(code)
    return function()
        if candidate ~= code then return end
        candidate = nil
        hl.dispatch(hl.dsp.exec_cmd("@HOME@/.local/bin/coucou --voice-session"))
    end
end
hl.bind("SUPER + SUPER_L", toggle(super_left), { release = true, description = "Coucou: iniciar/parar conversa com os pets" })
hl.bind("SUPER + SUPER_R", toggle(super_right), { release = true, description = "Coucou: iniciar/parar conversa com os pets" })

-- Botões e roda também tornam o gesto uma combinação. Não consomem eventos
-- e deixam funcionar os binds habituais de arrastar/redimensionar janelas.
local function cancel() candidate = nil end
for _, key in ipairs({ "mouse:272", "mouse:273", "mouse:274", "mouse:275", "mouse:276", "mouse:277", "mouse:278", "mouse:279", "mouse_up", "mouse_down", "mouse_left", "mouse_right" }) do
    hl.bind(key, cancel, { ignore_mods = true, non_consuming = true, transparent = true, description = "Coucou: cancelar Super isolada ao usar o rato" })
end
