"""Brief CPUFreq probe admission test. Use a reviewed root-owned copy under /run."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import secrets
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
if os.getuid() != 0 or ROOT.parent != Path("/run") or ROOT.stat().st_uid or ROOT.stat().st_mode & 0o022:
    raise SystemExit("run a hash-verified private copy under /run as root")
sys.path.insert(0, str(ROOT))
import trace_capture as trace  # noqa: E402


def kernel_diagnostic(group, probe):
    """Return only a parser diagnostic preceding this exact probe's command."""
    try:
        lines = (trace.TRACE / "error_log").read_text().splitlines()
    except OSError:
        return None
    for i in reversed(range(len(lines))):
        if not re.search(r":" + re.escape(group + "/" + probe) + r"\s", lines[i]):
            continue
        for previous in reversed(lines[max(0, i-3):i]):
            if "error: " in previous:
                msg = previous.split("error: ", 1)[1].strip()
                if re.fullmatch(r"[a-zA-Z0-9 '()/_.:-]{1,140}", msg) and not re.search(r"(?:0x)?[a-fA-F0-9]{8,}", msg):
                    return msg
    return None


def interrupted(signum, frame):
    raise RuntimeError(f"signal {signum}")


def main():
    os.umask(0o077)
    name = "sw_cpu_verify_" + secrets.token_hex(5)
    trace.GROUP = name
    instance = trace.TRACE / "instances" / name
    group = trace.TRACE / "events" / name
    if instance.exists() or group.exists():
        raise SystemExit("reserved name in use")
    before = time.monotonic_ns()
    counts = Counter()
    observations = {}
    failures = []
    trace_end = {}

    def record(row):
        event = row["event"]
        counts[event] += 1
        if event == "observe":
            observations[str(row["cpu"])] = {k: row.get(k) for k in ("effective", "aggregate", "user_req", "boost_req")}
        elif event == "probe_unavailable":
            failures.append(dict(row, kernel_diagnostic=kernel_diagnostic(name, row["probe"])))
        elif event == "trace_end":
            trace_end.update(row)

    def read_limits():
        return {str(c): int(Path(f"/sys/devices/system/cpu/cpufreq/policy{c}/scaling_max_freq").read_text())
                for c in trace.CPUS}

    capture = trace.Capture(record)
    first = {}
    last = {}
    error = None
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGALRM):
        signal.signal(sig, interrupted)
    signal.alarm(20)
    try:
        capture.start(())
        first = read_limits()
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline and len(capture.policies) != len(trace.CPUS):
            capture.drain()
            time.sleep(.01)
        capture.bind_qos()
        last = read_limits()
        capture.drain()
    except (OSError, RuntimeError) as exc:
        error = {"type": type(exc).__name__, "errno": getattr(exc, "errno", None)}
    finally:
        signal.alarm(0)
        try:
            capture.close()
        except OSError as exc:
            error = {"stage": "close", "errno": exc.errno}
        # If normal teardown stopped midway, recover only this group's known probes.
        if capture.owns_instance and instance.exists():
            (instance / "tracing_on").write_text("0")
            instance.rmdir()
        for probe in reversed(trace.PROBES):
            if (group / probe).exists():
                trace.append_control(trace.TRACE / "dynamic_events", f"-:{name}/{probe}")

    cleaned = not instance.exists() and not group.exists()
    all_observed = all(str(c) in observations and observations[str(c)]["effective"] == last.get(str(c))
                       for c in trace.CPUS)
    passed = (not error and not failures and cleaned and all_observed and capture.qos_ready
              and capture.enabled == set(trace.PROBES) and capture.static == {"cpu_frequency_limits"}
              and trace_end.get("overruns") == 0 and trace_end.get("unparsed") == 0)
    print(json.dumps({"kernel": os.uname().release, "kernel_build_id_checked": trace.subprocess.check_output(
                          ["/usr/bin/perf", "buildid-list", "--kernel"], text=True, timeout=3).strip(),
                      "group": name, "start_monotonic_ns": before, "end_monotonic_ns": time.monotonic_ns(),
                      "initial_max_khz": first, "final_max_khz": last, "observed": observations,
                      "enabled": sorted(capture.enabled), "static": sorted(capture.static),
                      "qos_bound": capture.qos_ready, "counts": dict(counts), "failures": failures,
                      "error": error, "trace_end": trace_end, "cleaned": cleaned, "passed": passed},
                     indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
