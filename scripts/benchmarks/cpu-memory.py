#!/usr/bin/env python3
"""Bounded CPU and memory probes. Run on Linux, serially on an otherwise idle host."""
import argparse
import math
import os
from pathlib import Path
import signal
import statistics
import subprocess
import tempfile
import time


def sample(command, temperature, freq):
    """Measure timer wakeups in the parent while the low-priority group runs."""
    wake = []
    temperatures = []
    clocks = []
    if temperature and int(temperature.read_text()) >= 85000:
        raise RuntimeError("CPU at or above the test stop temperature (85 C)")
    started = time.monotonic()
    with subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        start_new_session=True,
        env={**os.environ, "LC_ALL": "C"},
    ) as proc:
        try:
            next_sample = started
            while proc.poll() is None:
                now = time.monotonic()
                if now >= next_sample:
                    next_sample = now + 0.05
                    if temperature:
                        temperatures.append(int(temperature.read_text()) / 1000)
                        if temperatures[-1] >= 85:
                            raise RuntimeError("CPU at or above the test stop temperature (85 C)")
                    if freq.is_file():
                        clocks.append(int(freq.read_text()) / 1000)
                if now - started > 10:
                    raise TimeoutError(command)
                tick = time.monotonic()
                time.sleep(0.005)
                wake.append(max(0, (time.monotonic() - tick - 0.005) * 1e6))
            output = proc.communicate()[0]
            if proc.returncode:
                raise RuntimeError(output)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
    wake.sort()
    p95 = wake[math.ceil(len(wake) * 0.95) - 1] if wake else 0
    return output, p95, max(temperatures, default=None), max(clocks, default=None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", default=0, type=int, help="logical CPU for single-worker tests")
    parser.add_argument("--multi", default="0,1,2,3", help="2-4 distinct logical CPUs")
    args = parser.parse_args()
    multi = list(map(int, args.multi.split(",")))
    allowed = os.sched_getaffinity(0)
    if not (2 <= len(set(multi)) == len(multi) <= 4 and {*multi, args.cpu} <= allowed):
        parser.error("select 2-4 distinct available logical CPUs and an allowed single CPU")
    free = next(line.split()[1] for line in Path("/proc/meminfo").read_text().splitlines()
                if line.startswith("MemAvailable:"))
    if int(free) < 1024 * 1024:
        parser.error("need 1 GiB of available RAM")
    temperature = next((p.parent / "temp1_input" for p in Path("/sys/class/hwmon").glob("hwmon*/name")
                        if p.read_text().strip() == "k10temp"), None)
    freq = Path(f"/sys/devices/system/cpu/cpu{args.cpu}/cpufreq/cpuinfo_avg_freq")
    sha = ["openssl", "speed", "-elapsed", "-seconds", "1", "-bytes", "16384", "-evp", "sha256", "-mr"]
    print("loadavg", os.getloadavg(), "MemAvailable_KiB", free, "CPU temperature sensor", bool(temperature))
    with tempfile.TemporaryDirectory() as work:
        tool = str(Path(work) / "mem")
        source = Path(__file__).resolve().with_name("memory-baseline.c")
        subprocess.run(["cc", "-O2", "-Wall", "-Wextra", "-fno-builtin-memcpy", str(source), "-o", tool],
                       check=True, timeout=20)
        probes = [
            ("timer baseline", ["sleep", "1"]),
            ("sha single MB/s", sha),
            ("sha multi MB/s", sha + ["-multi", str(len(multi))]),
            ("copy GB/s", [tool, "copy"]),
            ("chase ns/load", [tool, "chase"]),
        ]
        for name, operation in probes:
            cpus = args.multi if name.startswith("sha multi") else str(args.cpu)
            cmd = ["taskset", "-c", cpus, "nice", "-n", "5", *operation]
            values = []
            for repeat in range(4):
                output, p95, temp, clock = sample(cmd, temperature, freq)
                if operation[0] == "openssl":
                    record = next(line for line in reversed(output.splitlines()) if line.startswith("+F:"))
                    score = float(record.split(":")[-1]) / 1e6
                elif operation[0] == "sleep":
                    score = p95
                else:
                    score = float(output.split()[0])
                print(name, "warmup" if repeat == 0 else repeat, f"{score:.3f}",
                      f"wake_p95_us={p95:.1f}", f"Tmax_C={temp}", f"peak_sample_MHz={clock}", flush=True)
                if repeat:
                    values.append(score)
            print(name, "median", statistics.median(values), "range", min(values), max(values))


if __name__ == "__main__":
    main()
