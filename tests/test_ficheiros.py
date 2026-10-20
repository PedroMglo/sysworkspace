"""Testes do helper ficheiros (ações do Dolphin) e dos menus; sem janelas nem notificações reais."""
from repo_sources import source as repo_source
import configparser
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import xml.dom.minidom

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = repo_source('.local/bin/ficheiros')
MENUS = ROOT / "domains/storage/home/.local/share/kio/servicemenus"
XBEL = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE xbel>
<xbel xmlns:bookmark="http://www.freedesktop.org/standards/desktop-bookmarks">
 <bookmark href="file:///casa">
  <title>Home</title>
 </bookmark>
 <bookmark href="remote:/">
  <title>Network</title>
 </bookmark>
</xbel>
"""


def load():
    loader = SourceFileLoader("ficheiros", str(SCRIPT))
    module = module_from_spec(spec_from_loader("ficheiros", loader))
    loader.exec_module(module)
    return module


def xattr_ok(pasta):
    try:
        os.setxattr(pasta, "user.teste", b"1")
        return True
    except OSError:
        return False


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t = Path(self.tmp.name)
        self.home = self.t / "home"
        self.home.mkdir()
        env = patch.dict(os.environ, {"HOME": str(self.home)})
        env.start()
        self.addCleanup(env.stop)
        self.m = load()
        self.avisos = []
        notificar = patch.object(self.m, "notificar", side_effect=lambda *a, **k: self.avisos.append(a) or "1")
        notificar.start()
        self.addCleanup(notificar.stop)


class Nomes(Base):
    def test_livre_nunca_reutiliza_um_nome(self):
        self.assertEqual(self.m.livre(self.t, "foto", ".png"), self.t / "foto.png")
        (self.t / "foto.png").touch()
        (self.t / "foto (2).png").touch()
        self.assertEqual(self.m.livre(self.t, "foto", ".png"), self.t / "foto (3).png")

    def test_ordem_natural_pelo_nome(self):
        nomes = ["doc10.pdf", "doc2.pdf", "doc.pdf", "Doc1.pdf"]
        ordenados = sorted((self.t / n for n in nomes), key=self.m.chave_natural)
        self.assertEqual([p.name for p in ordenados], ["doc.pdf", "Doc1.pdf", "doc2.pdf", "doc10.pdf"])

    def test_produzir_so_da_o_nome_final_no_fim(self):
        alvo = self.t / "saida.txt"
        feito = self.m.produzir(alvo, lambda t: ["sh", "-c", f"echo ok > '{t}'"])
        self.assertEqual(feito, alvo)
        self.assertEqual(alvo.read_text(), "ok\n")
        self.assertEqual(sorted(p.name for p in self.t.iterdir()), ["home", "saida.txt"])

    def test_produzir_em_falha_nao_deixa_restos(self):
        with self.assertRaises(self.m.Falha) as erro:
            self.m.produzir(self.t / "x.txt", lambda t: ["sh", "-c", f"echo meio > '{t}'; echo partiu >&2; exit 3"])
        self.assertIn("partiu", str(erro.exception))
        self.assertEqual([p.name for p in self.t.iterdir()], ["home"])

    def test_produzir_nao_substitui_ficheiro_criado_entretanto(self):
        alvo = self.t / "r.txt"
        feito = self.m.produzir(alvo, lambda t: ["sh", "-c", f"echo novo > '{t}'; echo outro > '{alvo}'"])
        self.assertEqual(feito, self.t / "r (2).txt")
        self.assertEqual(alvo.read_text(), "outro\n")

    def test_conversao_salta_quem_ja_esta_no_formato(self):
        acao = self.m.por_ficheiro("", ".png", lambda s, t: ["cp", str(s), str(t)], {".png"})
        (self.t / "a.png").write_text("a")
        (self.t / "b.jpg").write_text("b")
        resumo, feitos = acao([self.t / "a.png"])
        self.assertEqual(feitos, [])
        self.assertIn("nada criado", resumo)
        resumo, feitos = acao([self.t / "a.png", self.t / "b.jpg"])
        self.assertEqual(feitos, [self.t / "b.png"])
        self.assertIn("1 já no formato", resumo)


class Acoes(Base):
    def test_acao_desconhecida_e_ficheiro_inexistente(self):
        with self.assertRaises(SystemExit):
            self.m.correr_acao("nao-existe", [str(self.t)])
        self.assertEqual(self.m.correr_acao("checksum", [str(self.t / "falta")]), 1)
        self.assertIn("impossível", self.avisos[-1][0])

    def test_falha_chega_como_notificacao_critica(self):
        (self.t / "a.pdf").write_text("%PDF")
        with patch.object(self.m.shutil, "which", return_value="/usr/bin/pdfunite"):
            self.assertEqual(self.m.correr_acao("pdf-juntar", ["file://" + str(self.t / "a.pdf")]), 1)
        titulo, corpo, _, urgencia, _ = self.avisos[-1]
        self.assertIn("falhou", titulo)
        self.assertIn("dois PDFs", corpo)
        self.assertEqual(urgencia, "critical")

    @unittest.skipUnless(shutil.which("jq"), "sem jq")
    def test_json_so_reescreve_se_for_valido(self):
        bom, mau = self.t / "bom.json", self.t / "mau.json"
        bom.write_text('{"b":1,"a":[1]}')
        bom.chmod(0o600)
        mau.write_text("{partido")
        resumo, feitos = self.m.json_formatar([bom])
        self.assertEqual(json.loads(bom.read_text()), {"b": 1, "a": [1]})
        self.assertTrue(bom.read_text().startswith('{\n  "b": 1'))
        self.assertEqual(bom.stat().st_mode & 0o777, 0o600)
        self.assertEqual(feitos, [bom])
        self.assertEqual(self.m.json_formatar([bom])[1], [])
        with self.assertRaises(self.m.Falha):
            self.m.json_formatar([mau])
        self.assertEqual(mau.read_text(), "{partido")
        self.assertEqual(sorted(p.name for p in self.t.iterdir()), ["bom.json", "home", "mau.json"])

    @unittest.skipUnless(shutil.which("magick"), "sem ImageMagick")
    def test_conversao_de_imagem_real(self):
        origem = self.t / "foto.png"
        subprocess.run(["magick", "-size", "64x48", "xc:red", str(origem)], check=True)
        antes = origem.read_bytes()
        self.assertEqual(self.m.correr_acao("img-webp", [str(origem)]), 0)
        self.assertEqual(origem.read_bytes(), antes)
        info = subprocess.run(["magick", "identify", "-format", "%m %wx%h", str(self.t / "foto.webp")],
                              capture_output=True, text=True, check=True).stdout
        self.assertEqual(info, "WEBP 64x48")

    def test_executar_usa_o_interpretador_sem_mudar_permissoes(self):
        script = self.t / "s.py"
        script.write_text("#!/usr/bin/env python3\nprint(1)\n")
        script.chmod(0o644)
        with patch.object(self.m.subprocess, "Popen") as popen:
            self.m.executar_terminal([script])
        self.assertEqual(popen.call_args[0][0], ["abrir-terminal", "-e", "/usr/bin/env", "python3", str(script)])
        self.assertEqual(popen.call_args[1]["cwd"], self.t)
        self.assertEqual(script.stat().st_mode & 0o777, 0o644)
        dados = self.t / "dados.bin"
        dados.write_bytes(b"\x00\x01")
        with self.assertRaises(self.m.Falha):
            self.m.executar_terminal([dados])

    def test_projeto_so_abre_pastas_da_lista(self):
        raiz = self.t / "app"
        (raiz / "src").mkdir(parents=True)
        lista = json.dumps({"projetos": [{"nome": "app", "dir": str(raiz)}]})
        with patch.object(self.m, "run", return_value=subprocess.CompletedProcess([], 0, lista, "")), \
                patch.object(self.m.subprocess, "Popen") as popen:
            self.m.abrir_projeto([raiz / "src"])
            self.assertEqual(popen.call_args[0][0], ["projeto", "abrir", "app"])
            with self.assertRaises(self.m.Falha):
                self.m.abrir_projeto([self.t])


class Menus(Base):
    def menus(self):
        result = {}
        for path in sorted(MENUS.glob("*.desktop")):
            parser = configparser.ConfigParser(interpolation=None)
            parser.optionxform = str
            parser.read(path)
            result[path] = parser
        return result

    def test_menus_e_acoes_coincidem(self):
        usadas = set()
        for path, menu in self.menus().items():
            self.assertTrue(path.name.startswith("ficheiros-"), path)
            self.assertTrue(os.access(path, os.X_OK), f"{path.name}: o KIO ignora menus não executáveis")
            entrada = menu["Desktop Entry"]
            self.assertEqual(entrada["Type"], "Service")
            self.assertTrue(entrada["MimeType"].endswith(";"))
            declaradas = [a for a in entrada["Actions"].split(";") if a]
            grupos = [g.removeprefix("Desktop Action ") for g in menu.sections() if g.startswith("Desktop Action ")]
            self.assertEqual(declaradas, grupos, path.name)
            for acao in declaradas:
                seccao = menu[f"Desktop Action {acao}"]
                self.assertEqual(seccao["Exec"], f"ficheiros acao {acao} %F")
                self.assertEqual(seccao["Name"], self.m.ACOES[acao][0])
                usadas.add(acao)
        self.assertEqual(usadas, set(self.m.ACOES), "ações sem menu ou menus sem ação")

    def test_menus_registados_no_manifesto_como_executaveis(self):
        manifesto = {e["target"]: e for e in json.loads((ROOT / "manifests/files.json").read_text())["files"]}
        for path in MENUS.glob("*.desktop"):
            entrada = manifesto[".local/share/kio/servicemenus/" + path.name]
            self.assertEqual(entrada["mode"], "0o755")

    def test_template_matugen_nao_confunde_o_dms(self):
        # O DMS corta o config.toml no primeiro "[config]"/"[templates]" literal (strings.Index).
        texto = (repo_source('.config/matugen/config.toml')).read_text()
        for marca in ("[config]", "[templates]"):
            inicio = texto.index(marca)
            self.assertTrue(inicio == 0 or texto[inicio - 1] == "\n", marca)
            self.assertEqual(texto[inicio:].split("\n", 1)[0], marca)
        self.assertLess(texto.index("[config]"), texto.index("[templates]"))
        self.assertIn("konsole.colorscheme", texto)


class Preparar(Base):
    def setUp(self):
        super().setUp()
        self.locais = self.home / ".local/share/user-places.xbel"
        self.locais.parent.mkdir(parents=True)
        self.locais.write_text(XBEL)
        if not xattr_ok(self.t):
            self.skipTest("sistema de ficheiros sem xattr de utilizador")

    def preparar(self):
        with patch("builtins.print"):
            return self.m.preparar()

    def test_vista_e_locais_uma_so_vez(self):
        self.assertEqual(self.preparar(), 0)
        vista = os.getxattr(self.m.VISTA_GLOBAL, self.m.VISTA_ATTR).decode()
        self.assertIn("ViewMode=1", vista)
        texto = self.locais.read_text()
        xml.dom.minidom.parseString(texto)
        self.assertLess(texto.index("Projetos"), texto.index('href="remote:/"'))
        self.assertIn(f'href="file://{self.home}/_projects"', texto)
        self.assertIn('href="sftp://storage-cloud/srv/cloud"', texto)
        self.preparar()
        self.assertEqual(self.locais.read_text(), texto)

    def test_nao_estraga_a_vista_escolhida_no_dolphin(self):
        self.m.VISTA_GLOBAL.mkdir(parents=True)
        os.setxattr(self.m.VISTA_GLOBAL, self.m.VISTA_ATTR, b"[Dolphin]\nVersion=4\nViewMode=0\n")
        self.preparar()
        self.assertIn(b"ViewMode=0", os.getxattr(self.m.VISTA_GLOBAL, self.m.VISTA_ATTR))

    def test_sem_locais_do_dolphin_nao_cria_ficheiro(self):
        self.locais.unlink()
        self.preparar()
        self.assertFalse(self.locais.exists())


@unittest.skipUnless(shutil.which("file"), "sem file")
class Escolher(Base):
    def setUp(self):
        super().setUp()
        for patcher in (patch.object(self.m, "MENUS", MENUS),
                        patch.object(self.m.shutil, "which", return_value="/usr/bin/fzf")):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.png = self.t / "foto.png"
        self.png.write_bytes(bytes.fromhex(
            "89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de"
            "0000000c4944415408d763f8ffff3f0005fe02fea7d6a4b20000000049454e44ae426082"))
        self.pdf = self.t / "doc.pdf"
        self.pdf.write_bytes(b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n")
        self.sh = self.t / "correr.sh"
        self.sh.write_text("echo ola\n")

    def test_acoes_seguem_o_tipo_como_no_dolphin(self):
        imagem = self.m.acoes_para([self.png])
        self.assertTrue(imagem[0].startswith("img-"), imagem)
        self.assertEqual(imagem[-2:], ["checksum", "enviar-cloud"], "as genéricas ficam no fim")
        self.assertTrue(all(a.startswith("pdf-") for a in self.m.acoes_para([self.pdf])[:-2]))
        self.assertEqual(self.m.acoes_para([self.png, self.pdf]), ["checksum", "enviar-cloud"])
        self.assertIn("executar-terminal", self.m.acoes_para([self.sh]))
        pasta = self.m.acoes_para([self.t])
        self.assertTrue(pasta and all(self.m.ACOES[a] for a in pasta))
        self.assertNotIn("checksum", pasta)

    def test_sem_fzf_explica_em_vez_de_falhar(self):
        with patch.object(self.m.shutil, "which", return_value=None), \
                patch.object(self.m.subprocess, "run") as correr, patch("sys.stderr"):
            self.assertEqual(self.m.escolher([str(self.png)]), 1)
        correr.assert_not_called()

    def test_sem_acoes_nao_abre_o_fzf(self):
        with patch.object(self.m, "acoes_para", return_value=[]), \
                patch.object(self.m.subprocess, "run") as correr, patch("sys.stderr"):
            self.assertEqual(self.m.escolher([str(self.png)]), 1)
            self.assertEqual(self.m.escolher([str(self.t / "nao-existe")]), 1)
        correr.assert_not_called()

    def test_cancelar_no_fzf_nao_faz_nada(self):
        cancelado = subprocess.CompletedProcess([], 130, stdout="")
        with patch.object(self.m.subprocess, "run", return_value=cancelado), \
                patch.object(self.m, "correr_acao") as acao:
            self.assertEqual(self.m.escolher([str(self.png)]), 0)
        acao.assert_not_called()

    def test_escolha_corre_a_acao_nos_ficheiros(self):
        escolhido = subprocess.CompletedProcess([], 0, stdout="checksum\tSoma\n")
        with patch.object(self.m.subprocess, "run", return_value=escolhido), \
                patch.object(self.m, "correr_acao", return_value=0) as acao:
            self.m.escolher([str(self.png)])
        acao.assert_called_once_with("checksum", [str(self.png)])


class Yazi(unittest.TestCase):
    def test_config_valida_e_usa_o_helper(self):
        import tomllib
        pasta = ROOT / "domains/storage/home/.config/yazi"
        config = tomllib.loads((pasta / "yazi.toml").read_text())
        teclas = tomllib.loads((pasta / "keymap.toml").read_text())
        self.assertEqual(len(config["mgr"]["ratio"]), 3)
        openers = config["opener"]
        for regra in config["open"]["prepend_rules"]:
            for uso in regra["use"]:
                self.assertTrue(uso in openers or uso in {"edit", "open", "reveal", "extract", "play"}, uso)
        comandos = {k["run"] for k in teclas["mgr"]["prepend_keymap"]}
        self.assertIn("shell --block -- ficheiros escolher %s", comandos)
        self.assertIn("escolher", (SCRIPT).read_text())


class Pesquisa(unittest.TestCase):
    HELPER = repo_source('.local/share/kio_filenamesearch/kio-filenamesearch-grep')

    @unittest.skipUnless(shutil.which("rg"), "sem ripgrep")
    def test_procura_conteudo_e_respeita_gitignore(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            (pasta / ".gitignore").write_text("ignorado.txt\n")
            (pasta / "sim.txt").write_text("agulha\n")
            (pasta / "ignorado.txt").write_text("agulha\n")
            (pasta / ".escondido").write_text("Agulha\n")
            subprocess.run(["git", "init", "-q", str(pasta)], check=True)
            r = subprocess.run([str(self.HELPER), "--run", "agulha"], cwd=pasta, capture_output=True, check=True)
            encontrados = sorted(Path(os.fsdecode(p)).name for p in r.stdout.split(b"\0") if p)
            self.assertEqual(encontrados, [".escondido", "sim.txt"])
            self.assertEqual(subprocess.run([str(self.HELPER), "--check"]).returncode, 0)


class Terminal(unittest.TestCase):
    def test_abre_wezterm_na_pasta_e_espera_no_fim_do_comando(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            falso = pasta / "wezterm"
            falso.write_text('#!/bin/sh\nfor a; do printf "%s\\n" "$a"; done\n')
            falso.chmod(0o755)
            env = dict(os.environ, PATH=f"{pasta}:{os.environ['PATH']}")
            script = repo_source('.local/bin/abrir-terminal')
            simples = subprocess.run([str(script)], cwd=pasta, env=env, capture_output=True, text=True).stdout
            self.assertEqual(simples.splitlines(), ["start", "--always-new-process", "--cwd", str(pasta)])
            com = subprocess.run([str(script), "-e", "ls", "-l"], cwd=pasta, env=env, capture_output=True, text=True)
            linhas = com.stdout.splitlines()
            self.assertEqual(linhas[:5], ["start", "--always-new-process", "--cwd", str(pasta), "--"])
            self.assertEqual(linhas[-2:], ["ls", "-l"])
            self.assertTrue(re.search(r"read -r", com.stdout))


if __name__ == "__main__":
    unittest.main()
