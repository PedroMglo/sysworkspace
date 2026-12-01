"""Check the scoped UWSM transaction offline and capture selected live monotonic stamps."""

import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import subprocess
import tempfile

SESSION = "hyprland.desktop"
WM = f"wayland-wm@{SESSION}.service"
GRAPH = f"wayland-session@{SESSION}.target"
UNITS = ["sys-kernel-tracing.mount", "local-fs.target", "sysinit.target", "basic.target",
         "nvidia-powerd.service", "asusd.service", "user@1000.service", "greetd.service",
         "power-profiles-daemon.service", "graphical.target"]
USER_UNITS = """wayland-wm@.service wayland-wm-env@.service wayland-session@.target
wayland-session-pre@.target wayland-session-envelope@.target wayland-session-shutdown.target
wayland-session-xdg-autostart@.target wayland-session-waitenv.service graphical-session.target
graphical-session-pre.target xdg-desktop-autostart.target session.slice background.slice
basic.target paths.target timers.target sockets.target shutdown.target app.slice""".split()
FIELDS = """Id MainPID Type FragmentPath DropInPaths NeedDaemonReload ExecMainStartTimestampMonotonic
ActiveEnterTimestampMonotonic InactiveExitTimestampMonotonic""".split()


def observe_units(units, user=False):
    args = ["systemctl", *(["--user"] if user else []), "show", *units]
    props = subprocess.check_output([*args, "--property=" + ",".join(FIELDS)], text=True, timeout=10)
    return [dict(row.split("=", 1) for row in block.splitlines())
            for block in props.strip().split("\n\n")]


def first_rows(filters, fields):
    args = ["journalctl", "-b", *filters, "-o", "json", "--output-fields=" + ",".join(fields)]
    p = subprocess.Popen(args, stdout=subprocess.PIPE, text=True)
    try:
        first = p.stdout.readline()
        if not first:
            raise RuntimeError("Journal has no matching record: " + str(filters))
        data = json.loads(first)
        return {key: data[key] for key in [*fields, "__MONOTONIC_TIMESTAMP"] if key in data}
    finally:
        p.terminate()
        p.communicate(timeout=5)


def user_parser():
    lookup = [Path("/usr/lib/systemd/user"), Path(f"/run/user/{os.getuid()}/systemd/user"),
              Path("/etc/systemd/user"), Path.home()/".config/systemd/user"]
    with tempfile.TemporaryDirectory(prefix="uwsm-order-") as tmp:
        root = Path(tmp)
        directories = []
        hashes = {}
        for i, source in enumerate(lookup):
            dest = root / str(i)
            dest.mkdir()
            directories.insert(0, str(dest))
            names = [*USER_UNITS, WM]
            for drop in ["service.d", "target.d", "wayland-wm@.service.d", WM+".d"]:
                names.extend(str(p.relative_to(source)) for p in (source / drop).glob("*.conf"))
            for name in sorted(set(names)):
                path = source / name
                if path.is_file():
                    dst = dest / name
                    dst.parent.mkdir(exist_ok=True)
                    shutil.copyfile(path, dst)
                    hashes[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
        # On this host the runtime drop-in and persistent drop-in have distinct names.
        env = dict(os.environ, SYSTEMD_UNIT_PATH=":".join(directories),
                   SYSTEMD_GENERATOR_PATH=str(root / "absent"), SYSTEMD_LOG_LEVEL="debug",
                   SYSTEMD_LOG_COLOR="0", LC_ALL="C")
        args = ["systemd-analyze", "--user", "--generators=no", "--man=no", "verify", GRAPH]
        p = subprocess.run(args, capture_output=True, text=True, env=env, timeout=10)
        output = p.stdout + p.stderr
        jobs = [name for name in [GRAPH, WM, f"wayland-wm-env@{SESSION}.service", "graphical-session.target"]
                if f"{name}: Installed new job {name}/start" in output]
        cycles = [row for row in output.splitlines() if "ordering cycle" in row.lower()]
        if p.returncode or cycles or len(jobs) != 4:
            relevant = [s for s in output.splitlines()
                        if re.search(r"Failed|not found|ordering cycle|refusing", s, re.I)]
            raise ValueError(relevant[-14:])
        return {"returncode": p.returncode, "cycles": cycles, "jobs": jobs, "sha256": hashes}


def main():
    filters = ["_PID","_UID","_EXE","_SYSTEMD_UNIT","_SYSTEMD_USER_UNIT","_SYSTEMD_CGROUP"]
    uid = os.getuid()
    fields = ["_PID","_EXE","MESSAGE_ID","INVOCATION_ID","_SYSTEMD_INVOCATION_ID"]
    permission_paths = ["/sys/kernel/tracing/kprobe_events", "/sys/kernel/tracing/instances",
                        "/dev/nvidia0", "/dev/nvidiactl",
                        "/sys/bus/pci/devices/0000:c4:00.0/power/runtime_status",
                        "/proc/driver/nvidia/gpus/0000:c4:00.0/power",
                        "/sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq"]
    result = {"boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
              "uid": uid, "user_parser": user_parser(), "system_timestamps_us": observe_units(UNITS),
              "user_timestamps_us": observe_units([WM, "graphical-session.target"], user=True),
              "linger_enabled": (Path("/var/lib/systemd/linger") / Path.home().name).is_file(),
              "hypr_first_journal": [first_rows(["_EXE=/usr/bin/Hyprland", f"_UID={n}"], filters)
                                     for n in (pwd.getpwnam("greeter").pw_uid, uid)],
              "nvidia_first_started_journal": first_rows(["_PID=1", "UNIT=nvidia-powerd.service",
                    "MESSAGE_ID=39f53479d3a045ac8e11786248231fbf"], fields),
              "nvidia_first_executable_journal": first_rows(["_EXE=/usr/bin/nvidia-powerd",
                    "_SYSTEMD_UNIT=nvidia-powerd.service"], fields),
              "direct_user_access_no_open": {
                  path: {"read": os.access(path, os.R_OK), "write": os.access(path, os.W_OK)}
                  for path in permission_paths}}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
