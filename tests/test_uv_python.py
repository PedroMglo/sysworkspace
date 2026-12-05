"""Declared uv selectors stay separate from metadata, credentials and projects."""

import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import tooling
import workstation as ws
from workstation_core import catalog, drift, tool_state


def manifest():
    return dict(
        vscode_extensions=[dict(id="publisher.extension", version="1.0")],
        npm_packages=[],
        uv_tools=[
            dict(name="example", version="1.2", registry="pypi", python="3.13"),
            dict(name="other", version="2.0", registry="pypi"),
        ],
    )


class UVPythonTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        self.directory = self.home / ".local/share/uv/tools/example"
        self.directory.mkdir(parents=True)
        self.receipt = self.directory / "uv-receipt.toml"
        self.receipt.write_text(
            '[tool]\nrequirements=[{name="example"}]\npython="/PRIVATE_VALUE/python"\n'
        )
        (self.directory / "lib/python3.13/site-packages").mkdir(parents=True)
        self.config = self.directory / "pyvenv.cfg"

    def test_numeric_python_is_an_explicit_install_option_in_locked_and_unlocked_plans(
        self,
    ):
        for locked in (False, True):
            commands = tooling.plan(manifest(), ["uv"], locked=locked, only=["example"])
            self.assertEqual(
                commands,
                [
                    ["uv", "python", "install", "3.13"],
                    [
                        "uv",
                        "tool",
                        "install",
                        "--python",
                        "3.13",
                        "example==1.2" if locked else "example",
                    ]
                ],
            )
        self.assertEqual(
            tooling.plan(manifest(), ["uv"], only=["other"]),
            [["uv", "tool", "install", "other"]],
        )

    def test_paths_options_untyped_and_conflicting_requests_are_rejected(self):
        for value in (
            "/usr/bin/python3.13",
            "--python=3.13",
            "cpython@3.13",
            "3.13;command",
            "3.13\n",
            None,
            True,
            3.13,
        ):
            data = manifest()
            data["uv_tools"][0]["python"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                tooling.plan(data, ["uv"])
        data = manifest()
        data["uv_tools"].append(
            dict(name="Example", version="1.2", registry="pypi", python="3.12")
        )
        with self.assertRaises(ValueError):
            tool_state.python_requests(data)
        for rows in (None, [None], "invalid"):
            with self.assertRaises(ValueError):
                tool_state.python_requests(dict(uv_tools=rows))

    def test_bad_request_blocks_apply_before_any_process(self):
        path = self.home / "manifest.json"
        data = manifest()
        data["uv_tools"][-1]["python"] = "/PRIVATE_VALUE/python"
        path.write_text(json.dumps(data))
        with (
            patch.object(tooling, "MANIFEST", path),
            patch.object(tooling.subprocess, "run") as run,
            self.assertRaises(ValueError),
        ):
            tooling.main(["apply", "--kind", "uv"])
        run.assert_not_called()

    def test_public_version_metadata_omits_paths_options_and_receipt_python(self):
        self.config.write_text(
            "home = /PRIVATE_VALUE/python\nversion_info = 3.13.14\nindex = PRIVATE_VALUE\n"
        )
        with (
            patch.object(
                tooling,
                "distributions",
                return_value=[dict(name="example", version="1.2")],
            ),
            patch.object(
                tooling.subprocess,
                "run",
                side_effect=AssertionError("No interpreter/application"),
            ),
        ):
            observed = tool_state.uv(self.home)
        self.assertEqual(
            observed,
            dict(
                example=dict(version="1.2", registry="pypi", python_version="3.13.14")
            ),
        )
        self.assertNotIn("PRIVATE", json.dumps(observed))
        self.assertNotIn("python", observed["example"])

    def test_absent_ambiguous_or_invalid_metadata_does_not_remove_known_tool(self):
        for text in (
            None,
            "version_info = invalid\n",
            "version = 3.13.14\nversion_info = 3.14.8\n",
        ):
            if self.config.exists():
                self.config.unlink()
            if text is not None:
                self.config.write_text(text)
            with patch.object(
                tooling,
                "distributions",
                return_value=[dict(name="example", version="1.2")],
            ):
                self.assertEqual(
                    tool_state.uv(self.home),
                    dict(example=dict(version="1.2", registry="pypi")),
                )

    def test_python_metadata_reader_refuses_links_fifo_and_bounds_before_open(self):
        private = self.home / "private"
        private.write_text("PRIVATE_VALUE")
        for kind in ("link", "fifo", "large"):
            if os.path.lexists(self.config):
                self.config.unlink()
            if kind == "link":
                self.config.symlink_to(private)
            elif kind == "fifo":
                os.mkfifo(self.config)
            else:
                self.config.write_bytes(b"x" * 65537)
            with (
                self.subTest(kind=kind),
                patch.object(
                    tool_state.os, "open", side_effect=AssertionError("No file open")
                ),
            ):
                self.assertIsNone(tool_state.uv_python(self.home, self.directory))
        self.assertEqual(private.read_text(), "PRIVATE_VALUE")

    def test_capture_keeps_declared_request_without_promoting_resolved_version(self):
        self.config.write_text("version_info = 3.14.8\n")
        with (
            patch.object(
                tooling,
                "distributions",
                return_value=[dict(name="example", version="1.2")],
            ),
            patch.object(tooling.subprocess, "run", side_effect=FileNotFoundError),
        ):
            result = tooling.capture(self.home, uv_python={"example": "3.13"})
            undecided = tooling.capture(self.home)
        self.assertEqual(
            result["uv_tools"],
            [dict(name="example", version="1.2", registry="pypi", python="3.13")],
        )
        self.assertEqual(
            undecided["uv_tools"],
            [dict(name="example", version="1.2", registry="pypi")],
        )
        self.assertNotIn("PRIVATE", json.dumps(result))
        self.assertNotIn("python_version", result["uv_tools"][0])

    def test_capture_cli_preserves_requests_already_declared_in_manifest(self):
        self.config.write_text("version_info = 3.13.14\n")
        path = self.home / "manifest.json"
        path.write_text(json.dumps(manifest()))
        with (
            patch.object(tooling, "MANIFEST", path),
            patch.object(Path, "home", return_value=self.home),
            patch.object(
                tooling,
                "distributions",
                return_value=[dict(name="example", version="1.2")],
            ),
            patch.object(tooling.subprocess, "run", side_effect=FileNotFoundError),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(tooling.main(["capture", "--write"]), 0)
        self.assertEqual(
            json.loads(path.read_text())["uv_tools"],
            [dict(name="example", version="1.2", registry="pypi", python="3.13")],
        )

    def test_drift_distinguishes_matching_changed_and_unknown_python_from_absent_package(
        self,
    ):
        for version, status in [
            ("3.13.14", "ok"),
            ("3.14.8", "drift"),
            (None, "unknown"),
        ]:
            row = dict(version="1.8.0", registry="pypi")
            if version:
                row["python_version"] = version
            with (
                patch.object(
                    tool_state, "observe", return_value={"ms-fabric-cli": row}
                ),
                patch.object(
                    ws.subprocess,
                    "run",
                    side_effect=AssertionError("No other native query"),
                ),
            ):
                result = drift.collect(
                    ws, self.home, "portable", component="tool:uv:ms-fabric-cli"
                )
            (item,) = result["resources"]
            self.assertEqual(item["status"], status)
            self.assertEqual(item["comparison_scope"], "uv-python-selector")
            self.assertEqual(item["current"]["version"], "1.8.0")
        with patch.object(tool_state, "observe", return_value={}):
            (item,) = drift.collect(
                ws, self.home, "portable", component="tool:uv:ms-fabric-cli"
            )["resources"]
        self.assertEqual(item["status"], "drift")

    def test_catalog_rejects_bad_python_metadata_without_any_native_inspection(self):
        read = catalog.read

        def changed(root, name):
            data = read(root, name)
            if name == "tooling":
                data["uv_tools"][-1]["python"] = "/PRIVATE_VALUE/python"
            return data

        with (
            patch.object(catalog, "read", changed),
            patch.object(ws.subprocess, "run", side_effect=AssertionError("No query")),
        ):
            with self.assertRaises(ValueError):
                catalog.build()


class ToolSelectionTests(unittest.TestCase):
    def test_selection_is_exact_and_does_not_change_input_or_other_kinds(self):
        data = manifest()
        original = json.dumps(data, sort_keys=True)
        self.assertEqual(
            tooling.plan(data, ["vscode"], only=["publisher.extension"]),
            [["code", "--install-extension", "publisher.extension"]],
        )
        self.assertEqual(json.dumps(data, sort_keys=True), original)
        for kinds, only in [(["uv"], ["unknown"]), (["uv", "vscode"], ["example"])]:
            with self.assertRaises(ValueError):
                tooling.plan(data, kinds, only=only)
        data["uv_tools"][0]["registry"] = "manual"
        with self.assertRaises(ValueError):
            tooling.plan(data, ["uv"], only=["example"])

    def test_central_plan_propagates_kind_selection_and_locked_without_execution(self):
        for action in ("plan", "apply"):
            with (
                patch.object(ws.subprocess, "run") as run,
                contextlib.redirect_stdout(io.StringIO()) as out,
            ):
                self.assertEqual(
                    ws.main(
                        [
                            action,
                            "--layer",
                            "tooling",
                            "--tool-kind",
                            "uv",
                            "--tool",
                            "ms-fabric-cli",
                            "--locked",
                            "--json",
                        ]
                    ),
                    0,
                )
            run.assert_not_called()
            data = json.loads(out.getvalue())
            (command,) = data["commands"]
            self.assertFalse(data["execute"])
            self.assertEqual(
                command[-5:], ["--kind", "uv", "--tool", "ms-fabric-cli", "--locked"]
            )

    def test_bad_selection_scope_is_rejected_before_managers_or_capture(self):
        for args in [
            ["plan", "--layer", "home", "--tool-kind", "uv", "--tool", "example"],
            ["plan", "--layer", "tooling", "--tool", "example"],
            ["capture", "--layer", "tooling", "--tool-kind", "uv", "--tool", "example"],
            ["plan", "--layer", "home", "--locked"],
        ]:
            with (
                patch.object(ws.subprocess, "run") as run,
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit),
            ):
                ws.main(args)
            run.assert_not_called()
        with (
            patch.object(tooling.subprocess, "run") as run,
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit),
        ):
            tooling.main(["capture", "--kind", "uv", "--tool", "example", "--write"])
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
