"""Install the exact qualified pair after reviewing the private physical receipt.

Run with native root authentication and --evidence /absolute/private/receipt.json.
Does not select a boot, start the loader, alter stock files or remove evidence.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

LIB = Path("/usr/local/libexec/sysworkspace-nvidia-initfs")
STATE = Path("/var/lib/sysworkspace-rtd3-experiment")
UNIT = "sysworkspace-nvidia-initfs-qualified.service"
RECOVERY_ID = "sysworkspace-nvidia-initfs-stock-recovery-20261201"


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def create(path, data, mode):
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, mode)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    if os.getuid() != 0:
        raise SystemExit("native root authentication required")
    os.umask(0o022)
    source = Path(__file__).resolve().parent
    evidence = json.loads(args.evidence.read_text())
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    if (evidence["qualification"] != "physical_pass" or evidence["boot_id"] != boot
            or evidence["vram_bytes"] != 6 * 2**30 or evidence["vram_mismatched_words"]
            or evidence["suspend_seconds"] < 10
            or min(evidence["before_resume_tflops"], evidence["after_resume_tflops"])
            < .95 * evidence["stock_tflops"]):
        raise SystemExit("physical qualification does not meet the frozen gates")
    for name, expected in evidence["evidence_sha256"].items():
        if Path(name).name != name or sha(args.evidence.parent / name) != expected:
            raise SystemExit("physical evidence changed")
    loader = json.loads((STATE / (boot + ".loader.json")).read_text())
    if loader["status"] != "loaded_candidate" or loader["loaded_mode"] != "3":
        raise SystemExit("candidate identity not qualified")
    plan = json.loads((STATE / (boot + ".loader-claimed")).read_text())
    if os.uname().release != plan["kernel"] or loader["loaded_build_id"] != plan["candidate_build_id"]:
        raise SystemExit("kernel/driver qualification mismatch")
    for path, expected in (plan["input_hashes"] | plan["preboot_hashes"]).items():
        if sha(path) != expected:
            raise SystemExit("preflight input changed: " + path)
    # Experiment-only capture and units are deliberately absent from normal boot.
    omitted = {"/usr/local/libexec/sysworkspace-rtd3-experiment/capture.py"}
    omitted.update("/etc/systemd/system/sysworkspace-nvidia-initfs-" + name + ".service"
                   for name in ("load", "passive", "inhibit"))
    inputs = {path: value for path, value in plan["input_hashes"].items() if path not in omitted}
    targets = {LIB / "load-qualified.py": source / "load-qualified.py",
               Path("/etc/systemd/system") / UNIT: source / UNIT}
    recovery = Path("/boot/loader/entries") / (RECOVERY_ID + ".conf")
    outputs = [*targets, recovery, STATE / "qualified.json", STATE / "adoption-20261201.json"]
    if any(path.exists() or path.is_symlink() for path in outputs):
        raise SystemExit("adoption output exists; review it instead of overwriting")
    entries = list(Path("/boot/loader/entries").glob("*-" + plan["kernel"] + ".conf"))
    if len(entries) != 1:
        raise SystemExit("ambiguous official recovery entry")
    lines = entries[0].read_text().splitlines()
    if sum(line.startswith("options ") for line in lines) != 1:
        raise SystemExit("ambiguous recovery boot options")
    recovery_text = "\n".join(
        "title Sysworkspace NVIDIA official recovery (" + plan["kernel"] + ")" if line.startswith("title ")
        else line + " sysworkspace.nvidia_initfs_disable=1" if line.startswith("options ")
        else line for line in lines) + "\n"
    for target, origin in targets.items():
        create(target, origin.read_bytes(), 0o644)
        inputs[str(target)] = sha(target)
    create(recovery, recovery_text.encode(), 0o644)
    qualified = {key: plan[key] for key in ("kernel", "kernel_build_id", "candidate_build_id", "modprobe_preview")}
    qualified.update(schema=1, qualification="physical_pass", qualified_boot_id=boot,
                     evidence_sha256=sha(args.evidence), input_hashes=inputs)
    create(STATE / "qualified.json", json.dumps(qualified, indent=2).encode(), 0o600)
    subprocess.run(["/usr/sbin/restorecon", *map(str, targets), str(recovery)], check=True)
    subprocess.run(["/usr/bin/systemctl", "daemon-reload"], check=True)
    subprocess.run(["/usr/bin/systemctl", "enable", UNIT], check=True)
    subprocess.run(["/usr/bin/systemctl", "disable", "sysworkspace-nvidia-initfs-load.service",
                    "sysworkspace-nvidia-initfs-inhibit.service"], check=True)
    record = {"schema": 1, "prepared_boot_id": boot, "source_sha256": sha(__file__),
              "qualified": qualified, "recovery_entry": RECOVERY_ID,
              "recovery_sha256": sha(recovery), "normal_boot_verified": False,
              "recovery_boot_verified": False, "stock_files_modified": False}
    create(STATE / "adoption-20261201.json", json.dumps(record, indent=2).encode(), 0o600)
    print(json.dumps({"status": "INSTALLED_NOT_BOOTED", "recovery_entry": RECOVERY_ID}))


if __name__ == "__main__":
    main()
