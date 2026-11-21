"""Bounded 4 KiB QD1 file-read attribution on the internal Btrfs volume of this station."""
import ctypes
import json
import mmap
import os
from pathlib import Path
import pwd
import random
import socket
import subprocess
import sys
import tempfile
import time

SECTOR_BYTES = 4096
FILE_BYTES = 16 * 1024**2
USER = 1000
DISK = "nvme0n1"
TARGET_FD = 73
SEEDS = (827, 829, 829, 827, 827, 829)
SAMPLES = 512
FIELDS = ("enter", "leave", "issue", "complete", "wake", "run",
          "issued", "completed", "wakes", "switches", "error")


def host_snapshot():
    pressure = {}
    for which in ("cpu", "io", "memory"):
        for row in Path("/proc/pressure", which).read_text().splitlines():
            kind, *fields = row.split()
            pressure[f"{which}_{kind}_us"] = int(dict(i.split("=") for i in fields)["total"])
    return {"mono_ns": time.monotonic_ns(), "psi_totals": pressure,
            "disk_stat": list(map(int, Path("/sys/block", DISK, "stat").read_text().split()))}


def health():
    # Request health and counters only. Copy selected fields from the JSON privately.
    cmd = ["/usr/sbin/smartctl", "-j", "-H", "-A", "/dev/nvme0"]
    result = subprocess.run(cmd, text=True, capture_output=True, timeout=4)
    raw = json.loads(result.stdout)
    source = raw.get("nvme_smart_health_information_log", {})
    keys = ("critical_warning", "temperature", "percentage_used", "media_errors",
            "num_err_log_entries", "unsafe_shutdowns", "data_units_read", "data_units_written")
    btrfs = subprocess.check_output(["/usr/sbin/btrfs", "device", "stats", "/home/pmglo"], text=True, timeout=4)
    counters = {line.split("].", 1)[1].split()[0]: int(line.split()[-1]) for line in btrfs.splitlines()
                if line.startswith("[/dev/nvme0n1p3].")}
    return {"nvme": {k: source.get(k) for k in keys}, "smart_pass": raw.get("smart_status", {}).get("passed"),
            "smartctl_exit": result.returncode, "btrfs": counters}


def worker():
    account = pwd.getpwuid(USER)
    os.setgroups([])
    os.setresgid(account.pw_gid, account.pw_gid, account.pw_gid)
    os.setresuid(USER, USER, USER)
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(38, 1, 0, 0, 0):  # PR_SET_NO_NEW_PRIVS
        raise OSError(ctypes.get_errno(), "no_new_privs")
    libc.pread.argtypes = (ctypes.c_int, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_longlong)
    libc.pread.restype = ctypes.c_ssize_t
    os.umask(0o077)
    home = Path(account.pw_dir)
    mount = subprocess.check_output(["/usr/bin/findmnt", "-no", "SOURCE,FSTYPE", "-T", str(home)],
                                    text=True, timeout=3).strip().split()
    if mount != ["/dev/nvme0n1p3[/home]", "btrfs"]:
        raise RuntimeError("unexpected filesystem")
    free = os.statvfs(home)
    if free.f_bavail * free.f_frsize < 256 * 1024**2:
        raise RuntimeError("insufficient free space")
    timings = []
    phases = []
    aborted = None
    with tempfile.TemporaryDirectory(prefix=".ssd-latency-", dir=home) as tmp:
        path = Path(tmp) / "sample"
        content = random.Random(11933)
        with path.open("xb") as f:
            for _ in range(16):
                f.write(content.randbytes(1024**2))
            f.flush()
            os.fdatasync(f.fileno())
            os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
        fd = os.open(path, os.O_RDONLY | os.O_DIRECT | os.O_NOFOLLOW)
        if fd != TARGET_FD:
            os.dup2(fd, TARGET_FD)
            os.close(fd)
        with mmap.mmap(-1, SECTOR_BYTES) as buf:
            address = ctypes.addressof(ctypes.c_char.from_buffer(buf))
            try:
                start = time.monotonic()
                for phase, seed in enumerate((658, *SEEDS)):
                    if phase > 1:
                        time.sleep(1)
                    before = host_snapshot()
                    rng = random.Random(seed)
                    order = rng.sample(range(FILE_BYTES // SECTOR_BYTES), 32 if phase == 0 else SAMPLES)
                    for number in order:
                        t0 = time.monotonic_ns()
                        n = libc.pread(TARGET_FD, address, SECTOR_BYTES, number * SECTOR_BYTES)
                        t1 = time.monotonic_ns()
                        if n != SECTOR_BYTES:
                            raise OSError(ctypes.get_errno(), "short or failed O_DIRECT read")
                        timings.append([phase, t0, t1])
                        if t1-t0 > 500_000_000 or time.monotonic()-start > 30:
                            aborted = "latency_or_duration_limit"
                            break
                    phases.append({"phase": phase, "seed": seed, "before": before, "after": host_snapshot()})
                    if aborted:
                        break
            finally:
                os.close(TARGET_FD)
    return {"written_bytes": FILE_BYTES, "read_bytes": len(timings) * SECTOR_BYTES,
            "uid": os.getuid(), "space_before_bytes": free.f_bavail * free.f_frsize,
            "file_removed": not path.exists(), "phases": phases, "aborted": aborted, "timings": timings}


def main():
    directory = Path(__file__).resolve().parent
    if os.geteuid() or directory.parent != Path("/run") or directory.stat().st_uid or directory.stat().st_mode & 0o022:
        raise SystemExit("use a hash-verified private copy under /run as root")
    from bcc import BPF
    import bcc
    baseline = health()
    smart = baseline["nvme"]
    if not baseline["smart_pass"] or smart["critical_warning"] or (smart["temperature"] or 0) >= 70:
        raise SystemExit("health or temperature gate")
    use = socket.socketpair()
    for sock in use:
        sock.settimeout(90)
    pid = os.fork()
    if pid == 0:
        use[0].close()
        try:
            if use[1].recv(1) != b"G":
                os._exit(0)
            answer = worker()
        except Exception as exc:
            answer = {"failure": type(exc).__name__, "errno": getattr(exc, "errno", None),
                      "stage": "worker"}
        try:
            use[1].sendall(json.dumps(answer).encode())
        finally:
            use[1].close()
        os._exit(0)
    use[1].close()
    tracer = None
    try:
        major, minor = Path("/sys/block", DISK, "dev").read_text().strip().split(":")
        code = (directory / "ssd-tail.bpf.c").read_text()
        code = code.replace("TARGET_TID", str(pid)).replace("DISK_MAJOR", str(int(major))).replace("DISK_MINOR", str(int(minor)))
        # Fedora's struct filename embeds a named structure anonymously.
        tracer = BPF(text=code, cflags=["-fms-extensions"])
        if tracer.num_open_tracepoints() != 4 or len(tracer.raw_tracepoint_fds) != 2:
            raise RuntimeError("missing tracepoints")
        use[0].sendall(b"G")
        with use[0].makefile("rb") as source:
            payload = json.loads(source.read(2 * 1024**2))
        if "failure" in payload:
            print(json.dumps(payload))
            return 2
        values = {int(n.value): {f: int(getattr(row, f)) for f in FIELDS} for n, row in tracer["ops"].items()}
        pending = len(list(tracer["inflight"].keys()))
        if len(values) != len(payload["timings"]):
            raise RuntimeError("syscall coverage mismatch")
        rows = []
        for i, (phase, start, end) in enumerate(payload.pop("timings"), start=1):
            rows.append({"n": i, "phase": phase, "user_start": start, "user_end": end, **values[i]})
        payload.update({"kernel": os.uname().release, "bcc": bcc.__version__, "boot": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                        "before_health": baseline, "after_health": health(), "pending_block_entries": pending, "rows": rows})
    finally:
        use[0].close()
        _, status = os.waitpid(pid, 0)
        if tracer:
            tracer.cleanup()
    if status:
        raise RuntimeError("worker did not exit normally")
    print(json.dumps(payload, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
