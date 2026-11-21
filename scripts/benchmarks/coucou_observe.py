#!/usr/bin/env python3
"""Measure one Coucou window by cgroup membership without reading application content."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import resource
import subprocess
import time

UNIT = "app-Coucou@autostart.service"
HZ = os.sysconf("SC_CLK_TCK")


def text(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def number(path):
    value = text(path)
    return int(value) if value is not None else None


def command(*args):
    return subprocess.check_output(args, text=True, timeout=4).strip()


def cpu_self():
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time() + children.ru_stime + children.ru_utime


def stat(path):
    raw = text(path)
    if raw is None:
        return None
    label, _, tail = raw.rpartition(")")
    fields = tail.split()
    return label.partition("(")[2], int(fields[11])+int(fields[12]), int(fields[19])


def lookup():
    active = command("systemctl", "--user", "show", UNIT, "-p", "ControlGroup", "--value")
    if Path(active).name != UNIT:
        raise ValueError("Coucou cgroup missing")
    cg = Path("/sys/fs/cgroup") / active.lstrip("/")
    main = int(command("systemctl", "--user", "show", UNIT, "-p", "MainPID", "--value"))
    wm = int(command("systemctl", "--user", "show", "wayland-wm@hyprland.desktop.service",
                     "-p", "MainPID", "--value"))
    if not main or not wm:
        raise RuntimeError("Expected desktop processes unavailable")
    # The unit can have a session wrapper. Choose the compositor within that same cgroup.
    if text(Path("/proc", str(wm), "comm")) != "Hyprland":
        path = command("systemctl", "--user", "show", "wayland-wm@hyprland.desktop.service",
                       "-p", "ControlGroup", "--value")
        pids = Path("/sys/fs/cgroup", path.lstrip("/"), "cgroup.procs").read_text().split()
        wm, = [int(pid) for pid in pids if text(Path("/proc", pid, "comm")) == "Hyprland"]
    return cg, main, wm


def display(main):
    monitors = json.loads(command("hyprctl", "-j", "monitors"))
    clients = json.loads(command("hyprctl", "-j", "clients"))
    layers = json.loads(command("hyprctl", "-j", "layers"))
    owned = [c for c in clients if c["pid"] == main]
    classes = {"coucou", "org.wezfurlong.wezterm", "firefox", "chromium", "google-chrome",
               "code", "org.gnome.nautilus", "com.spotify.client", "org.videolan.vlc"}
    app_counts = Counter(c["class"].lower() for c in clients if c["class"].lower() in classes)
    namespaces = []
    for monitor in layers.values():
        for level in monitor.get("levels", {}).values():
            namespaces.extend(x["namespace"] for x in level if x.get("pid") == main)
    return {"monitors": [{k: m.get(k) for k in ("name", "width", "height", "refreshRate", "scale", "dpmsStatus")}
                         for m in monitors],
            "mapped": [dict(address=c["address"], mapped=c["mapped"], hidden=c["hidden"],
                            workspace=c["workspace"]["id"],monitor=c["monitor"]) for c in owned],
            "active_workspaces": [m["activeWorkspace"]["id"] for m in monitors],
            "selected_windows": dict(app_counts), "layers": sorted(namespaces)}


def sample(cgroup, main, wm):
    instant = time.monotonic_ns()
    usec = dict(line.split() for line in (cgroup/"cpu.stat").read_text().splitlines())["usage_usec"]
    processes = {}
    threads = {}
    for pid in (cgroup/"cgroup.procs").read_text().split():
        p = Path("/proc",pid)
        s = stat(p/"stat")
        if s is None:
            continue
        key = f"{pid}:{s[2]}"
        processes[key] = [s[0],s[1]]
        try:
            for task in (p/"task").iterdir():
                t = stat(task/"stat")
                if t:
                    threads[f"{key}/{task.name}:{t[2]}"] = [t[0],t[1]]
        except OSError:
            continue
    if str(main) not in {k.split(":")[0] for k in processes}:
        raise RuntimeError("Coucou main process changed")
    comp = stat(Path("/proc",str(wm),"stat"))
    if comp is None:
        raise RuntimeError("compositor changed")
    bat = Path("/sys/class/power_supply/BAT0")
    light = Path("/sys/class/backlight/amdgpu_bl1")
    gpu = Path("/sys/bus/pci/devices/0000:c4:00.0/power")
    # Log metadata only; bytes written can include diagnostics unrelated to agent events.
    log = Path.home()/".local/share/coucou/coucou.log"
    try:
        ls = log.stat()
        log_meta = [ls.st_ino,ls.st_size]
    except OSError:
        log_meta = None
    return dict(t=instant, usec=int(usec), procs=processes, threads=threads, compositor=comp,
                own=cpu_self(),log_meta=log_meta,
                ac=number("/sys/class/power_supply/AC0/online"),power_uw=number(bat/"power_now"),
                energy_uwh=number(bat/"energy_now"),battery_status=text(bat/"status"),
                backlight=number(light/"actual_brightness"),max_backlight=number(light/"max_brightness"),
                profile=text("/sys/firmware/acpi/platform_profile"),gpu=text(gpu/"runtime_status"),
                gpu_suspended_ms=number(gpu/"runtime_suspended_time"),
                host_ticks=list(map(int,Path("/proc/stat").read_text().splitlines()[0].split()[1:9])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--label",required=True)
    parser.add_argument("--seconds",type=int,default=18,choices=range(5,901),metavar="5..900")
    parser.add_argument("--settle",type=int,default=4,choices=range(0,121),metavar="0..120")
    parser.add_argument("--step",type=int,default=2,choices=range(1,16),metavar="1..15")
    parser.add_argument("--hub",choices=("visible","hidden"))
    args=parser.parse_args()
    os.umask(0o077)
    cg,main_pid,wm=lookup()
    initial=display(main_pid)
    time.sleep(args.settle)
    with args.output.open("x") as f:
        def emit(row):
            print(json.dumps(row,separators=(",",":")),file=f,flush=True)
        emit(dict(label=args.label,hz=HZ,main=main_pid,wm=wm,display=initial,boot=text("/proc/sys/kernel/random/boot_id")))
        start=time.monotonic()
        for offset in sorted(set(range(0,args.seconds+1,args.step))|{args.seconds}):
            time.sleep(max(0,start+offset-time.monotonic()))
            row = sample(cg,main_pid,wm)
            if args.seconds >= 60 and offset % 30 == 0:
                row["display"] = display(main_pid)
            emit(row)
        final=display(main_pid)
        def visible(d):
            return any(c["mapped"] and not c["hidden"] and c["workspace"] in d["active_workspaces"] for c in d["mapped"])
        match=all(visible(d)==(args.hub=="visible") for d in [initial,final]) if args.hub else None
        emit(dict(final_display=final,hub_condition_verified=match))
        if match is False:
            raise RuntimeError("Hub condition was not verified")


if __name__=="__main__":
    main()
