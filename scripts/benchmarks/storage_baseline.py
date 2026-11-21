#!/usr/bin/env python3
"""Run bounded fio jobs on a private regular file in the specified directory."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile


MIB = 1024**2


def nvme_temperatures():
    values = []
    for name in Path("/sys/class/hwmon").glob("hwmon*/name"):
        if name.read_text().strip() == "nvme":
            sensor = name.parent / "temp1_input"
            if sensor.is_file():
                values.append(int(sensor.read_text()) / 1000)
    return values


def counters(path):
    if path is None:
        return {}
    fields = list(map(int, path.read_text().split()))
    full = Path("/proc/pressure/io").read_text().splitlines()[1]
    return {
        "read_ios": fields[0], "read_sectors": fields[2], "write_ios": fields[4],
        "write_sectors": fields[6], "busy_ms": fields[9],
        "host_io_full_us": int(full.split()[-1].split("=")[1]),
    }


def run_job(fio, sample, operation, offset, size, bs, stat_path):
    temperature = nvme_temperatures()
    if any(t >= 75 for t in temperature):
        raise RuntimeError("NVMe temperature reached the 75 °C test ceiling")
    args = [
        fio,
        "--name=storage-baseline",
        f"--filename={sample}",
        "--output-format=json",
        "--ioengine=psync",
        "--iodepth=1",
        "--direct=1",
        "--fallocate=none",
        "--refill_buffers=1",
        "--randrepeat=1",
        f"--offset={offset}",
        f"--size={size}",
        f"--bs={bs}",
        f"--rw={operation}",
        "--runtime=5",
    ]
    expected = size
    if operation == "write":
        args.append("--end_fsync=1")
    elif operation == "randread":
        expected = 2 * MIB
        args.extend(["--readonly", f"--io_size={expected}"])
    else:
        args.append("--readonly")
    previous = counters(stat_path)
    run = subprocess.run(args, capture_output=True, check=True, timeout=20)
    current = counters(stat_path)
    job = json.loads(run.stdout)["jobs"][0]
    stats = job["write" if operation == "write" else "read"]
    if job["error"] or stats["io_bytes"] != expected:
        raise RuntimeError("fio did not complete the bounded I/O sample")
    after = nvme_temperatures()
    print(json.dumps({
        "operation": operation, "offset": offset, "bytes": expected,
        "block_bytes": bs, "runtime_ms": stats["runtime"],
        "MiB_per_s": stats["bw_bytes"] / MIB,
        "iops": stats["iops"],
        "clat_mean_us": stats["clat_ns"]["mean"] / 1000,
        "clat_p95_us": stats["clat_ns"]["percentile"]["95.000000"] / 1000,
        "clat_p99_us": stats["clat_ns"]["percentile"]["99.000000"] / 1000,
        "clat_max_us": stats["clat_ns"]["max"] / 1000,
        "nvme_c_before": temperature, "nvme_c_after": after,
        "counter_delta": {k: current[k] - v for k, v in previous.items()},
    }), flush=True)
    if any(t >= 75 for t in after):
        raise RuntimeError("NVMe temperature reached the 75 °C test ceiling")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="existing on-disk scratch directory")
    parser.add_argument("--tail-check", metavar="BLOCK",
                        help="repeat reads on 16 MiB and record counters of this sysfs block name")
    args = parser.parse_args()
    stat_path = None
    if args.tail_check:
        if Path(args.tail_check).name != args.tail_check:
            parser.error("pass a block device name, for example nvme0n1")
        stat_path = Path("/sys/block") / args.tail_check / "stat"
        if not stat_path.is_file():
            parser.error("unknown block device")
    if not args.directory.is_dir():
        parser.error("pass an existing directory")
    if shutil.disk_usage(args.directory).free < 1024 * MIB:
        parser.error("at least 1 GiB free is required")
    fio = shutil.which("fio")
    if not fio:
        parser.error("fio is required")
    with tempfile.TemporaryDirectory(prefix=".fio-baseline-", dir=args.directory) as tmp:
        sample = Path(tmp) / "sample"
        sample.touch(mode=0o600)
        parts = 1 if args.tail_check else 4
        for part in range(parts):
            run_job(fio, sample, "write", part * 16 * MIB, 16 * MIB, MIB, stat_path)
        for operation, block_size in (("read", MIB), ("randread", 4096)):
            for _ in range(4):
                run_job(fio, sample, operation, 0, parts * 16 * MIB, block_size, stat_path)


if __name__ == "__main__":
    main()
