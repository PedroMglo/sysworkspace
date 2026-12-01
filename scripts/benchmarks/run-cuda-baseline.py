#!/usr/bin/env python3
"""Run a short, supervised benchmark on GPU 0. Emit NVML samples on stderr."""

import argparse
import os
import signal
import subprocess
import sys
import time


def query(fields):
    return subprocess.check_output(
        ["nvidia-smi", "-i", "0", "--query-gpu=" + fields,
         "--format=csv,noheader,nounits"],
        text=True, timeout=3,
    ).strip()


def run(command, deadline, include_power_limit=False):
    gpu = query("uuid")
    fields = ("temperature.gpu,power.draw,clocks.gr,clocks.mem,pcie.link.gen.current,"
              "pcie.link.width.current,pstate,utilization.gpu,utilization.memory,"
              "memory.used,clocks_event_reasons.active")
    if include_power_limit:
        fields += ",gpu.power.current_limit"
    initial = query(fields).split(",")
    if float(initial[0]) >= 77 or float(initial[7]) > 30:
        raise SystemExit("GPU busy or too hot to start")
    begin = time.monotonic()
    print("elapsed_s,monotonic_s," + fields, file=sys.stderr)
    proc = subprocess.Popen(command, start_new_session=True,
                            env={**os.environ, "CUDA_VISIBLE_DEVICES": gpu})
    try:
        while True:
            row = query(fields)
            now = time.monotonic()
            elapsed = now - begin
            print(f"{elapsed:.3f},{now:.6f},{row}", file=sys.stderr, flush=True)
            if proc.poll() is not None:
                return proc.returncode
            if float(row.split(",", 1)[0]) >= 83 or elapsed >= deadline:
                raise SystemExit("GPU temperature or time limit reached")
            time.sleep(0.1)
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deadline", type=int, choices=range(1, 46), default=45, metavar="1..45")
    parser.add_argument("--power-limit", action="store_true",
                        help="also sample the active power limit (requires driver support)")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="compiled CUDA benchmark and arguments")
    args = parser.parse_args()
    if args.command[:1] == ["--"]:
        args.command = args.command[1:]
    if not args.command:
        parser.error("a compiled CUDA benchmark command is required")
    raise SystemExit(run(args.command, args.deadline, args.power_limit))
