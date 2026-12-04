"""A/B/A on a single private Micron fixture. Argument: a new results directory."""

import hashlib
import itertools
import json
import mmap
import os
from pathlib import Path
import random
import select
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time


HERE = Path(__file__).resolve().parent
CTRL = Path("/sys/class/nvme/nvme0")
STAT = Path("/sys/block/nvme0n1/stat")
AC = Path("/sys/class/power_supply/AC0/online")
QOS = CTRL / "power/pm_qos_latency_tolerance_us"
SENSOR = next(CTRL.glob("hwmon*/temp1_input"))
SIZE = 8 * 1024**2
BLOCK = 4096
SEED = 351
GAPS = (0.015, 0.250, 2.4)
clock = time.monotonic_ns


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def stat():
    return list(map(int, STAT.read_text().split()))


def quiet(start, end):
    counts = (0, 2, 4, 6, 11, 13, 15)
    return not (start[8] or end[8]) and all(start[i] == end[i] for i in counts)


def receipt(path, content):
    with path.open("x") as out:
        json.dump(content, out)
        out.write("\n")
        out.flush()
        os.fsync(out.fileno())


def conditions(budget):
    require(AC.read_text().strip() == "1", "AC required")
    require(QOS.read_text().strip() == str(budget), "budget changed")
    temperature = int(SENSOR.read_text())
    require(temperature < 70000, "NVMe temperature ceiling")
    return temperature


def delay(seconds):
    start = stat()
    t0 = clock()
    time.sleep(seconds)
    end = stat()
    return dict(
        pre=start,
        ready=end,
        gap_s=seconds,
        elapsed_gap_ns=clock() - t0,
        quiet=quiet(start, end),
    )


def direct(fd, buf, source, offset):
    t0 = clock()
    n = os.preadv(fd, [buf], offset)
    t1 = clock()
    require(
        n == BLOCK and buf[:] == source[offset : offset + BLOCK], "direct read mismatch"
    )
    return (t1 - t0) / 1e6


def checksum(path, digest):
    # WNOWAIT preserves the finished child's own I/O accounting until reap.
    t0 = clock()
    with subprocess.Popen(
        ["/usr/bin/sha256sum", "--", path], stdout=subprocess.PIPE
    ) as child:
        os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOWAIT)
        elapsed_ms = (clock() - t0) / 1e6
        counters = Path(f"/proc/{child.pid}/io").read_text().splitlines()
        charged = int(
            next(line.split()[1] for line in counters if line.startswith("read_bytes:"))
        )
        answer = child.communicate()[0].split()[0].decode()
        require(child.returncode == 0 and answer == digest, "checksum failed")
    return dict(ms=elapsed_ms, child_read_bytes=charged, end=stat())


def arm(stage, budget, fixture, fd, buf, source, digest):
    rng = random.Random(SEED)
    # Match the original RNG position for the first 18 direct-read triplets.
    rng.randbytes(SIZE)
    rows = []
    temps = []
    for i, order in enumerate(list(itertools.permutations(GAPS)) * 4):
        require(
            AC.read_text().strip() == "1" and QOS.read_text().strip() == str(budget),
            "AC or policy changed",
        )
        if i % 4 == 0:
            temps.append(int(conditions(budget)))
        for gap in order:
            offsets = [k * BLOCK for k in rng.sample(range(SIZE // BLOCK), 3)]
            direct(fd, buf, source, offsets[0])
            row = delay(gap)
            row["first_ms"] = direct(fd, buf, source, offsets[1])
            row["second_ms"] = direct(fd, buf, source, offsets[2])
            row.update(kind="pair", offsets=offsets, end=stat(), iteration=i)
            rows.append(row)
        # Drop only clean pages of our file, then establish a last physical IO
        # before the idle interval. O_DIRECT does not warm its page cache.
        os.posix_fadvise(fixture.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
        direct(fd, buf, source, 0)
        row = delay(2.4)
        row.update(checksum(fixture.name, digest), kind="cold", iteration=i)
        rows.append(row)
        ready = stat()
        rows.append(
            dict(
                kind="warm", iteration=i, ready=ready, **checksum(fixture.name, digest)
            )
        )
    temps.append(conditions(budget))
    for kind, field, sectors in (("pair", "first_ms", 16), ("cold", "ms", SIZE // 512)):
        group = [r for r in rows if r["kind"] == kind and r["gap_s"] == 2.4]
        isolated = []
        for r in group:
            a, b = r["ready"], r["end"]
            work_matches = (
                b[0] - a[0] == 2 if kind == "pair" else r["child_read_bytes"] == SIZE
            )
            if (
                r["quiet"]
                and work_matches
                and b[2] - a[2] == sectors
                and not (a[8] or b[8])
                and all(a[i] == b[i] for i in (4, 6, 11, 13, 15))
            ):
                isolated.append(r)
        for label, sample in (("all", group), ("isolated", isolated)):
            median = statistics.median(r[field] for r in sample) if sample else None
            print(stage, kind, label, "n", len(sample), "median ms", median, flush=True)
    return dict(
        stage=stage, qos_us=budget, sha256=digest, temperatures_mC=temps, rows=rows
    )


def response(proc, label, timeout=90):
    require(
        select.select([proc.stdout], [], [], timeout)[0], "no response from supervisor"
    )
    data = json.loads(proc.stdout.readline())
    require(data["stage"] == label, "unexpected supervisor response")
    return data


def read_stage(proc, label, directory):
    data = response(proc, label)
    receipt(directory / f"table-{label}.json", data)
    print("Get Features verified", label, data["budget_us"], flush=True)


def request(proc, command):
    proc.stdin.write(command + "\n")
    proc.stdin.flush()


def per_file_trial(proc, directory, fixture, fd, buf, source, digest):
    rows = []
    read_stage(proc, "A", directory)
    for i in range(12):
        order = ("default", "scoped") if i % 2 == 0 else ("scoped", "default")
        for mode in order:
            temp = conditions(100000)
            os.posix_fadvise(fixture.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
            direct(fd, buf, source, 0)
            row = delay(2.4)
            t0 = clock()
            if mode == "scoped":
                request(proc, "candidate")
                row["candidate_table"] = response(proc, "B")
            t1 = clock()
            row.update(checksum(fixture.name, digest))
            if mode == "scoped":
                request(proc, "restore")
                row["restored_table"] = response(proc, "A2")
            t2 = clock()
            row.update(
                mode=mode,
                iteration=i,
                temperature_mC=temp,
                total_ms=(t2 - t0) / 1e6,
                setup_ms=(t1 - t0) / 1e6,
                whole_end=stat(),
            )
            rows.append(row)
    request(proc, "finish")
    read_stage(proc, "final", directory)
    receipt(directory / "per-file.json", dict(sha256=digest, rows=rows))


def main(directory, per_file=False):
    os.umask(0o077)
    require(os.getuid() != 0, "run the workload as the logged-in user")
    mount = subprocess.check_output(
        ["findmnt", "-n", "-o", "SOURCE,FSTYPE", "-T", directory.parent], text=True
    ).split()
    require(
        mount == ["/dev/nvme0n1p3[/home]", "btrfs"],
        "fixture must be on the internal NVMe",
    )
    require(
        shutil.disk_usage(directory.parent).free > 1024**3, "free space below 1 GiB"
    )
    conditions(100000)
    directory.mkdir(mode=0o700)
    source = random.Random(SEED).randbytes(SIZE)
    digest = hashlib.sha256(source).hexdigest()
    with (
        tempfile.NamedTemporaryFile(dir=directory) as fixture,
        mmap.mmap(-1, BLOCK) as buf,
    ):
        fixture.write(source)
        fixture.flush()
        os.fsync(fixture.fileno())
        fd = os.open(fixture.name, os.O_RDONLY | os.O_DIRECT)
        try:
            os.posix_fadvise(fixture.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
            ready = stat()
            smoke = checksum(fixture.name, digest)
            require(
                smoke["child_read_bytes"] >= SIZE
                and smoke["end"][2] - ready[2] >= SIZE // 512,
                "private cold-file calibration did not read 8 MiB from disk",
            )
            code = (HERE / "px13_apst_guard.py").read_text()
            extra = ["--per-file"] if per_file else []
            proc = subprocess.Popen(
                ["pkexec", "/usr/bin/python3", "-I", "-c", code, *extra],
                text=True,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
            )
            try:
                if per_file:
                    per_file_trial(proc, directory, fixture, fd, buf, source, digest)
                else:
                    for stage, budget, command in (
                        ("A", 100000, "candidate"),
                        ("B", 15000, "restore"),
                        ("A2", 100000, "finish"),
                    ):
                        read_stage(proc, stage, directory)
                        result = arm(stage, budget, fixture, fd, buf, source, digest)
                        receipt(directory / f"arm-{stage}.json", result)
                        request(proc, command)
                    read_stage(proc, "final", directory)
            finally:
                proc.stdin.close()
                # On cancellation while B is active the guard reports A2 on
                # stdout before exiting on EOF. Keep this recovery evidence.
                for line in proc.stdout:
                    record = json.loads(line)
                    receipt(directory / f"recovery-{record['stage']}.json", record)
                proc.stdout.close()
                rc = proc.wait()
            require(rc == 0, "supervisor failed")
        finally:
            os.close(fd)


if __name__ == "__main__":

    def cancelled(signum, frame):
        raise SystemExit(128 + signum)

    for signum in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, cancelled)
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["--per-file"]):
        sys.exit("usage: px13_apst_trial.py NEW_RESULTS_DIRECTORY [--per-file]")
    main(Path(sys.argv[1]).resolve(), bool(sys.argv[2:]))
