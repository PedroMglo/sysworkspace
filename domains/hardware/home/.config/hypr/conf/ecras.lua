-- Dados dos ecrãs deste portátil (a lógica está em monitors.lua).
-- O perfil portable substitui este ficheiro por valores genéricos.
return {
    -- Painel interno (eDP), detetado em /sys/class/drm.
    interno = { mode = "2880x1800@60", position = "0x270", scale = 2 },

    -- Monitores externos conhecidos, pela descrição EDID ("hyprctl monitors").
    -- O primeiro ligado faz de "externo" (workspaces 1–5); os outros usam o modo preferido.
    conhecidos = {
        { desc = "AOC AG456UCZD ATYR49A000058", nome = "AOC 34\"", mode = "3440x1440@240", position = "1440x0", scale = 1 },
    },

    -- Ecrã tátil e caneta: seguem o painel interno e desligam-se quando ele está desligado.
    toque = { "elan9008:00-04f3:4359", "elan9008:00-04f3:4359-stylus" },
}
