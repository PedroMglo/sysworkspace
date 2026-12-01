"""Read-only probes of NVIDIA's PCI config handle and kernel file layout.

Bound to reviewed kernel/module build IDs. Run hash-checked root copies in /run.
Only this process's three power reads and one one-byte config read are observed.
Raw kernel pointers are compared in memory and never emitted.
"""
import json
import os
from pathlib import Path
import re
import secrets
import signal
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent

TRACE = Path("/sys/kernel/tracing")
KERNEL_ID = "5e01708db7500dec84d4fd9ba3d1be168095c012"
MODULE_ID = "e1b9fe1d1c3e29de977718d5f5d9b5a23262758c"
PROBES = {
    # Open procfs callback receives seq_file in %di; its private field is nv.
    # nv_dynamic_power_available: nv->os_state at +8, config file at +0x808.
    "info": ("p nvidia:nv_procfs_read_power config=+2056(+8(+104(%di))):x64 "
             "state=+496(+0(+104(%di))):u32 requested=+568(+0(+104(%di))):u32 "
             "pr3=+601(+0(+104(%di))):u8"),
    # BTF: file.private_data=24, inode=32; inode.i_sb=40; sb.s_id=992.
    # seq_file: op=80,file=96,private=104; kernfs_open_file: file=8,seq_file=16.
    "file": ("p vfs_read file=%di:x64 priv=+24(%di):x64 fs=+992(+40(+32(%di))):string "
             "sf_file=+96(+24(%di)):x64 sf_op=+80(+24(%di)):x64 "
             "of_file=+8(+24(%di)):x64 of_seq=+16(+24(%di)):x64 "
             "sf_of_file=+8(+104(+24(%di))):x64 "
             "sf_of_seq=+16(+104(+24(%di))):x64"),
}


def module_build_id():
    raw = Path("/sys/module/nvidia/notes/.note.gnu.build-id").read_bytes()
    names, size, _ = struct.unpack_from("<III", raw)
    start = 12 + (names + 3) // 4 * 4
    return raw[start:start + size].hex()


def stopped(signum, frame):
    raise RuntimeError(f"signal {signum}")


def number(data, key):
    match = re.search(r"\b" + key + r"=(0x[0-9a-f]+|\d+|\(fault\))", data)
    if not match or match[1] == "(fault)":
        return None
    return int(match[1], 0)


def redact_file(line):
    file = number(line, "file")
    private = number(line, "priv")

    def equal(key, reference=file):
        value = number(line, key)
        return None if value is None or not reference else value == reference

    def zero(key):
        value = number(line, key)
        return None if value is None else value == 0

    return {"sysfs": 'fs="sysfs"' in line,
            "private_as_seq_file_matches": equal("sf_file"),
            "private_as_seq_op_null": zero("sf_op"),
            "private_as_kernfs_file_matches": equal("of_file"),
            "private_as_kernfs_seq_null": zero("of_seq"),
            "seq_private_kernfs_file_matches": equal("sf_of_file"),
            "seq_private_kernfs_seq_matches": equal("sf_of_seq", private)}


def main():
    if os.getuid() != 0 or ROOT.parent != Path("/run") or ROOT.stat().st_uid or ROOT.stat().st_mode & 0o022:
        raise SystemExit("use hash-checked root copies in /run")
    sys.path.insert(0, str(ROOT))
    from trace_capture import append_control
    kernel = subprocess.check_output(["/usr/bin/perf", "buildid-list", "--kernel"], text=True, timeout=3).strip()
    if kernel != KERNEL_ID or module_build_id() != MODULE_ID:
        raise SystemExit("unreviewed kernel or module")
    name = "sw_rtd3_cfg_" + secrets.token_hex(5)
    instance = TRACE / "instances" / name
    group = TRACE / "events" / name
    if instance.exists() or group.exists():
        raise SystemExit("name collision")
    installed = []
    admitted = []
    owned = False
    fd = None
    result = {"kernel_build_id": kernel, "module_build_id": MODULE_ID,
              "power_queries": [], "config_observations": [], "driver_reads": [], "overruns": None,
              "group": name, "failures": []}
    for sig in (signal.SIGALRM, signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, stopped)
    signal.alarm(20)
    try:
        instance.mkdir()
        owned = True
        (instance / "tracing_on").write_text("0")
        (instance / "trace_clock").write_text("mono")
        (instance / "buffer_size_kb").write_text("16")
        for event, body in PROBES.items():
            kind, definition = body.split(" ", 1)
            stage = "register"
            try:
                append_control(TRACE / "dynamic_events", f"{kind}:{name}/{event} {definition}")
                installed.append(event)
                stage = "filter"
                (instance / "events" / name / event / "filter").write_text(f"common_pid == {os.getpid()}")
                admitted.append(event)
            except OSError as error:
                result["failures"].append({"event": event, "stage": stage, "errno": error.errno})
        fd = os.open(instance / "trace_pipe", os.O_RDONLY | os.O_NONBLOCK)
        (instance / "tracing_on").write_text("1")
        if "info" in admitted:
            (instance / "events" / name / "info" / "enable").write_text("1")
            for _ in range(3):
                before = time.monotonic()
                text = Path("/proc/driver/nvidia/gpus/0000:c4:00.0/power").read_text()
                status = re.search(r"^Runtime D3 status:\s*(.*)$", text, re.M)
                result["driver_reads"].append({"mono_before_s": before, "mono_after_s": time.monotonic(),
                                               "rtd3": status[1] if status else None})
            (instance / "events" / name / "info" / "enable").write_text("0")
        if "file" in admitted:
            (instance / "events" / name / "file" / "enable").write_text("1")
            config = os.open("/sys/bus/pci/devices/0000:c4:00.0/config", os.O_RDONLY | os.O_CLOEXEC)
            try:
                result["config_bytes_read"] = len(os.read(config, 1))
            finally:
                os.close(config)
            (instance / "events" / name / "file" / "enable").write_text("0")
        (instance / "tracing_on").write_text("0")
        raw = b""
        for _ in range(8):
            try:
                raw += os.read(fd, 16384)
            except BlockingIOError:
                break
        for line in raw.decode(errors="replace").splitlines():
            if ": info:" in line:
                value = number(line, "config")
                result["power_queries"].append({"config_handle_present": None if value is None else bool(value),
                                                "state": number(line, "state"),
                                                "requested": number(line, "requested"),
                                                "cached_pr3": number(line, "pr3")})
            elif ": file:" in line:
                result["config_observations"].append(redact_file(line))
        result["overruns"] = sum(int(re.search(r"^overrun:\s+(\d+)", p.read_text(), re.M)[1])
                                  for p in (instance / "per_cpu").glob("cpu*/stats"))
    finally:
        signal.alarm(0)
        if owned:
            (instance / "tracing_on").write_text("0")
            if fd is not None:
                os.close(fd)
            instance.rmdir()
        for event in reversed(installed):
            append_control(TRACE / "dynamic_events", f"-:{name}/{event}")
        result["cleaned"] = not instance.exists() and not group.exists()
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
