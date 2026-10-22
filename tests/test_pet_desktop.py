from repo_sources import source as repo_source
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


PATH = repo_source(".local/bin/pet-desktop")
LOADER = importlib.machinery.SourceFileLoader("pet_desktop", str(PATH))
SPEC = importlib.util.spec_from_loader(LOADER.name, LOADER)
desktop = importlib.util.module_from_spec(SPEC)
LOADER.exec_module(desktop)
SESSION_STATE = desktop.session_state

ITEM = {"address": "0x123", "mapped": True, "at": [100, 200], "size": [400, 300],
        "monitor": 0, "workspace": {"id": 1}}


class States:
    def contains(self, state):
        return state in ("showing", "editable")


class Node:
    name = "Test field"
    role = "entry"
    calls = 0

    def get_state_set(self):
        return States()

    def get_role(self):
        return self.role

    def get_name(self):
        return self.name

    def get_child_count(self):
        return 0

    def get_editable_text_iface(self):
        return self

    def set_text_contents(self, _text):
        self.calls += 1
        return True


class DesktopTests(unittest.TestCase):
    def setUp(self):
        ready = patch.object(desktop, "session_state", return_value={"locked": False, "display_powered": True, "ready": True})
        self.state = ready.start()
        self.addCleanup(ready.stop)

    def test_window_requires_exact_live_address(self):
        with patch.object(desktop, "clients", return_value=[ITEM]):
            self.assertEqual(desktop.window("0x123"), ITEM)
            for address in ["0x999", "0x123; touch /tmp/example", "activewindow", ""]:
                with self.assertRaises(ValueError):
                    desktop.window(address)

    def test_pointer_coordinates_are_relative_and_bounded(self):
        self.assertEqual(desktop.point(ITEM, 10, 20), (110, 220))
        for x, y in [(-1, 0), (400, 0), (0, 300)]:
            with self.assertRaises(ValueError):
                desktop.point(ITEM, x, y)

    def test_focus_race_prevents_typing_into_another_window(self):
        args = SimpleNamespace(command="type", window="0x123", text="test")
        with patch.object(desktop, "focus"), patch.object(desktop, "run", return_value='{"address":"0x999"}') as run:
            with self.assertRaisesRegex(ValueError, "not focused"):
                desktop.execute(args)
            self.assertEqual(run.call_args.args[0], ["hyprctl", "-j", "activewindow"])
            self.assertEqual(run.call_count, 1)

    def test_typing_uses_argument_array_without_a_shell(self):
        text = '-M ctrl olá Portugal — literal $(touch /tmp/example) `echo no`'
        args = SimpleNamespace(command="type", window="0x123", text=text)
        with patch.object(desktop, "focus"), patch.object(desktop, "focused"), patch.object(desktop, "run") as run:
            self.assertTrue(desktop.execute(args)["ok"])
            run.assert_called_once_with(["wtype", "--", text])

    def test_screenshot_is_private_and_does_not_replace_files(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "capture.png"
            args = SimpleNamespace(window="0x123", output=str(path))
            png = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 400, 300)
            def capture(command, **_kwargs):
                return '[{"id":0,"activeWorkspace":{"id":1}}]' if command[0] == "hyprctl" else png
            with patch.object(desktop, "window", return_value=ITEM), patch.object(desktop, "run", side_effect=capture):
                result = desktop.screenshot(args)
                self.assertEqual(result["path"], str(path))
                self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
                with self.assertRaises(FileExistsError):
                    desktop.screenshot(args)
                self.assertEqual(path.read_bytes(), png)

    def test_capture_scale_mismatch_cannot_produce_wrong_click_coordinates(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "scaled.png"
            args = SimpleNamespace(window="0x123", output=str(output))
            png = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 800, 600)
            def capture(command, **_kwargs):
                return '[{"id":0,"activeWorkspace":{"id":1}}]' if command[0] == "hyprctl" else png
            with patch.object(desktop, "window", return_value=ITEM), patch.object(desktop, "run", side_effect=capture):
                with self.assertRaisesRegex(ValueError, "scale"):
                    desktop.screenshot(args)
            self.assertFalse(output.exists())

    def test_screenshot_refuses_hidden_workspace_before_capturing(self):
        args = SimpleNamespace(window="0x123", output=None)
        with patch.object(desktop, "window", return_value=ITEM), patch.object(desktop, "run", return_value='[{"id":0,"activeWorkspace":{"id":2}}]') as run:
            with self.assertRaisesRegex(ValueError, "not visible"):
                desktop.screenshot(args)
            self.assertEqual(run.call_count, 1)

    def test_key_releases_even_when_key_down_fails(self):
        args = SimpleNamespace(command="key", window="0x123", modifiers="CTRL", key="a")
        with patch.object(desktop, "focus"), patch.object(desktop, "focused"), patch.object(desktop, "run", side_effect=[OSError("failure"), "ok"]) as run:
            with self.assertRaises(OSError):
                desktop.execute(args)
            self.assertEqual(run.call_count, 2)
            self.assertIn('state = "up"', run.call_args.args[0][-1])

    def test_a11y_stale_name_and_protected_input_do_not_write(self):
        node = Node()
        atspi = SimpleNamespace(Role=SimpleNamespace(PASSWORD_TEXT="password"),
                               StateType=SimpleNamespace(SHOWING="showing", EDITABLE="editable"))
        args = SimpleNamespace(command="fill", pid=123, node="", expected_name="wrong", text="test")
        with patch.object(desktop, "a11y", return_value=(atspi, node)):
            with self.assertRaisesRegex(ValueError, "changed"):
                desktop.accessibility_action(args)
            args.expected_name = node.name
            node.role = "password"
            with self.assertRaisesRegex(ValueError, "Protected"):
                desktop.accessibility_action(args)
            self.assertEqual(node.calls, 0)
            node.role = "entry"
            self.assertTrue(desktop.accessibility_action(args)["ok"])
            self.assertEqual(node.calls, 1)

    def test_editable_state_without_text_interface_fails_without_typing(self):
        node = Node()
        atspi = SimpleNamespace(Role=SimpleNamespace(PASSWORD_TEXT="password"),
                               StateType=SimpleNamespace(SHOWING="showing", EDITABLE="editable"))
        args = SimpleNamespace(command="fill", pid=123, node="", expected_name=node.name, text="test")
        with patch.object(desktop, "a11y", return_value=(atspi, node)), \
                patch.object(node, "get_editable_text_iface", return_value=None), \
                patch.object(desktop, "run") as run:
            with self.assertRaisesRegex(ValueError, "editable-text interface"):
                desktop.accessibility_action(args)
            run.assert_not_called()

    def test_scoped_inspection_keeps_absolute_paths_and_skips_protected_children(self):
        class Tree(Node):
            def __init__(self, name, children=(), role="button"):
                self.name, self.children, self.role = name, children, role
            def get_child_count(self):
                return len(self.children)
            def get_child_at_index(self, index):
                return self.children[index]
            def get_role_name(self):
                return self.role
            def get_action_iface(self):
                return None
        target = Tree("Reviewed window", [Tree("Safe"), Tree("Secret", role="password")])
        app = Tree("Application", [Tree("Other window"), target])
        atspi = SimpleNamespace(Role=SimpleNamespace(PASSWORD_TEXT="password"),
                                StateType=SimpleNamespace(SHOWING="showing", EDITABLE="editable"))
        with patch.object(desktop, "a11y", return_value=(atspi, app)):
            result = desktop.inspect(123, 20, "1")
            self.assertEqual([n["node"] for n in result["nodes"]], ["1", "1.0"])
            self.assertEqual([n["name"] for n in result["nodes"]], ["Reviewed window", "Safe"])
            self.assertFalse(result["truncated"])

    def test_invalid_node_paths_are_rejected(self):
        for path in ["..", "-1", "0/1", "0.2..3", "1;command"]:
            with self.assertRaises(ValueError):
                desktop.node_at(Node(), path)

    def test_native_run_is_bounded_and_not_a_shell(self):
        with patch.object(desktop.subprocess, "run", return_value=SimpleNamespace(stdout="{}")) as run:
            self.assertEqual(json.loads(desktop.run(["hyprctl", "-j", "clients"])), {})
            self.assertEqual(run.call_args.kwargs, {"capture_output": True, "text": True, "timeout": 5, "check": True})

    def test_locked_unknown_and_powered_off_sessions_block_all_gui_commands(self):
        for state in [{"locked": True, "display_powered": True},
                      {"locked": None, "display_powered": True},
                      {"locked": False, "display_powered": False}]:
            self.state.return_value = state
            for command in ["focus", "type", "key", "click", "scroll", "screenshot", "inspect", "press", "fill"]:
                args = SimpleNamespace(command=command)
                with self.subTest(state=state, command=command), patch.object(desktop, "run") as run:
                    with self.assertRaises(ValueError):
                        desktop.execute(args)
                    run.assert_not_called()

    def test_session_state_reads_real_logind_hint_and_power_separately(self):
        for hint, power, ready in [("yes", True, False), ("no", False, False), ("no", True, True)]:
            with self.subTest(hint=hint, power=power):
                answers = ["3", hint, json.dumps([{"dpmsStatus": power, "disabled": False}])]
                with patch.object(desktop, "run", side_effect=answers):
                    state = SESSION_STATE()
                self.assertEqual(state["locked"], hint == "yes")
                self.assertEqual(state["display_powered"], power)
                self.assertEqual(state["ready"], ready)

    def test_missing_bus_does_not_misreport_session_as_unlocked(self):
        with patch.object(desktop, "run", side_effect=OSError("unavailable")):
            self.assertEqual(SESSION_STATE(), {"locked": None, "display_powered": None, "ready": False})


if __name__ == "__main__":
    unittest.main()
