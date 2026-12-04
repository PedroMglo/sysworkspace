"""System-wide shmem policy comparison. The unprivileged reader is identical in each arm."""

import argparse
import contextlib
import ctypes
import hashlib
import json
import mmap
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import tempfile
import time

from px13_apst_trial import checksum, conditions, request, response, stat
from px13_expert_reads import (
    ENERGY,
    MATRIX,
    ORDER,
    PAGE,
    RECEIPT_SHA,
    SIZES,
    host_idle,
    identity,
    pinned,
    read_group,
    require,
)

THP = Path("/sys/kernel/mm/transparent_hugepage")
MODULUS = int(ENERGY.with_name("max_energy_range_uj").read_text())


def memory():
    info = Path("/proc/meminfo").read_text()
    vm = dict(s.split() for s in Path("/proc/vmstat").read_text().splitlines())
    return {
        k: int(re.search(rf"^{k}:\s+(\d+)", info, re.M)[1])
        for k in ("Shmem", "ShmemHugePages", "MemAvailable", "SwapFree")
    } | {k: int(vm[k]) for k in ("pswpin", "pswpout", "compact_stall", "oom_kill")}


def count_allocations():
    return {
        str(k): int((THP / f"hugepages-{k}kB/stats/shmem_alloc").read_text())
        for k in (8, 16, 64, 2048)
    }


def stamp():
    return [
        time.monotonic_ns(),
        time.process_time_ns(),
        int(ENERGY.read_text()),
        resource.getrusage(resource.RUSAGE_SELF).ru_minflt,
    ]


def interval(first, last):
    wall, cpu, energy, faults = [y - x for x, y in zip(first, last)]
    return dict(
        ms=wall / 1e6,
        cpu_ms=cpu / 1e6,
        package_J=(energy % MODULUS) / 1e6,
        faults=faults,
    )


def footprint():
    # One page modified per 2 MiB. st_blocks reports backing allocation on
    # this unique memfd, independent of how much has been mapped via PTEs.
    size = 128 * 1024**2
    fd = os.memfd_create("px13-sparse-control")
    try:
        os.ftruncate(fd, size)
        with mmap.mmap(fd, size) as buf:
            for offset in range(0, size, 2 * 1024**2):
                buf[offset] = 7
            return os.fstat(fd).st_blocks * 512
    finally:
        os.close(fd)


def sample(fd, records, prime):
    require(os.preadv(fd, [prime], 0) == PAGE, "short primer")
    before = stat()
    calls = count_allocations()
    t0 = stamp()
    # Default shared mmap and ordinary first touch, with no advice, explicit
    # alignment, MAP_HUGETLB or per-candidate code.
    with mmap.mmap(-1, max(SIZES)) as buf, memoryview(buf) as view:
        for offset in range(0, len(buf), PAGE):
            buf[offset] = 0x5A
        ready = stamp()
        for i in ORDER:
            read_group(fd, view, i, records[i], False)
        delivered = stamp()
        middle = stat()
        t1 = stamp()
        for i in ORDER:
            read_group(fd, view, i, records[i], False)
        reused = stamp()
        end = stat()
        address = ctypes.addressof(ctypes.c_char.from_buffer(buf))
        pmd = 0
        for item in re.split(
            r"(?m)^(?=[0-9a-f]+-[0-9a-f]+ )", Path("/proc/self/smaps").read_text()
        ):
            match = re.match(r"([0-9a-f]+)-([0-9a-f]+) ", item)
            if match and int(match[1], 16) <= address < int(match[2], 16):
                pmd = int(re.search(r"ShmemPmdMapped:\s+(\d+)", item)[1])
                break
    for a, b in ((before, middle), (middle, end)):
        require((b[2] - a[2]) * 512 >= sum(SIZES), "unconfirmed physical reads")
    counts = count_allocations()
    return dict(
        first=interval(t0, delivered),
        setup=interval(t0, ready),
        reuse=interval(t1, reused),
        before=before,
        middle=middle,
        end=end,
        shmem_pmd_kib=pmd,
        system_shmem_alloc={k: v - calls[k] for k, v in counts.items()},
    )


def phase(fixture, other, digest, out):
    prepared = pinned(fixture.parent / "receipt.json", RECEIPT_SHA)
    records = pinned(fixture.parent / "records.json", prepared["records"])
    rows = []
    temps = []
    initial = memory()
    with contextlib.ExitStack() as stack:
        fd = os.open(fixture, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECT | os.O_NOATIME)
        stack.callback(os.close, fd)
        require(identity(fd) == prepared["file_id"], "fixture identity")
        prime = stack.enter_context(mmap.mmap(-1, PAGE))
        second = stack.enter_context(other.open("rb"))
        warm = os.open(other, os.O_DIRECT | os.O_RDONLY)
        stack.callback(os.close, warm)
        # Verify the full dataset once per new reader, outside the measurements.
        with mmap.mmap(-1, max(SIZES)) as buf, memoryview(buf) as view:
            for i in ORDER:
                require(
                    len(records[i]["hashes"]) * MATRIX <= SIZES[i],
                    "unexpected matrix sizes",
                )
                read_group(fd, view, i, records[i], True)
        for _ in range(9):
            temps.append(conditions(100000))
            row = sample(fd, records, prime)
            row["sparse_B"] = footprint()
            os.posix_fadvise(second.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
            require(os.preadv(warm, [prime], 0) == PAGE, "short control primer")
            row["sha_start"] = stat()
            row["sha"] = checksum(other, digest)
            rows.append(row)
        require(identity(fd) == prepared["file_id"], "changed fixture")
    temps.append(conditions(100000))
    with out.open("x") as f:
        json.dump(
            dict(rows=rows, temperatures_mC=temps, begin=initial, end=memory()), f
        )


def main(args):
    os.umask(0o077)
    require(os.getuid() != 0, "run reader as user")
    if args.phase:
        phase(args.fixture, Path(args.phase[0]), args.phase[1], args.output)
        return
    conditions(100000)
    host_idle()
    for path in (args.fixture, args.output.parent):
        source = subprocess.check_output(
            ["findmnt", "-no", "SOURCE", "-T", path], text=True
        ).strip()
        require(source.split("[")[0] == "/dev/nvme0n1p3", "not on internal SSD")
    args.output.mkdir(mode=0o700)
    with tempfile.NamedTemporaryFile(dir=args.output) as tmp:
        data = os.urandom(8 * 1024**2)
        tmp.write(data)
        tmp.flush()
        os.fsync(tmp.fileno())
        digest = hashlib.sha256(data).hexdigest()

        def measure(stage):
            host_idle()
            subprocess.run(
                [
                    sys.executable,
                    "-B",
                    __file__,
                    args.fixture,
                    args.output / f"{stage}.json",
                    "--phase",
                    tmp.name,
                    digest,
                ],
                check=True,
                timeout=32,
            )

        if args.active_only:
            measure("active")
            return
        code = Path(__file__).with_name("px13_shmem_guard.py").read_text()
        proc = subprocess.Popen(
            ["pkexec", "/usr/bin/python3", "-I", "-c", code],
            text=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )
        try:
            for i, seq in enumerate(((2048, 64, 16, 8), (8, 16, 64, 2048)), 1):
                for label in ("begin", *seq, "end"):
                    stage = f"{i}-{label}"
                    proof = response(
                        proc, stage, timeout=420 if stage == "1-begin" else 60
                    )
                    with (args.output / f"policy-{stage}.json").open("x") as f:
                        json.dump(proof, f)
                    measure(stage)
                    request(proc, "done")
                    print("Validated", stage, flush=True)
            with (args.output / "final.json").open("x") as f:
                json.dump(response(proc, "final"), f)
        finally:
            proc.stdin.close()
            proc.stdout.close()
            require(proc.wait() == 0, "supervisor failed; verify sysfs readback")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--phase", nargs=2, help=argparse.SUPPRESS)
    parser.add_argument("--active-only", action="store_true")
    main(parser.parse_args())
