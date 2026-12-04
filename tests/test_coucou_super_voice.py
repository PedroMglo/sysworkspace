"""Run the real Lua routing with a fake compositor, without opening a mic."""
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'domains/desktop/home/.config/hypr/conf/coucou-voice.lua'


@unittest.skipUnless(shutil.which('lua'), 'Lua is not installed')
class CoucouSuperVoiceTests(unittest.TestCase):
    def run_lua(self, scenario):
        harness = r'''
local binds, events, sent = {}, {}, {}
hl = { dsp = { exec_cmd = function(cmd) return cmd end } }
hl.on = function(event, callback) events[event] = callback end
hl.bind = function(key, callback, opts) binds[key] = { callback = callback, opts = opts } end
hl.dispatch = function(cmd) sent[#sent + 1] = cmd end
'''
        helper = r'''
local function key(code, state) events["input.keyboard.key"](code, 0, state) end
local function release(code)
    key(code, 0)
    binds[code == 133 and "SUPER + SUPER_L" or "SUPER + SUPER_R"].callback()
end
'''
        result = subprocess.run(['lua', '-'], input=harness + SOURCE.read_text() + helper + scenario,
                                text=True, capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_both_super_keys_toggle_only_once_per_release(self):
        self.run_lua('''
key(133, 1); key(133, 1); release(133)
assert(#sent == 1 and sent[1] == "@HOME@/.local/bin/coucou --voice-session")
release(133); assert(#sent == 1)
key(134, 1); release(134); assert(#sent == 2)
assert(binds["SUPER + SUPER_L"].opts.release)
assert(not binds["SUPER + SUPER_L"].opts.locked)
''')

    def test_shortcuts_and_modifiers_do_not_open_the_microphone(self):
        self.run_lua('''
key(133, 1); key(36, 1); key(36, 0); release(133)
key(37, 1); key(133, 1); key(37, 0); release(133)
key(133, 1); key(50, 1); key(50, 0); release(133)
key(133, 1); key(134, 1); release(134); release(133)
assert(#sent == 0)
key(133, 1); release(133); assert(#sent == 1)
''')

    def test_typing_and_mouse_gestures_are_preserved(self):
        self.run_lua('''
key(38, 1); key(38, 0); assert(#sent == 0)
for _, name in ipairs({"mouse:272", "mouse:273", "mouse_up", "mouse_down"}) do
    key(133, 1); binds[name].callback(); release(133)
    local opts = binds[name].opts
    assert(opts.non_consuming and opts.transparent and opts.ignore_mods)
end
assert(#sent == 0)
''')


if __name__ == '__main__':
    unittest.main()
