#!/usr/bin/env python3
"""Collect NVIDIA experiment evidence; never install, reset or unlock a GPU.

Default: selected sysfs/proc facts only, no NVIDIA device open. --probe-driver
adds one bounded nvidia-smi query after a host-health check. JSON goes to stdout;
redirect it to local/, never commit machine captures. Candidate != validated.
"""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess


UNLOCK_REVISION = "d28c485418c3d9d034cd4bac19200bc33dd3453b"
EVIDENCE = {
    "28a0": "docs/ada-28a0-report.md",
    "28e0": "https://github.com/JustAResearcher/gpu-unlock-ada/issues/106",
    "2882": "docs/ada-2882-report.md",
}
SMI_FIELDS = (
    "pci.bus_id", "driver_version", "vbios_version", "memory.total",
    "temperature.gpu", "power.draw", "power.limit", "pcie.link.gen.current",
    "pcie.link.gen.max", "pcie.link.width.current", "pcie.link.width.max",
)


def read_text(path):
    try:
        return path.read_text().strip()
    except (OSError, UnicodeError):
        return None


def hexadecimal(value):
    try:
        return int(value, 16)
    except (ValueError, TypeError):
        return None


def pci_address(value):
    """Normalize NVML's eight-digit domain without aliasing a nonzero domain."""
    match = re.fullmatch(r"([0-9a-f]{4,8}):([0-9a-f]{2}):([0-9a-f]{2})\.([0-7])",
                         value.lower())
    if not match or int(match[1], 16) > 0xffff:
        raise ValueError("Unsupported PCI address")
    return f"{int(match[1], 16):04x}:{match[2]}:{match[3]}.{match[4]}"


def bar1_size(device):
    resource = read_text(device / "resource")
    try:
        start, end, flags = (int(v, 16) for v in resource.splitlines()[1].split())
        return end - start + 1 if flags & 0x200 and end >= start and end else None
    except (AttributeError, IndexError, ValueError):
        return None


def candidate(device_id):
    if device_id not in EVIDENCE:
        return {"status": "not_assessed", "hardware_validated": False,
                "reason": "No curated evidence for this ID; never extend an allowlist by name."}
    reference = EVIDENCE[device_id]
    if not reference.startswith("https:"):
        reference = ("https://github.com/JustAResearcher/gpu-unlock-ada/blob/"
                     + UNLOCK_REVISION + "/" + reference)
    return {"status": "experimental_candidate", "hardware_validated": False,
            "evidence": reference, "opt_in": "ad107_experimental",
            "reason": "Upstream admission/report only; board, firmware, kernel and driver need local validation."}


def health(proc_root):
    taint = read_text(proc_root / "sys/kernel/tainted")
    try:
        oops = bool(int(taint) & (1 << 7))
    except (ValueError, TypeError):
        return {"status": "unknown", "reason": "Kernel taint unavailable"}
    if oops:
        return {"status": "blocked", "reason": "Kernel oops taint set; do not open NVIDIA devices"}
    try:
        processes = list(proc_root.iterdir())
    except OSError:
        return {"status": "unknown", "reason": "Process state unavailable"}
    for process in processes:
        if not process.name.isdigit():
            continue
        # Read tasks as well as leaders: a driver thread can be blocked while
        # its process leader is sleeping. No cmdline, environment or PID retained.
        try:
            tasks = list((process / "task").iterdir())
        except OSError:
            if process.exists():
                return {"status": "unknown", "reason": "Incomplete process visibility"}
            continue
        for task in tasks:
            status = read_text(task / "status")
            if status is None:
                if task.exists():
                    return {"status": "unknown", "reason": "Incomplete task visibility"}
                continue
            name = re.search(r"^Name:\s*(.*)$", status, re.M)
            state = re.search(r"^State:\s*(\S)", status, re.M)
            if not name or not state:
                return {"status": "unknown", "reason": "Unrecognized task status"}
            if name and state and state[1] == "D" and name[1].startswith(("nv_", "nvidia")):
                return {"status": "blocked", "reason": "NVIDIA task in uninterruptible sleep"}
    return {"status": "observed_clear", "reason": "Point-in-time oops/task check; no driver-health guarantee"}


def collect(sys_root=Path("/sys"), proc_root=Path("/proc")):
    devices_root = sys_root / "bus/pci/devices"
    devices = []
    if devices_root.is_dir():
        for device in sorted(devices_root.iterdir()):
            if hexadecimal(read_text(device / "vendor")) != 0x10de:
                continue
            pci_class = hexadecimal(read_text(device / "class"))
            if pci_class is None or pci_class >> 16 != 3:
                continue
            identity = hexadecimal(read_text(device / "device"))
            if identity is None:
                continue
            device_id = f"{identity:04x}"
            try:
                address = pci_address(device.name)
            except ValueError:
                continue
            driver = device / "driver"
            devices.append({
                "pci_address": address, "pci_id": "10de:" + device_id,
                "subsystem_vendor": read_text(device / "subsystem_vendor"),
                "subsystem_device": read_text(device / "subsystem_device"),
                "revision": read_text(device / "revision"),
                "driver": driver.resolve().name if driver.is_symlink() else None,
                "runtime_status": read_text(device / "power/runtime_status"),
                "bar1_bytes": bar1_size(device),
                "assessment": candidate(device_id),
            })
    return {
        "schema": 1, "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "kernel": platform.release(),
        "platform_profile": read_text(sys_root / "firmware/acpi/platform_profile"),
        "cpu_policies": [
            {"policy": policy.name, **{key: read_text(policy / key) for key in (
                "scaling_max_freq", "cpuinfo_max_freq", "scaling_governor",
                "energy_performance_preference")}}
            for policy in sorted((sys_root / "devices/system/cpu/cpufreq").glob("policy*"))
        ],
        "power_supplies": [
            {"type": read_text(supply / "type"), "online": read_text(supply / "online")}
            for supply in sorted((sys_root / "class/power_supply").glob("*"))
            if read_text(supply / "type") in ("Mains", "USB", "USB_C", "USB_PD")
        ],
        "loaded_nvidia_version": read_text(sys_root / "module/nvidia/version"),
        "pci_enumeration": "observed" if devices_root.is_dir() else "unavailable",
        "health": health(proc_root), "gpus": devices,
        "driver_probe": {"status": "not_requested"},
        "experiment": {"hardware_validated": False, "automatic_apply": False,
                       "next_step": "Review exact-board evidence, capture stock benchmarks, prepare a separate boot entry."},
    }


def probe_driver(report):
    if report["health"]["status"] != "observed_clear":
        return {"status": "skipped", "reason": report["health"]["reason"]}
    if not report["gpus"]:
        return {"status": "skipped", "reason": "No enumerated NVIDIA display function"}
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=" + ",".join(SMI_FIELDS),
             "--format=csv,noheader,nounits"],
            check=True, capture_output=True, text=True, timeout=5,
        )
        rows = {}
        known = {gpu["pci_address"] for gpu in report["gpus"]}
        for fields in csv.reader(result.stdout.splitlines()):
            if len(fields) != len(SMI_FIELDS):
                raise ValueError("Unexpected nvidia-smi column count")
            row = dict(zip(SMI_FIELDS, (v.strip() for v in fields)))
            address = pci_address(row.pop("pci.bus_id"))
            if address not in known or address in rows:
                raise ValueError("NVIDIA identity changed or is ambiguous")
            rows[address] = row
        if not rows:
            raise ValueError("Empty NVIDIA response")
        return {"status": "observed", "gpus": rows,
                "limit": "N/A is unknown; a mobile budget can change under load. Query may wake the dGPU."}
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "reason": "Stop GPU work; do not retry automatically"}
    except (OSError, subprocess.CalledProcessError, ValueError):
        return {"status": "unavailable", "reason": "Driver query failed or unsupported response; no compatibility inferred"}


def literal(source, name, rust):
    pattern = (r"pub const " + re.escape(name) + r": u32 = (0x[0-9a-fA-F_]+);"
               if rust else r"#define\s+" + re.escape(name) + r"\s+(0x[0-9a-fA-F]+)u?\b")
    matches = re.findall(pattern, source)
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous register literal: " + name)
    return int(matches[0].replace("_", ""), 16)


def audit_sources(nvdriver, gpu_unlock):
    paths = (nvdriver / "src/nvidia/src/gpu/ada_tensor_unlock.rs",
             gpu_unlock / "kernel/gpu_unlock/gfw_eval.h")
    try:
        contents = [path.read_bytes() for path in paths]
        rust, header = (data.decode() for data in contents)
        pairs = (("SS0", "ADA_SM_SPEED_SELECT_0", "GU_FEAT_SS0_OFFSET"),
                 ("SS1", "ADA_SM_SPEED_SELECT_1", "GU_FEAT_SS1_OFFSET"),
                 ("FEAT_PLM", "ADA_FEAT_PLM", "GU_FEAT_PLM_OFFSET"))
        comparisons = [{"register": label,
                        "nvdriver": f"0x{literal(rust, left, True):08x}",
                        "gpu_unlock": f"0x{literal(header, right, False):08x}"}
                       for label, left, right in pairs]
        divergent = any(row["nvdriver"] != row["gpu_unlock"] for row in comparisons)
        return {"status": "divergent" if divergent else "literals_match",
                "comparisons": comparisons,
                "sha256": [hashlib.sha256(data).hexdigest() for data in contents],
                "limit": "Literal comparison only; cannot prove register aliasing, firmware permissions or hardware safety."}
    except (OSError, UnicodeError, ValueError) as error:
        return {"status": "unknown", "reason": str(error)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe-driver", action="store_true")
    parser.add_argument("--nvdriver", type=Path, help="Optional local source checkout")
    parser.add_argument("--gpu-unlock", type=Path, help="Optional local source checkout")
    args = parser.parse_args()
    if bool(args.nvdriver) != bool(args.gpu_unlock):
        parser.error("Supply both source checkouts for a literal audit")
    report = collect()
    if args.probe_driver:
        report["driver_probe"] = probe_driver(report)
    if args.nvdriver:
        report["source_audit"] = audit_sources(args.nvdriver, args.gpu_unlock)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    # An observed inventory is never a successful hardware qualification.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
