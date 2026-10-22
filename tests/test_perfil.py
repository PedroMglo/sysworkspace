"""Testes da CLI perfil com powerprofilesctl, dms e hyprctl simulados (não muda a energia real)."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "home/.local/bin/perfil"
PERFIS_LUA = ROOT / "home/.config/hypr/conf/perfis.lua"


def load():
    loader = SourceFileLoader("perfil", str(SCRIPT))
    module = module_from_spec(spec_from_loader("perfil", loader))
    loader.exec_module(module)
    return module


class FakeSys:
    def __init__(self, energia="balanced", dms_ok=True):
        self.calls = []
        self.energia = energia
        self.dms_ok = dms_ok

    def run(self, cmd, **kw):
        cmd = list(cmd)
        self.calls.append(list(cmd))
        if cmd[:2] == ["powerprofilesctl", "set"]:
            self.energia = cmd[2]
        if cmd[:2] == ["powerprofilesctl", "get"]:
            return SimpleNamespace(returncode=0, stdout=self.energia + "\n", stderr="")
        if cmd[0] == "dms" and not self.dms_ok:
            return SimpleNamespace(returncode=1, stdout="", stderr="No running instances")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    def named(self, prog):
        return [c for c in self.calls if c[0] == prog]


class PerfilTests(unittest.TestCase):
    def setUp(self):
        self.mod = load()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = patch.dict(os.environ, {"XDG_STATE_HOME": self.tmp.name})
        env.start()
        self.addCleanup(env.stop)
        self.fake = FakeSys()
        p = patch.object(self.mod.subprocess, "run", side_effect=self.fake.run)
        p.start()
        self.addCleanup(p.stop)
        self.state = Path(self.tmp.name) / "hypr/perfil"

    def call(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            rc = self.mod.main(list(args))
        return rc, out.getvalue()

    def test_default_state_without_file(self):
        rc, out = self.call("--json")
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertEqual(data["perfil"], "equilibrado")
        self.assertEqual({p["id"] for p in data["perfis"]},
                         {"equilibrado", "autonomia", "desempenho", "apresentacao"})

    def test_autonomia_sets_power_saver_and_reloads(self):
        self.call("autonomia")
        self.assertIn(["powerprofilesctl", "set", "power-saver"], self.fake.calls)
        self.assertIn(["hyprctl", "reload"], self.fake.calls)
        self.assertEqual(self.state.read_text(), "perfil\tautonomia\nanterior\tequilibrado\n")

    def test_same_look_does_not_reload(self):
        self.call("desempenho")
        self.assertIn(["powerprofilesctl", "set", "performance"], self.fake.calls)
        self.assertNotIn(["hyprctl", "reload"], self.fake.calls)

    def test_apresentacao_enables_and_leaving_disables_dnd(self):
        self.call("apresentacao")
        dms = self.fake.named("dms")
        self.assertIn(["dms", "ipc", "call", "notifications", "enableDoNotDisturbIndefinitely"], dms)
        self.assertIn(["dms", "ipc", "call", "inhibit", "enable"], dms)
        self.fake.calls.clear()
        self.call("voltar")
        dms = self.fake.named("dms")
        self.assertIn(["dms", "ipc", "call", "notifications", "disableDoNotDisturb"], dms)
        self.assertIn(["dms", "ipc", "call", "inhibit", "disable"], dms)
        self.assertTrue(self.state.read_text().startswith("perfil\tequilibrado\n"))

    def test_alternar(self):
        self.call("alternar")
        self.assertTrue(self.state.read_text().startswith("perfil\tautonomia\n"))
        self.call("alternar")
        self.assertTrue(self.state.read_text().startswith("perfil\tequilibrado\n"))
        self.call("desempenho")
        self.call("alternar")
        self.assertTrue(self.state.read_text().startswith("perfil\tequilibrado\n"))

    def test_arrancar_reapplies_energy(self):
        self.call("autonomia")
        self.fake.calls.clear()
        self.fake.energia = "balanced"
        self.call("arrancar")
        self.assertEqual(self.fake.calls, [["powerprofilesctl", "set", "power-saver"]])

    def test_arrancar_ends_apresentacao(self):
        self.call("autonomia")
        self.call("apresentacao")
        self.fake.calls.clear()
        self.call("arrancar")
        self.assertTrue(self.state.read_text().startswith("perfil\tautonomia\n"))
        self.assertIn(["powerprofilesctl", "set", "power-saver"], self.fake.calls)
        self.assertIn(["hyprctl", "reload"], self.fake.calls)
        self.assertIn(["dms", "ipc", "call", "notifications", "disableDoNotDisturb"], self.fake.calls)

    def test_arrancar_gives_up_when_dms_absent(self):
        self.call("apresentacao")
        self.fake.dms_ok = False
        self.fake.calls.clear()
        with patch.object(self.mod.time, "sleep"), \
                patch.object(self.mod.time, "monotonic", side_effect=[0, 10, 20, 40, 41, 42]):
            self.call("arrancar")
        self.assertEqual(len(self.fake.named("dms")), 4)
        self.assertTrue(self.state.read_text().startswith("perfil\tapresentacao\n"))

    def test_external_saving_mode_updates_appearance_without_resetting_energy(self):
        self.fake.energia = "power-saver"
        self.assertEqual(self.call("sincronizar")[0], 0)
        self.assertEqual(self.mod.ler()[0], "autonomia")
        self.assertEqual(self.fake.named("powerprofilesctl"), [["powerprofilesctl", "get"]])
        self.assertEqual(self.fake.named("hyprctl"), [["hyprctl", "reload"]])
        self.fake.calls.clear()
        self.call("sincronizar")
        self.assertEqual(self.fake.named("hyprctl"), [])

    def test_external_profiles_are_adopted_in_both_directions(self):
        for energy, expected in [("power-saver", "autonomia"),
                                 ("performance", "desempenho"), ("balanced", "equilibrado")]:
            self.fake.energia = energy
            self.assertEqual(self.call("sincronizar")[0], 0)
            self.assertEqual(self.mod.ler()[0], expected)
        self.assertFalse(any(c[:2] == ["powerprofilesctl", "set"] for c in self.fake.calls))

    def test_balanced_signal_preserves_presentation(self):
        self.call("apresentacao")
        self.fake.calls.clear()
        self.call("sincronizar")
        self.assertEqual(self.mod.ler()[0], "apresentacao")
        self.assertFalse(self.fake.named("dms"))

    def test_unknown_external_profile_does_not_change_desired_state(self):
        self.call("autonomia")
        self.fake.energia = "unknown"
        self.assertEqual(self.call("sincronizar")[0], 1)
        self.assertEqual(self.mod.ler()[0], "autonomia")

    def test_unknown_profile_in_file_falls_back(self):
        self.state.parent.mkdir(parents=True)
        self.state.write_text("perfil\tturbo\nanterior\tautonomia\n")
        rc, out = self.call("--json")
        data = json.loads(out)
        self.assertEqual((data["perfil"], data["anterior"]), ("equilibrado", "autonomia"))

    def test_text_status_warns_about_external_change(self):
        self.call("autonomia")
        self.fake.energia = "performance"
        rc, out = self.call()
        self.assertIn("Autonomia", out)
        self.assertIn("o perfil pede power-saver", out)

    def test_bad_argument(self):
        rc, _ = self.call("turbo")
        self.assertEqual(rc, 2)

    def test_lua_reads_same_state_format(self):
        lua = PERFIS_LUA.read_text()
        self.assertIn('"/hypr/perfil"', lua)
        self.assertIn('match("perfil\\t(%a+)")', lua)
        self.assertIn('atual == "autonomia"', lua)


if __name__ == "__main__":
    unittest.main()
