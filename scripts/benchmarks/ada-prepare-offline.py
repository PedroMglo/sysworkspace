"""Prepare pinned Ada research assets without installing/loading hardware code.

Uses NVIDIA's exact official .run as a data archive because the historical
CachyOS URL now returns HTML. Every selected blob retains upstream's SHA-256.
Never execute the installer, change upstream pins, or select an experimental boot.
"""
import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tarfile
import time

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / ".build/px13-gpu-unlock-d28c4854"
SOURCE = BASE / "source"
REVISION = "d28c485418c3d9d034cd4bac19200bc33dd3453b"
KERNEL = "7.3.6-200.fc44.x86_64"
RUN_SHA = "45e2d4c134a23c35e50f253a4aa63e7e5e8d17e3d185d4a07c8a58e9612ed392"
SRC_SHA = "7e118923c7a23edc36114d63273a46e3e04e9af98695a42203e7ac2dfe9fc1dc"


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(args, log, **kwargs):
    with log.open("x") as output:
        subprocess.run(args, stdout=output, stderr=subprocess.STDOUT,
                       check=True, timeout=240, **kwargs)


def load(name):
    spec = importlib.util.spec_from_file_location(name, SOURCE / "firmware" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def position_for_child(stream, offset):
    # BufferedReader.seek() can adjust only its buffer cursor. A child receives
    # the OS descriptor position, not that cursor; reposition the descriptor.
    stream.seek(offset)
    os.lseek(stream.fileno(), offset, os.SEEK_SET)


def assets(manifest):
    archive = BASE / "inputs/NVIDIA-kernel-module-source-610.43.03.tar.xz"
    vendor = BASE / "inputs/NVIDIA-Linux-x86_64-610.43.03.run"
    if sha(archive) != SRC_SHA or sha(vendor) != RUN_SHA:
        raise ValueError("unreviewed vendor input")
    output = BASE / "assets-v2"
    sdk = BASE / "sdk610"
    if output.exists():
        raise FileExistsError("preserve existing assets; verify rather than overwrite")
    output.mkdir(mode=0o700)
    if not sdk.exists():
        sdk.mkdir(mode=0o700)
        with tarfile.open(archive, "r:xz") as tar:
            tar.extractall(sdk, filter="data")
    # Reuse the protected SDK from the first attempt. extract_boot_assets below
    # verifies each consumed NVIDIA source file and all derived blobs by pins.
    package = manifest["source_artifacts"][2]
    gsp_pin = package["firmware"][0]
    license_pin = package["notice"]["sha256"]
    gsp = None
    license_data = None
    # This pinned Makeself header uses `tail -n +1022`: skip 1021 lines.
    # Its compressed tar is Zstandard. Use the existing system decompressor;
    # never execute the installer or its embedded decompression program.
    with vendor.open("rb") as stream:
        for _ in range(1021):
            stream.readline()
        offset = stream.tell()
        if offset != 160635 or stream.read(4) != bytes.fromhex("28b52ffd"):
            raise ValueError("unexpected pinned archive boundary")
        position_for_child(stream, offset)
        process = subprocess.Popen(["/usr/bin/zstd", "-dc"], stdin=stream, stdout=subprocess.PIPE)
        try:
            total = 0
            with tarfile.open(fileobj=process.stdout, mode="r|") as tar:
                for member in tar:
                    total += member.size
                    if total > 3 * 2**30:
                        raise ValueError("unexpected decompressed archive size")
                    if not member.isfile():
                        continue
                    if Path(member.name).name == "gsp_ga10x.bin":
                        if gsp is not None or member.size != gsp_pin["size"]:
                            raise ValueError("ambiguous/changed GSP input")
                        gsp = tar.extractfile(member).read()
                    elif "LICENSE" in member.name and member.size < 2**20:
                        data = tar.extractfile(member).read()
                        if hashlib.sha256(data).hexdigest() == license_pin:
                            license_data = data
            # Drain trailing tar padding before joining the owned decompressor.
            while process.stdout.read(1024 * 1024):
                pass
            if process.wait(timeout=15):
                raise ValueError("vendor archive decompression failed")
        finally:
            process.stdout.close()
            if process.poll() is None:
                process.kill()
                process.wait()
    if gsp is None or hashlib.sha256(gsp).hexdigest() != gsp_pin["sha256"] or license_data is None:
        raise ValueError("vendor blobs do not match upstream pins")
    (output / "gsp_ga10x.bin").write_bytes(gsp)
    (output / "NVIDIA-LICENSE").write_bytes(license_data)
    generator = load("generate_v67")
    for key, function in (("generated_payload", generator.build_payload),
                          ("generated_ad102_payload", generator.build_ad102_payload)):
        data = function()
        if hashlib.sha256(data).hexdigest() != manifest[key]["sha256"]:
            raise ValueError("generated payload differs from unchanged upstream pin")
        (output / manifest[key]["filename"]).write_bytes(data)
    source = sdk / "NVIDIA-kernel-module-source-610.43.03"
    extractor = load("extract_boot_assets")
    for chip in ("ga102", "ad102"):
        extractor.extract_assets(source, output, chip)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("assets", "module", "tests"))
    args = parser.parse_args()
    if os.getuid() == 0:
        raise SystemExit("run as the workspace owner; no root installation")
    if subprocess.check_output(["git", "-C", str(SOURCE), "rev-parse", "HEAD"], text=True).strip() != REVISION:
        raise SystemExit("upstream source revision changed")
    if subprocess.check_output(["git", "-C", str(SOURCE), "status", "--porcelain"], text=True):
        raise SystemExit("upstream source tree changed")
    with (BASE / "lease.lock").open("a") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        stamp = str(time.time_ns())
        record = {"owner": "Sysworkspace #50", "source_revision": REVISION,
                  "recipe_sha256": sha(__file__), "phase": args.phase, "started_ns": int(stamp),
                  "source_tier": "T1", "outputs_tier": "T2", "review_days": 14,
                  "auto_delete": False, "hardware_code_executed": False}
        receipt = BASE / (args.phase + "-" + stamp + ".json")
        manifest = json.loads((SOURCE / "firmware/artifacts-610.43.03.json").read_text())
        try:
            if args.phase == "assets":
                assets(manifest)
                record.update(vendor_input_sha256=RUN_SHA, source_input_sha256=SRC_SHA,
                              origin="NVIDIA .run; all upstream per-blob pins unchanged",
                              assets_sha256={p.name: sha(p) for p in (BASE / "assets-v2").iterdir()})
            elif args.phase == "module":
                if os.uname().release != KERNEL:
                    raise ValueError("unreviewed build kernel")
                run(["/usr/bin/make", "-j2", "KDIR=/lib/modules/" + KERNEL + "/build"],
                    BASE / ("module-" + stamp + ".log"), cwd=SOURCE / "kernel/gpu_unlock")
                record["unsigned_module_sha256"] = sha(SOURCE / "kernel/gpu_unlock/gpu_unlock.ko")
            else:
                env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
                run(["/usr/bin/make", "test-full", "ASSETS=" + str(BASE / "assets-v2"),
                     "NVIDIA_SOURCE=" + str(BASE / "sdk610/NVIDIA-kernel-module-source-610.43.03")],
                    BASE / ("tests-" + stamp + ".log"), cwd=SOURCE, env=env)
            record["status"] = "passed"
        except Exception as error:
            record.update(status="failed", error=str(error))
            raise
        finally:
            record["completed_ns"] = time.time_ns()
            receipt.write_text(json.dumps(record, indent=2))
            print(json.dumps(record), flush=True)


if __name__ == "__main__":
    main()
