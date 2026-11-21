#!/usr/bin/env python3
"""Measure a disposable WezTerm renderer on a focused AOC monitor, without screenshots."""

import argparse
import csv
import errno
import fcntl
import json
import math
import os
import pty
import re
import select
from pathlib import Path
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import termios
import time
import tty


def monitors():
    data = json.loads(subprocess.check_output(["hyprctl", "-j", "monitors"], timeout=2))
    return [
        {
            "connector": m["name"], "aoc": "aoc" in m.get("make", "").lower(),
            "width": m["width"], "height": m["height"], "hz": m["refreshRate"],
            "scale": m["scale"], "vrr": m["vrr"], "focused": m["focused"],
        }
        for m in data
    ]


def pager():
    """Bridge the dedicated pane to less, retaining only synthetic prompt position changes."""
    folder = Path.cwd()
    document = folder / "documento.txt"
    mark = re.compile(rb"AOC@(\d+)!")
    env = os.environ.copy()
    for key in ("LESS", "LESSOPEN", "LESSCLOSE", "LESSKEYIN", "LESSKEYIN_SYSTEM"):
        env.pop(key, None)
    env.update(LESSHISTFILE="-", LESSSECURE="1")
    input_fd = sys.stdin.fileno()
    rows = os.get_terminal_size(input_fd).lines
    minimum_jump = max(2, rows // 2)
    original = termios.tcgetattr(input_fd)
    size = fcntl.ioctl(input_fd, termios.TIOCGWINSZ, bytes(8))
    pid, master = pty.fork()
    if pid == 0:
        fcntl.ioctl(0, termios.TIOCSWINSZ, size)
        os.execvpe("less", ["less", "-S", "-PsAOC@%lt!  PageDown / PageUp", "--", str(document)], env)
    previous = None
    changes = []
    tail = b""
    start = time.monotonic()
    try:
        tty.setraw(input_fd)
        while time.monotonic() - start < 11:
            readable = select.select([input_fd, master], [], [], .25)[0]
            if input_fd in readable:
                # Relay bytes only within this disposable pane; never log input.
                keys = os.read(input_fd, 4096)
                if not keys:
                    break
                os.write(master, keys)
            if master not in readable:
                continue
            try:
                chunk = os.read(master, 8192)
            except OSError as error:
                if error.errno == errno.EIO:
                    break
                raise
            if not chunk:
                break
            sys.stdout.buffer.write(chunk)
            sys.stdout.buffer.flush()
            combined = tail + chunk
            for event in mark.finditer(combined):
                if event.end() <= len(tail):
                    continue
                line = int(event[1])
                if previous is not None and abs(line - previous) >= minimum_jump:
                    changes.append((time.monotonic() - start, line > previous))
                previous = line
            tail = combined[-24:]
    finally:
        termios.tcsetattr(input_fd, termios.TCSADRAIN, original)
        os.close(master)
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        os.waitpid(pid, 0)
    bins = [sum(second <= elapsed < second + 1 for elapsed, _ in changes)
            for second in range(11)]
    (folder / "interaction.json").write_text(json.dumps({
        "pager": "less", "terminal_rows": rows, "minimum_jump_lines": minimum_jump,
        "downward_page_positions": sum(down for _, down in changes),
        "upward_page_positions": sum(not down for _, down in changes),
        "position_changes_per_s": bins,
    }), encoding="utf-8")


def frame_times(path):
    with path.open(newline="", encoding="utf-8") as stream:
        rows = csv.reader(stream)
        for row in rows:
            names = [col.strip().lower() for col in row]
            if "frametime" in names:
                column = names.index("frametime")
                break
        else:
            return []
        samples = []
        for row in rows:
            if len(row) <= column:
                continue
            try:
                ms = float(row[column])
            except ValueError:
                continue
            if math.isfinite(ms) and ms > 0:
                samples.append(ms)
        return samples


def capture(target):
    with tempfile.TemporaryDirectory(prefix="wezterm-aoc-", dir="/tmp") as directory:
        folder = Path(directory)
        (folder / "documento.txt").write_text(
            "".join(f"Linha {i:06} | Registo de teste do paginador\n" for i in range(1, 8001)),
            encoding="utf-8",
        )
        config = folder / "MangoHud.conf"
        config.write_text(
            f"no_display\npermit_upload=0\nautostart_log=2\nlog_duration=6\n"
            f"log_interval=0\noutput_folder={folder}\n", encoding="utf-8",
        )
        env = os.environ.copy()
        env.pop("MANGOHUD_CONFIG", None)
        env["MANGOHUD_CONFIGFILE"] = str(config)
        cmd = [
            "mangohud", "wezterm-gui", "--config", 'exit_behavior="Close"', "start",
            "--no-auto-connect", "--always-new-process", "--class", "sysworkspace-aoc-probe",
            "--cwd", directory, "--", sys.executable, str(Path(__file__).resolve()), "--pager",
        ]
        with subprocess.Popen(cmd, cwd=folder, env=env, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL) as process:
            deadline = time.monotonic() + 20
            try:
                while process.poll() is None:
                    if time.monotonic() > deadline:
                        raise SystemExit("Tempo de execução excedido.")
                    if target not in monitors():
                        raise SystemExit("Mudaram o foco ou as condições do monitor durante o ensaio.")
                    time.sleep(.75)
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
            if process.returncode:
                raise SystemExit("A instância de teste do WezTerm terminou com erro.")
        stats_path = folder / "interaction.json"
        if not stats_path.exists():
            raise SystemExit("O paginador não devolveu contagens de navegação.")
        interaction = json.loads(stats_path.read_text(encoding="utf-8"))
        validate_interaction(interaction)
        logs = [frame_times(path) for path in folder.glob("*.csv")]
        candidates = [values for values in logs if len(values) >= 30]
        if len(candidates) != 1:
            raise SystemExit("MangoHud não forneceu uma única série de frametimes utilizável.")
        values = candidates[0]
        if not 5 <= sum(values) / 1000 <= 7:
            raise SystemExit("Os intervalos do CSV não cobrem a janela de seis segundos.")
        return values, interaction


def validate_interaction(interaction):
    bins = interaction["position_changes_per_s"]
    if (interaction["downward_page_positions"] < 2 or interaction["upward_page_positions"] < 2
            or sum(n > 0 for n in bins[1:9]) < 5):
        raise SystemExit("Navegação insuficiente: usar PageDown e PageUp ao longo do ensaio.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", help="abrir um documento de teste no less dentro do WezTerm no AOC focado")
    parser.add_argument("--pager", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.pager:
        pager()
        return
    displays = monitors()
    tools = {name: shutil.which(name) is not None for name in ("mangohud", "wezterm-gui", "less")}
    if not args.run:
        print(json.dumps({"monitors": displays, "tools": tools}, ensure_ascii=False))
        return
    target = next((m for m in displays if m["aoc"] and m["focused"]), None)
    if target is None:
        raise SystemExit("AOC ausente ou sem foco. Nenhuma janela de teste foi aberta.")
    if not all(tools.values()) or not sys.stdin.isatty():
        raise SystemExit("A medição precisa de MangoHud, wezterm-gui e um terminal para confirmar o ecrã.")
    print("Na janela de teste, mantenha PageDown e PageUp premidas alternadamente, 2 s cada, durante 11 s. "
          "Comece logo que aparecer o documento e mantenha a navegação ativa.",
          file=sys.stderr, flush=True)
    samples, interaction = capture(target)
    print("O documento do less ficou visível no AOC durante todo o ensaio? [sim/não]",
          file=sys.stderr, flush=True)
    if sys.stdin.readline().strip().lower() != "sim":
        raise SystemExit("Localização da superfície por confirmar. Amostra descartada.")
    values = sorted(samples)
    frame_ms = 1000 / target["hz"]
    print(json.dumps({
        "monitor": target, "interaction": interaction, "source": "MangoHud application frametime", "count": len(samples),
        "median_ms": statistics.median(values), "p95_ms": values[math.ceil(.95 * len(values)) - 1],
        "p99_ms": values[math.ceil(.99 * len(values)) - 1], "max_ms": values[-1],
        "over_1_5_nominal_monitor_periods": sum(v > 1.5 * frame_ms for v in values),
        "frametime_ms": samples,
    }))


if __name__ == "__main__":
    main()
