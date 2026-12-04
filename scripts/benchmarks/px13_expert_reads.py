"""Read-only PX13 storage replay using an explicitly supplied prepared group file."""

import argparse
from contextlib import ExitStack
import ctypes
import hashlib
import itertools
import json
import mmap
import os
from pathlib import Path
import re
import subprocess
import time

from px13_apst_trial import conditions, request, response, stat


PAGE = 4096
HUGE = 2 * 1024**2
MATRIX = 4_406_400
SIZES = (26_439_680, 26_439_680, 39_661_568, 237_948_928)
ORDER = (3, 2, 0, 1)
LAYOUTS = ("shared", "private-small", "private-huge")
RECEIPT_SHA = "845d8beaa955c5a8d379dca216665ef615676b3798309f496f9334dcc3efe51f"
ENERGY = Path("/sys/class/powercap/intel-rapl:0/energy_uj")
clock = time.monotonic_ns


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def pinned(path, digest):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == digest, "metadata digest changed")
    return json.loads(data)


def identity(fd):
    s = os.fstat(fd)
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def host_idle():
    # Avoid competing with identifiable model runners. Exited workers and
    # processes in inaccessible namespaces cannot be classified here.
    for path in Path("/proc").glob("[0-9]*"):
        try:
            name = (path / "comm").read_text().strip()
            if name.startswith(("tesy", "llama-", "vllm")):
                raise RuntimeError("native model work active")
            cwd = Path(os.readlink(path / "cwd"))
            if any(
                p == "Tesy" or p.startswith("tesy-") for p in cwd.parts
            ) and name.startswith(("python", "cmake", "ninja", "cc1", "clang")):
                raise RuntimeError("project work active")
        except OSError:
            continue


def prepare_buffer(stack, kind, fresh=False):
    size = ((max(SIZES) + HUGE - 1) // HUGE) * HUGE
    flags = mmap.MAP_SHARED if kind == "shared" else mmap.MAP_PRIVATE
    mapping_size = max(SIZES) if fresh and kind == "shared" else size + HUGE
    mem = stack.enter_context(
        mmap.mmap(-1, mapping_size, flags=flags | mmap.MAP_ANONYMOUS)
    )
    address = ctypes.addressof(ctypes.c_char.from_buffer(mem))
    offset = 0 if fresh and kind == "shared" else -address % HUGE
    if kind != "shared":
        advice = mmap.MADV_HUGEPAGE if kind == "private-huge" else mmap.MADV_NOHUGEPAGE
        mem.madvise(advice, offset, size)
    useful = max(SIZES) if fresh else size
    view = stack.enter_context(memoryview(mem)[offset : offset + useful])
    start = clock()
    for page in range(0, useful, PAGE):
        view[page] = 90
    elapsed = (clock() - start) / 1e6
    return view, address + offset, dict(prefault_ms=elapsed, used_B=useful)


def huge_kib(address):
    mappings = re.split(
        r"(?m)^(?=[0-9a-f]+-[0-9a-f]+ )", Path("/proc/self/smaps").read_text()
    )
    for item in mappings:
        header = re.match(r"([0-9a-f]+)-([0-9a-f]+) ", item)
        if header and int(header[1], 16) <= address < int(header[2], 16):
            return int(re.search(r"AnonHugePages:\s+(\d+)", item)[1])
    raise RuntimeError("buffer mapping unavailable")


def read_group(fd, view, index, proof, full):
    size = SIZES[index]
    with view[:size] as dst:
        t0 = clock()
        n = os.preadv(fd, [dst], sum(SIZES[:index]))
        elapsed = clock() - t0
        require(n == size, "short group read")
        marker = hashlib.sha256()
        for offset in (0, (size - 64) // 2, size - 64):
            marker.update(dst[offset : offset + 64])
        require(marker.hexdigest() == proof["markers"]["A"][0], "marker mismatch")
        if full:
            for i, digest in enumerate(proof["hashes"]):
                require(
                    hashlib.sha256(dst[i * MATRIX : (i + 1) * MATRIX]).hexdigest()
                    == digest,
                    "matrix digest mismatch",
                )
            require(not any(dst[len(proof["hashes"]) * MATRIX :]), "padding mismatch")
    return elapsed


def batch(fd, buffers, kind, records, prime, modulus):
    require(os.preadv(fd, [prime], 0) == PAGE, "short priming read")
    a = stat()
    e0 = int(ENERGY.read_text())
    cpu = time.process_time_ns()
    start = clock()
    times = [read_group(fd, buffers[kind], i, records[i], False) for i in ORDER]
    wall = clock() - start
    cpu = time.process_time_ns() - cpu
    energy = (int(ENERGY.read_text()) - e0) % modulus
    b = stat()
    require((b[2] - a[2]) * 512 >= sum(SIZES), "unconfirmed physical reads")
    return dict(
        layout=kind,
        wall_ns=wall,
        cpu_ns=cpu,
        package_uJ=energy,
        reads_ns=times,
        before=a,
        after=b,
    )


def first_delivery(fd, records, out, modulus, reverse):
    rows = []
    temps = []
    with mmap.mmap(-1, PAGE) as prime:
        orders = list(itertools.permutations(LAYOUTS))
        for iteration, order in enumerate(reversed(orders) if reverse else orders):
            host_idle()
            temps.append(conditions(100000))
            for kind in order:
                require(os.preadv(fd, [prime], 0) == PAGE, "short priming read")
                a = stat()
                e0 = int(ENERGY.read_text())
                cpu = time.process_time_ns()
                start = clock()
                with ExitStack() as storage:
                    buf, address, setup = prepare_buffer(storage, kind, fresh=True)
                    ready = clock()
                    times = [read_group(fd, buf, i, records[i], False) for i in ORDER]
                    done = clock()
                    cpu = time.process_time_ns() - cpu
                    energy = (int(ENERGY.read_text()) - e0) % modulus
                    b = stat()
                    huge = huge_kib(address)
                require((b[2] - a[2]) * 512 >= sum(SIZES), "unconfirmed physical reads")
                if kind == "private-huge":
                    require(huge * 1024 >= max(SIZES), "huge pages not realized")
                elif kind == "private-small":
                    require(huge == 0, "unexpected huge pages")
                rows.append(
                    dict(
                        layout=kind,
                        iteration=iteration,
                        wall_ns=done - start,
                        setup_ns=ready - start,
                        cpu_ns=cpu,
                        package_uJ=energy,
                        reads_ns=times,
                        anon_huge_kib=huge,
                        before=a,
                        after=b,
                    )
                )
    temps.append(conditions(100000))
    with (out / "first-delivery.json").open("x") as f:
        json.dump(dict(rows=rows, temperatures_mC=temps), f)


def run(path, out, baseline_only, fresh, reverse):
    os.umask(0o077)
    require(os.getuid() != 0, "workload must run unprivileged")
    source = subprocess.check_output(
        ["findmnt", "-no", "SOURCE,FSTYPE", "-T", path], text=True
    ).split()
    require(source == ["/dev/nvme0n1p3[/root]", "btrfs"], "unexpected group device")
    host_idle()
    conditions(100000)
    out.mkdir(mode=0o700)
    prepared = pinned(path.parent / "receipt.json", RECEIPT_SHA)
    records = pinned(path.parent / "records.json", prepared["records"])
    modulus = int(ENERGY.with_name("max_energy_range_uj").read_text())
    with ExitStack() as stack:
        fd = os.open(path, os.O_RDONLY | os.O_DIRECT | os.O_NOATIME | os.O_NOFOLLOW)
        stack.callback(os.close, fd)
        require(
            identity(fd) == prepared["file_id"] and os.fstat(fd).st_size == sum(SIZES),
            "fixture identity mismatch",
        )
        buffers, setup = {}, {}
        with ExitStack() as parity:
            for kind in LAYOUTS:
                buffers[kind], address, setup[kind] = prepare_buffer(
                    parity if fresh else stack, kind
                )
                setup[kind]["anon_huge_kib"] = huge_kib(address)
                for i in ORDER:
                    read_group(fd, buffers[kind], i, records[i], True)
        require(
            setup["private-huge"]["anon_huge_kib"] * 1024 >= max(SIZES)
            and setup["private-small"]["anon_huge_kib"] == 0,
            "huge-page treatment not realized",
        )
        prime = stack.enter_context(mmap.mmap(-1, PAGE))
        with (out / "setup.json").open("x") as f:
            json.dump(setup, f)
        if fresh:
            first_delivery(fd, records, out, modulus, reverse)
            require(
                identity(fd) == prepared["file_id"], "fixture changed during replay"
            )
            return
        proc = None
        if not baseline_only:
            code = Path(__file__).with_name("px13_apst_guard.py").read_text()
            proc = subprocess.Popen(
                ["pkexec", "/usr/bin/python3", "-I", "-c", code, "--workload-hint"],
                text=True,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
            )
        phases = ("A1", "A2", "A3") if baseline_only else ("A1", "B1", "A2", "B2", "A3")
        try:
            for ordinal, stage in enumerate(phases):
                proof = (
                    response(proc, stage, timeout=420 if stage == "A1" else 90)
                    if proc
                    else None
                )
                rows, temps = [], []
                for block in range(3):
                    host_idle()
                    temps.append(conditions(100000))
                    layouts = LAYOUTS if ordinal % 2 == 0 else LAYOUTS[::-1]
                    shift = (block + ordinal) % 3
                    for kind in layouts[shift:] + layouts[:shift]:
                        rows.append(batch(fd, buffers, kind, records, prime, modulus))
                temps.append(conditions(100000))
                require(
                    identity(fd) == prepared["file_id"], "fixture changed during replay"
                )
                with (out / f"{stage}.json").open("x") as f:
                    json.dump(dict(readback=proof, rows=rows, temperatures_mC=temps), f)
                print("Completed", stage, flush=True)
                if proc:
                    request(
                        proc,
                        "finish"
                        if stage == "A3"
                        else "restore"
                        if stage.startswith("B")
                        else "candidate",
                    )
            if proc:
                with (out / "final.json").open("x") as f:
                    json.dump(response(proc, "final"), f)
        finally:
            if proc:
                proc.stdin.close()
                tail = proc.stdout.read()
                if tail:
                    with (out / "recovery.jsonl").open("x") as f:
                        f.write(tail)
                proc.stdout.close()
                require(
                    proc.wait() == 0,
                    "controller supervisor returned an error; inspect readback",
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("new_results", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--baseline-only", action="store_true")
    group.add_argument("--first-delivery", choices=("forward", "reverse"))
    args = parser.parse_args()
    run(
        args.fixture,
        args.new_results,
        args.baseline_only,
        bool(args.first_delivery),
        args.first_delivery == "reverse",
    )
