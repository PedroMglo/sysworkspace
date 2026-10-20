"""Testes do screenrec com systemd, slurp, vainfo, hyprctl e sysfs simulados (não grava nada)."""
from repo_sources import source as repo_source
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
SCRIPT = repo_source('.local/bin/screenrec')

MONITORS = [
    {"name": "eDP-1", "x": 0, "y": 270, "width": 2880, "height": 1800, "scale": 2.0, "transform": 0, "focused": True},
    {"name": "DP-8", "x": 1440, "y": 0, "width": 3440, "height": 1440, "scale": 1.0, "transform": 0, "focused": False},
]
VAINFO_H264 = """vainfo: Driver version: Mesa Gallium driver
      VAProfileH264Main               :\tVAEntrypointVLD
      VAProfileH264High               :\tVAEntrypointEncSlice
      VAProfileAV1Profile0            :\tVAEntrypointEncSlice
"""
VAINFO_AV1 = """      VAProfileH264High               :\tVAEntrypointVLD
      VAProfileAV1Profile0            :\tVAEntrypointEncSlice
"""


def load():
    loader = SourceFileLoader("screenrec", str(SCRIPT))
    module = module_from_spec(spec_from_loader("screenrec", loader))
    loader.exec_module(module)
    return module


def ok(stdout="", rc=0, stderr=""):
    return SimpleNamespace(returncode=rc, stdout=stdout, stderr=stderr)


class FakeSys:
    """systemd do utilizador com uma unidade screenrec.service."""

    def __init__(self, vainfo=VAINFO_H264, slurp=None, falha_wf=False, pactl="alsa_output.pci.analog"):
        self.calls = []
        self.notes = []
        self.unit = {"ActiveState": "inactive", "InvocationID": "", "MainPID": "0"}
        self.vainfo = vainfo
        self.slurp = slurp
        self.falha_wf = falha_wf
        self.pactl = pactl
        self.journal = "failed to create display: No such file or directory\n"
        self.inv = 0

    def run(self, cmd, timeout=10):
        self.calls.append(list(cmd))
        name = cmd[0]
        if name == "notify-send":
            self.notes.append(cmd)
            return ok("abrir\n" if "-A" in cmd else "")
        if name == "systemctl" and cmd[2] == "show":
            return ok("".join(f"{k}={v}\n" for k, v in self.unit.items()))
        if name == "systemctl" and cmd[2] == "stop":
            self.unit = {"ActiveState": "inactive", "InvocationID": "", "MainPID": "0"}
            return ok()
        if name == "systemd-run":
            if "_aviso" in cmd:
                return ok()
            self.inv += 1
            self.unit = {"ActiveState": "failed" if self.falha_wf else "active",
                         "InvocationID": f"inv{self.inv}", "MainPID": "4242"}
            return ok()
        if name == "hyprctl":
            return ok(json.dumps(MONITORS))
        if name == "vainfo":
            return ok(self.vainfo)
        if name == "slurp":
            return ok(self.slurp or "", rc=0 if self.slurp else 1)
        if name == "pactl":
            return ok(self.pactl + "\n") if self.pactl else ok(rc=1)
        if name == "xdg-user-dir":
            return ok(os.environ["HOME"] + "/Vídeos\n")
        if name == "journalctl":
            return ok(self.journal)
        if name == "gdbus":
            return ok("()\n")
        return ok(rc=127)

    def runs(self):
        return [c for c in self.calls if c[0] == "systemd-run" and "_aviso" not in c]


class ScreenrecTests(unittest.TestCase):
    def setUp(self):
        self.mod = load()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        env = {"HOME": str(self.root / "home"), "XDG_RUNTIME_DIR": str(self.root / "run"),
               "XDG_STATE_HOME": str(self.root / "state"), "WAYLAND_DISPLAY": "wayland-1",
               "AQ_DRM_DEVICES": "/dev/dri/card1"}
        self.env = patch.dict(os.environ, env)
        self.env.start()
        for k in ("SCREENREC_CODEC", "SERVICE_RESULT", "INVOCATION_ID", "SCREENREC_FICHEIRO"):
            os.environ.pop(k, None)
        (self.root / "home").mkdir()
        self.mod.SYS_DRM = self.sysfs(amd=True, nvidia=True)
        self.lancados = []
        self.mod.lancar = self.lancados.append
        self.tools = {"wf-recorder", "slurp", "vainfo", "uwsm"}
        for target, attr, fake in ((self.mod.time, "sleep", lambda s: None),
                                   (self.mod.shutil, "which", lambda t: f"/usr/bin/{t}" if t in self.tools else None)):
            p = patch.object(target, attr, fake)
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def sysfs(self, amd, nvidia, base="sys"):
        drm = self.root / base / "class/drm"
        drm.mkdir(parents=True)
        for name, card, vendor, present in (("renderD128", "card0", "0x10de", nvidia),
                                            ("renderD129", "card1", "0x1002", amd)):
            if not present:
                continue
            dev = self.root / base / f"devices/{vendor}"
            dev.mkdir(parents=True)
            (dev / "vendor").write_text(vendor + "\n")
            for n in (name, card):
                (drm / n).mkdir()
                (drm / n / "device").symlink_to(dev)
        return drm

    def use(self, fake):
        self.mod.run = fake.run
        return fake

    def state(self):
        return json.loads((self.root / "run/screenrec/state.json").read_text())

    # ── codificador ──

    def test_codec_h264_on_integrated_gpu_never_nvidia(self):
        self.use(FakeSys())
        c = self.mod.escolher_codec()
        self.assertEqual(c["codec"], "h264_vaapi")
        self.assertEqual(c["args"], ["-c", "h264_vaapi", "-d", "/dev/dri/renderD129",
                                    "-p", "rc_mode=CQP", "-p", "qp=18"])
        self.assertEqual(c["disponiveis"], ["h264_vaapi", "av1_vaapi", "libx264"])

    def test_codec_av1_then_libx264_with_420(self):
        self.use(FakeSys(vainfo=VAINFO_AV1))
        c = self.mod.escolher_codec()
        self.assertEqual(c["codec"], "av1_vaapi")
        self.assertIn("mesa-va-drivers-freeworld", c["motivo"])
        self.use(FakeSys(vainfo=""))
        c = self.mod.escolher_codec()
        self.assertEqual(c["args"], ["-c", "libx264", "-x", "yuv420p", "-p", "crf=18"])

    def test_codec_only_nvidia_or_no_vainfo_uses_software(self):
        self.mod.SYS_DRM = self.sysfs(amd=False, nvidia=True, base="sys-nv")
        fake = self.use(FakeSys())
        c = self.mod.escolher_codec()
        self.assertEqual(c["codec"], "libx264")
        self.assertEqual(c["motivo"], "sem GPU integrada")
        self.assertFalse([x for x in fake.calls if x[0] == "vainfo"])

    def test_codec_override(self):
        self.use(FakeSys(vainfo=VAINFO_AV1))
        with patch.dict(os.environ, {"SCREENREC_CODEC": "libx264"}):
            self.assertEqual(self.mod.escolher_codec()["codec"], "libx264")
        with patch.dict(os.environ, {"SCREENREC_CODEC": "h264_vaapi"}):
            c = self.mod.escolher_codec()
            self.assertEqual(c["codec"], "av1_vaapi")
            self.assertIn("indisponível", c["motivo"])

    # ── alvo ──

    def test_click_on_scaled_output_records_whole_output(self):
        self.use(FakeSys(slurp="eDP-1 0 270 1440 900\n"))
        self.assertEqual(self.mod.escolher()["args"], ["-o", "eDP-1"])
        self.use(FakeSys(slurp="DP-8 2000 300 6 3\n"))
        self.assertEqual(self.mod.escolher()["args"], ["-o", "DP-8"])

    def test_drag_records_even_area_and_escape_cancels(self):
        self.use(FakeSys(slurp="DP-8 1500 10 801 333\n"))
        a = self.mod.escolher()
        self.assertEqual(a["args"], ["-g", "1500,10 800x332"])
        self.assertEqual(a["monitor"], "DP-8")
        fake = self.use(FakeSys(slurp=None))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.mod.start(), 0)
        self.assertFalse(fake.runs())

    # ── start / stop ──

    def test_start_runs_transient_unit_and_records_state(self):
        fake = self.use(FakeSys())
        self.assertEqual(self.mod.start(ecra=True), 0)
        [cmd] = fake.runs()
        self.assertIn("--unit=screenrec.service", cmd)
        for prop in ("KillSignal=SIGINT", "StandardError=journal", "PartOf=graphical-session.target"):
            self.assertIn(prop, cmd)
        self.assertIn(f"ExecStopPost={self.mod.SELF} _terminou", cmd)
        wf = cmd[cmd.index("--") + 1:]
        out = self.root / "home/Vídeos/Gravações"
        self.assertEqual(wf[:6], ["wf-recorder", "-o", "eDP-1", "-r", "30", "-f"])
        self.assertTrue(wf[6].startswith(str(out)))
        self.assertEqual(wf[7:], ["-c", "h264_vaapi", "-d", "/dev/dri/renderD129",
                                 "-p", "rc_mode=CQP", "-p", "qp=18"])
        self.assertIn(f"SCREENREC_FICHEIRO={wf[6]}", cmd)
        st = self.state()
        self.assertEqual((st["gravando"], st["invocacao"], st["codec"]), (True, "inv1", "h264_vaapi"))
        self.assertEqual(fake.notes[-1][-2], "A gravar…")
        s = self.mod.status()
        self.assertTrue(s["gravando"])
        self.assertEqual(s["alvo"], "ecrã eDP-1")

    def test_start_twice_does_not_start_second_recording(self):
        fake = self.use(FakeSys())
        self.mod.start(ecra=True)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.mod.start(ecra=True), 0)
        self.assertEqual(len(fake.runs()), 1)

    def test_start_failure_reported_without_state(self):
        fake = self.use(FakeSys(falha_wf=True))
        self.assertEqual(self.mod.start(ecra=True), 1)
        self.assertEqual(len(fake.runs()), 1)
        self.assertFalse(self.state().get("gravando"))

    def test_start_refuses_while_another_start_holds_lock(self):
        fake = self.use(FakeSys())
        with self.mod.locked(0) as got:
            self.assertTrue(got)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(self.mod.start(ecra=True), 1)
        self.assertFalse(fake.runs())

    def test_missing_wf_recorder(self):
        self.tools.discard("wf-recorder")
        fake = self.use(FakeSys())
        self.assertEqual(self.mod.start(ecra=True), 1)
        self.assertEqual(fake.notes[-1][-2], "wf-recorder não está instalado")

    def test_sound_uses_default_sink_monitor_or_falls_back(self):
        fake = self.use(FakeSys())
        self.mod.start(ecra=True, som=True)
        self.assertEqual(fake.runs()[0][-1], "--audio=alsa_output.pci.analog.monitor")
        self.assertTrue(self.state()["som"])
        self.mod.stop()
        fake = self.use(FakeSys(pactl=""))
        self.mod.start(ecra=True, som=True)
        self.assertFalse(any(a.startswith("--audio") for a in fake.runs()[0]))
        self.assertEqual(fake.notes[0][-2], "Sem som")
        self.assertFalse(self.state()["som"])

    def test_stop_and_toggle(self):
        fake = self.use(FakeSys())
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(self.mod.stop(), 0)
        self.assertIn("não há gravação", out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()):
            self.mod.main(["toggle"])
        self.assertEqual(len(fake.runs()), 0)  # slurp cancelado
        fake.slurp = "eDP-1 0 270 1440 900"
        self.mod.main(["toggle"])
        self.assertEqual(len(fake.runs()), 1)
        self.mod.main(["toggle"])
        self.assertIn(["systemctl", "--user", "stop", "screenrec.service"], fake.calls)

    # ── estado ──

    def test_status_cleans_stale_state(self):
        self.use(FakeSys())
        self.mod.write_state({"gravando": True, "invocacao": "velha", "inicio": 1})
        self.assertFalse(self.mod.status()["gravando"])
        self.assertEqual(self.state(), {"gravando": False})

    def test_status_reports_unknown_recording_when_state_lost(self):
        fake = self.use(FakeSys())
        fake.unit = {"ActiveState": "active", "InvocationID": "x", "MainPID": "9"}
        s = self.mod.status()
        self.assertTrue(s["gravando"])
        self.assertIn("desconhecido", s["alvo"])

    # ── fim ──

    def end(self, result, size, inv="inv1", **extra):
        out = self.root / "home/rec.mp4"
        if size is not None:
            out.write_bytes(b"x" * size)
        env = {"SERVICE_RESULT": result, "INVOCATION_ID": inv, "SCREENREC_FICHEIRO": str(out),
               "SCREENREC_ALVO": "ecrã eDP-1", "SCREENREC_INICIO": "1000", **extra}
        with patch.dict(os.environ, env):
            self.assertEqual(self.mod.terminou(), 0)
        return out

    def test_end_success_saves_last_and_spawns_actionable_notice(self):
        fake = self.use(FakeSys())
        self.mod.write_state({"gravando": True, "invocacao": "inv1"})
        out = self.end("success", 2048)
        self.assertEqual(self.state(), {"gravando": False})
        last = json.loads((self.root / "state/screenrec/ultima.json").read_text())
        self.assertEqual((last["ficheiro"], last["bytes"]), (str(out), 2048))
        [aviso] = [c for c in fake.calls if "_aviso" in c]
        self.assertIn("RuntimeMaxSec=600", aviso)
        self.assertEqual(aviso[-3:-1], ["_aviso", str(out)])
        self.assertFalse(fake.notes)

    def test_end_failure_notifies_reason_and_removes_empty_file(self):
        fake = self.use(FakeSys())
        out = self.end("exit-code", 0, EXIT_STATUS="1")
        self.assertFalse(out.exists())
        [note] = fake.notes
        self.assertIn("critical", note)
        self.assertEqual(note[-2], "A gravação falhou")
        self.assertIn("código 1", note[-1])
        self.assertIn("failed to create display", note[-1])
        self.assertIn(["journalctl", "--user", "_SYSTEMD_INVOCATION_ID=inv1", "-o", "cat", "--no-pager", "-n", "3"],
                      fake.calls)
        self.assertFalse((self.root / "state/screenrec/ultima.json").exists())

    def test_end_of_other_invocation_keeps_new_state(self):
        self.use(FakeSys())
        self.mod.write_state({"gravando": True, "invocacao": "inv2"})
        self.end("success", 10, inv="inv1")
        self.assertTrue(self.state()["gravando"])

    def test_notice_actions(self):
        fake = self.use(FakeSys())
        p = self.root / "home/a b.mp4"
        p.write_bytes(b"1")
        self.mod.aviso(str(p), "0:04")
        self.assertEqual(self.lancados, [["xdg-open", str(p)]])
        self.mod.run = lambda cmd, timeout=10: (fake.calls.append(cmd), ok("pasta\n"))[1]
        self.mod.aviso(str(p), "0:04")
        gdbus = [c for c in fake.calls if c[0] == "gdbus"][0]
        self.assertIn(f"['{p.as_uri()}']", gdbus)

    def test_status_json_cli(self):
        self.use(FakeSys())
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.mod.main(["status", "--json"])
        self.assertEqual(json.loads(out.getvalue()), {"gravando": False, "a_parar": False, "ultima": None})


if __name__ == "__main__":
    unittest.main()
