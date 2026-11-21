#!/usr/bin/env python3
"""Check the specific Fedora PX13 one-boot tracing inputs without changing the machine."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys

KERNEL = "7.3.4-200.fc44.x86_64"
BUILD_ID = "806934c7f3b3ed1f6b1442add8db04da5874cf75"
MODULE_SHA256 = "796d6e047602426f1f1df962dfb535913c5331713751de6efa582c8621102773"
BOOT = Path("/boot")


def empty_tuned_settings(cfg, env):
    """Return True only for recognized empty definitions or an absent setting."""
    key = "tuned_initrd"
    env_values = [line.split(b"=", 1)[1] for line in env.splitlines() if line.startswith(b"tuned_initrd=")]
    env_expected = env.startswith(b"# GRUB Environment Block") and env_values in ([], [b""])
    cfg_rows = [line.strip() for line in cfg.splitlines()
                if key in line and not line.lstrip().startswith("#")]
    allowed = {'set tuned_initrd=""', "set tuned_initrd=''", "set tuned_initrd=", "export tuned_initrd"}
    return env_expected and all(line in allowed for line in cfg_rows)


def inputs():
    checks = {}
    evidence = {}
    errors = []

    def check(label, operation):
        try:
            checks[label] = bool(operation())
        except OSError as error:
            checks[label] = None
            errors.append({"check": label, "errno": error.errno})

    check("kernel", lambda: os.uname().release == KERNEL)
    check("model", lambda: "HN7306WV" in Path("/sys/class/dmi/id/product_name").read_text())
    check("module_version", lambda: Path("/sys/module/nvidia/version").read_text().strip() == "620.70.06")
    check("module_build_id", lambda: Path("/sys/module/nvidia/notes/.note.gnu.build-id").read_bytes()
          == bytes.fromhex("040000001400000003000000474e5500" + BUILD_ID))
    module = Path("/usr/lib/modules") / KERNEL / "extra/nvidia/nvidia.ko.xz"

    def disk_module():
        with module.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest() == MODULE_SHA256

    check("disk_module", disk_module)
    check("unlocked", lambda: "[none]" in Path("/sys/kernel/security/lockdown").read_text())
    secure = Path("/sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c")
    check("secure_boot_disabled", lambda: secure.read_bytes()[4:] == b"\x00")
    check("bootconfig_empty", lambda: Path("/proc/bootconfig").read_bytes() == b"")
    cmdline = Path("/proc/cmdline").read_text().split()
    checks["running_bzimage"] = any(k.startswith("BOOT_IMAGE=") and k.endswith("/vmlinuz-" + KERNEL) for k in cmdline)
    checks["no_current_bootconfig_flag"] = "bootconfig" not in cmdline
    config = (BOOT / ("config-" + KERNEL)).read_text().splitlines()
    checks["kernel_config"] = all(line in config for line in (
        "CONFIG_BOOT_CONFIG=y", "CONFIG_BOOTTIME_TRACING=y", "CONFIG_KPROBE_EVENTS=y",
        "CONFIG_KRETPROBES=y", "CONFIG_DYNAMIC_FTRACE=y", "# CONFIG_KPROBE_EVENTS_ON_NOTRACE is not set",
        "# CONFIG_BOOT_CONFIG_EMBED is not set", "# CONFIG_BOOT_CONFIG_FORCE is not set",
    ))
    mountinfo = Path("/proc/self/mountinfo").read_text().splitlines()
    mounts = {line.split()[4]: line.split(" - ", 1)[1].split()[0] for line in mountinfo}
    checks["separate_boot_and_esp"] = mounts.get("/boot") == "ext4" and mounts.get("/boot/efi") == "vfat"
    checks["supplement_path_free"] = not os.path.lexists(BOOT / "px13-rtd3-xbc.img")
    check("grub_bls_configured", lambda: "GRUB_ENABLE_BLSCFG=true" in Path("/etc/default/grub").read_text().splitlines())
    check("grub_cfg_uses_bls", lambda: re.search(r"^\s*blscfg\s*$", (BOOT / "grub2/grub.cfg").read_text(), re.M))

    def grub_auth():
        try:
            evidence["grub_user_cfg_nonempty"] = (BOOT / "grub2/user.cfg").stat().st_size > 0
        except FileNotFoundError:
            evidence["grub_user_cfg_nonempty"] = False
        return True  # Menu editing may still require local GRUB authentication.

    check("can_stat_grub_auth_file", grub_auth)

    def entry():
        files = [p for p in (BOOT / "loader/entries").iterdir() if p.name.endswith("-" + KERNEL + ".conf")]
        if len(files) != 1:
            evidence["candidate_entries"] = len(files)
            return False
        fields = {"linux": [], "initrd": [], "efi": []}
        for line in files[0].read_text().splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] in fields:
                fields[parts[0]].extend(parts[1:])
        normal = "/initramfs-" + KERNEL + ".img"
        expected = fields["linux"] == ["/vmlinuz-" + KERNEL] and not fields["efi"]
        evidence["entry_type_linux_plus_initrd"] = bool(expected and fields["initrd"])
        evidence["original_initrd_count"] = len(fields["initrd"])
        tokens = fields["initrd"]
        if tokens == [normal]:
            evidence["original_grub_arguments"] = tokens
            evidence["original_image_count"] = 1
            return expected
        if tokens != [normal, "$tuned_initrd"]:
            return False
        # Fedora's 92-tuned.install may append an optional variable. Preserve its
        # position and reject nonempty/unknown sources before authorizing an edit.
        evidence["original_grub_arguments"] = tokens
        cfg = (BOOT / "grub2/grub.cfg").read_text()
        env = (BOOT / "grub2/grubenv").read_bytes()
        empty = empty_tuned_settings(cfg, env)
        evidence["tuned_initrd_absent_or_empty_in_grub_files"] = empty
        if empty:
            evidence["original_image_count"] = 1
        return expected and empty

    check("exact_bls_entry", entry)

    def no_footer():
        with (BOOT / ("initramfs-" + KERNEL + ".img")).open("rb") as f:
            stat = os.fstat(f.fileno())
            evidence["original_image_bytes"] = stat.st_size
            evidence["original_image_sha256"] = hashlib.file_digest(f, "sha256").hexdigest()
            f.seek(-64, os.SEEK_END)
            tail = f.read(64)
            final = os.fstat(f.fileno())
        return b"#BOOTCONFIG\n" not in tail and (stat.st_mtime_ns, stat.st_size) == (final.st_mtime_ns, final.st_size)

    check("base_initrd_has_no_bootconfig_footer", no_footer)
    return {"checks": checks, "evidence": evidence, "read_errors": errors, "passed": all(checks.values())}


if __name__ == "__main__":
    result = inputs()
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["passed"] else 2)
