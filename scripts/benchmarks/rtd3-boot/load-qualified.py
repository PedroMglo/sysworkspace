"""Load only the physically qualified init-fs module; otherwise keep stock autoload.

No BLS default, stock module, initramfs, kernel index or update policy is changed.
Recovery: add sysworkspace.nvidia_initfs_disable=1 to the normal boot arguments.
"""
import importlib.util
import json
import os
from pathlib import Path
import struct
import subprocess
import time

LIB = Path("/usr/local/libexec/sysworkspace-nvidia-initfs")
STATE = Path("/var/lib/sysworkspace-rtd3-experiment")
DISABLE = "sysworkspace.nvidia_initfs_disable=1"


def eligible(plan, kernel, cmdline, loaded):
    if plan.get("schema") != 1 or plan.get("qualification") != "physical_pass":
        raise ValueError("physical qualification required")
    if kernel != plan.get("kernel"):
        raise ValueError("kernel changed; use stock until requalified")
    args = cmdline.split()
    if DISABLE in args or "sysworkspace.nvidia_initfs=1" in args:
        raise ValueError("recovery or one-boot experiment selected")
    if any(arg.startswith("nvidia.NVreg_DynamicPowerManagement=") for arg in args):
        raise ValueError("module policy overridden; preserve stock autoload")
    if loaded:
        raise ValueError("driver already loaded; preserve it")


def main():
    if (os.getuid() != 0 or Path(__file__).resolve().parent != LIB or LIB.stat().st_uid
            or LIB.stat().st_mode & 0o022):
        raise SystemExit("reviewed root-owned installed copy required")
    os.umask(0o077)
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    fd = os.open(STATE / (boot + ".qualified.json"),
                 os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600)
    record = {"boot_id": boot, "mono_start_s": time.monotonic(), "status": "stock_fallback"}
    try:
        manifest = STATE / "qualified.json"
        if manifest.is_symlink() or manifest.stat().st_uid or manifest.stat().st_mode & 0o022:
            raise ValueError("unreviewed manifest ownership/mode")
        plan = json.loads(manifest.read_text())
        eligible(plan, os.uname().release, Path("/proc/cmdline").read_text(),
                 Path("/sys/module/nvidia").exists())
        spec = importlib.util.spec_from_file_location("initfs_common", LIB / "load-initfs.py")
        common = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(common)
        record["source_sha256"] = common.sha(__file__)
        kernel_id = subprocess.check_output(["/usr/bin/perf", "buildid-list", "--kernel"],
                                            text=True, timeout=3).strip()
        if kernel_id != plan["kernel_build_id"]:
            raise ValueError("running kernel Build ID changed")
        common.verify_runtime_inputs(plan["input_hashes"])
        args = ["/usr/sbin/modprobe", "--dirname=" + str(LIB / "root"),
                "--set-version=" + plan["kernel"], "nvidia"]
        preview = subprocess.check_output(args + ["--show-depends"], text=True, timeout=5)
        if preview != plan["modprobe_preview"]:
            raise ValueError("module options/dependencies changed")
        record["status"] = "load_attempted"
        done = subprocess.run(args, capture_output=True, text=True, timeout=45)
        record.update(returncode=done.returncode, stderr=done.stderr[-4000:], stdout=done.stdout[-4000:])
        if done.returncode:
            raise RuntimeError("candidate load failed; stock autoload remains available")
        raw = Path("/sys/module/nvidia/notes/.note.gnu.build-id").read_bytes()
        names, size, _ = struct.unpack_from("<III", raw)
        start = 12 + (names + 3) // 4 * 4
        record.update(loaded_build_id=raw[start:start + size].hex(),
                      loaded_mode=Path("/sys/module/nvidia/parameters/NVreg_DynamicPowerManagement").read_text().strip())
        if record["loaded_build_id"] != plan["candidate_build_id"] or record["loaded_mode"] != "3":
            raise RuntimeError("unexpected loaded identity/policy; investigate without unloading")
        record["status"] = "loaded_qualified"
    except Exception as error:
        record["error"] = str(error)
    finally:
        record["mono_end_s"] = time.monotonic()
        with os.fdopen(fd, "w") as stream:
            json.dump(record, stream, indent=2)
    # A stale qualification must never prevent the official driver boot path.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
