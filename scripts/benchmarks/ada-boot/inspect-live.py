"""Read exact canary state/BAR and optionally collect a private CPUFreq window.

No BAR writes, firmware execution, driver unload or reset. Runtime power control
is held on only around the child MMIO reader and restored even if it faults.
Redirect stdout as the ordinary owner to retain private JSONL locally.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DEVICE = Path("/sys/bus/pci/devices/0000:c4:00.0")
STATE = Path("/var/lib/sysworkspace-ada-experiment")
PINS = {"observe-session.py": "4260b2c06a059dcfdd169d6ad960423bd38a5529574d222e576ff43b6d1de08b",
        "trace_capture.py": "4f8f91d7e2f7f6dd0035f0a9aaede9aee3a8f445f29560c1723142855ceba5b8"}
READER_SHA = "6e866644ece35d34df88a2b4c8589ee342370547e38d0784afbdf2880cf22191"
GUARD_SHA = "f80320c7ac66da6534066e14f55fb1ec6a8dffa31e58be6a59ca9f10827685a1"
READER = """
import json,mmap,os,struct,sys
fd=os.open(sys.argv[1], os.O_RDONLY|os.O_CLOEXEC)
try:
 with mmap.mmap(fd,4096,flags=mmap.MAP_SHARED,prot=mmap.PROT_READ,offset=0x823000) as memory:
  print(json.dumps({name:hex(struct.unpack_from('<I',memory,offset)[0]) for name,offset in
   [('FEAT_PLM',0x804),('READOUT1',0x818),('SS0',0x81c),('SS1',0x820)]}))
finally: os.close(fd)
"""


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def workload_activity(query_gpu=True):
    path = HERE / "workload_guard.py"
    if sha(path) != GUARD_SHA:
        raise ValueError("workload guard changed")
    spec = importlib.util.spec_from_file_location("sw_workload_guard", path)
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    if query_gpu:
        return guard.external_workloads(uid=-1)
    # NVML polling can itself wake the device. While awaiting D3cold, inspect
    # only process metadata; no query may keep the transition from happening.
    return guard.classify(guard.processes(), set(), uid=-1)


def kernel_reader():
    name = "sw_ada_readout"
    if Path("/sys/module/" + name).exists():
        raise ValueError("foreign/preexisting diagnostic module preserved")
    source = REPO / ".build/px13-gpu-unlock-d28c4854/readout/sw_ada_readout.ko"
    if sha(source) != READER_SHA:
        raise ValueError("unreviewed diagnostic module")
    folder = STATE / "readout"
    folder.mkdir(mode=0o700, exist_ok=True)
    signed = folder / "sw_ada_readout.ko"
    receipt = folder / "signed.json"
    if not signed.exists():
        shutil.copyfile(source, signed)
        if sha(signed) != READER_SHA:
            raise ValueError("diagnostic copy differs")
        subprocess.run(["/usr/src/kernels/7.3.6-200.fc44.x86_64/scripts/sign-file", "sha256",
                        "/etc/pki/akmods/private/private_key.priv", "/etc/pki/akmods/certs/public_key.der",
                        str(signed)], check=True, timeout=30)
        receipt.write_text(json.dumps({"unsigned_sha256": READER_SHA, "signed_sha256": sha(signed)}))
    expected = json.loads(receipt.read_text())
    if expected["unsigned_sha256"] != READER_SHA or sha(signed) != expected["signed_sha256"]:
        raise ValueError("signed diagnostic changed")
    # Bound this invocation by a journal cursor. Historical complete samples
    # must not conceal a missing register in the current diagnostic run.
    cursor_log = subprocess.check_output(
        ["journalctl", "-k", "-b", "-n", "0", "--show-cursor"], text=True, timeout=10)
    cursor = re.search(r"^-- cursor: (.+)$", cursor_log, re.M)
    if cursor is None:
        raise ValueError("kernel journal cursor unavailable; reader not loaded")
    subprocess.run(["/usr/sbin/insmod", str(signed)], check=True, timeout=10)
    try:
        subprocess.run(["journalctl", "--sync"], check=True, timeout=10)
        log = subprocess.check_output(["journalctl", "-k", "-b", "--no-pager", "-o", "short-monotonic",
                                       "--after-cursor=" + cursor.group(1),
                                       "--grep=sw_ada_readout"], text=True, timeout=10)
        values = {key: value for key, value in re.findall(r"sw_ada_readout: ([A-Z0-9_]+)=(0x[0-9a-f]+)", log)}
        inaccessible = [key for key, value in values.items() if int(value, 16) & 0xffff0000 == 0xbadf0000]
        return {"coverage": "read" if len(values) == 7 and not inaccessible else "partial", "registers": values,
                "inaccessible_registers": inaccessible,
                "kernel_log": log, "signed_sha256": expected["signed_sha256"], "provider": "seven ioread32 loads"}
    finally:
        subprocess.run(["/usr/sbin/rmmod", name], check=True, timeout=10)
        if Path("/sys/module/" + name).exists():
            raise RuntimeError("own diagnostic remains loaded")


def bar_snapshot(device, use_kernel_reader=False):
    control = device / "power/control"
    previous = control.read_text().strip()
    if previous not in ("on", "auto"):
        raise ValueError("unreviewed power control")
    record = {"previous_control": previous, "previous_state": (device / "power_state").read_text().strip(),
              "bar_writes": False}
    held_active = (use_kernel_reader and device == DEVICE and Path("/sys/module/sw_ada_hold").exists()
                   and record["previous_state"] == "D0")
    record["power_control_written"] = not held_active
    try:
        if not held_active:
            control.write_text("on")
        for _ in range(60):
            if (device / "power_state").read_text().strip() == "D0":
                break
            time.sleep(.05)
        else:
            raise RuntimeError("D0 not confirmed; BAR not accessed")
        if not held_active and control.read_text().strip() != "on":
            raise RuntimeError("power policy changed; preserve concurrent work")
        if use_kernel_reader:
            record.update(kernel_reader())
            return record
        # A SIGBUS from inaccessible MMIO must not prevent the parent restoring
        # the policy. Do not retry denied/faulting reads with relaxed protections.
        result = subprocess.run([sys.executable, "-I", "-c", READER, str(device / "resource0")],
                                capture_output=True, text=True, timeout=10)
        record.update(returncode=result.returncode, stderr=result.stderr[-2000:])
        if result.returncode == 0:
            record.update(coverage="read", registers=json.loads(result.stdout))
        else:
            record["coverage"] = "unavailable"
    except Exception as error:
        record.update(coverage="unavailable", error=str(error))
    finally:
        if not held_active and control.read_text().strip() == "on":
            control.write_text(previous)
        record["final_control"] = control.read_text().strip()
    return record


def release_hold(target="D3cold"):
    if "sysworkspace.ada_hold=1" not in Path("/proc/cmdline").read_text().split():
        raise ValueError("held canary boot required")
    busy = workload_activity()
    if busy:
        raise RuntimeError("external workload preserved; PM reference not released: " + json.dumps(busy))
    if (DEVICE / "power/control").read_text().strip() != "auto":
        raise ValueError("preserve changed power policy; auto required for this comparison")
    module = "sw_ada_hold"
    image = STATE / "held/sw_ada_hold.ko"
    plan = json.loads((STATE / "held/prepared.json").read_text())
    if sha(image) != plan["artifact_hashes"][str(image)]:
        raise ValueError("own hold image changed")
    description = subprocess.check_output(["/usr/bin/readelf", "-n", str(image)], text=True, timeout=5)
    expected = re.search(r"Build ID: ([a-f0-9]+)", description).group(1)
    note = Path("/sys/module/" + module + "/notes/.note.gnu.build-id").read_bytes()
    names, size, _ = struct.unpack_from("<III", note)
    start = 12 + (names + 3) // 4 * 4
    if note[start:start + size].hex() != expected:
        raise ValueError("loaded hold is not the prepared own module")
    subprocess.run(["/usr/sbin/rmmod", module], check=True, timeout=10)
    record = {"own_hold_released": not Path("/sys/module/" + module).exists(),
              "target_state": target, "target_confirmed": False, "d3cold_confirmed": False, "samples": []}
    deadline = time.monotonic() + 60
    while True:
        row = {"mono_s": time.monotonic(), "power_state": (DEVICE / "power_state").read_text().strip(),
               "runtime_status": (DEVICE / "power/runtime_status").read_text().strip(),
               "suspended_ms": (DEVICE / "power/runtime_suspended_time").read_text().strip()}
        record["samples"].append(row)
        busy = workload_activity(query_gpu=False)
        if busy:
            record.update(d3cold_confirmed=False, interrupted_by_workload=busy)
            break
        if row["power_state"] == target and row["runtime_status"] == "suspended":
            record.update(target_confirmed=True, d3cold_confirmed=target == "D3cold")
            break
        if time.monotonic() >= deadline:
            record["d3cold_confirmed"] = False
            break
        time.sleep(.25)
    return record


def runtime_comparison(record, target):
    """Optionally test D3hot retention; always restore the original PCI policy."""
    policy = DEVICE / "d3cold_allowed"
    original = policy.read_text().strip()
    if original != "1":
        raise ValueError("original d3cold_allowed=1 required; preserve concurrent policy")
    try:
        if target == "D3hot":
            policy.write_text("0")
        record["release_hold"] = release_hold(target)
        if record["release_hold"]["target_confirmed"]:
            record["bar_after_runtime_resume"] = bar_snapshot(DEVICE, use_kernel_reader=True)
    finally:
        # A concurrent change to 1 already restores the desired policy. Do not
        # overwrite any unexpected value. No GPU reset or re-unlock is attempted.
        if target == "D3hot" and policy.read_text().strip() == "0":
            policy.write_text(original)
        record["final_d3cold_allowed"] = policy.read_text().strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace-seconds", type=int, choices=range(0, 181), default=0)
    parser.add_argument("--kernel-reader", action="store_true", help="use the pinned seven-register kernel sampler")
    parser.add_argument("--release-hold", action="store_true", help="verify/release only the own PM reference and await D3cold")
    parser.add_argument("--runtime-target", choices=("D3cold", "D3hot"), default="D3cold",
                        help="bounded retention test; D3hot temporarily disables and then restores d3cold_allowed")
    args = parser.parse_args()
    if args.release_hold and not args.kernel_reader:
        parser.error("release comparison requires the available kernel reader")
    if args.runtime_target != "D3cold" and not args.release_hold:
        parser.error("runtime target requires release comparison")
    if os.getuid() != 0:
        raise SystemExit("native root authentication required")
    os.umask(0o077)
    if (os.uname().release != "7.3.6-200.fc44.x86_64"
            or DEVICE.joinpath("vendor").read_text().strip() != "0x10de"
            or DEVICE.joinpath("device").read_text().strip() != "0x28a0"
            or DEVICE.joinpath("driver").resolve().name != "nvidia"
            or not Path("/sys/module/gpu_unlock").exists()):
        raise SystemExit("exact active canary required")
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    paths = [STATE / "prepared.json", STATE / "armed.json",
             STATE / "held/prepared.json", STATE / "held/armed.json",
             Path("/run/initramfs/sysworkspace-ada-status"),
             Path("/run/initramfs/sysworkspace-ada-kernel.log"),
             Path("/var/lib/sysworkspace-rtd3-experiment") / (boot + ".qualified.json")]
    record = {"event": "canary_snapshot", "boot_id": boot, "mono_s": time.monotonic(),
              "files": {str(path): path.read_text() if path.exists() else None for path in paths}}
    record["grubenv"] = subprocess.check_output(
        ["/usr/bin/grub2-editenv", "/boot/grub2/grubenv", "list"], text=True, timeout=5)
    if args.release_hold:
        busy = workload_activity()
        if busy:
            record["release_hold"] = {"status": "not_started", "external_workload_preserved": busy}
            print(json.dumps(record), flush=True)
            return
    record["bar"] = bar_snapshot(DEVICE, use_kernel_reader=args.kernel_reader)
    try:
        if args.release_hold:
            runtime_comparison(record, args.runtime_target)
    except Exception as error:
        record["comparison_error"] = str(error)
        raise
    finally:
        print(json.dumps(record), flush=True)
    if not args.trace_seconds:
        return
    source = REPO / "scripts/benchmarks/boot-power-observer"
    with tempfile.TemporaryDirectory(prefix="sw_ada_observer_", dir="/run") as directory:
        folder = Path(directory)
        for name, expected in PINS.items():
            if sha(source / name) != expected:
                raise ValueError("observer changed")
            shutil.copyfile(source / name, folder / name)
            if sha(folder / name) != expected:
                raise ValueError("observer copy differs")
        result = subprocess.run([sys.executable, "-I", "-B", str(folder / "observe-session.py"),
                                 "--seconds", str(args.trace_seconds)], check=False)
        print(json.dumps({"event": "observer_return", "returncode": result.returncode}), flush=True)


if __name__ == "__main__":
    main()
