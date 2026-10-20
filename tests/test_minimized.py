"""Exercita a gestão de minimizadas num Hyprland simulado, sem janelas da sessão."""
from repo_sources import source as repo_source
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
LUA = shutil.which('lua')
SETUP = r'''
local wins, actions = {}, {}
local mon = { active_workspace = {id=7} }
local focused
local cursor = {x=10, y=10}
hl = {
    get_active_monitor = function() return mon end,
    get_active_window = function() return focused end,
    get_windows = function() return wins end,
    get_cursor_pos = function() return cursor end,
    dsp = {
        window = {
            move = function(args) return {kind="move", args=args} end,
            pin = function(args) return {kind="pin", args=args} end,
        },
        workspace = { toggle_special = function(n) return {kind="toggle", name=n} end },
        focus = function(args) return {kind="focus", args=args} end,
    },
}
local function win(address, ws, hist)
    local w = {address=address, workspace={name=ws}, focus_history_id=hist,
               mapped=true, hidden=false, at={x=100,y=100}, size={x=400,y=300}}
    wins[#wins+1] = w
    return w
end
hl.dispatch = function(a)
    actions[#actions+1] = a
    if a.kind == "toggle" then
        if mon.active_special_workspace then mon.active_special_workspace = nil
        else mon.active_special_workspace = {name="special:"..a.name} end
    elseif a.kind == "move" then
        for _,w in ipairs(wins) do
            if "address:"..w.address == a.args.window then
                w.workspace = {name=tostring(a.args.workspace)}
            end
        end
    end
end
local M = dofile(arg[1])
'''


@unittest.skipUnless(LUA, 'Lua não instalado; executar também na estação Hyprland')
class Minimized(unittest.TestCase):
    def run_lua(self, body):
        result = subprocess.run(
            [LUA, '-', str(repo_source('.config/hypr/conf/minimized.lua'))],
            input=SETUP + '\n' + body, text=True, capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_window_never_moves_another(self):
        self.run_lua('''
            focused = win("0x1", "2", 0)
            assert(not M.send("0xdead"))
            assert(not M.restore("0xdead"))
            assert(#actions == 0)
        ''')

    def test_minimize_and_restore_are_symmetric(self):
        self.run_lua('''
            focused = win("0x1", "2", 0)
            assert(M.toggle_window())
            assert(focused.workspace.name == "special:minimized")
            mon.active_special_workspace = {name="special:minimized"}
            assert(M.toggle_window())
            assert(focused.workspace.name == "7")
            assert(not mon.active_special_workspace)
            assert(actions[#actions].kind == "focus")
        ''')

    def test_restore_hidden_area_never_opens_it(self):
        self.run_lua('''
            win("0x1", "special:minimized", 1)
            assert(M.restore("0x1"))
            for _,a in ipairs(actions) do assert(a.kind ~= "toggle") end
        ''')

    def test_restore_is_explicit_and_targets_current_monitor(self):
        self.run_lua('''
            focused = win("0x1", "2", 0)
            local other = win("0x2", "special:minimized", 1)
            assert(M.restore("0x2"))
            assert(focused.workspace.name == "2")
            assert(other.workspace.name == "7")
            assert(actions[1].args.window == "address:0x2")
        ''')

    def test_restore_all_preserves_normal_windows(self):
        self.run_lua('''
            local one = win("0x1", "special:minimized", 3)
            local two = win("0x2", "special:minimized", 1)
            local normal = win("0x3", "4", 0)
            mon.active_special_workspace = {name="special:minimized"}
            assert(M.restore_all())
            assert(one.workspace.name == "7" and two.workspace.name == "7")
            assert(normal.workspace.name == "4")
            assert(not mon.active_special_workspace)
            assert(actions[#actions].args.window == "address:0x2")
        ''')

    def test_last_uses_focus_history_and_explicit_target(self):
        self.run_lua('''
            local one = win("0x1", "special:minimized", 3)
            local two = win("0x2", "special:minimized", 1)
            assert(M.restore_last())
            assert(two.workspace.name == "7")
            assert(one.workspace.name == "special:minimized")
            assert(M.restore("0x1", 9))
            assert(one.workspace.name == "9")
        ''')

    def test_invalid_target_and_normal_window_are_unchanged(self):
        self.run_lua('''
            win("0x1", "special:minimized", 3)
            focused = win("0x2", "2", 0)
            assert(not M.restore("0x1", -2))
            assert(not M.restore("0x2"))
            mon.active_workspace = nil
            assert(not M.restore_all())
            assert(#actions == 0)
        ''')

    def test_pinned_window_is_unpinned_before_minimize(self):
        self.run_lua('''
            focused = win("0x1", "2", 0)
            focused.pinned = true
            assert(M.send())
            assert(actions[1].kind == "pin")
            assert(actions[2].kind == "move")
        ''')

    def test_overview_changes_escape_ownership(self):
        self.run_lua('''
            local called = false
            M.sync_escape = function() called = true end
            M.set_overview(true)
            assert(M.overview_open and called)
            M.set_overview(false)
            assert(not M.overview_open)
        ''')

    def test_outside_click_hides_but_inside_and_titlebar_do_not(self):
        self.run_lua('''
            win("0x1", "special:minimized", 0)
            mon.active_special_workspace = {name="special:minimized"}
            cursor = {x=150, y=150}
            assert(not M.hide_outside())
            cursor = {x=150, y=75}
            assert(not M.hide_outside())
            cursor = {x=10, y=10}
            M.overview_open = true
            assert(not M.hide_outside())
            M.overview_open = false
            assert(M.hide_outside())
            assert(not mon.active_special_workspace)
        ''')
