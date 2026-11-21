"""Run the workspace policy against a deferred Hyprland model, without desktop windows."""
from repo_sources import source as repo_source
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
LUA = shutil.which('lua')
SETUP = r'''
local monitors = {{name="external", id=1, active_workspace={id=2}}}
if arg[2] == "dual" then monitors[2] = {name="internal", id=2, active_workspace={id=6}} end
local active = monitors[1]
local workspaces = {{id=2, windows=2, monitor=active}}
if monitors[2] then workspaces[#workspaces+1] = {id=6, windows=1, monitor=monitors[2]} end
local events, timers, rules, actions = {}, {}, {}, {}
local dirty = false
local function emit(name, ...)
    for _,callback in ipairs(events[name] or {}) do callback(...) end
end
local function workspace(id)
    for _,ws in ipairs(workspaces) do if ws.id == id then return ws end end
end
local function add(id, windows, mon)
    local ws = {id=id, windows=windows, monitor=mon or active, special=id<0}
    workspaces[#workspaces+1] = ws
    return ws
end
local function empty_count()
    local n = 0
    for _,ws in ipairs(workspaces) do if ws.id and ws.id>0 and ws.windows==0 then n=n+1 end end
    return n
end
local function flush()
    for pass=1,80 do
        if dirty then
            dirty = false
            for _,rule in ipairs(rules) do
                local spec = rule.spec
                local id = tonumber(spec.workspace)
                if rule.enabled and spec.persistent and id and not workspace(id) then
                    local mon
                    for _,m in ipairs(monitors) do if m.name==spec.monitor then mon=m end end
                    if mon then local ws=add(id,0,mon); emit("workspace.created",ws) end
                end
            end
            for _,ws in ipairs(workspaces) do
                if ws.id and ws.id>0 then
                    ws.persistent = false
                    for _,rule in ipairs(rules) do
                        if rule.enabled and tonumber(rule.spec.workspace)==ws.id and rule.spec.persistent~=nil then
                            ws.persistent=rule.spec.persistent
                        end
                    end
                end
            end
        end
        local armed = {}
        for _,timer in ipairs(timers) do if timer.enabled then armed[#armed+1]=timer end end
        for _,timer in ipairs(armed) do timer.enabled=false; timer.callback() end
        for i=#workspaces,1,-1 do
            local ws=workspaces[i]
            local visible=false
            for _,mon in ipairs(monitors) do if mon.active_workspace.id==ws.id then visible=true end end
            if ws.id and ws.id>0 and ws.windows==0 and not ws.persistent and not visible then
                table.remove(workspaces,i); emit("workspace.removed")
            end
        end
        local pending=dirty
        for _,timer in ipairs(timers) do pending=pending or timer.enabled end
        if not pending then return end
    end
    error("workspace policy did not settle")
end
hl = {
    exec_cmd=function(cmd, spec) actions[#actions+1]={kind="exec",cmd=cmd,spec=spec} end,
    get_workspaces=function() return workspaces end,
    get_workspace=workspace,
    get_active_monitor=function() return active end,
    get_monitor=function(name)
        for _,mon in ipairs(monitors) do if mon.name==name then return mon end end
    end,
    get_workspace_windows=function(id)
        local list={}
        for n=1,workspace(id).windows do list[n]={address=tostring(id)..":"..n} end
        return list
    end,
    workspace_rule=function(spec)
        local rule={spec=spec,enabled=true}
        function rule:set_enabled(value) self.enabled=value; dirty=true end
        rules[#rules+1]=rule; dirty=true
        return rule
    end,
    on=function(name,callback)
        events[name]=events[name] or {}; table.insert(events[name],callback)
    end,
    timer=function(callback,opts)
        assert(opts.type=="oneshot")
        local timer={callback=callback,enabled=true}
        timers[#timers+1]=timer
        return timer
    end,
    dsp={
        workspace={move=function(args) return {kind="monitor",args=args} end},
        window={move=function(args) return {kind="move",args=args} end},
        focus=function(args) return {kind="focus",args=args} end,
    },
}
hl.dispatch=function(action)
    actions[#actions+1]=action
    if action.kind=="focus" then active.active_workspace={id=action.args.workspace}
    elseif action.kind=="move" then
        local id=tonumber(action.args.window:match("address:(%d+):"))
        workspace(id).windows=workspace(id).windows-1
        workspace(action.args.workspace).windows=workspace(action.args.workspace).windows+1
    end
end
ecras={
    papeis=function() return {externo=monitors[1],interno=monitors[2]} end,
    interno=function() return "external" end,
    seletor=function(mon) return mon.name end,
    ao_mudar={},
}
-- The old persistent workspace list must never be read or rewritten.
io.open=function() error("unexpected workspace state file access") end
dofile(arg[1])
'''


@unittest.skipUnless(LUA, 'Lua is only required for desktop policy tests')
class Workspaces(unittest.TestCase):
    def run_lua(self, body, dual=False):
        result = subprocess.run(
            [LUA, '-', str(repo_source('.config/hypr/conf/workspaces.lua')), 'dual' if dual else 'single'],
            input=SETUP + '\n' + body, text=True, capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_scratch_terminal_spawns_only_for_its_new_empty_workspace(self):
        self.run_lua('''
            flush(); assert(#actions==0)
            emit("workspace.created", {addressable_name="special:minimized",is_empty=true})
            emit("workspace.created", {addressable_name="special:terminal",is_empty=false})
            emit("config.reloaded"); flush(); assert(#actions==0)
            emit("workspace.created", {addressable_name="special:terminal",is_empty=true})
            assert(#actions==1 and actions[1].kind=="exec")
            assert(actions[1].cmd=="uwsm app -- wezterm start --class hypr-scratch")
            assert(actions[1].spec.workspace=="special:terminal silent")
            for _,rule in ipairs(rules) do assert(rule.spec.on_created_empty==nil) end
        ''')

    def test_special_and_named_workspaces_without_numeric_ids(self):
        self.run_lua('''
            local special={name="special:minimized",special=true,windows=1,monitor=active}
            local named={name="named",special=false,windows=1,monitor=active}
            workspaces[#workspaces+1]=special
            workspaces[#workspaces+1]=named
            flush()
            assert(empty_count()==1 and #actions==0)
            assert(spatial.add()>0)
            for _,callback in ipairs(ecras.ao_mudar) do callback() end
            flush()
            assert(empty_count()==1 and #actions==0)
            assert(special.windows==1 and named.windows==1)
        ''', dual=True)

    def test_startup_keeps_all_windows_and_one_spare(self):
        self.run_lua('''
            flush()
            assert(workspace(2).windows==2 and empty_count()==1)
            assert(workspace(tonumber(spatial.list())).persistent)
            assert(#actions==0)
        ''')

    def test_last_window_closed_replaces_old_spare_with_current_empty(self):
        self.run_lua('''
            flush()
            local previous=tonumber(spatial.list())
            workspace(2).windows=0; emit("window.close"); flush()
            assert(spatial.list()=="2" and empty_count()==1)
            assert(not workspace(previous) and #actions==0)
        ''')

    def test_inactive_empty_is_removed_without_touching_occupied_workspaces(self):
        self.run_lua('''
            flush(); add(8,1)
            workspace(8).windows=0; emit("window.close"); flush()
            assert(not workspace(8) and workspace(2).windows==2)
            assert(empty_count()==1 and #actions==0)
        ''')

    def test_moving_or_minimizing_last_window_uses_same_cleanup(self):
        self.run_lua('''
            flush(); add(-99,2)
            workspace(2).windows=0; emit("window.move_to_workspace"); flush()
            assert(empty_count()==1 and spatial.list()=="2")
            assert(workspace(-99).windows==2 and #actions==0)
        ''')

    def test_direct_shortcut_to_another_empty_drops_old_spare(self):
        self.run_lua('''
            flush(); local old=tonumber(spatial.list())
            add(5,0); active.active_workspace={id=5}; emit("workspace.active"); flush()
            assert(spatial.list()=="5" and not workspace(old))
            assert(empty_count()==1 and #actions==0)
        ''')

    def test_repeated_add_before_refresh_reuses_pending_workspace(self):
        self.run_lua('''
            local first=spatial.add()
            for n=1,20 do assert(spatial.add()==first) end
            flush()
            for n=1,20 do assert(spatial.add()==first) end
            flush(); assert(empty_count()==1)
        ''')

    def test_using_spare_creates_exactly_one_new_spare(self):
        self.run_lua('''
            flush(); local used=tonumber(spatial.list())
            workspace(used).windows=1; emit("window.open"); flush()
            assert(workspace(used).windows==1)
            assert(tonumber(spatial.list())~=used and empty_count()==1)
            assert(#actions==0)
        ''')

    def test_reserved_workspace_is_global_and_new_id_respects_monitor_home(self):
        self.run_lua('''
            flush(); local old=tonumber(spatial.list())
            local id=spatial.add("internal"); flush()
            assert(id>=6 and id<=10 and workspace(id).monitor.name=="internal")
            assert(not workspace(old) and empty_count()==1)
            assert(#actions==0)
        ''', dual=True)

    def test_empty_visible_monitor_is_never_removed_by_moving_a_window(self):
        self.run_lua('''
            workspace(2).windows=0; workspace(6).windows=0; flush()
            assert(workspace(2) and workspace(6))
            local persistent=0
            for _,ws in ipairs(workspaces) do if ws.persistent then persistent=persistent+1 end end
            assert(persistent==1 and #actions==0)
        ''', dual=True)

    def test_event_bursts_settle_without_creating_extra_rules(self):
        self.run_lua('''
            flush(); local count=#rules
            for n=1,40 do emit("config.reloaded"); emit("window.open") end
            flush(); assert(#rules==count and empty_count()==1)
        ''')

    def test_disconnected_reserved_monitor_recreates_spare_on_connected_monitor(self):
        self.run_lua('''
            flush(); local old=spatial.add("internal"); flush()
            table.remove(monitors,2); workspace(old).monitor=nil
            emit("monitor.removed"); flush()
            assert(workspace(tonumber(spatial.list())).monitor==active)
            assert(workspace(2).windows==2 and #actions==0)
        ''', dual=True)

    def test_explicit_remove_still_moves_windows_to_neighbor(self):
        self.run_lua('''
            flush(); local neighbor=tonumber(spatial.list())
            assert(spatial.remove(2)==neighbor); flush()
            assert(workspace(neighbor).windows==2 and not workspace(2))
            assert(actions[1].kind=="move" and actions[2].kind=="move")
            assert(actions[3].kind=="focus" and empty_count()==1)
        ''')

    def test_no_monitor_does_not_create_or_move_anything(self):
        self.run_lua('''
            active=nil; flush()
            assert(spatial.add()==0 and spatial.cleanup()==0 and #actions==0)
        ''')
