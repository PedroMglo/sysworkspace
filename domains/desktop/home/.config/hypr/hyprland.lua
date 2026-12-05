-- Hyprland 0.57 (Lua) · Fedora 44 · sessão uwsm · frontend DankMaterialShell
--
--   conf/  configuração própria (editar aqui; conf/plugins.lua carrega hypr-desktop e hyprbars)
--   dms/   gerado pelo DMS (cores, gaps, cursor, atalhos e regras feitos na UI)
--
-- Variáveis de ambiente da sessão: ~/.config/uwsm/env-hyprland
-- Atalhos: SUPER + F1

-- Ecrãs do DMS 2 (opcional; ausente numa instalação nova) antes de conf.monitors:
-- o Hyprland usa a última regra que coincide, e conf/monitors.lua + conf/ecras.lua
-- são o dono dos ecrãs (modos, tampa, refresh revisto). O DMS só cobre o resto.
if package.searchpath("dms.outputs", package.path) then
    require("dms.outputs")
end
require("conf.monitors")
require("conf.input")
require("conf.look")
require("conf.workspaces")
require("conf.rules")
require("conf.binds")
require("conf.plugins")
require("conf.perfis")

-- DankMaterialShell: carregado no fim para que as definições feitas na UI prevaleçam.
require("dms.colors")
require("dms.layout")
require("dms.cursor")
require("dms.binds")
if package.searchpath("dms.binds-user", package.path) then
    require("dms.binds-user")
end
require("dms.windowrules")
