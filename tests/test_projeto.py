"""Testes do comando projeto com systemd, WezTerm e Hyprland simulados (não abre janelas)."""
from repo_sources import source as repo_source
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = repo_source('.local/bin/projeto')
EXEMPLO = repo_source('.config/projetos.example.toml')


def load():
    loader = SourceFileLoader("projeto", str(SCRIPT))
    module = module_from_spec(spec_from_loader("projeto", loader))
    loader.exec_module(module)
    return module


def ok(stdout="", rc=0, stderr=""):
    return subprocess.CompletedProcess([], rc, stdout, stderr)


class Base(unittest.TestCase):
    def setUp(self):
        self.m = load()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t = Path(self.tmp.name)
        env = patch.dict(os.environ, {"XDG_STATE_HOME": str(self.t / "state"), "XDG_CONFIG_HOME": str(self.t / "cfg"),
                                      "XDG_RUNTIME_DIR": str(self.t / "run")})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("PROJETOS_CONFIG", None)

    def config(self, texto):
        p = self.t / "projetos.toml"
        p.write_text(texto)
        return p

    def projeto(self, **extra):
        pasta = self.t / "proj"
        pasta.mkdir(exist_ok=True)
        raw = {"nome": "proj", "dir": str(pasta), **extra}
        return self.m._projeto(raw, {}, 1)


class Config(Base):
    def test_example_is_valid_and_its_docs_exist(self):
        projetos = self.m.carregar(EXEMPLO)
        self.assertTrue(projetos)
        repo = self.m.achar(projetos, "sysworkspace")
        for rotulo, _ in self.m.alvos(repo):
            if "://" not in rotulo:
                self.assertTrue((ROOT / rotulo).exists(), rotulo)
        self.assertTrue(repo["acoes"]["git"]["terminal"])

    def test_full_project(self):
        p = self.m.carregar(self.config('''
[geral]
editor = "zed"
[[projeto]]
nome = "app"
dir = "~/x"
docs = ["README.md", "https://exemplo.pt"]
servicos = ["http://localhost:8080"]
unidades = ["app.service", "sistema:cockpit.socket"]
[projeto.acoes]
testes = "pytest"
deploy = { cmd = "make deploy", terminal = true }
[[projeto]]
nome = "b"
dir = "/srv/b"
editor = false
'''))
        a, b = p
        self.assertEqual(a["dir"], Path.home() / "x")
        self.assertEqual(a["editor"], "zed")
        self.assertEqual(b["editor"], "")
        self.assertEqual(a["unidades"], [{"nome": "app.service", "escopo": "user"},
                                         {"nome": "cockpit.socket", "escopo": "sistema"}])
        self.assertEqual(a["acoes"], {"testes": {"cmd": "pytest", "terminal": False},
                                      "deploy": {"cmd": "make deploy", "terminal": True}})
        self.assertEqual(self.m.alvos(a), [("README.md", str(Path.home() / "x/README.md")),
                                           ("https://exemplo.pt", "https://exemplo.pt"),
                                           ("http://localhost:8080", "http://localhost:8080")])

    def test_invalid_configs_are_rejected_with_a_reason(self):
        casos = {
            '[[projeto]]\nnome = "a"\ndir = "/a"\ncor = 1\n': "chave desconhecida cor",
            '[[projeto]]\nnome = "../a"\ndir = "/a"\n': '"nome" em falta ou inválido',
            '[[projeto]]\nnome = "a"\n': '"dir" em falta',
            '[[projeto]]\nnome = "a"\ndir = "rel"\n': "absoluto",
            '[[projeto]]\nnome = "a"\ndir = "/a"\nunidades = ["x y.service"]\n': 'unidade "x y.service"',
            '[[projeto]]\nnome = "a"\ndir = "/a"\nunidades = ["app"]\n': 'unidade "app"',
            '[[projeto]]\nnome = "a"\ndir = "/a"\nservicos = ["localhost:80"]\n': "URL http(s)",
            '[[projeto]]\nnome = "a"\ndir = "/a"\ndocs = "README"\n': '"docs" tem de ser uma lista',
            '[[projeto]]\nnome = "a"\ndir = "/a"\neditor = 1\n': '"editor"',
            '[[projeto]]\nnome = "a"\ndir = "/a"\n[projeto.acoes]\nx = { cmd = "y", bg = 1 }\n': 'ação "x"',
            '[[projeto]]\nnome = "a"\ndir = "/a"\n[projeto.acoes]\nx = ""\n': 'ação "x"',
            '[[projeto]]\nnome = "a"\ndir = "/a"\n[[projeto]]\nnome = "a"\ndir = "/b"\n': "nome repetido",
            '[geral]\neditor = "x"\ntema = 1\n': "[geral]",
            '[projetos]\n': "secção desconhecida",
            'nome = \n': "projetos.toml",
        }
        for texto, erro in casos.items():
            with self.subTest(erro=erro), self.assertRaises(self.m.ErroConfig) as cm:
                self.m.carregar(self.config(texto))
            self.assertIn(erro, str(cm.exception))
        with self.assertRaisesRegex(self.m.ErroConfig, "projeto init"):
            self.m.carregar(self.t / "nao-existe.toml")

    def test_lista_json_reports_config_errors_for_the_launcher(self):
        os.environ["PROJETOS_CONFIG"] = str(self.config("[[projeto]]\n"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(self.m.main(["lista", "--json"]), 2)
        d = json.loads(out.getvalue())
        self.assertEqual(d["projetos"], [])
        self.assertIn("nome", d["erro"])

    def test_lista_json(self):
        pasta = self.t / "p"
        pasta.mkdir()
        os.environ["PROJETOS_CONFIG"] = str(self.config(
            f'[[projeto]]\nnome = "p"\ndir = "{pasta}"\nunidades = ["a.service"]\n[projeto.acoes]\nt = "true"\n'))
        respostas = {"systemctl": ok("ActiveState=active\nSubState=running\nLoadState=loaded\n"
                                     "ActiveEnterTimestamp=@1700000000\n")}
        out = io.StringIO()
        with patch.object(self.m, "run", side_effect=lambda cmd, **kw: respostas.get(cmd[0], ok(rc=1))), \
                contextlib.redirect_stdout(out):
            self.assertEqual(self.m.main(["lista", "--json"]), 0)
        p = json.loads(out.getvalue())["projetos"][0]
        self.assertTrue(p["existe"])
        self.assertIsNone(p["sessao"])
        self.assertEqual(p["unidades"][0]["ativo"], "active")
        self.assertEqual(p["unidades"][0]["desde"], 1700000000)
        self.assertEqual(p["acoes"], [{"nome": "t", "cmd": "true", "terminal": False, "ultima": None}])


class Acoes(Base):
    def test_unit_name_is_safe(self):
        self.assertEqual(self.m.unit_name("a.b", "x y"), "projeto-a_b-x_y.service")

    def test_comando_uses_login_shell_and_direnv(self):
        p = self.projeto()
        with patch.dict(os.environ, {"SHELL": "/usr/bin/zsh"}):
            self.assertEqual(self.m.comando(p, "make"), ["/usr/bin/zsh", "-lc", "make"])
        with patch.dict(os.environ, {"SHELL": "/usr/bin/fish"}):
            self.assertEqual(self.m.comando(p, "make"), ["/bin/sh", "-c", "make"])
        (p["dir"] / ".envrc").write_text("export A=1\n")
        with patch.dict(os.environ, {"SHELL": "/bin/bash"}), patch.object(self.m.shutil, "which", return_value="/x"):
            self.assertEqual(self.m.comando(p, "make"),
                             ["direnv", "exec", str(p["dir"]), "/bin/bash", "-lc", "make"])

    def test_executar_writes_log_and_result(self):
        p = self.projeto(acoes={"t": "pwd; echo ola; echo erro >&2; exit 3"})
        with patch.dict(os.environ, {"SHELL": "/bin/sh"}):
            rc, res = self.m.executar(p, "t", eco=False)
        self.assertEqual(rc, 3)
        log = Path(res["log"]).read_text()
        self.assertIn(f"{p['dir']}\nola\nerro", log)
        guardado = json.loads((self.t / "state/projetos/proj/t.json").read_text())
        self.assertEqual(guardado["rc"], 3)
        self.assertEqual(self.m.ultima("proj", "t")["log"], res["log"])
        self.assertEqual(self.m.resumo(res["log"]), f"{p['dir']}\nola\nerro")

    def test_resumo_skips_progress_lines(self):
        log = self.t / "x.log"
        log.write_text("$ pytest\n# /p\n\n....s..F\n=====\nFAILED test_a\n1 failed\n")
        self.assertEqual(self.m.resumo(log), "FAILED test_a\n1 failed")

    def test_background_action_starts_unit_and_refuses_duplicates(self):
        p = self.projeto(acoes={"t": "make"})
        chamadas = []

        def fake(cmd, **kw):
            chamadas.append(cmd)
            return ok(rc=1 if cmd[:3] == ["systemctl", "--user", "is-active"] and len(chamadas) == 1 else 0)
        with patch.object(self.m, "run", side_effect=fake):
            self.assertEqual(self.m.cmd_acao(p, "t", False, False, False), 0)
            self.assertEqual(self.m.cmd_acao(p, "t", False, False, False), 1)
        sr = chamadas[1]
        self.assertEqual(sr[0], "systemd-run")
        self.assertIn("--unit=projeto-proj-t.service", sr)
        self.assertIn(f"--working-directory={p['dir']}", sr)
        self.assertEqual(sr[-3:], ["_executar", "proj", "t"])
        self.assertEqual(chamadas[-1][0], "notify-send")
        self.assertIn("Já está a correr.", chamadas[-1])
        self.assertEqual(sum(c[0] == "systemd-run" for c in chamadas), 1)

    def test_terminal_action_and_errors(self):
        p = self.projeto(acoes={"g": {"cmd": "lazygit", "terminal": True}})
        with patch.object(self.m, "wezterm") as wz, patch.object(self.m, "run", return_value=ok()) as run:
            self.assertEqual(self.m.cmd_acao(p, "g", False, False, False), 0)
            wz.assert_called_once_with(self.m.SELF, "acao", "proj", "g", "--aqui", "--pausa", cwd=p["dir"])
            self.assertEqual(self.m.cmd_acao(p, "nada", False, False, False), 1)
            self.assertIn("ação desconhecida", run.call_args.args[0][-1])


class Sessoes(Base):
    def test_sessoes_maps_workspaces_to_live_gui_processes(self):
        base = self.t / "run/wezterm"
        base.mkdir(parents=True)
        vivo = os.getpid()
        for nome in (f"gui-sock-{vivo}", "gui-sock-999999999", "gui-sock-x", "sock"):
            (base / nome).touch()
        panes = [{"workspace": "default"}, {"workspace": "proj"}, {"workspace": "proj"}]
        with patch.object(self.m, "run", return_value=ok(json.dumps(panes))) as run:
            self.assertEqual(self.m.sessoes(), {"default": vivo, "proj": vivo})
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.kwargs["env"]["WEZTERM_UNIX_SOCKET"], str(base / f"gui-sock-{vivo}"))

    def test_terminal_focuses_existing_session_or_opens_one(self):
        p = self.projeto()
        with patch.object(self.m, "sessoes", return_value={"proj": 42}), \
                patch.object(self.m, "focar", return_value=True) as focar, patch.object(self.m, "wezterm") as wz:
            self.assertEqual(self.m.cmd_terminal(p, False), 0)
        focar.assert_called_once_with(42)
        wz.assert_not_called()
        with patch.object(self.m, "sessoes", return_value={"proj": 42}), \
                patch.object(self.m, "focar", return_value=False), patch.object(self.m, "zoxide"), \
                patch.object(self.m, "wezterm") as wz:
            self.assertEqual(self.m.cmd_terminal(p, False), 0)
        wz.assert_called_once_with(cwd=p["dir"], workspace="proj")

    def test_focar_detects_missing_window(self):
        with patch.object(self.m, "run", return_value=ok("window not found")):
            self.assertFalse(self.m.focar(1))
        with patch.object(self.m, "run", return_value=ok("ok")) as run:
            self.assertTrue(self.m.focar(7))
        self.assertEqual(run.call_args.args[0][-1], 'hl.dsp.focus({ window = "pid:7" })')


class Escolher(Base):
    def test_entradas(self):
        p = self.projeto(editor=False, docs=["README.md"], unidades=["a.service"], acoes={"t": "make"})
        rot = [r for _, r, _ in self.m.entradas([p])]
        self.assertEqual(rot, ["proj › shell aqui", "proj › sessão WezTerm", "proj › abrir README.md",
                               "proj › estado e logs", "proj › ação t   (make)"])
        argv = {r: a for _, r, a in self.m.entradas([p])}
        self.assertEqual(argv["proj › ação t   (make)"], ["acao", "proj", "t", "--aqui", "--pausa"])
        com_editor = self.projeto(editor="code")
        self.assertIn("proj › editor", [r for _, r, _ in self.m.entradas([com_editor])])

    def test_init_adds_folders_from_projects(self):
        home = self.t / "home"
        (home / ".config").mkdir(parents=True)
        (home / ".config/projetos.example.toml").write_text(EXEMPLO.read_text())
        for d in ("app", "notas", "sysworkspace", ".cache", "com espaço"):
            (home / "_projects" / d).mkdir(parents=True)
        (home / "_projects/ficheiro.txt").touch()
        (home / "_projects/notas/00_README.md").touch()
        out = io.StringIO()
        with patch.object(self.m, "HOME", home), contextlib.redirect_stdout(out):
            self.assertEqual(self.m.cmd_init(), 0)
            self.assertEqual(self.m.cmd_init(), 1)
        nomes = [p["nome"] for p in self.m.carregar(self.t / "cfg/projetos.toml")]
        self.assertEqual(nomes, ["sysworkspace", "app", "notas"])
        projetos = self.m.carregar(self.t / "cfg/projetos.toml")
        self.assertEqual(self.m.achar(projetos, "notas")["docs"], ["00_README.md"])
        self.assertEqual(self.m.achar(projetos, "app")["docs"], [])
        self.assertIn("3 projetos", out.getvalue())


if __name__ == "__main__":
    unittest.main()
