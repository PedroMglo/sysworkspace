"""Testes do desktop-doctor com /proc, /sys, HOME e comandos simulados (nada do sistema real)."""
from repo_sources import source as repo_source
import contextlib
import io
import json
import os
import shutil
import subprocess
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader

sys.dont_write_bytecode = True
SCRIPT = repo_source('.local/bin/desktop-doctor')


def load():
    loader = SourceFileLoader("desktop_doctor", str(SCRIPT))
    module = module_from_spec(spec_from_loader("desktop_doctor", loader))
    loader.exec_module(module)
    return module


RPM = "\n".join([
    "hyprland 0.56.2-3.fc44", "aquamarine 0.15.1-1.fc44", "quickshell 0.3.2-1.fc44", "dms 1.6.3-1.fc44",
    "package openlogi is not installed",
])
JOURNAL = "\n".join(json.dumps(e) for e in [
    {"MESSAGE": "Two services allocated 12", "_SYSTEMD_USER_UNIT": "init.scope"},
    {"MESSAGE": "Two services allocated 13", "_SYSTEMD_USER_UNIT": "init.scope"},
])


class FakeSystem:
    """Árvore /proc + /sys + HOME num diretório temporário e respostas dos comandos."""

    def __init__(self, root):
        self.root = Path(root)
        self.proc, self.sys, self.home = self.root / "proc", self.root / "sys", self.root / "home"
        self.bin = self.root / "bin"
        for d in (self.proc, self.sys, self.home, self.bin):
            d.mkdir()
        (self.proc / "stat").write_text("cpu  100 0 100 800 0 0 0 0 0 0\nbtime 1000000\n")
        (self.proc / "self").mkdir()
        (self.proc / "self/mountinfo").write_text("1 0 0:1 / / rw - btrfs /dev/nvme0n1p3 rw,compress=zstd:3\n")
        self.os_release = self.root / "os-release"
        self.os_release.write_text('PRETTY_NAME="Fedora Linux 44"\n')
        self.units = {}
        self.cmd = {
            "rpm -q": (0, RPM),
            "hyprctl version -j": (0, json.dumps({"version": "0.56.2", "tag": "v0.56.2"})),
            "hyprctl configerrors -j": (0, '[""]'),
            "hyprctl monitors -j": (0, json.dumps([{"name": "eDP-1", "width": 2880, "height": 1800,
                                                     "refreshRate": 60.0, "scale": 2.0, "vrr": False}])),
            "hyprctl clients -j": (0, json.dumps([{"class": "wezterm", "title": "segredo", "workspace": {"name": "1"}}])),
            "hyprctl workspaces -j": (0, json.dumps([{"id": 1}])),
            "hyprctl plugin list -j": (0, json.dumps([{"name": "hyprbars"}, {"name": "hypr-desktop"}])),
            "systemctl --user list-units --failed": (0, "[]"),
            "systemctl list-units --failed": (0, "[]"),
            "busctl --user get-property": (0, "u 6"),
            "systemctl --user show-environment": (0, "XDG_CURRENT_DESKTOP=Hyprland\nWAYLAND_DISPLAY=wayland-1\n"
                                                      "HYPRLAND_INSTANCE_SIGNATURE=abc\nDISPLAY=:0"),
            "coredumpctl list": (1, ""),
            "journalctl --user -b -p err": (0, JOURNAL),
            "powerprofilesctl get": (0, "balanced"),
        }
        # GPUs: NVIDIA (dGPU) suspensa e AMD (iGPU) que desenha o ambiente
        self.gpu("0000:c4:00.0", "0x10de", ["card0", "renderD129"], "suspended", "auto")
        self.gpu("0000:c5:00.0", "0x1002", ["card1", "renderD128"], "active", "on", busy="12")
        # Hyprland com a AMD e um handle EGL inofensivo da NVIDIA
        self.process(3030, "Hyprland", "Hyprland --watchdog-fd 4", exe="/usr/bin/Hyprland",
                     devs=["/dev/dri/card1", "/dev/dri/renderD128", "/dev/nvidia0"],
                     env={"AQ_DRM_DEVICES": "/dev/dri/card1"}, start=500)
        self.process(3257, "qs", "qs -p /run/user/1000/danklinux-shell/x", exe="/usr/bin/qs")
        # HOME: plugins, unidades, atalhos
        hypr = self.home / ".config/hypr/conf"
        hypr.mkdir(parents=True)
        (hypr / "plugins.lua").write_text('for _, so in ipairs({ "libhypr-desktop.so", "hyprbars.so" }) do end\n')
        (hypr / "binds.lua").write_text(
            'local function app(cmd) return hl.dsp.exec_cmd("uwsm app -- " .. cmd) end\n'
            'hl.bind("SUPER + Return", app("wezterm start --always-new-process"))\n'
            'hl.bind("SUPER + Print", hl.dsp.exec_cmd("sh -c \'dms screenshot | swappy -f -\'"))\n')
        lib = self.home / ".local/lib/hyprland"
        lib.mkdir(parents=True)
        for so in ("libhypr-desktop.so", "hyprbars.so"):
            (lib / so).write_text("")
        wants = self.home / ".config/systemd/user/graphical-session.target.wants"
        wants.mkdir(parents=True)
        (wants / "dms.service").write_text("")
        for prog in ("uwsm", "wezterm", "dms", "swappy", "sh"):
            exe = self.bin / prog
            exe.write_text("")
            exe.chmod(0o755)

    def gpu(self, pci, vendor, nodes, status, control, busy=None):
        d = self.sys / "bus/pci/devices" / pci
        (d / "power").mkdir(parents=True)
        (d / "class").write_text("0x030000\n")
        (d / "vendor").write_text(vendor + "\n")
        (d / "driver").symlink_to("/drivers/nvidia" if vendor == "0x10de" else "/drivers/amdgpu")
        for n in nodes:
            (d / "drm" / n).mkdir(parents=True)
        (d / "power/runtime_status").write_text(status + "\n")
        (d / "power/control").write_text(control + "\n")
        (d / "power/runtime_active_time").write_text("1000\n")
        (d / "power/runtime_suspended_time").write_text("9000\n")
        if busy is not None:
            (d / "gpu_busy_percent").write_text(busy + "\n")
        return d

    def process(self, pid, comm, args, exe="", devs=(), env=None, start=0, ticks=(0, 0), rss_pages=1000):
        d = self.proc / str(pid)
        (d / "fd").mkdir(parents=True, exist_ok=True)
        (d / "comm").write_text(comm + "\n")
        (d / "cmdline").write_bytes(args.replace(" ", "\0").encode() + b"\0")
        fields = ["S"] + ["0"] * 40
        fields[11], fields[12], fields[19] = str(ticks[0]), str(ticks[1]), str(start * os.sysconf("SC_CLK_TCK"))
        (d / "stat").write_text(f"{pid} ({comm}) " + " ".join(fields) + "\n")
        (d / "statm").write_text(f"5000 {rss_pages} 0 0 0 0 0\n")
        (d / "environ").write_bytes(b"".join(f"{k}={v}\0".encode() for k, v in (env or {}).items()))
        if exe:
            link = d / "exe"
            if link.is_symlink():
                link.unlink()
            link.symlink_to(exe)
        for n, dev in enumerate(devs, start=3):
            (d / "fd" / str(n)).symlink_to(dev)
        return d

    def show(self, units):
        blocks = []
        for u in units:
            x = {"Id": u, "LoadState": "loaded", "ActiveState": "active", "SubState": "running", "Result": "success",
                 "NRestarts": "0", "UnitFileState": "enabled",
                 "ExecStart": f"{{ path={self.bin / 'uwsm'} ; argv[]=x ; }}"}
            x.update(self.units.get(u, {}))
            blocks.append("\n".join(f"{k}={v}" for k, v in x.items()))
        return "\n\n".join(blocks)

    def exec(self, cmd, timeout):
        line = " ".join(cmd)
        if line.startswith("systemctl --user show --property"):
            return SimpleNamespace(returncode=0, stdout=self.show(cmd[5:]), stderr="")
        for key in sorted(self.cmd, key=len, reverse=True):
            if line.startswith(key):
                value = self.cmd[key]
                if isinstance(value, BaseException):
                    raise value
                rc, out = value
                return SimpleNamespace(returncode=rc, stdout=out, stderr="erro simulado" if rc else "")
        raise FileNotFoundError(cmd[0])


class DoctorTests(unittest.TestCase):
    def test_drift_uses_bootstrap_scope_for_regenerated_application_files(self):
        self.dd.REPO = Path(__file__).resolve().parents[1]
        manager = self.dd.load_script('bootstrap_manage', self.dd.REPO / 'scripts/manage.py')
        desired = dict(type='file', install_policy='create-only', seed=dict(type='file', sha256='seed', mode=0o644))
        rows = [('.config/generated.lua', None, dict(type='file', sha256='regenerated', mode=0o600), desired, None),
                ('.config/missing.lua', None, dict(type='absent'), desired, None)]
        fake_system = SimpleNamespace(MANIFEST=dict(files=[]))
        with patch.object(manager, 'items', return_value=rows), patch.object(
                self.dd, 'load_script', side_effect=[manager, fake_system]):
            result = self.dd.collect_drift()
        self.assertEqual(result['home'], [dict(path='.config/missing.lua', kind='ausente')])

    def test_registration_and_modular_manager_work_from_an_isolated_installed_script(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            pointer = home / '.config/sysworkspace/repository'
            pointer.parent.mkdir(parents=True)
            root = Path(__file__).resolve().parents[1]
            pointer.write_text(str(root) + '\n')
            env = dict(os.environ, HOME=str(home))
            for key in ('SYSWORKSPACE_REPO', 'FEDORA_HYPRLAND_REPO'):
                env.pop(key, None)
            script = '''from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import sys
from pathlib import Path
loader = SourceFileLoader('isolated_doctor', sys.argv[1])
doctor = module_from_spec(spec_from_loader(loader.name, loader))
loader.exec_module(doctor)
assert str(doctor.REPO) == sys.argv[2]
before = list(sys.path)
manage = doctor.load_script('isolated_manage', doctor.REPO / 'scripts/manage.py')
assert sys.path == before
rows = manage.items(Path.home(), 'original', ['.local/bin/sysworkspace'])
assert len(rows) == 1
'''
            result = subprocess.run([sys.executable, '-I', '-c', script, str(SCRIPT), str(root)],
                                    env=env, cwd=temp, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.fs = FakeSystem(self.tmp.name)
        self.dd = load()
        for name, value in {"PROC": self.fs.proc, "SYS": self.fs.sys, "HOME": self.fs.home,
                            "OS_RELEASE": self.fs.os_release, "REPO": self.fs.root / "sem-repo",
                            "CACHE": self.fs.root / "cache", "STATE": self.fs.root / "state",
                            "SYSTEM_TX": self.fs.root / "system-last.json",
                            "PROTON_STATUS": self.fs.root / "proton-status.json",
                            "_exec": self.fs.exec}.items():
            setattr(self.dd, name, value)
        path = patch.dict(os.environ, {"PATH": str(self.fs.bin), "XDG_CACHE_HOME": str(self.fs.root / "xdg-cache")})
        path.start()
        self.addCleanup(path.stop)

    def run_checks(self):
        d = self.dd.collect()
        return d, {c["key"]: c for c in d["checks"]}

    def level(self, key):
        return self.run_checks()[1][key]["level"]

    # ------------------------------------------------------------------ base
    def test_healthy_system(self):
        d, c = self.run_checks()
        for key in ("session", "config", "plugins", "components", "failed_user", "failed_system", "portal",
                    "gpu_render", "nvidia", "actions", "crashes", "mounts"):
            self.assertEqual(c[key]["level"], "ok", (key, c[key]))
        self.assertEqual(c["gpu_render"]["detail"], "AMD (/dev/dri/card1)")
        self.assertEqual(c["drift"]["level"], "unknown")  # sem repositório: nunca ✅
        self.assertEqual(c["journal"]["level"], "info")
        self.assertNotIn("stale", c)

    def test_shutdown_mount_detected_without_accessing_volume(self):
        (self.fs.proc / "self/mountinfo").write_text(
            "304 44 8:2 / /mnt/test\\040disk rw,noatime shared:764 - ext4 /dev/sda2 rw,seclabel,shutdown\n")
        d, c = self.run_checks()
        self.assertEqual(c["mounts"]["level"], "bad")
        self.assertEqual(d["shutdown_mounts"], [{"target": "/mnt/test disk", "device": "/dev/sda2", "fs": "ext4"}])
        self.assertIn("desmontado", c["mounts"]["fix"])

    def test_missing_or_invalid_mountinfo_is_unknown(self):
        mountinfo = self.fs.proc / "self/mountinfo"
        for invalid in ("", "incomplete\n"):
            mountinfo.write_text(invalid)
            self.assertEqual(self.level("mounts"), "unknown")
        mountinfo.unlink()
        self.assertEqual(self.level("mounts"), "unknown")

    def test_missing_command_is_unknown_never_ok(self):
        for key in [k for k in self.fs.cmd if k.startswith("hyprctl")]:
            del self.fs.cmd[key]
        d, c = self.run_checks()
        for key in ("session", "config", "plugins"):
            self.assertEqual(c[key]["level"], "unknown", key)
        self.assertIn("comando não instalado", c["session"]["detail"])

    def test_invalid_json_and_timeout_are_unknown(self):
        self.fs.cmd["hyprctl configerrors -j"] = (0, "{oops")
        self.fs.cmd["coredumpctl list"] = __import__("subprocess").TimeoutExpired("coredumpctl", 8)
        d, c = self.run_checks()
        self.assertEqual(c["config"]["level"], "unknown")
        self.assertIn("JSON inválido", c["config"]["detail"])
        self.assertEqual(c["crashes"]["level"], "unknown")
        self.assertIn("sem resposta", c["crashes"]["detail"])

    def test_config_errors_are_bad(self):
        self.fs.cmd["hyprctl configerrors -j"] = (0, json.dumps(["binds.lua:3: unknown dispatcher"]))
        self.assertEqual(self.level("config"), "bad")

    # ------------------------------------------------------------------ sessão
    def test_outdated_session_and_replaced_binaries(self):
        self.fs.cmd["rpm -q"] = (0, RPM.replace("hyprland 0.56.2-3", "hyprland 0.57.0-1"))
        self.fs.process(3257, "qs", "qs -p /run/user/1000/danklinux-shell/x", exe="/usr/bin/qs (deleted)")
        d, c = self.run_checks()
        self.assertEqual(c["session"]["level"], "warn")
        self.assertIn("instalado 0.57.0", c["session"]["detail"])
        self.assertEqual(c["stale"]["level"], "warn")
        self.assertEqual(d["stale"][0]["exe"], "/usr/bin/qs")

    def test_plugins_missing_or_not_loaded(self):
        (self.fs.home / ".local/lib/hyprland/hyprbars.so").unlink()
        d, c = self.run_checks()
        self.assertEqual(c["plugins"]["level"], "bad")
        self.assertIn("hyprbars", c["plugins"]["detail"])
        self.assertIn("hypr-plugins-build", c["plugins"]["fix"])
        (self.fs.home / ".local/lib/hyprland/hyprbars.so").write_text("")
        self.fs.cmd["hyprctl plugin list -j"] = (0, json.dumps([{"name": "hypr-desktop"}]))
        d, c = self.run_checks()
        self.assertEqual(c["plugins"]["title"], "Plugins não carregados")

    def test_plugins_off_switch(self):
        (self.fs.home / ".config/hypr/plugins.off").write_text("# compatibilidade\nhyprbars\n")
        self.fs.cmd["hyprctl plugin list -j"] = (0, json.dumps([{"name": "hypr-desktop"}]))
        c = self.run_checks()[1]["plugins"]
        self.assertEqual(c["level"], "info")
        self.assertIn("desligados em plugins.off: hyprbars", c["detail"])

    # ------------------------------------------------------------------ componentes
    def test_optional_component_not_installed_is_reported_not_retried(self):
        wants = self.fs.home / ".config/systemd/user/graphical-session.target.wants"
        (wants / "openlogi-agent.service").write_text("")
        self.fs.units["openlogi-agent.service"] = {"LoadState": "not-found", "ActiveState": "inactive",
                                                   "SubState": "dead", "ExecStart": ""}
        c = self.run_checks()[1]["components"]
        self.assertEqual(c["level"], "warn")
        self.assertIn("ativado mas não instalado", c["detail"])
        self.assertIn("systemctl --user disable openlogi-agent.service", c["fix"])

    def test_optional_component_skipped_by_condition_is_a_note(self):
        wants = self.fs.home / ".config/systemd/user/graphical-session.target.wants"
        (wants / "openlogi-agent.service").write_text("")
        self.fs.units["openlogi-agent.service"] = {"ActiveState": "inactive", "SubState": "dead", "ConditionResult": "no",
                                                   "ExecStart": "{ path=/usr/bin/openlogi-agent ; argv[]=x ; }"}
        c = self.run_checks()[1]["components"]
        self.assertEqual(c["level"], "warn")
        self.assertIn("openlogi-agent não arrancou (condição: opcional ausente)", c["detail"])
        self.assertNotIn("disable", c["fix"])

    def proton(self, installed="4.18.6-1.fc44", **status):
        if installed:
            self.fs.cmd["rpm -q"] = (0, RPM + f"\nproton-vpn-gtk-app {installed}")
        base = {"versions": {"proton-vpn-gtk-app": "4.18.6"}, "tested": True,
                "patches": [{"name": "rede-fisica", "impact": "reconexão", "status": "aplicado"},
                            {"name": "barra-com-fechar", "impact": "cosmético", "status": "aplicado"}]}
        base.update(status)
        (self.fs.root / "proton-status.json").write_text(json.dumps(base))
        return self.run_checks()[1]["proton"]

    def test_proton_launcher_states(self):
        self.assertNotIn("proton", self.run_checks()[1])
        self.assertEqual(self.proton()["level"], "ok")
        self.assertEqual(self.proton(tested=False)["level"], "warn")
        c = self.proton(installed="4.19.0-1.fc44")
        self.assertEqual((c["level"], c["title"]), ("warn", "Proton VPN atualizado desde o arranque"))
        cosm = [{"name": "rede-fisica", "impact": "reconexão", "status": "aplicado"},
                {"name": "barra-com-fechar", "impact": "cosmético", "status": "alvo-ausente", "detail": "x"}]
        self.assertEqual(self.proton(patches=cosm)["level"], "warn")
        cosm[0].update(status="alvo-ausente", detail="NetworkMonitor._poll_network_state já não usa ...")
        c = self.proton(patches=cosm)
        self.assertEqual(c["level"], "bad")
        self.assertIn("rede-fisica: NetworkMonitor", c["detail"])

    def test_proton_installed_without_status(self):
        self.fs.cmd["rpm -q"] = (0, RPM + "\nproton-vpn-gtk-app 4.18.6-1.fc44")
        self.assertEqual(self.run_checks()[1]["proton"]["level"], "info")

    def test_failed_unit_and_restarts(self):
        self.fs.units["dms.service"] = {"ActiveState": "failed", "SubState": "failed", "Result": "exit-code"}
        self.assertEqual(self.level("components"), "bad")
        self.fs.units["dms.service"] = {"NRestarts": "4"}
        c = self.run_checks()[1]["components"]
        self.assertEqual(c["level"], "warn")
        self.assertIn("dms reiniciou 4×", c["detail"])

    def test_missing_exec_binary(self):
        self.fs.units["dms.service"] = {"ExecStart": "{ path=/nao/existe/dms ; argv[]=dms ; }"}
        c = self.run_checks()[1]["components"]
        self.assertIn("programa ausente (/nao/existe/dms)", c["detail"])

    def test_failed_units_lists(self):
        self.fs.cmd["systemctl list-units --failed"] = (0, json.dumps([{"unit": "foo.service"}]))
        self.fs.cmd["systemctl --user list-units --failed"] = (1, "")
        c = self.run_checks()[1]
        self.assertEqual(c["failed_system"]["level"], "bad")
        self.assertIn("foo.service", c["failed_system"]["detail"])
        self.assertEqual(c["failed_user"]["level"], "unknown")

    # ------------------------------------------------------------------ portal
    def test_portal_environment_and_screencast(self):
        self.fs.cmd["systemctl --user show-environment"] = (0, "XDG_CURRENT_DESKTOP=GNOME\nWAYLAND_DISPLAY=wayland-1")
        c = self.run_checks()[1]["portal"]
        self.assertEqual(c["level"], "bad")
        self.assertIn("HYPRLAND_INSTANCE_SIGNATURE", c["detail"])
        self.fs.cmd["systemctl --user show-environment"] = (0, "XDG_CURRENT_DESKTOP=Hyprland\nWAYLAND_DISPLAY=w\n"
                                                                "HYPRLAND_INSTANCE_SIGNATURE=a")
        self.fs.cmd["busctl --user get-property"] = (1, "")
        c = self.run_checks()[1]["portal"]
        self.assertEqual(c["title"], "Portais: ScreenCast não responde")

    def test_filechooser_can_fail_while_screencast_is_healthy(self):
        command = ("busctl --user get-property org.freedesktop.portal.Desktop "
                   "/org/freedesktop/portal/desktop org.freedesktop.portal.FileChooser version")
        for response in ((1, ""), (0, "unexpected")):
            with self.subTest(response=response):
                self.fs.cmd[command] = response
                c = self.run_checks()[1]["portal"]
                self.assertEqual(c["level"], "bad")
                self.assertEqual(c["title"], "Portais: FileChooser não responde")
        self.fs.cmd[command] = (0, "u 4\n")
        c = self.run_checks()[1]["portal"]
        self.assertEqual(c["level"], "ok")
        self.assertIn("FileChooser v4", c["detail"])

    # ------------------------------------------------------------------ GPU
    def nvidia(self, status):
        (self.fs.sys / "bus/pci/devices/0000:c4:00.0/power/runtime_status").write_text(status + "\n")

    def hardware_expectations(self, model="ProArt PX13 HN7306WV_HN7306WV"):
        path = self.fs.home / ".config/desktop-doctor/hardware.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(repo_source('.config/desktop-doctor/hardware.json').read_text())
        dmi = self.fs.sys / "class/dmi/id"
        dmi.mkdir(parents=True, exist_ok=True)
        (dmi / "product_name").write_text(model)
        return path

    def test_expected_nvidia_absent_is_bad_but_other_machine_is_not(self):
        self.hardware_expectations()
        shutil.rmtree(self.fs.sys / "bus/pci/devices/0000:c4:00.0")
        c = self.run_checks()[1]
        self.assertEqual(c["gpu_presence"]["level"], "bad")
        self.assertIn("RTX 4060", c["gpu_presence"]["detail"])
        self.assertEqual(c["gpu_render"]["level"], "ok")
        self.hardware_expectations("outro portátil")
        self.assertEqual(self.level("gpu_presence"), "info")

    def test_suspended_nvidia_is_present_but_unbound_driver_is_bad(self):
        self.hardware_expectations()
        self.assertEqual(self.level("gpu_presence"), "ok")
        self.assertEqual(self.level("nvidia"), "ok")
        (self.fs.sys / "bus/pci/devices/0000:c4:00.0/driver").unlink()
        self.assertEqual(self.level("nvidia"), "bad")
        self.assertEqual(self.level("gpu_presence"), "ok")

    def test_incomplete_pci_does_not_claim_absence_or_health(self):
        self.hardware_expectations()
        (self.fs.sys / "bus/pci/devices/0000:c4:00.0/vendor").unlink()
        self.assertEqual(self.level("gpu_presence"), "unknown")
        shutil.rmtree(self.fs.sys / "bus/pci")
        self.assertEqual(self.level("gpu_presence"), "unknown")

    def test_invalid_expectations_are_unknown(self):
        path = self.hardware_expectations()
        for invalid in ("[]", "{", '{"schema":1,"machines":{"model":[]}}'):
            path.write_text(invalid)
            self.assertEqual(self.level("gpu_presence"), "unknown")

    def test_gpu_command_is_private_and_does_not_start_other_collectors(self):
        self.hardware_expectations()
        self.fs.cmd["modinfo -k"] = (0, "615.78.08")
        with patch.object(self.dd, "collect_procs", side_effect=AssertionError), \
                patch.object(self.dd, "collect", side_effect=AssertionError), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(self.dd.cmd_gpu(True), 0)
        data = json.loads(output.getvalue())
        self.assertEqual(data["nvidia_installed_version"], "615.78.08")
        self.assertEqual(data["gpu"]["nvidia_holders"], [])
        self.assertEqual(set(data["hardware"]), {"product_name", "bios_version", "bios_date", "expected_gpu_vendors"})
        self.assertFalse(self.dd.CACHE.exists())

    def test_nvidia_awake_by_monitor_app(self):
        self.nvidia("active")
        self.fs.process(12874, "missioncenter-m", "missioncenter-magpie-glibc", devs=["/dev/nvidia0", "/dev/nvidiactl"])
        c = self.run_checks()[1]["nvidia"]
        self.assertEqual(c["level"], "warn")
        self.assertIn("missioncenter-m (12874)", c["detail"])
        self.assertNotIn("Hyprland", c["detail"])  # handle EGL do Hyprland não é culpado
        self.assertIn("Mission Center", c["fix"])

    def test_nvidia_active_without_visible_holder_is_info(self):
        self.nvidia("active")
        self.assertEqual(self.level("nvidia"), "info")

    def test_nvidia_runtime_pm_disabled(self):
        (self.fs.sys / "bus/pci/devices/0000:c4:00.0/power/control").write_text("on\n")
        self.assertEqual(self.level("nvidia"), "warn")

    def test_render_on_nvidia_warns(self):
        self.fs.process(3030, "Hyprland", "Hyprland", env={"AQ_DRM_DEVICES": "/dev/dri/card0"})
        c = self.run_checks()[1]["gpu_render"]
        self.assertEqual(c["level"], "warn")
        self.assertIn("NVIDIA", c["detail"])

    def test_render_from_open_card_without_env(self):
        self.fs.process(3030, "Hyprland", "Hyprland", env={})
        self.assertEqual(self.run_checks()[1]["gpu_render"]["detail"], "AMD (/dev/dri/card1)")

    # ------------------------------------------------------------------ ações
    def test_split_commands(self):
        sc = self.dd.split_commands
        self.assertEqual(sc("uwsm app -- brave-browser --x"), ["brave-browser"])
        self.assertEqual(sc("sh -c 'dms screenshot region --stdout | swappy -f -'"), ["dms", "swappy"])
        self.assertEqual(sc("FOO=1 env notify-send 'a b'"), ["notify-send"])
        self.assertEqual(sc("$HOME/x"), [])
        self.assertEqual(sc("wezterm start --class rede -- rede --pager"), ["wezterm", "rede"])
        self.assertEqual(sc("wezterm start --always-new-process"), ["wezterm"])

    def test_missing_action_program_is_bad(self):
        (self.fs.bin / "swappy").unlink()
        c = self.run_checks()[1]["actions"]
        self.assertEqual(c["level"], "bad")
        self.assertIn("swappy (hypr/conf/binds.lua)", c["detail"])

    def test_script_dependencies_are_checked(self):
        (self.fs.home / ".local/bin").mkdir(parents=True)
        (self.fs.home / ".local/bin/screenrec").write_text("command -v wf-recorder >/dev/null || exit 1\n")
        c = self.run_checks()[1]["actions"]
        self.assertIn("wf-recorder (.local/bin/screenrec)", c["detail"])

    def test_external_global_references_survive_without_entering_declared_source_audit(self):
        bins = self.fs.home / ".local/bin"
        bins.mkdir(parents=True)
        (bins / "coucou").write_text("command -v companion-dependency\n")
        (bins / "pet-desktop").write_text("command -v pet-dependency\n")
        apps = self.fs.home / ".local/share/applications"
        apps.mkdir(parents=True)
        (apps / "Coucou.desktop").write_text("[Desktop Entry]\nExec=external-coucou-provider %f\n")
        live = {row["program"] for row in self.dd.collect_actions()}
        for name in ("companion-dependency", "pet-dependency", "external-coucou-provider"):
            self.assertIn(name, live)
        declared = self.fs.root / "declared.lua"
        declared.write_text('app("reviewed-program")\n')
        reviewed = {row["program"] for row in self.dd.collect_actions({".config/hypr/conf/test.lua": declared})}
        self.assertIn("reviewed-program", reviewed)
        for name in ("companion-dependency", "pet-dependency", "external-coucou-provider"):
            self.assertNotIn(name, reviewed)

    def test_python_wrappers_desktop_entries_and_wezterm_menu_are_checked(self):
        bin_ = self.fs.home / ".local/bin"
        bin_.mkdir(parents=True)
        (bin_ / "screenrec").write_text(
            "if not shutil.which('slurp'):\n    pass\n"
            "out = run(['vainfo', '--display', 'drm'])\n"
            "cmd = [\"wf-recorder\", '-f', path]\n"
            "subprocess.run(['notify-send', 'x'])\n")
        apps = self.fs.home / ".local/share/applications"
        apps.mkdir(parents=True)
        (apps / "swappy.desktop").write_text("[Desktop Entry]\nExec=leitor-pdf %f\n")
        (apps / "terceiro.desktop").write_text("[Desktop Entry]\nExec=sh -c '([ -x a ] && b)'\n")
        wez = self.fs.home / ".config/wezterm"
        wez.mkdir(parents=True)
        (wez / "wezterm.lua").write_text("config.launch_menu = {\n  { label = 'Monitor', args = { 'monitor-x' } },\n}\n")
        detail = self.run_checks()[1]["actions"]["detail"]
        for prog in ("slurp", "vainfo", "wf-recorder"):
            self.assertIn(f"{prog} (.local/bin/screenrec)", detail)
        self.assertIn("leitor-pdf (applications/swappy.desktop)", detail)
        self.assertNotIn("terceiro", detail)
        self.assertIn("monitor-x (wezterm/launch_menu)", detail)

    # ------------------------------------------------------------------ drift
    def fake_repo(self, home_items, system_files):
        repo = self.fs.root / "repo"
        (repo / "scripts").mkdir(parents=True)
        (repo / "scripts/manage.py").write_text(
            "def items(home, profile):\n    return " + repr(home_items) + "\n")
        (repo / "scripts/system.py").write_text(
            "from pathlib import Path\nMANIFEST = {'files': " + repr(system_files) + "}\n"
            "def wanted(path):\n    return b'wanted'\n")
        self.dd.REPO = repo

    def test_drift_home_kinds_and_system_permissions(self):
        same = {"type": "file", "sha256": "a", "mode": 0o644}
        etc = self.fs.root / "etc"
        etc.mkdir()
        good, wrong_mode, wrong_data = etc / "good", etc / "mode", etc / "data"
        for f in (good, wrong_mode):
            f.write_bytes(b"wanted")
        wrong_data.write_bytes(b"other")
        for f in (good, wrong_mode, wrong_data):
            f.chmod(0o644)
        wrong_mode.chmod(0o600)
        self.fake_repo(
            [("a", None, same, same, b""), ("b", None, {"type": "absent"}, same, b""),
             ("c", None, dict(same, mode=0o600), same, b""), ("d", None, dict(same, sha256="z"), same, b"")],
            [{"path": str(good), "mode": "0o644"}, {"path": str(wrong_mode), "mode": "0o644"},
             {"path": str(wrong_data), "mode": "0o644"}, {"path": str(etc / "absent"), "mode": "0o644"}])
        d, c = self.run_checks()
        self.assertEqual([(x["path"], x["kind"]) for x in d["drift"]["home"]],
                         [("b", "ausente"), ("c", "permissões"), ("d", "conteúdo")])
        kinds = {Path(x["path"]).name: x["kind"] for x in d["drift"]["system"]}
        self.assertEqual(kinds, {"mode": "permissões", "data": "conteúdo", "absent": "ausente"})
        self.assertEqual(c["drift_home"]["level"], "warn")
        self.assertEqual(c["drift_system"]["level"], "warn")

    def test_drift_clean(self):
        self.fake_repo([], [])
        c = self.run_checks()[1]
        self.assertEqual(c["drift_home"]["level"], "ok")
        self.assertEqual(c["drift_system"]["level"], "ok")

    def test_drift_profile_comes_from_last_applied_journal(self):
        base = self.fs.home / ".local/state/hyprland-setup/backups"
        for name, meta in (("repo-20260101-a", {"profile": "portable", "status": "applied"}),
                           ("repo-20260102-b", {"profile": "original", "status": "rolled-back"})):
            (base / name).mkdir(parents=True)
            (base / name / "transaction.json").write_text(json.dumps(meta))
        self.assertEqual(self.dd.active_profile(), "portable")

    def test_system_transaction_state(self):
        self.assertNotIn("system_tx", self.run_checks()[1])
        last = self.fs.root / "system-last.json"
        for status, level in (("done", "ok"), ("rolled_back", "warn"), ("files", "bad"), ("rollback_incomplete", "bad")):
            last.write_text(json.dumps({"status": status, "dir": "/var/backups/fedora-hyprland/x", "updated": "t",
                                        "error": "falhou"}))
            c = self.run_checks()[1]["system_tx"]
            self.assertEqual(c["level"], level, status)
        self.assertIn("system.py recover", c["fix"])

    # ------------------------------------------------------------------ crashes
    def test_crash_in_current_session_warns_older_is_info(self):
        def dump(t):
            return {"time": t * 1_000_000, "exe": "/usr/bin/quickshell", "sig": 6, "pid": 9}
        # Hyprland arrancou em btime + 500 s
        self.fs.cmd["coredumpctl list"] = (0, json.dumps([dump(1000100), {"exe": "/usr/bin/other", "time": 0}]))
        c = self.run_checks()[1]["crashes"]
        self.assertEqual(c["level"], "info")
        self.assertIn("quickshell ×1", c["detail"])
        self.fs.cmd["coredumpctl list"] = (0, json.dumps([dump(1000600)]))
        c = self.run_checks()[1]["crashes"]
        self.assertEqual((c["level"], c["title"]), ("warn", "Crashes nesta sessão"))

    # ------------------------------------------------------------------ saída
    def test_json_is_stable_and_has_no_window_titles(self):
        d = self.dd.collect()
        data = self.dd.to_json(d)
        self.assertEqual(data["schema"], 1)
        for key in ("generated", "summary", "checks", "sources", "versions", "gpu", "units", "actions"):
            self.assertIn(key, data)
        self.assertNotIn("segredo", json.dumps(data))
        self.assertEqual(data["hypr"]["clients"], [{"class": "wezterm", "workspace": "1"}])
        self.assertEqual(data["versions"]["packages"]["openlogi"], None)
        json.dumps(data)  # serializável

    def test_main_writes_private_cache_and_exit_code(self):
        out = io.StringIO()
        with patch.object(sys, "argv", ["desktop-doctor", "--json"]), contextlib.redirect_stdout(out):
            rc = self.dd.main()
        self.assertEqual(rc, 0)
        cache = self.dd.CACHE / "last.json"
        self.assertEqual(json.loads(cache.read_text())["schema"], 1)
        self.assertEqual(cache.stat().st_mode & 0o777, 0o600)
        self.fs.cmd["hyprctl configerrors -j"] = (0, json.dumps(["erro"]))
        with patch.object(sys, "argv", ["desktop-doctor"]), contextlib.redirect_stdout(io.StringIO()) as text:
            self.assertEqual(self.dd.main(), 1)
        self.assertIn("❌ Erros na configuração do Hyprland", text.getvalue())

    def test_render_full_lists_sources(self):
        text = self.dd.render(self.dd.collect(), full=True)
        self.assertIn("## Fontes", text)
        self.assertIn("hyprctl version", text)
        self.assertIn("NVIDIA  0000:c4:00.0", text)

    # ------------------------------------------------------------------ baseline
    def test_baseline_attributes_packaged_and_cache_dms_shell(self):
        for command in ('qs -p /usr/share/quickshell/dms',
                        'qs -p /home/example/.cache/DankMaterialShell/sysworkspace/abcd',
                        'quickshell -c dms'):
            self.assertEqual(self.dd.group_of(command.split()[0], command), 'DMS (shell)')
        self.assertEqual(self.dd.group_of('qs', 'qs -c spatial'), 'Vista/Alt+Tab')
        self.assertIsNone(self.dd.group_of('qs', 'qs -p /tmp/unrelated'))

    def test_baseline_and_compare(self):
        clock = {"t": 0.0}
        fake_time = SimpleNamespace(monotonic=lambda: clock["t"], time=lambda: 0.0, sleep=None)
        hz = os.sysconf("SC_CLK_TCK")

        def sleep(seconds):
            clock["t"] += seconds
            # Hyprland gasta 10% de um núcleo; NVIDIA ativa metade do tempo
            self.fs.process(3030, "Hyprland", "Hyprland", ticks=(int(hz * clock["t"] * 0.1), 0))
            act = self.fs.sys / "bus/pci/devices/0000:c4:00.0/power/runtime_active_time"
            act.write_text(str(1000 + int(clock["t"] * 500)) + "\n")
            (self.fs.proc / "stat").write_text(f"cpu  {100 + int(clock['t'] * 10)} 0 100 {800 + int(clock['t'] * 90)} 0 0 0\n"
                                               "btime 1000000\n")

        with patch.object(self.dd, "time", fake_time):
            b = self.dd.baseline(10, interval=1.0, sleep=sleep)
        self.assertEqual(b["seconds"], 10.0)
        self.assertAlmostEqual(b["groups"]["Hyprland"]["cpu"], 10.0, delta=0.5)
        self.assertEqual(b["nvidia_active_percent"], 50.0)
        self.assertEqual(b["cpu_total_percent"], 10.0)
        self.assertEqual(b["gpu_busy"]["AMD"], {"avg": 12.0, "max": 12})
        self.assertEqual(b["context"]["power_profile"], "balanced")
        self.assertIn("Hyprland", self.dd.render_baseline(b))
        other = json.loads(json.dumps(b))
        other["context"]["power_profile"] = "power-saver"
        other["groups"]["Hyprland"]["cpu"] = 4.0
        text = self.dd.compare(b, other)
        self.assertIn("Contexto diferente", text)
        self.assertIn("-6.00", text)


if __name__ == "__main__":
    unittest.main()
