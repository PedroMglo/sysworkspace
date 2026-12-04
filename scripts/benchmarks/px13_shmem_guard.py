"""Bounded root supervisor for per-size internal shmem THP trials on the PX13."""

import json
import os
from pathlib import Path
import re
import select
import signal
import socket
import sys
import time

ROOT = Path("/sys/kernel/mm/transparent_hugepage")
SIZES = (2048, 64, 16, 8)
AC = Path("/sys/class/power_supply/AC0/online")


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def policy(kib):
    return ROOT / f"hugepages-{kib}kB/shmem_enabled"


def selected(path):
    return re.search(r"\[([^\]]+)\]", path.read_text())[1]


def state():
    return {p.parent.name: selected(p) for p in ROOT.glob("hugepages-*/shmem_enabled")}


def admission():
    require(AC.read_text().strip() == "1", "AC disconnected")
    available = int(
        re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1]
    )
    require(available > 6 * 1024**2, "low available memory")


def handshake(stage, seconds):
    print(json.dumps(dict(stage=stage, policies=state())), flush=True)
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        admission()
        if select.select([sys.stdin], [], [], 1)[0]:
            require(sys.stdin.readline() == "done\n", "reader cancelled")
            return
    raise TimeoutError("shmem stage expired")


def cycle(kib, initial, stage):
    require(state() == initial, "a policy changed before this trial")
    node = policy(kib)
    key = node.parent.name
    try:
        node.write_text("within_size")
        require(
            state() == initial | {key: "within_size"}, "candidate readback mismatch"
        )
        handshake(stage, 45)
    finally:
        require(
            selected(node) in ("within_size", initial[key]), "conflicting policy writer"
        )
        node.write_text(initial[key])
        require(state() == initial, "restore readback mismatch")


def main():
    require(os.geteuid() == 0 and "PKEXEC_UID" in os.environ, "use native pkexec")
    require(
        Path("/sys/class/dmi/id/product_name").read_text().strip()
        == "ProArt PX13 HN7306WV_HN7306WV",
        "wrong host",
    )
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, signal.SIG_IGN)
    with socket.socket(socket.AF_UNIX) as lock:
        lock.bind("\0sysworkspace.px13.shmem-trial")
        admission()
        initial = state()
        require(
            selected(ROOT / "shmem_enabled") == "never"
            and all(
                value == ("inherit" if name == "hugepages-2048kB" else "never")
                for name, value in initial.items()
            ),
            "unexpected initial shmem policy",
        )
        for i, sequence in enumerate((SIZES, SIZES[::-1]), 1):
            handshake(f"{i}-begin", 60)
            for kib in sequence:
                cycle(kib, initial, f"{i}-{kib}")
            handshake(f"{i}-end", 60)
        require(state() == initial, "final restore mismatch")
        print(json.dumps(dict(stage="final", policies=initial)), flush=True)


if __name__ == "__main__":
    main()
