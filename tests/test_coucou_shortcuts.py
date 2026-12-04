"""The dictation release fallback never starts capture during ordinary typing."""

from pathlib import Path
import shutil
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
LUA = shutil.which("lua")


@unittest.skipUnless(LUA, "Lua is required for desktop binding checks")
class CoucouShortcuts(unittest.TestCase):
    def test_release_without_modifiers_and_normal_typing(self):
        source = (ROOT / "domains/desktop/home/.config/hypr/conf/binds.lua").read_text()
        section = source[source.index("-- Coucou:"):source.index("-- ── Workspaces")]
        harness = r'''
local binds, events, timers = {}, {}, {}
hl = {
    bind = function(key, callback, options)
        binds[key] = {callback=callback, options=options}
    end,
    dispatch = function(action) events[#events+1] = action end,
    dsp = {global = function(id) return id end},
    timer = function(callback, options)
        assert(options.type == "oneshot" and options.timeout <= 10)
        timers[#timers+1] = callback
        return {}
    end,
}
'''
        checks = r'''
local release = binds.V
assert(release.options.release and release.options.ignore_mods)
assert(release.options.non_consuming and release.options.transparent)
-- Typing V by itself must not start or even signal a capture.
release.callback()
assert(#events == 0 and #timers == 0)
-- Only the press arrives when modifiers are released before V on 0.56.2.
binds["CTRL + ALT + V"].callback()
assert(#events == 1 and events[1]:match(":flowDictate$"))
release.callback()
assert(#events == 1 and #timers == 1)
timers[1]()
assert(#events == 2 and events[2]:match(":flowRelease$"))
-- Duplicate release / subsequent ordinary typing cannot restart capture.
release.callback()
release.callback()
assert(#events == 2 and #timers == 1)
'''
        result = subprocess.run(
            [LUA, "-"], input="coucou_installed = true\n" + harness + section + checks,
            text=True, capture_output=True, timeout=5,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        # Opt-in: without the Coucou voice module no Coucou keys are reserved.
        absent = subprocess.run(
            [LUA, "-"], input="coucou_installed = false\n" + harness + section + "assert(next(binds) == nil)\n",
            text=True, capture_output=True, timeout=5,
        )
        self.assertEqual(absent.returncode, 0, absent.stderr)


if __name__ == "__main__":
    unittest.main()
