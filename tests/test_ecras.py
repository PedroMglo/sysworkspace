"""Testes da CLI ecras com hyprctl e notify-send simulados (não toca nos ecrãs reais)."""
from repo_sources import source as repo_source
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader

sys.dont_write_bytecode = True
SCRIPT = repo_source('.local/bin/ecras')


def load():
    loader = SourceFileLoader("ecras", str(SCRIPT))
    module = module_from_spec(spec_from_loader("ecras", loader))
    loader.exec_module(module)
    return module


ESTADO = {
    "modo": "auto", "efetivo": "auto", "tampa": "aberta", "interno": "eDP-1", "painel": True,
    "externos_ligados": ["DP-8"], "indisponiveis": ["HDMI-A-1 (card0)"],
    "monitores": [
        {"nome": "eDP-1", "descricao": "Samsung", "rotulo": "Portátil", "papel": "interno",
         "modo": "2880x1800@60", "refresh": 60, "refresh_disponiveis": [60], "refresh_escolhido": False},
        {"nome": "DP-8", "descricao": "AOC", "rotulo": "AOC", "papel": "externo",
         "modo": "3440x1440@240", "refresh": 240, "refresh_disponiveis": [240, 120, 60],
         "refresh_escolhido": False},
    ],
}


class FakeHypr:
    def __init__(self, answer="manter"):
        self.calls = []
        self.answer = answer

    def run(self, cmd, **kw):
        if cmd[:2] == ["hyprctl", "repl"]:
            self.calls.append(cmd[2])
            out = json.dumps(ESTADO) if "estado" in cmd[2] else "ok"
            return SimpleNamespace(returncode=0, stdout=out, stderr="")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    def popen(self, cmd, **kw):
        """notify-send --wait: devolve a resposta, ou expira (answer=None) e depois devolve só o id."""
        answer, calls = self.answer, {"n": 0}

        def communicate(timeout=None):
            calls["n"] += 1
            if answer is None and calls["n"] == 1:
                raise subprocess.TimeoutExpired(cmd, timeout)
            return ("42\n" if answer is None else f"42\n{answer}\n"), ""
        return SimpleNamespace(communicate=communicate, kill=lambda: None)


class Cli(unittest.TestCase):
    def setUp(self):
        self.m = load()

    def run_cli(self, argv, answer="manter"):
        fake = FakeHypr(answer)
        out = io.StringIO()
        with patch.object(self.m.subprocess, "run", fake.run), \
                patch.object(self.m.subprocess, "Popen", fake.popen), \
                patch.object(self.m.time, "sleep"), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = self.m.main(argv)
        return code, fake.calls, out.getvalue()

    def test_status_mentions_unusable_hdmi(self):
        code, _, out = self.run_cli([])
        self.assertEqual(code, 0)
        self.assertIn("240, 120, 60 Hz", out)
        self.assertIn("HDMI-A-1 (card0)", out)

    def test_mode_kept_when_confirmed(self):
        code, calls, _ = self.run_cli(["espelho"])
        self.assertEqual(code, 0)
        self.assertEqual(calls[1:], ['return ecras.modo("espelho")'])

    def test_mode_reverts_without_answer(self):
        code, calls, _ = self.run_cli(["interno"], answer=None)
        self.assertEqual(code, 3)
        self.assertEqual(calls[1:], ['return ecras.modo("interno")', 'return ecras.modo("auto")'])

    def test_mode_reverts_on_revert_button(self):
        code, calls, _ = self.run_cli(["externo"], answer="reverter")
        self.assertEqual(code, 3)
        self.assertEqual(calls[-1], 'return ecras.modo("auto")')

    def test_auto_needs_no_confirmation(self):
        ESTADO["modo"] = "externo"
        try:
            code, calls, _ = self.run_cli(["auto"], answer=None)
        finally:
            ESTADO["modo"] = "auto"
        self.assertEqual(code, 0)
        self.assertEqual(calls[1:], ['return ecras.modo("auto")'])

    def test_refresh_targets_external_and_reverts_to_base(self):
        code, calls, _ = self.run_cli(["refresh", "120"], answer=None)
        self.assertEqual(code, 3)
        self.assertEqual(calls[1:], ['return ecras.refresh("DP-8", 120.0)', 'return ecras.refresh("DP-8", 0)'])

    def test_usage_on_unknown_command(self):
        code, calls, _ = self.run_cli(["qualquer"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
