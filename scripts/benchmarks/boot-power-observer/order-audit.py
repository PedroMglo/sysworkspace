"""Replay a bounded systemd transaction in a disposable alternate root as a user."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

OBSERVER = "sysworkspace-boot-power-observer.service"
TARGETS = ["greetd.service", "nvidia-powerd.service", "asusd.service",
           "power-profiles-daemon.service", "user@1000.service"]
STANDARD = """graphical.target multi-user.target basic.target sysinit.target local-fs.target
local-fs-pre.target swap.target sockets.target timers.target paths.target slices.target
shutdown.target sys-kernel-tracing.mount tmp.mount system.slice user.slice user-.slice
dbus.socket dbus-broker.service -.mount systemd-user-sessions.service user-runtime-dir@.service
systemd-journald.socket systemd-journald.service systemd-journald-dev-log.socket
systemd-journald-audit.socket systemd-journald-varlink@.socket systemd-journald-varlink.socket
systemd-udevd.service systemd-udev-trigger.service systemd-udev-load-credentials.service
systemd-udevd-control.socket systemd-udevd-kernel.socket systemd-udevd-varlink.socket
systemd-logind.service modprobe@.service user@.service""".split()
LINKS = ["/etc/systemd/system/default.target", "/etc/systemd/system/display-manager.service",
         "/etc/systemd/system/dbus.service",
         "/etc/systemd/system/multi-user.target.wants/nvidia-powerd.service",
         "/etc/systemd/system/graphical.target.wants/power-profiles-daemon.service"]
ROOTS = ("/etc/systemd/system.control", "/run/systemd/system.control", "/etc/systemd/system",
         "/run/systemd/system", "/usr/lib/systemd/system")
DROPINS = ["service.d", "user@.service.d", "user@1000.service.d", "user-runtime-dir@.service.d",
           "target.d", "mount.d", "socket.d", "slice.d"]
ENV = dict(os.environ, LC_ALL="C", SYSTEMD_LOG_COLOR="0", SYSTEMD_LOG_TIME="0")


def command(args, *, debug=False):
    p = subprocess.run(args, env=dict(ENV, SYSTEMD_LOG_LEVEL="debug" if debug else "info"),
                       capture_output=True, text=True, timeout=15)
    return p.returncode, p.stdout + p.stderr


def populate(root):
    hashes = {}
    binaries = set()

    def copy(p):
        if not (p.is_file() or p.is_symlink()):
            return
        dest = root / str(p).lstrip("/")
        dest.parent.mkdir(parents=True, exist_ok=True)
        if p.is_symlink():
            dest.symlink_to(os.readlink(p))
            hashes[str(p)] = "symlink " + os.readlink(p)
            return
        data = p.read_bytes()
        dest.write_bytes(data)
        hashes[str(p)] = hashlib.sha256(data).hexdigest()
        for line in data.decode().splitlines():
            if line.startswith(("ExecStart=", "ExecStop=", "ExecStartPre=", "ExecStopPost=",
                                "ExecReload=", "ExecStartPost=", "ExecStopPre=")):
                words = line.split("=", 1)[1].lstrip("-!:+@").split()
                if words:
                    binaries.add(words[0] if words[0].startswith("/") else "/usr/bin/" + words[0])

    units = set(STANDARD + TARGETS)
    for search in ROOTS:
        base = Path(search)
        for n in sorted(units):
            copy(base / n)
        for directory in sorted(set(DROPINS + [n + ".d" for n in units])):
            for p in sorted((base / directory).glob("*.conf")):
                copy(p)
    for name in LINKS:
        copy(Path(name))
    for search in ROOTS:
        base = Path(search)
        for target in ("sysinit.target", "sockets.target", "multi-user.target"):
            for name in STANDARD:
                src = base / (target + ".wants") / name
                if src.is_symlink():
                    copy(src)
    src = Path(__file__).with_name(OBSERVER)
    dst = root / "etc/systemd/system" / OBSERVER
    shutil.copyfile(src, dst)
    hashes[OBSERVER] = hashlib.sha256(src.read_bytes()).hexdigest()
    # Existence and mode only for verify(1). systemd never executes these.
    for exe in binaries | {"/usr/bin/python3"}:
        dest = root / exe.lstrip("/")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.touch()
        dest.chmod(0o755)
    return hashes


def verify(root, target):
    code, out = command(["systemd-analyze", "--root", str(root), "--generators=no", "--man=no",
                         "verify", target], debug=True)
    names = dict.fromkeys([OBSERVER, *TARGETS, "graphical.target", "sysinit.target"], False)
    for line in out.splitlines():
        for name in names:
            if (name + ": Installed new job " + name + "/start") in line:
                names[name] = True
    cycles = [s.strip() for s in out.splitlines() if "ordering cycle" in s.lower()]
    errors = [s.strip().replace(str(root), "<root>") for s in out.splitlines()
              if any(x in s for x in ("Failed to create ", "Failed to start ", "not executable",
                                      "Required dependency", "not found, refusing"))]
    return {"returncode": code, "installed_start_jobs": names, "cycles": cycles, "errors": errors}


def main():
    with tempfile.TemporaryDirectory(prefix="boot-order-") as scratch:
        root = Path(scratch)
        provenance = populate(root)
        units = root / "etc/systemd/system"
        src = root / "var/lib/sysworkspace-boot-power-observer/armed"
        src.parent.mkdir(parents=True)
        src.touch()
        # Normal target, then a supertarget with the late udev/logind requests included.
        initial = verify(root, "graphical.target")
        code, msg = command(["systemctl", "--root", str(root), "--no-reload", "enable", OBSERVER])
        if code:
            raise RuntimeError(msg.replace(scratch, "<root>"))
        enabled_link = units / "sysinit.target.wants" / OBSERVER
        normal = verify(root, "graphical.target")
        transaction = "order-audit.target"
        extra = units / transaction
        extra.write_text("[Unit]\nDescription=Graphical boot plus device and login requests\n"
                         "DefaultDependencies=no\nRequires=graphical.target asusd.service user@1000.service\n")
        combined = verify(root, transaction)
        controls = {}
        for service in TARGETS:
            directory = units / (service + ".d")
            directory.mkdir(exist_ok=True)
            reverse = directory / "99-order-audit.conf"
            reverse.write_text("[Unit]\nBefore=" + OBSERVER + "\n")
            controls[service] = verify(root, transaction)
            reverse.unlink()
        evidence = {"systemd": command(["systemd-analyze","--version"])[1].splitlines()[0],
                    "fragment_sha256_or_symlink": provenance,
                    "simulated_enable": str(enabled_link.relative_to(root)),
                    "enabled_points_to": os.readlink(enabled_link), "without_enable": initial,
                    "graphical_boot": normal, "plus_udev_and_login": combined,
                    "deliberate_reverse_edge": controls}
        print(json.dumps(evidence, indent=2))
        if not (initial["returncode"] == normal["returncode"] == combined["returncode"] == 0
                and not (initial["cycles"] or normal["cycles"] or combined["cycles"])
                and not initial["installed_start_jobs"][OBSERVER]
                and normal["installed_start_jobs"][OBSERVER]
                and all(combined["installed_start_jobs"].values())
                and all(c["cycles"] for c in controls.values())):
            raise SystemExit("systemd transaction check incomplete")


if __name__ == "__main__":
    main()
