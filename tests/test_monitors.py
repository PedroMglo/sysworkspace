"""Exercise the display shortcut without accessing DRM, state files or the session."""
from repo_sources import source as repo_source
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
LUA = shutil.which("lua")
SETUP = r'''
local files, binds, events, timers, rules = {}, {}, {}, {}, {}
local closed, connected = false, true
local monitors = {
    {name="eDP-1", description="Panel"},
    {name="DP-5", description="External"},
}
package.preload["conf.ecras"] = function()
    return {interno={mode="preferred",position="auto",scale=1},conhecidos={},toque={}}
end
io.open = function(path, mode)
    if mode == "w" then
        return {write=function(_, text) files[path]=text end, close=function() end}
    end
    local text = path:find("/proc/",1,true) and (closed and "closed" or "open") or files[path]
    if not text then return nil end
    return {read=function() return text end, close=function() end}
end
io.popen = function()
    local lines = {"interno eDP-1 card1 1"}
    if connected then lines[#lines+1]="externo DP-5 card1 1" end
    local i=0
    return {lines=function() return function() i=i+1; return lines[i] end end, close=function() end}
end
os.execute = function() error("unexpected shell command") end
hl = {
    monitor=function(spec) rules[spec.output]=spec end,
    device=function() end,
    get_monitors=function() return monitors end,
    bind=function(key, fn) binds[key]=fn end,
    exec_cmd=function() end,
    dsp={exec_cmd=function() return function() end end},
    on=function(event, fn) events[event]=fn end,
    timer=function(fn) timers[#timers+1]=fn; return {} end,
}
local function settle()
    for pass=1,10 do
        monitors={}
        for _,name in ipairs({"eDP-1","DP-5"}) do
            if (name=="eDP-1" or connected) and not (rules[name] and rules[name].disabled) then
                monitors[#monitors+1]={name=name,description=name,width=1920,height=1080,refresh_rate=60}
            end
        end
        assert(#monitors>0,"all outputs disabled")
        local batch=timers; timers={}
        for _,fn in ipairs(batch) do fn() end
        if #timers==0 then return end
    end
    error("display policy did not settle")
end
local function press()
    binds["SUPER + P"]()
    settle()
end
dofile(arg[1])
settle()
'''


@unittest.skipUnless(LUA, "Lua is required for display policy tests")
class Monitors(unittest.TestCase):
    def run_lua(self, body):
        result = subprocess.run(
            [LUA, "-", str(repo_source('.config/hypr/conf/monitors.lua'))],
            input=SETUP + "\n" + body, text=True, capture_output=True, check=False, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_shortcut_disables_external_and_can_reenable_it(self):
        self.run_lua('''
            assert(#monitors==2)
            press()
            assert(#monitors==1 and monitors[1].name=="eDP-1")
            press()
            assert(#monitors==1 and monitors[1].name=="DP-5")
            press()
            assert(#monitors==2)
        ''')

    def test_disabling_output_does_not_reset_manual_mode(self):
        self.run_lua('''
            press()
            events["monitor.removed"](); settle()
            assert(#monitors==1 and monitors[1].name=="eDP-1")
            assert(ecras.estado():find('"modo":"interno"',1,true))
        ''')

    def test_closed_lid_never_selects_only_internal(self):
        self.run_lua('''
            closed=true
            binds["switch:on:Lid Switch"](); settle()
            for i=1,4 do
                press()
                assert(#monitors==1 and monitors[1].name=="DP-5")
                assert(not ecras.estado():find('"modo":"interno"',1,true))
            end
        ''')

    def test_disconnected_external_keeps_panel_available(self):
        self.run_lua('''
            press(); press()
            connected=false
            press()
            assert(#monitors==1 and monitors[1].name=="eDP-1")
            assert(ecras.estado():find('"modo":"auto"',1,true))
        ''')

    def test_reconnecting_external_restores_both_outputs(self):
        self.run_lua('''
            press()
            connected=false; events["monitor.removed"](); settle()
            connected=true; events["monitor.added"](); settle()
            assert(#monitors==2)
        ''')

    def test_mirror_mode_returns_to_internal_first(self):
        self.run_lua('''
            assert(ecras.modo("espelho")=="ok"); settle()
            assert(rules["DP-5"].mirror=="eDP-1")
            press()
            assert(#monitors==1 and monitors[1].name=="eDP-1")
            assert(rules["DP-5"].mirror=="")
        ''')
