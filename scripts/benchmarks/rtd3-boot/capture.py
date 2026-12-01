"""Finite passive RTD3 capture. No NVML, driver power queries or device access."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import time

STATE = Path("/var/lib/sysworkspace-rtd3-experiment")
LIB = Path("/usr/local/libexec/sysworkspace-rtd3-experiment")
BDFS = ("0000:c4:00.0", "0000:c4:00.1", "0000:00:03.1")
PCI_FIELDS = ("control", "runtime_status", "runtime_active_time", "runtime_suspended_time")


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def clocks():
    return {"mono_s": time.monotonic(), "boot_s": time.clock_gettime(time.CLOCK_BOOTTIME)}


def suspend_gap(previous, current):
    return max(0, current["boot_s"] - previous["boot_s"] - current["mono_s"] + previous["mono_s"])


def qualified(modes, versions, plan):
    return plan is None or (modes == {str(plan.get("expected_mode", 2))} and versions == {plan.get("driver")})


def snapshot():
    row = clocks()
    row["pci"] = {bdf: {field: read(Path("/sys/bus/pci/devices") / bdf / "power" / field)
                        for field in PCI_FIELDS} for bdf in BDFS}
    row["module_mode"] = read("/sys/module/nvidia/parameters/NVreg_DynamicPowerManagement")
    row["module_version"] = read("/sys/module/nvidia/version")
    row["profile"] = read("/sys/firmware/acpi/platform_profile")
    row["cpu"] = {str(cpu): {field: read(Path(f"/sys/devices/system/cpu/cpufreq/policy{cpu}") / field)
                             for field in ("scaling_max_freq", "energy_performance_preference")}
                  for cpu in (0, 4)}
    row["power"] = {p.name: {field: read(p / field) for field in (
        "type", "scope", "online", "status", "capacity", "energy_now", "power_now")}
        for p in Path("/sys/class/power_supply").glob("*") if read(p / "scope") != "Device"}
    return row


def notify_ready():
    address = os.environ.get("NOTIFY_SOCKET")
    if address:
        if address.startswith("@"):
            address = "\0" + address[1:]
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sender:
            sender.connect(address)
            sender.sendall(b"READY=1\nSTATUS=Passive RTD3 capture ready")


def validate_plan(plan, boot_id, kernel):
    if plan.get("prepared_boot_id") == boot_id:
        raise ValueError("capture is reserved for the next boot")
    if plan.get("kernel") != kernel or plan.get("expected_mode") not in (2, 3):
        raise ValueError("prepared kernel/mode do not match the capture contract")
    cmdline = (read("/proc/cmdline") or "").split()
    if plan["expected_mode"] == 2:
        if "nvidia.NVreg_DynamicPowerManagement=0x02" not in cmdline:
            raise ValueError("candidate kernel argument is absent")
    elif (cmdline.count("sysworkspace.nvidia_initfs=1") != 1 or
          any(arg.startswith("nvidia.NVreg_DynamicPowerManagement=") for arg in cmdline)):
        raise ValueError("mode 3 capture requires the reviewed init-fs candidate entry")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, choices=range(10, 1801), default=600)
    parser.add_argument("--output", type=Path, help="unprivileged foreground capture only")
    args = parser.parse_args()
    os.umask(0o077)
    boot_id = read("/proc/sys/kernel/random/boot_id")
    plan = None
    if os.getuid() == 0:
        if Path(__file__).resolve().parent != LIB or LIB.stat().st_uid or LIB.stat().st_mode & 0o022:
            raise SystemExit("use the reviewed root-owned installed copy")
        if args.output is not None:
            raise SystemExit("privileged output path is fixed")
        plan = json.loads((STATE / "armed").read_text())
        validate_plan(plan, boot_id, os.uname().release)
        output = STATE / (boot_id + ".jsonl")
    else:
        if args.output is None:
            parser.error("--output is required in foreground mode")
        output = args.output
    stopped = False

    def stop(signum, frame):
        nonlocal stopped
        stopped = True

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, stop)
    # Refuse to overwrite a receipt or follow an output symlink.
    fd = os.open(output, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w") as stream:
        def emit(event, **data):
            stream.write(json.dumps({"event": event, **data}) + "\n")
            stream.flush()

        if plan is not None:
            os.rename(STATE / "armed", STATE / (boot_id + ".claimed"))
        start = clocks()
        emit("start", **start, kernel=os.uname().release, boot_id=boot_id,
             source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
             source_commit=plan.get("source_commit") if plan else None,
             expected_mode=plan["expected_mode"] if plan else None, seconds=args.seconds,
             observation="sysfs only; no NVML or /proc NVIDIA power reads")
        previous = start
        count = 0
        suspended_samples = 0
        gaps = []
        modes = set()
        versions = set()
        try:
            ready = False
            while not stopped and clocks()["boot_s"] - start["boot_s"] < args.seconds:
                row = snapshot()
                gap = suspend_gap(previous, row)
                if gap > 1:
                    gaps.append(gap)
                    emit("resume_gap", **clocks(), suspended_s=gap)
                previous = row
                count += 1
                suspended_samples += row["pci"][BDFS[0]]["runtime_status"] == "suspended"
                if row["module_mode"] is not None:
                    modes.add(row["module_mode"])
                if row["module_version"] is not None:
                    versions.add(row["module_version"])
                emit("sample", **row)
                if not ready:
                    notify_ready()
                    ready = True
                time.sleep(1)
        finally:
            emit("end", **clocks(), samples=count, suspended_samples=suspended_samples,
                 observed_modes=sorted(modes), expected_mode_observed=str(plan["expected_mode"]) in modes if plan else None,
                 observed_versions=sorted(versions),
                 expected_driver_observed=plan is None or versions == {plan.get("driver")},
                 suspend_gaps_s=gaps, interrupted=stopped)
    return 0 if qualified(modes, versions, plan) else 2


if __name__ == "__main__":
    raise SystemExit(main())
