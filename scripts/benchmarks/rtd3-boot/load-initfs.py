"""One-boot candidate loader. No unload/reset, depmod or stock file writes.

Standard modprobe uses a private module tree and the existing options/softdeps.
Only the selected BLS entry supplies the experiment argument.
"""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import time

LIB = Path("/usr/local/libexec/sysworkspace-nvidia-initfs")
STATE = Path("/var/lib/sysworkspace-rtd3-experiment")
ARGUMENT = "sysworkspace.nvidia_initfs=1"


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate(plan, boot_id, kernel, cmdline, loaded):
    if boot_id == plan.get("prepared_boot_id") or kernel != plan.get("kernel"):
        raise ValueError("requires the next reviewed boot")
    if cmdline.split().count(ARGUMENT) != 1:
        raise ValueError("experimental entry not selected")
    if any(arg.startswith("nvidia.NVreg_DynamicPowerManagement=") for arg in cmdline.split()):
        raise ValueError("preserve the stock module policy")
    if loaded:
        raise ValueError("NVIDIA already loaded; preserve it and report partial coverage")


def verify_runtime_inputs(inputs, digest=sha):
    # /boot is a separate filesystem and not yet mounted at this early stage.
    # Its hashes belong to preboot validation; the running kernel is pinned by
    # its actual Build ID here. Never silently skip an unavailable input.
    for path, expected in inputs.items():
        if Path(path).is_relative_to("/boot"):
            raise ValueError("boot filesystem input belongs to preboot validation")
        if digest(path) != expected:
            raise ValueError("input changed: " + path)


def main():
    if (os.getuid() != 0 or Path(__file__).resolve().parent != LIB or LIB.stat().st_uid
            or LIB.stat().st_mode & 0o022):
        raise SystemExit("reviewed root-owned installed copy required")
    os.umask(0o077)
    plan = json.loads((STATE / "loader-armed").read_text())
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    record = {"boot_id": boot, "source_sha256": sha(__file__), "mono_s": time.monotonic()}
    try:
        fd = os.open(STATE / (boot + ".loader.json"), os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise SystemExit("owned boot receipt already exists; preserve the first result")
    result = 0
    try:
        validate(plan, boot, os.uname().release, Path("/proc/cmdline").read_text(),
                 Path("/sys/module/nvidia").exists())
        # Consume this attempt before further validation. Dependencies can
        # request a failed oneshot again during boot; never retry implicitly.
        os.rename(STATE / "loader-armed", STATE / (boot + ".loader-claimed"))
        kernel_id = subprocess.check_output(["/usr/bin/perf", "buildid-list", "--kernel"],
                                            text=True, timeout=3).strip()
        if kernel_id != plan["kernel_build_id"]:
            raise ValueError("unreviewed running kernel")
        verify_runtime_inputs(plan["input_hashes"])
        args = ["/usr/sbin/modprobe", "--dirname=" + str(LIB / "root"),
                "--set-version=" + plan["kernel"], "nvidia"]
        preview = subprocess.check_output(args + ["--show-depends"], text=True, timeout=5)
        if preview != plan["modprobe_preview"]:
            raise ValueError("modprobe options/dependencies changed")
        done = subprocess.run(args, capture_output=True, text=True, timeout=45)
        record.update(returncode=done.returncode, stderr=done.stderr[-4000:],
                      stdout=done.stdout[-4000:], mono_after_s=time.monotonic())
        if done.returncode:
            raise RuntimeError("candidate load failed; stock autoload remains available")
        raw = Path("/sys/module/nvidia/notes/.note.gnu.build-id").read_bytes()
        names, size, _ = struct.unpack_from("<III", raw)
        start = 12 + (names + 3) // 4 * 4
        build_id = raw[start:start + size].hex()
        record.update(loaded_build_id=build_id,
                      loaded_mode=Path("/sys/module/nvidia/parameters/NVreg_DynamicPowerManagement").read_text().strip())
        if build_id != plan["candidate_build_id"] or record["loaded_mode"] != "3":
            raise RuntimeError("loaded identity/policy differs; do not qualify this boot")
        record["status"] = "loaded_candidate"
    except Exception as error:
        record.update(status="failed_or_partial", error=str(error))
        result = 2
    finally:
        with os.fdopen(fd, "w") as stream:
            json.dump(record, stream, indent=2)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
