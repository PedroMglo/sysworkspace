#!/usr/bin/env python3
"""Mede o custo da vista geral e do Alt+Tab (Quickshell "spatial") com N janelas.

Abre N janelas GTK leves, sem foco, em workspaces que não estão à vista;
recolhe os contadores da vista (qs ipc call overview stats), PSS e CPU do
quickshell, e fecha as janelas no fim.

  scripts/bench-spatial.py 10 30 60          vista fechada (não mexe no ecrã)
  scripts/bench-spatial.py --abrir 30        abre também a vista e o Alt+Tab
                                             (ocupa o ecrã alguns segundos)
  scripts/bench-spatial.py --abrir --ecra /tmp/b 30   e guarda capturas de ecrã
"""
import argparse
import json
import os
import subprocess
import sys
import time

CLASS = "spatial.bench"   # + número do workspace: as regras por título não se aplicam ao abrir
CLK = os.sysconf("SC_CLK_TCK")
GTK_APP = r"""
import sys, gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Gio
n, app_id = int(sys.argv[1]), sys.argv[2]
app = Gtk.Application(application_id=app_id, flags=Gio.ApplicationFlags.NON_UNIQUE)
def go(app):
    for i in range(n):
        w = Gtk.ApplicationWindow(application=app, title=f"{app_id} {i}")
        w.set_default_size(640, 420)
        w.set_child(Gtk.Label(label=f"janela de teste {i}"))
        w.present()
app.connect("activate", go)
app.run([])
"""


def run(*cmd, check=True):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=20, check=check).stdout


def hypr(what):
    return json.loads(run("hyprctl", "-j", what))


def repl(code):
    return run("hyprctl", "repl", code).strip()


def stats():
    return json.loads(run("qs", "-c", "spatial", "ipc", "call", "overview", "stats"))


def ipc(fn):
    run("qs", "-c", "spatial", "ipc", "call", "overview", fn)


def capture_failures():
    """Capturas que o Quickshell não conseguiu criar e repete logo a seguir (ciclo)."""
    log = subprocess.run(["qs", "log", "-c", "spatial"], capture_output=True, text=True, timeout=60).stdout
    return log.count("Backbuffer creation failed")


def qs_pid():
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                argv = f.read().split(b"\0")
        except OSError:
            continue
        if argv and argv[0].endswith(b"quickshell") and b"spatial" in argv:
            return int(pid)
    sys.exit("quickshell -c spatial não está a correr")


def pss_mb(pid):
    with open(f"/proc/{pid}/smaps_rollup") as f:
        for line in f:
            if line.startswith("Pss:"):
                return int(line.split()[1]) / 1024
    return 0.0


def ticks(pid):
    with open(f"/proc/{pid}/stat") as f:
        fields = f.read().rsplit(")", 1)[1].split()
    return int(fields[11]) + int(fields[12])


def cpu_during(pid, action, seconds):
    t0, c0 = time.monotonic(), ticks(pid)
    action()
    rest = seconds - (time.monotonic() - t0)
    if rest > 0:
        time.sleep(rest)
    return 100 * (ticks(pid) - c0) / CLK / (time.monotonic() - t0)


def bench_windows():
    return [c for c in hypr("clients") if c["class"].startswith(CLASS)]


def free_spaces():
    active = {m["activeWorkspace"]["id"] for m in hypr("monitors")}
    return [ws for ws in (4, 5, 9, 10, 3, 8) if ws not in active][:4]


def wait(cond, timeout, step=0.05):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(step)
    return cond()


def churn(wins, spaces, moves):
    def go():
        for i in range(moves):
            w = wins[i % len(wins)]
            ws = spaces[(i + 1) % len(spaces)] if i % 2 == 0 else int(w["workspace"]["id"])
            run("hyprctl", "dispatch",
                f'hl.dsp.window.move({{ workspace = {ws}, follow = false, window = "address:{w["address"]}" }})')
            time.sleep(0.15)
    return go


SHOTS = None


def shot(name):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        subprocess.run(["grim", os.path.join(SHOTS, name + ".png")], timeout=10, check=False)


def measure(pid, n, spaces, open_views):
    apps = [subprocess.Popen([sys.executable, "-c", GTK_APP, str(n // len(spaces) + (i < n % len(spaces))),
                              f"{CLASS}{ws}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for i, ws in enumerate(spaces)]
    try:
        if not wait(lambda: len(bench_windows()) >= n, 30, 0.3):
            sys.exit(f"só abriram {len(bench_windows())} de {n} janelas")
        time.sleep(1.5)
        wins = bench_windows()
        if any(w["workspace"]["id"] not in spaces for w in wins):
            sys.exit("as janelas de teste não foram para os workspaces de teste")
        r = {"janelas": n, "total": len(hypr("clients"))}
        f0 = capture_failures()
        s0 = stats()
        r["fechada"] = {"cartoes": s0["cards"], "previews": s0["previews"], "pss_mb": round(pss_mb(pid), 1),
                        "cpu_repouso": round(cpu_during(pid, lambda: None, 3), 2)}
        r["fechada"]["cpu_mudancas"] = round(cpu_during(pid, churn(wins, spaces, 20), 4), 2)
        r["fechada"]["previews_recriados"] = stats()["previewsCreated"] - s0["previewsCreated"]
        r["fechada"]["falhas_captura"] = (f1 := capture_failures()) - f0
        if open_views:
            r["aberta"] = open_overview(pid, wins, spaces, n)
            r["aberta"]["falhas_captura"] = (f2 := capture_failures()) - f1
            r["alt_tab"] = alt_tab(pid, n)
            r["alt_tab"]["falhas_captura"] = capture_failures() - f2
        return r
    finally:
        for app in apps:
            app.terminate()
        for app in apps:
            app.wait(10)
        wait(lambda: not bench_windows(), 10)


def open_overview(pid, wins, spaces, n):
    s0 = stats()
    ipc("open")
    wait(lambda: stats()["armed"], 2)
    r = {"arm_ms": stats()["armMs"], "por": stats()["armedBy"]}
    time.sleep(0.6)
    s = stats()
    r.update(cartoes=s["cards"], previews=s["previews"], capturas=s["captures"], pss_mb=round(pss_mb(pid), 1))
    shot(f"vista-{n}")
    r["cpu_aberta"] = round(cpu_during(pid, lambda: None, 2), 1)
    r["cpu_mudancas"] = round(cpu_during(pid, churn(wins, spaces, 10), 2.5), 1)
    r["previews_recriados"] = stats()["previewsCreated"] - s0["previewsCreated"] - s["previews"] + s0["previews"]
    ipc("close")
    wait(lambda: not stats()["opened"], 2)
    time.sleep(0.6)
    return r


def alt_tab(pid, n):
    ipc("switchNext")
    time.sleep(0.4)
    s = stats()
    r = {"celulas": s["cells"], "capturas": s["captures"], "pss_mb": round(pss_mb(pid), 1)}
    r["cpu_aberto"] = round(cpu_during(pid, lambda: None, 1.5), 1)
    for _ in range(25):
        ipc("switchNext")
    time.sleep(0.5)  # a fila desliza 160 ms até à seleção
    st = json.loads(run("qs", "-c", "spatial", "ipc", "call", "overview", "switchState"))
    shot(f"alt-tab-{n}")
    r["selecao"] = st["index"]
    r["selecao_visivel"] = st.get("selectionVisible")
    ipc("switchCancel")
    time.sleep(0.4)
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("janelas", nargs="*", type=int, default=[10, 30, 60])
    ap.add_argument("--abrir", action="store_true", help="abre também a vista e o Alt+Tab")
    ap.add_argument("--ecra", metavar="DIR", help="guarda capturas de ecrã da vista e do Alt+Tab")
    a = ap.parse_args()
    global SHOTS
    SHOTS = a.ecra
    if bench_windows():
        sys.exit("já há janelas de teste abertas")
    pid = qs_pid()
    spaces = free_spaces()
    rules = ", ".join(
        f'hl.window_rule({{ name = "spatial-bench-{ws}-{os.getpid()}", match = {{ class = "^spatial\\\\.bench{ws}$" }}, '
        f'workspace = "{ws} silent", no_initial_focus = true }})' for ws in spaces)
    repl(f"spatial_bench = {{ {rules} }}; return #spatial_bench")
    out = {"monitores": len(hypr("monitors")), "workspaces_teste": spaces, "resultados": []}
    try:
        for n in a.janelas:
            out["resultados"].append(measure(pid, n, spaces, a.abrir))
            print(json.dumps(out["resultados"][-1], ensure_ascii=False), file=sys.stderr)
    finally:
        repl("for _, r in ipairs(spatial_bench or {}) do r:set_enabled(false) end; spatial_bench = nil; return 0")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
