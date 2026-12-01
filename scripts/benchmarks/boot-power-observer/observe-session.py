"""Bounded CPUFreq session capture; execute a hash-verified root copy in /run."""
import argparse
import json
import os
from pathlib import Path
import secrets
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import trace_capture as trace  # noqa: E402


class RecordBudget:
    """Stop collection at the cap without disrupting tracefs teardown."""
    def __init__(self, limit=20000):
        self.limit = limit
        self.retained = 0
        self.dropped = 0
        self.truncated = False

    def __call__(self, row):
        if row.get("cpu", row.get("cpu_id")) not in (None, *trace.CPUS) and row["event"] != "sample":
            return
        terminal = row["event"] in ("trace_end", "end", "error")
        if not terminal and self.retained >= self.limit:
            self.truncated = True
            self.dropped += 1
            return
        if not terminal:
            self.retained += 1
        print(json.dumps({"record_mono_s": time.monotonic(), **row}), flush=True)


def main():
    if os.getuid() != 0 or ROOT.parent != Path("/run") or ROOT.stat().st_uid or ROOT.stat().st_mode & 0o022:
        raise SystemExit("run a hash-verified private copy under /run as root")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, choices=range(1, 1801), default=600)
    args = parser.parse_args()
    os.umask(0o077)
    trace.GROUP = "sw_session_" + secrets.token_hex(5)
    stop = False
    record = RecordBudget()

    def interrupt(signum, frame):
        nonlocal stop
        stop = True

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, interrupt)
    capture = trace.Capture(record)
    start = time.monotonic()
    try:
        capture.start(())
        next_sample = start
        while not stop and not record.truncated and time.monotonic() - start < args.seconds:
            if time.monotonic() >= next_sample:
                values = {}
                for cpu in trace.CPUS:
                    base = Path(f"/sys/devices/system/cpu/cpufreq/policy{cpu}")
                    values[str(cpu)] = {name: (base / name).read_text().strip() for name in (
                        "scaling_max_freq", "energy_performance_preference", "scaling_governor")}
                record({"event": "sample", "cpu": values})
                next_sample = time.monotonic() + 1
            capture.drain()
            capture.bind_qos()
            time.sleep(.05)
    finally:
        try:
            capture.close()
        finally:
            record({"event": "end", "elapsed_s": time.monotonic() - start,
                    "enabled": sorted(capture.enabled), "qos_ready": capture.qos_ready,
                    "truncated": record.truncated, "dropped": record.dropped,
                    "cleaned": not capture.instance.exists() and not (trace.TRACE / "events" / trace.GROUP).exists()})


if __name__ == "__main__":
    main()
