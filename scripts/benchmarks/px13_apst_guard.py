"""Root side of the bounded PX13 APST trial. Run by px13_apst_trial.py via pkexec."""

import json
import os
from pathlib import Path
import re
import select
import signal
import socket
import subprocess
import sys
import time


CTRL = Path("/sys/class/nvme/nvme0")
QOS = CTRL / "power/pm_qos_latency_tolerance_us"
AC = Path("/sys/class/power_supply/AC0/online")
BASE = [(100, 3)] * 3 + [(2000, 4)] + [(0, 0)] * 28
CANDIDATE = BASE[:3] + [(0, 0)] * 29


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def identity():
    fields = ("model", "firmware_rev", "device/vendor", "device/device", "state")
    values = [(CTRL / key).read_text().strip() for key in fields]
    require(
        values == ["MTFDKBK1T0QFM-1BD1AABGB", "V3MA101", "0x1344", "0x5413", "live"],
        "unexpected NVMe controller",
    )
    return (CTRL / "serial").read_text().strip(), CTRL.resolve()


def nvme(*args):
    return subprocess.check_output(["/usr/bin/nvme", *args], text=True, timeout=5)


def table():
    value = nvme("get-feature", "/dev/nvme0", "-f", "0x0c", "-H")
    require("Enable (APSTE): Enabled" in value, "APST enable mismatch")
    pattern = r"ITPT\): (\d+) ms\s+Idle Transition Power State\s+\(ITPS\): (\d+)"
    return [tuple(map(int, pair)) for pair in re.findall(pattern, value)]


def send(label, budget, entries):
    print(
        json.dumps(dict(stage=label, budget_us=budget, apste=True, entries=entries)),
        flush=True,
    )


def command(expected, seconds, budget):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        require(AC.read_text().strip() == "1", "AC detached")
        require(
            QOS.read_text().strip() == budget, "concurrent latency tolerance change"
        )
        ready, _, _ = select.select([sys.stdin], [], [], 1)
        if ready:
            require(
                sys.stdin.readline() == expected + "\n",
                "parent disconnected or cancelled",
            )
            return
    raise TimeoutError("APST trial deadline")


def verified(budget, expected):
    entries = table()
    require(
        QOS.read_text().strip() == budget and entries == expected,
        "APST readback mismatch",
    )
    return entries


def main():
    require(os.geteuid() == 0 and "PKEXEC_UID" in os.environ, "native pkexec required")
    # EOF and the monotonic deadline remain effective if a terminal closes or
    # the parent is killed. Do not lose the finally block to a group signal.
    for sig in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, signal.SIG_IGN)
    with socket.socket(socket.AF_UNIX) as lock:
        lock.bind("\0sysworkspace.px13.nvme0.apst-trial")
        original = identity()
        baseline = verified("100000", BASE)
        send("A", 100000, baseline)
        per_file = sys.argv[1:] == ["--per-file"]
        for _ in range(12 if per_file else 1):
            command("candidate", 30 if per_file else 240, "100000")
            require(identity() == original, "controller replaced before trial")
            verified("100000", baseline)
            try:
                QOS.write_text("15000")
                send("B", 15000, verified("15000", CANDIDATE))
                command("restore", 10 if per_file else 200, "15000")
            finally:
                require(
                    identity() == original, "cannot restore to a different controller"
                )
                if QOS.read_text().strip() == "15000":
                    QOS.write_text("100000")
                restored = verified("100000", baseline)
                send("A2", 100000, restored)
        command("finish", 240, "100000")
        send("final", 100000, verified("100000", baseline))


if __name__ == "__main__":
    main()
