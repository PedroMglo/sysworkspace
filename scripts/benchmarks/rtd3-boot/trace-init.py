"""Finite, one-boot observation of the PCI config filp_open return.

No device reads or policy writes. Raw trace pointers are redacted before output.
Run only reviewed root copies; --verify admits and removes the probe without
arming a boot or exercising filp_open. The boot mode requires a fixed marker.
"""
import argparse
import errno
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import subprocess
import time

ROOT = Path(__file__).resolve().parent
LIB = Path("/usr/local/libexec/sysworkspace-rtd3-init")
STATE = Path("/var/lib/sysworkspace-rtd3-experiment")
OUTPUT = Path("/run/sysworkspace-rtd3-init")
TRACE = Path("/sys/kernel/tracing")
CONFIG = "/sys/bus/pci/devices/0000:c4:00.0/config"
DEFINITION = (
    "filp_open path=+0($arg1):string file=$retval:x64 priv=+24($retval):x64 "
    "fs=+992(+40(+32($retval))):string "
    "sf_file=+96(+24($retval)):x64 sf_op=+80(+24($retval)):x64 "
    "of_file=+8(+24($retval)):x64 of_seq=+16(+24($retval)):x64 "
    "sf_of_file=+8(+104(+24($retval))):x64 "
    "sf_of_seq=+16(+104(+24($retval))):x64"
)


def load_probe():
    spec = importlib.util.spec_from_file_location("rtd3_config_probe", ROOT / "probe-config.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def redact_open(line, probe):
    value = probe.number(line, "file")
    if value is None:
        return {"result": "unreadable"}
    signed = value - (1 << 64) if value >= (1 << 63) else value
    if -4095 <= signed < 0:
        code = -signed
        return {"result": "error", "errno": code, "error": errno.errorcode.get(code, "UNKNOWN")}
    if value == 0:
        return {"result": "unexpected_null"}
    return {"result": "file", **probe.redact_file(line)}


def validate_plan(plan, boot_id, kernel, cmdline):
    if plan.get("prepared_boot_id") == boot_id or plan.get("kernel") != kernel:
        raise ValueError("capture requires the next reviewed kernel boot")
    if any(arg.startswith("nvidia.NVreg_DynamicPowerManagement=") for arg in cmdline.split()):
        raise ValueError("return to the stock command line first")


def notify_ready():
    target = os.environ.get("NOTIFY_SOCKET")
    if target:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sender:
            sender.connect("\0" + target[1:] if target.startswith("@") else target)
            sender.sendall(b"READY=1\nSTATUS=Finite PCI config open capture ready")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if os.getuid() != 0 or ROOT.stat().st_uid or ROOT.stat().st_mode & 0o022:
        raise SystemExit("root-owned reviewed copies required")
    if (args.verify and ROOT.parent != Path("/run")) or (not args.verify and ROOT != LIB):
        raise SystemExit("unreviewed install path")
    probe = load_probe()
    import sys
    sys.path.insert(0, str(ROOT))
    from trace_capture import append_control
    kernel_id = subprocess.check_output(["/usr/bin/perf", "buildid-list", "--kernel"],
                                        text=True, timeout=3).strip()
    if kernel_id != probe.KERNEL_ID:
        raise SystemExit("unreviewed kernel")
    boot_id = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    plan = None
    if args.verify:
        stream = sys.stdout
    else:
        plan = json.loads((STATE / "init-armed").read_text())
        validate_plan(plan, boot_id, os.uname().release, Path("/proc/cmdline").read_text())
        OUTPUT.mkdir(mode=0o700, exist_ok=True)
        if OUTPUT.is_symlink() or OUTPUT.stat().st_uid or OUTPUT.stat().st_mode & 0o077:
            raise SystemExit("untrusted output directory")
        fd = os.open(OUTPUT / (boot_id + ".jsonl"), os.O_EXCL | os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        stream = os.fdopen(fd, "w")
        os.rename(STATE / "init-armed", STATE / (boot_id + ".init-claimed"))

    def emit(event, **data):
        stream.write(json.dumps({"event": event, "mono_s": time.monotonic(), **data}) + "\n")
        stream.flush()

    stopped = False

    def stop(signum, frame):
        nonlocal stopped
        stopped = True

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, stop)
    name = "sw_rtd3_init_" + secrets.token_hex(5)
    event = name + "_opened"
    instance = TRACE / "instances" / name
    group = TRACE / "events" / name
    if instance.exists() or group.exists():
        raise SystemExit("trace name collision")
    installed = False
    owned = False
    fd = None
    count = 0
    unparsed = 0
    pending = ""
    emit("start", boot_id=boot_id, kernel_build_id=kernel_id,
         module_already_loaded=Path("/sys/module/nvidia").exists(), verify=args.verify,
         source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
         source_commit=plan.get("source_commit") if plan else None)
    try:
        instance.mkdir()
        owned = True
        (instance / "tracing_on").write_text("0")
        (instance / "trace_clock").write_text("mono")
        (instance / "buffer_size_kb").write_text("16")
        append_control(TRACE / "dynamic_events", f"r:{name}/{event} {DEFINITION}")
        installed = True
        (instance / "events" / name / event / "filter").write_text(f'path == "{CONFIG}"')
        emit("admitted", group=name)
        if not args.verify:
            fd = os.open(instance / "trace_pipe", os.O_RDONLY | os.O_NONBLOCK)
            (instance / "events" / name / event / "enable").write_text("1")
            (instance / "tracing_on").write_text("1")
            emit("ready", module_already_loaded=Path("/sys/module/nvidia").exists())
            notify_ready()
            deadline = time.monotonic() + 120
            while not stopped and time.monotonic() < deadline and count < 32:
                try:
                    pending += os.read(fd, 16384).decode(errors="replace")
                except BlockingIOError:
                    time.sleep(0.1)
                    continue
                lines = pending.split("\n")
                pending = lines.pop()
                for line in lines:
                    if f": {event}:" in line:
                        stamp = re.search(r"\s(\d+\.\d+): " + event + ":", line)
                        task = re.search(r"^\s*(.+)-(\d+)\s+\[", line)
                        emit("open_return", trace_mono_s=float(stamp[1]) if stamp else None,
                             task=task[1].strip() if task else None, pid=int(task[2]) if task else None,
                             **redact_open(line, probe))
                        count += 1
                    elif line.strip():
                        unparsed += 1
            loaded = Path("/sys/module/nvidia").exists()
            module_id = probe.module_build_id() if loaded else None
            emit("coverage", observations=count, event_cap=count >= 32,
                 partial_line=bool(pending), unparsed=unparsed, stopped=stopped,
                 module_loaded=loaded, module_build_id=module_id,
                 module_id_matches=module_id == probe.MODULE_ID)
        (instance / "tracing_on").write_text("0")
        overruns = sum(int(re.search(r"^overrun:\s+(\d+)", p.read_text(), re.M)[1])
                       for p in (instance / "per_cpu").glob("cpu*/stats"))
        emit("loss", overruns=overruns)
    finally:
        if owned:
            (instance / "tracing_on").write_text("0")
            if fd is not None:
                os.close(fd)
            instance.rmdir()
        if installed:
            # kretprobe misses include calls outside the retained path filter.
            try:
                profile = (TRACE / "kprobe_profile").read_text().splitlines()
                rows = [line.split() for line in profile if event in line.split()[0]]
                emit("probe_profile", counts=[{"hits": int(r[-2]), "missed": int(r[-1])} for r in rows])
            finally:
                append_control(TRACE / "dynamic_events", f"-:{name}/{event}")
        emit("end", cleaned=not instance.exists() and not group.exists())
        if not args.verify:
            stream.close()


if __name__ == "__main__":
    main()
