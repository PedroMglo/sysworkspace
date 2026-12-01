"""Bounded D3cold/D3hot/D3cold NVML availability test, restoring original policy.

Run with native root authentication on the qualified PX13. No driver unload,
power budget, parent policy or system suspend. CLI time is not GPU resume time.
"""
import json
import os
from pathlib import Path
import struct
import subprocess
import time

DEVICE = Path("/sys/bus/pci/devices/0000:c4:00.0")
STATE = Path("/var/lib/sysworkspace-rtd3-experiment")


def snapshot():
    return {name: (DEVICE / path).read_text().strip() for name, path in
            (("runtime", "power/runtime_status"), ("state", "power_state"),
             ("allowed", "d3cold_allowed"))}


def wait_state(expected):
    start = time.monotonic()
    while time.monotonic() - start < 45:
        value = snapshot()
        if value["runtime"] == "suspended" and value["state"] == expected:
            return value
        time.sleep(.25)
    raise TimeoutError("expected suspended " + expected + "; observed " + str(snapshot()))


def measure():
    before = snapshot()
    start = time.monotonic()
    done = subprocess.run(["/usr/bin/nvidia-smi", "-i", "0", "--query-gpu=uuid",
                           "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=8)
    result = {"before": before, "elapsed_s": time.monotonic() - start,
              "returncode": done.returncode, "stderr": done.stderr[-1000:]}
    if done.returncode:
        raise RuntimeError(str(result))
    return result


def main():
    if os.getuid() != 0:
        raise SystemExit("native root authentication required")
    if (os.uname().release != "7.3.6-200.fc44.x86_64"
            or (DEVICE / "vendor").read_text().strip() != "0x10de"
            or (DEVICE / "device").read_text().strip() != "0x28a0"):
        raise SystemExit("unreviewed kernel/device")
    raw = Path("/sys/module/nvidia/notes/.note.gnu.build-id").read_bytes()
    names, size, _ = struct.unpack_from("<III", raw)
    start = 12 + (names + 3) // 4 * 4
    if raw[start:start + size].hex() != "b0580187453e44f4e7e0d1725bd2adfc2967135e":
        raise SystemExit("requires physically qualified module")
    if (Path("/sys/class/power_supply/AC0/online").read_text().strip() != "1"
            or Path("/sys/firmware/acpi/platform_profile").read_text().strip() != "performance"):
        raise SystemExit("requires AC/performance")
    control = DEVICE / "d3cold_allowed"
    original = control.read_text().strip()
    if original != "1" or not control.stat().st_mode & 0o200:
        raise SystemExit("requires original writable native policy 1")
    target = STATE / "wake-cold-hot-cold-20261201.jsonl"
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", buffering=1) as stream:
        def emit(value):
            stream.write(json.dumps({"mono_s": time.monotonic(), **value}) + "\n")
            print(json.dumps(value), flush=True)
        emit({"event": "start", "original": original,
              "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip()})
        try:
            for name, value, expected in (("A", "1", "D3cold"), ("B", "0", "D3hot"),
                                          ("A2", "1", "D3cold")):
                if control.read_text().strip() != value:
                    control.write_text(value)
                emit({"event": "policy", "arm": name, "value": control.read_text().strip()})
                wait_state(expected)
                results = [measure() for _ in range(4)]
                emit({"event": "arm", "arm": name, "measurements": results})
        finally:
            if control.read_text().strip() != original:
                control.write_text(original)
            emit({"event": "restore", "restored": control.read_text().strip() == original})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
