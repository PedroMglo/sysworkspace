"""Collect repeated, hash-frozen CUDA arms with the same preceding warm-up.

No policy change. Stop owned work if a new graphical window appears. Raw and
GPU identity stay under local/. Run this protocol unchanged in both states.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import time

from workload_guard import external_workloads, processes

REPO = Path(__file__).resolve().parents[3]
BASE = REPO / ".build/px13-gpu-unlock-d28c4854"
RAW = REPO / "local/px13-unlock-20261201"
PINS = {"tensor_modes_issue_sm89.cubin": "a9f401ba7ab806054a03c3fd28729b79fee3516b1224f2bfbdf78cce43c0f5e0",
        "validate_gemm": "fd394b86685e3a6a631be803eb2d5d69fb8e86b0071559ca8bf0a8f4b5adc1d8",
        "gemm_bench": "70720bafc7465f4bd7bc0b8f47fe012f492a7754c8cfdc32207d3b6fedb73ba9",
        "mma_bench": "09fe05972d4d34d1f2c6edbf0992bc6f6677bf6a5d601f87daaba32b66fe01af"}


def windows():
    value = subprocess.check_output(["pet-desktop", "windows"], text=True, timeout=3)
    return {row["address"] for row in json.loads(value)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label")
    parser.add_argument("--arms", type=int, choices=(1, 2, 3), default=2)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9-]{1,60}", args.label) or os.getuid() == 0:
        raise SystemExit("ordinary owner and simple output label required")
    os.umask(0o077)
    busy = external_workloads()
    if busy:
        raise SystemExit("External workload preserved; no probes started: " + json.dumps(busy))
    for name, expected in PINS.items():
        if hashlib.sha256((BASE / name).read_bytes()).hexdigest() != expected:
            raise SystemExit("probe changed: " + name)
    identity = json.loads((RAW / "sm-rates-original.json").read_text())["gpu"].split(",")
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    dest = RAW / ("boot-" + boot) / args.label
    dest.parent.mkdir(mode=0o700, exist_ok=True)
    dest.mkdir(mode=0o700)
    initial_windows = windows()
    runner = BASE / "source/diagnostics/bench/tensor_modes_driver_runner.py"
    commands = [("tensor", ["python3", str(runner), str(BASE / "tensor_modes_issue_sm89.cubin"),
                             "--sha256", PINS["tensor_modes_issue_sm89.cubin"],
                             "--expect-uuid", identity[0].strip(), "--expect-power-limit", identity[4].strip(),
                             "--iters", "20000", "--reps", "3"]),
                ("validate", [str(BASE / "validate_gemm")]),
                ("gemm", [str(BASE / "gemm_bench")]),
                ("mma", [str(BASE / "mma_bench"), "20000", "3"])]
    record = {"boot_id": boot, "label": args.label, "pins": PINS, "arms": [],
              "started_ns": time.time_ns(), "warmup": "same tensor then numerical check before GEMM"}
    unit = "sysworkspace-ada-comparison-inhibit.service"
    subprocess.run(["systemd-run", "--user", "--unit=" + unit, "--collect", "--property=RuntimeMaxSec=600",
                    "/usr/bin/systemd-inhibit", "--what=sleep", "--mode=block",
                    "--why=Sysworkspace-Ada-matched-probes", "/usr/bin/sleep", "600"], check=True)
    try:
        for index in range(args.arms):
            if (Path("/sys/class/power_supply/AC0/online").read_text().strip() != "1"
                    or Path("/sys/firmware/acpi/platform_profile").read_text().strip() != "performance"):
                raise RuntimeError("power/profile changed")
            deadline = time.monotonic() + 90
            while True:
                busy = external_workloads()
                if busy:
                    raise RuntimeError("external workload preserved: " + json.dumps(busy))
                if windows() - initial_windows:
                    raise RuntimeError("owner activity: new window; tests stopped")
                status = subprocess.check_output(["nvidia-smi", "--query-gpu=temperature.gpu,utilization.gpu",
                                                   "--format=csv,noheader,nounits"], text=True, timeout=4)
                temp, busy = map(float, status.split(","))
                if temp <= 46 and busy <= 5:
                    break
                if time.monotonic() > deadline:
                    raise RuntimeError("comparable cool/idle state not reached")
                time.sleep(2)
            arm = {"index": index, "initial_gpu_c": temp, "started_mono_s": time.monotonic(), "commands": []}
            record["arms"].append(arm)
            for name, command in commands:
                busy = external_workloads()
                if busy:
                    raise RuntimeError("external workload preserved: " + json.dumps(busy))
                with (dest / f"arm{index}-{name}.txt").open("x") as out, (dest / f"arm{index}-{name}.csv").open("x") as err:
                    process = subprocess.Popen(["python3", str(REPO / "scripts/benchmarks/run-cuda-baseline.py"),
                                                "--power-limit", "--", *command], stdout=out, stderr=err)
                    interrupted = False
                    try:
                        supervisor_identity = processes().get(process.pid)
                        if supervisor_identity is None:
                            raise RuntimeError("own supervisor identity unavailable")
                        owned = (process.pid, supervisor_identity["starttime"])
                        while process.poll() is None:
                            busy = external_workloads(owned=owned)
                            if busy or windows() - initial_windows:
                                interrupted = True
                                break
                            time.sleep(1)
                    finally:
                        if process.poll() is None:
                            process.send_signal(signal.SIGINT)  # supervisor's finally stops its CUDA child
                            process.wait(timeout=10)
                    arm["commands"].append({"name": name, "returncode": process.returncode})
                if interrupted or process.returncode:
                    raise RuntimeError("owner interruption or probe failure: " + name)
            print(json.dumps({"arm_complete": index, "initial_gpu_c": temp}), flush=True)
        record["status"] = "passed"
    except Exception as error:
        record.update(status="stopped", error=str(error))
        raise
    finally:
        record["completed_ns"] = time.time_ns()
        (dest / "receipt.json").write_text(json.dumps(record, indent=2))
        subprocess.run(["systemctl", "--user", "stop", unit], check=False)


if __name__ == "__main__":
    main()
