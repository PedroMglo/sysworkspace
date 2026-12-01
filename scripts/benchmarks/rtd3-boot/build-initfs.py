"""Build only nvidia.ko in a private, locked internal workspace; never install.

Reuses the installed RPM Fusion source and its open-module defaults patch.
The upstream fix is pinned in nvidia-initfs.patch. Sources/receipts are retained
for rollback and review; no automatic deletion. Native Make is not supported by
the workstation's Cargo-only build-run wrapper, so this build has its own lease.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile
import time

REPO = Path(__file__).resolve().parents[3]
KERNEL = "7.3.6-200.fc44.x86_64"
ARCHIVE = Path("/usr/share/nvidia-kmod-620.73.04/nvidia-kmod-620.73.04-x86_64.tar.xz")
ARCHIVE_SHA = "6d4822fa08501868011a564f53712ae96f98f333ff2b7da2aed3c0514b53a444"
SRPM = Path("/usr/src/akmods/nvidia-kmod-620.73.04-1.fc44.src.rpm")
PATCH = Path(__file__).with_name("nvidia-initfs.patch")
BUILD = REPO / ".build/px13-rtd3-initfs-620.73.04"
HEADERS = Path("/usr/src/kernels") / KERNEL


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def command(args):
    return subprocess.check_output(args, text=True, timeout=30).strip()


def main():
    if os.getuid() == 0:
        raise SystemExit("build as the workspace owner; no root installation")
    if sha(ARCHIVE) != ARCHIVE_SHA or os.uname().release != KERNEL:
        raise SystemExit("unreviewed source or kernel")
    identity = {"kernel": KERNEL, "archive_sha256": ARCHIVE_SHA,
                "srpm_sha256": sha(SRPM), "patch_sha256": sha(PATCH),
                "kernel_config_sha256": sha(HEADERS / ".config"),
                "kernel_symvers_sha256": sha(HEADERS / "Module.symvers"),
                "gcc": command(["/usr/bin/gcc", "--version"]),
                "ld": command(["/usr/bin/ld", "--version"]),
                "make": command(["/usr/bin/make", "--version"]),
                "upstream_fix": "NVIDIA/open-gpu-kernel-modules#1512@c66b7b8abd779011b34ea6285487f0d1f5aa1f5a"}
    sdk = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    BUILD.mkdir(parents=True, mode=0o700, exist_ok=True)
    with (BUILD / "lease.lock").open("a") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX)
        identity_path = BUILD / "identity.json"
        if identity_path.exists() and json.loads(identity_path.read_text()) != identity:
            raise SystemExit("build identity changed; preserve this target and review a new one")
        identity_path.write_text(json.dumps(identity, indent=2))
        source = BUILD / "source"
        if not source.exists():
            source.mkdir(mode=0o700)
            with tarfile.open(ARCHIVE, "r:xz") as archive:
                members = [m for m in archive.getmembers() if m.name.startswith("kernel-open/")]
                archive.extractall(source, members=members, filter="data")
            payload = subprocess.check_output(["/usr/bin/rpm2cpio", str(SRPM)], timeout=15)
            pkg = subprocess.run(["/usr/bin/cpio", "-i", "--to-stdout", "./set_driver_defaults.patch"],
                                 input=payload, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 timeout=15, check=True).stdout.decode()
            blocks = pkg.split("diff -uNrp ")
            opened = ["diff -uNrp " + b for b in blocks if b.startswith("a/kernel-open/")]
            if len(opened) != 1:
                raise SystemExit("unreviewed packaging patch")
            pkg_patch = BUILD / "rpmfusion-open-defaults.patch"
            pkg_patch.write_text(opened[0])
            subprocess.run(["/usr/bin/patch", "--batch", "--fuzz=0", "-p1", "-i", str(pkg_patch)],
                           cwd=source, check=True)
            subprocess.run(["/usr/bin/patch", "--batch", "--fuzz=0", "-p1", "-i", str(PATCH)],
                           cwd=source, check=True)
            (BUILD / "prepared.json").write_text(json.dumps({
                "sdk": sdk, "package_patch_sha256": sha(pkg_patch),
                "nv_pci_sha256": sha(source / "kernel-open/nvidia/nv-pci.c"),
                "os_interface_sha256": sha(source / "kernel-open/nvidia/os-interface.c")}, indent=2))
        prepared = json.loads((BUILD / "prepared.json").read_text())
        if (prepared["sdk"] != sdk or sha(source / "kernel-open/nvidia/nv-pci.c") != prepared["nv_pci_sha256"]
                or sha(source / "kernel-open/nvidia/os-interface.c") != prepared["os_interface_sha256"]):
            raise SystemExit("prepared source differs")
        receipt = {"owner": "sysworkspace issues #47/#50", "sdk": sdk, "tier": "T2",
                   "retention_days": 14, "auto_delete": False, "pid": os.getpid(),
                   "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                   "started_ns": time.time_ns(), "completed_ns": None, "status": "running",
                   "rollback": "stock module files remain untouched; retain candidate until stock recovery"}
        receipt_path = BUILD / "receipt.json"
        receipt_path.write_text(json.dumps(receipt, indent=2))
        args = ["/usr/bin/make", "-j2", "NV_KERNEL_MODULES=nvidia", "CC=/usr/bin/gcc",
                f"SYSSRC={HEADERS}", f"KERNEL_UNAME={KERNEL}", "modules"]
        started = time.monotonic()
        with (BUILD / "build.log").open("a") as log:
            done = subprocess.run(args, cwd=source / "kernel-open", stdout=log, stderr=subprocess.STDOUT)
        artifact = source / "kernel-open/nvidia.ko"
        receipt.update(completed_ns=time.time_ns(), elapsed_s=time.monotonic() - started,
                       returncode=done.returncode, status="succeeded" if done.returncode == 0 else "failed")
        if done.returncode == 0:
            receipt.update(artifact=str(artifact), artifact_sha256=sha(artifact),
                           vermagic=command(["/usr/sbin/modinfo", "-F", "vermagic", str(artifact)]),
                           license=command(["/usr/sbin/modinfo", "-F", "license", str(artifact)]))
        receipt_path.write_text(json.dumps(receipt, indent=2))
        print(json.dumps(receipt, indent=2))
        return done.returncode


if __name__ == "__main__":
    raise SystemExit(main())
