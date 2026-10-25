"""Testes do gerador da cábula (domains/desktop/home/.local/bin/atalhos) sobre a configuração do repositório."""
from repo_sources import source as repo_source
import contextlib
import io
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = repo_source('.local/bin/atalhos')
CONFIG = ROOT / "domains/desktop/home/.config/hypr"


def load():
    loader = SourceFileLoader("atalhos", str(SCRIPT))
    module = module_from_spec(spec_from_loader("atalhos", loader))
    loader.exec_module(module)
    return module


class RepoConfig(unittest.TestCase):
    def setUp(self):
        self.m = load()

    def test_every_bind_is_documented(self):
        binds, problems = self.m.parse(CONFIG)
        self.assertEqual(problems, [])
        self.assertGreater(len(binds), 80)

    def test_portable_profile_is_documented(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp)
            for src in CONFIG.rglob("*.lua"):
                dst = config / src.relative_to(CONFIG)
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(src.read_bytes())
            portable = ROOT / "domains/hardware/profiles/portable/home/.config/hypr"
            for src in portable.rglob("*.lua"):
                (config / src.relative_to(portable)).write_bytes(src.read_bytes())
            _, problems = self.m.parse(config)
            self.assertEqual(problems, [])

    def test_key_labels(self):
        self.assertEqual(self.m.key_label("SUPER + code:10"), "Super+1")
        self.assertEqual(self.m.key_label("SUPER + SHIFT + code:20"), "Super+Shift+'")
        self.assertEqual(self.m.key_label("SUPER + mouse_down"), "Super+roda ↓")
        self.assertEqual(self.m.key_label("SUPER + ALT + Prior"), "Super+Alt+PgUp")
        self.assertEqual(self.m.key_label("SUPER + q"), "Super+Q")

    def test_cheatsheet_shape(self):
        binds, _ = self.m.parse(CONFIG)
        sheet = self.m.cheatsheet(binds)
        self.assertEqual(sheet["provider"], "hyprland-local")
        for cat, entries in sheet["binds"].items():
            self.assertTrue(entries, cat)
            for e in entries:
                self.assertTrue(e["key"] and e["desc"], e)
        keys = [e["key"] for e in sheet["binds"]["Workspaces"]]
        self.assertIn("Super+1…0", keys)
        self.assertNotIn("Super+5", keys)
        self.assertNotIn("function()", json.dumps(sheet))

    def test_documented_regeneration_command_runs_from_canonical_checkout(self):
        markdown = self.m.markdown({"binds": {}})
        command = markdown.split("```sh\n", 1)[1].split("\n```", 1)[0]
        args = shlex.split(command)
        redirect = args.index(">")
        result = subprocess.run([sys.executable, "-I", *args[1:redirect]], cwd=ROOT,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((ROOT / args[1]).resolve(), SCRIPT.resolve())
        self.assertEqual((ROOT / args[args.index("--config") + 1]).resolve(), CONFIG.resolve())
        self.assertIn("# Atalhos deste ambiente", result.stdout)
        self.assertIn("## Workspaces", result.stdout)


class Detection(unittest.TestCase):
    def setUp(self):
        self.m = load()
        self.tmp = tempfile.TemporaryDirectory()
        self.config = Path(self.tmp.name)
        (self.config / "conf").mkdir()
        (self.config / "hyprland.lua").write_text('require("conf.binds")\n-- require("conf.velho")\n')

    def tearDown(self):
        self.tmp.cleanup()

    def problems(self, body):
        (self.config / "conf/binds.lua").write_text(body)
        return self.m.parse(self.config)

    def test_flags_multiline_missing_description_duplicates_and_uncategorised(self):
        binds, problems = self.problems("\n".join([
            'hl.bind("SUPER + X", a, { description = "fora" })',
            "-- ── Teste ──",
            'hl.bind("SUPER + T", function()',
            "end, { description = \"multi\" })",
            'hl.bind("SUPER + Y", hl.dsp.exec_cmd("y"))',
            'hl.bind("SUPER + Z", hl.dsp.exec_cmd("z (a)"), { description = "um \\"z\\"" })',
            'hl.bind("Z + SUPER", b, { description = "repetido" })',
            '-- hl.bind("SUPER + W", comentado)',
        ]))
        text = "\n".join(problems)
        self.assertIn("SUPER + X fora de uma categoria", text)
        self.assertIn("SUPER + T ocupa várias linhas", text)
        self.assertIn("SUPER + Y sem description", text)
        self.assertIn("Z + SUPER repete conf/binds.lua:6", text)
        self.assertNotIn("SUPER + W", text)
        self.assertIn('um "z"', [b["desc"] for b in binds])

    def test_subgroups_and_table_entries(self):
        binds, problems = self.problems("\n".join([
            "-- ── Janelas ──────",
            'hl.bind("SUPER + Q", a, { description = "Fechar" })',
            "-- · Rato",
            "extra = {",
            '    hl.bind("ALT + left", b, { description = "Antes" }),',
            "}",
        ]))
        self.assertEqual(problems, [])
        self.assertEqual([(b["category"], b["subgroup"]) for b in binds], [("Janelas", None), ("Janelas", "Rato")])

    def test_main_writes_sheet_and_opens_modal(self):
        self.problems('-- ── A ──\nhl.bind("SUPER + Q", a, { description = "Fechar" })\n')
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": self.tmp.name}), \
                patch.object(self.m.subprocess, "call", return_value=0) as call:
            self.assertEqual(self.m.main(["--config", str(self.config)]), 0)
        sheet = json.loads((self.config / "dms/cheatsheets/hyprland-local.json").read_text())
        self.assertEqual(sheet["binds"]["A"], [{"key": "Super+Q", "desc": "Fechar"}])
        self.assertEqual(call.call_args[0][0][-1], "hyprland-local")

    def test_verify_exit_code(self):
        self.problems('hl.bind("SUPER + Q", a)\n')
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.m.main(["--config", str(self.config), "--verificar"]), 1)


if __name__ == "__main__":
    unittest.main()
