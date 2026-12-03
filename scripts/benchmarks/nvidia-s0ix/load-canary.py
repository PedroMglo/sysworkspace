"""One attempt at a reviewed resume profile; never unload or qualify it.

This file is also the stdlib-only validation library for prepare.py. The installed
copy runs before stock autoload, after switch_root. /boot is checked before arm,
never silently skipped by the early loader.
"""
import hashlib
import json
import lzma
import os
from pathlib import Path
import re
import shlex
import stat
import struct
import subprocess
import time

KERNEL = "7.3.6-200.fc44.x86_64"
KERNEL_ID = "5e01708db7500dec84d4fd9ba3d1be168095c012"
CORE_ID = "b0580187453e44f4e7e0d1725bd2adfc2967135e"
CORE_SHA = "3a10fe32f869d8a07cda0a6db295ec4b6d05a547e7496ee07d74abbb5f8f792a"
LIB = Path("/usr/local/libexec/sysworkspace-nvidia-s0ix")
STATE = Path("/var/lib/sysworkspace-nvidia-s0ix")
PRIVATE = Path("/usr/local/libexec/sysworkspace-nvidia-initfs/root")
QUALIFIED = Path("/var/lib/sysworkspace-rtd3-experiment/qualified.json")
CORE = PRIVATE / "lib/modules" / KERNEL / "extra/nvidia/nvidia.ko.xz"
OPTION = "NVreg_EnableS0ixPowerManagement=0"
PROFILES = {
    "s0ix-zero": {"slug": "s0ix", "experiment": "s0ix-zero-one-boot",
                  "entry": "sysworkspace-nvidia-s0ix-zero-20261203", "title": "S0ix=0",
                  "marker": "sysworkspace.nvidia_s0ix_canary=1", "options": (OPTION,),
                  "s0ix": 0, "preserve": 2, "notifiers": 1},
    "legacy": {"slug": "legacy", "experiment": "legacy-one-boot",
               "entry": "sysworkspace-nvidia-legacy-20261203", "title": "legacy procfs preservation",
               "marker": "sysworkspace.nvidia_legacy_canary=1",
               "options": ("NVreg_UseKernelSuspendNotifiers=0", "NVreg_PreserveVideoMemoryAllocations=1"),
               "s0ix": 1, "preserve": 1, "notifiers": 0},
}
PROFILE = "s0ix-zero"
UNIT = "sysworkspace-nvidia-s0ix-canary.service"
OPT_INS = ("sysworkspace.nvidia_initfs=1", PROFILES[PROFILE]["marker"])
OPTIONS = PROFILES[PROFILE]["options"]
NATIVE_SCRIPT = Path("/usr/bin/nvidia-sleep.sh")
NATIVE_UNITS = ("nvidia-suspend.service", "nvidia-resume.service", "nvidia-hibernate.service")
NATIVE_TARGETS = {
    "nvidia-suspend.service": ("systemd-suspend.service",),
    "nvidia-resume.service": ("systemd-suspend.service", "systemd-hibernate.service",
                              "systemd-suspend-then-hibernate.service"),
    "nvidia-hibernate.service": ("systemd-hibernate.service",),
}


def configure_profile(profile):
    global PROFILE, LIB, STATE, UNIT, OPT_INS, OPTIONS
    spec = PROFILES[profile]
    PROFILE = profile
    LIB = Path("/usr/local/libexec/sysworkspace-nvidia-" + spec["slug"])
    STATE = Path("/var/lib/sysworkspace-nvidia-" + spec["slug"])
    UNIT = "sysworkspace-nvidia-" + spec["slug"] + "-canary.service"
    OPT_INS = ("sysworkspace.nvidia_initfs=1", spec["marker"])
    OPTIONS = spec["options"]


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def secure_path(path, *, directory=False, links=False):
    """Check every component, including intentional trusted module-tree links.

    Owned state/install/artifacts never permit links. Reused qualification paths
    may contain existing root-owned links; their exact identities are frozen by
    fingerprint(), and both the logical and resolved parents are checked.
    """
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("absolute canonical path required: " + str(path))
    visited = set()

    def walk(target):
        for component in (*reversed(target.parents), target):
            if component in visited:
                continue
            visited.add(component)
            meta = component.lstat()
            if meta.st_uid:
                raise ValueError("root ownership required: " + str(component))
            if stat.S_ISLNK(meta.st_mode):
                if not links:
                    raise ValueError("symlink not permitted: " + str(component))
                resolved = component.resolve(strict=True)
                walk(resolved)
            elif meta.st_mode & 0o022:
                raise ValueError("writable by another account: " + str(component))
            elif component != path and not stat.S_ISDIR(meta.st_mode):
                # Resolved final files may also be visited by the recursive walk.
                if component != target:
                    raise ValueError("non-directory parent: " + str(component))

    walk(path)
    mode = path.stat().st_mode
    if not (stat.S_ISDIR(mode) if directory else stat.S_ISREG(mode)):
        raise ValueError("unexpected path type: " + str(path))


def fingerprint(path, *, links=False):
    path = Path(path)
    secure_path(path, links=links)
    identities = []
    for component in (*reversed(path.parents), path):
        if component.is_symlink():
            identities.append([str(component), os.readlink(component)])
    return {"sha256": sha(path), "links": identities, "resolved": str(path.resolve(strict=True))}


def verify_inputs(inputs, *, runtime=False):
    if not inputs:
        raise ValueError("empty input set")
    for name, expected in inputs.items():
        if runtime and Path(name).is_relative_to("/boot"):
            raise ValueError("boot input belongs to preboot validation: " + name)
        if fingerprint(name, links=True) != expected:
            raise ValueError("input changed: " + name)


def config_inventory():
    paths = []
    for folder in ("/etc/modprobe.d", "/run/modprobe.d", "/usr/local/lib/modprobe.d",
                   "/usr/lib/modprobe.d", "/lib/modprobe.d"):
        root = Path(folder)
        if root.exists():
            secure_path(root, directory=True, links=True)
            paths.extend(str(path) for path in sorted(root.glob("*.conf")))
    return paths


def check_cmdline(cmdline, *, experiment):
    args = cmdline.split()
    for marker in OPT_INS:
        if args.count(marker) != (1 if experiment else 0):
            raise ValueError("exact one-boot opt-ins required")
    for arg in args:
        if experiment and arg in OPT_INS:
            continue
        if arg.startswith(("sysworkspace.", "gpu_unlock.", "nvidia.NVreg_", "init=", "rdinit=")):
            raise ValueError("foreign experiment or module override: " + arg)


def validate_plan(plan, boot, kernel, cmdline, loaded):
    if (plan.get("schema") != 1 or plan.get("experiment") != PROFILES[PROFILE]["experiment"]
            or plan.get("profile", "s0ix-zero") != PROFILE
            or plan.get("kernel") != KERNEL or kernel != KERNEL
            or plan.get("kernel_build_id") != KERNEL_ID
            or plan.get("candidate_build_id") != CORE_ID):
        raise ValueError("unreviewed kernel/driver/plan")
    if not plan.get("prepared_boot_id") or boot == plan.get("prepared_boot_id"):
        raise ValueError("requires a subsequent reviewed boot")
    check_cmdline(cmdline, experiment=True)
    if loaded:
        raise ValueError("NVIDIA already loaded; preserve the active driver")


def modprobe_args(*, options=True):
    # Native kmod appends command-line options after the configuration options.
    # Do not edit the native preview to construct the candidate preview.
    return ["/usr/sbin/modprobe", "--dirname=" + str(PRIVATE),
            "--set-version=" + KERNEL, "nvidia", *(OPTIONS if options else ())]


def command(args, timeout=30):
    return subprocess.check_output(args, text=True, timeout=timeout)


def kernel_id(text):
    words = text.split() if isinstance(text, str) else []
    if not words or not re.fullmatch(r"[a-f0-9]{40}", words[0]):
        raise ValueError("invalid kernel Build ID")
    return words[0]


def preview(args):
    return command(args + ["--show-depends"], timeout=10)


def validate_preview(text):
    """Only native insert/builtin rows are allowed, with the pinned core once."""
    core_rows = []
    paths = []
    for row in text.splitlines():
        words = shlex.split(row)
        if not words:
            continue
        if words[0] == "builtin" and len(words) == 2:
            continue
        if len(words) < 2 or words[0] != "insmod" or not words[1].startswith("/"):
            raise ValueError("unreviewed modprobe action")
        paths.append(words[1])
        if Path(words[1]) == CORE:
            core_rows.append(words[2:])
    if len(core_rows) != 1:
        raise ValueError("preview does not select exactly the trusted b058 core")
    if core_rows[0][-len(OPTIONS):] != list(OPTIONS):
        raise ValueError("explicit profile options must be the final effective options")
    return paths


def note_build_id(raw):
    offset = 0
    while offset + 12 <= len(raw):
        names, size, kind = struct.unpack_from("<III", raw, offset)
        name_start = offset + 12
        start = name_start + (names + 3) // 4 * 4
        end = start + size
        if end > len(raw):
            raise ValueError("truncated build ID note")
        if kind == 3 and raw[name_start:name_start + names].rstrip(b"\0") == b"GNU":
            return raw[start:end].hex()
        offset = start + (size + 3) // 4 * 4
    raise ValueError("GNU build ID note absent")


def core_file_build_id(path):
    raw = lzma.decompress(Path(path).read_bytes())
    if raw[:6] != b"\x7fELF\x02\x01":
        raise ValueError("expected little-endian ELF64 module")
    start = struct.unpack_from("<Q", raw, 40)[0]
    stride, count = struct.unpack_from("<HH", raw, 58)
    for index in range(count):
        header = start + index * stride
        if struct.unpack_from("<I", raw, header + 4)[0] == 7:
            offset, length = struct.unpack_from("<QQ", raw, header + 24)
            try:
                return note_build_id(raw[offset:offset + length])
            except ValueError:
                continue
    raise ValueError("module build ID absent")


def params(text):
    values = {}
    for name in ("EnableS0ixPowerManagement", "DynamicPowerManagement",
                 "PreserveVideoMemoryAllocations", "UseKernelSuspendNotifiers"):
        found = re.findall(r"^" + name + r":\s*(\S+)\s*$", text, re.M)
        if len(found) != 1:
            raise ValueError("missing/ambiguous actual NVIDIA parameter: " + name)
        values[name] = int(found[0], 0)
    return values


def check_actual(values, *, s0ix=None):
    # Explicit s0ix retains the original API and the admission baseline (2/1).
    spec = PROFILES[PROFILE]
    expected = {"EnableS0ixPowerManagement": spec["s0ix"] if s0ix is None else s0ix,
                "DynamicPowerManagement": 3,
                "PreserveVideoMemoryAllocations": spec["preserve"] if s0ix is None else 2,
                "UseKernelSuspendNotifiers": spec["notifiers"] if s0ix is None else 1}
    if values != expected:
        raise ValueError("actual NVIDIA policy differs: " + repr(values))


def create(path, data, mode=0o600):
    secure_path(Path(path).parent, directory=True)
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, mode)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def json_bytes(data):
    return (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()


def unit_fields(text):
    """Apply native unit/drop-in list resets, preserving effective command order.

    systemctl cat returns the fragment and every effective drop-in in order.
    Join ordinary continuations without executing any commands. The relevant
    effective directives are checked below; the complete text is also pinned.
    """
    fields = {}
    section = None
    for row in text.replace("\\\n", " ").splitlines():
        row = row.strip()
        if not row or row.startswith(("#", ";")):
            continue
        if row.startswith("[") and row.endswith("]"):
            section = row[1:-1]
        elif "=" in row and section:
            name, value = row.split("=", 1)
            key = (section, name.strip())
            value = value.strip()
            if not value:
                fields[key] = []
            else:
                fields.setdefault(key, []).append(value)
    return fields


def validate_native_unit(unit, text):
    """Admit only the reviewed RPM integration, including effective drop-ins."""
    fields = unit_fields(text)
    if fields.get(("Service", "Type"), [])[-1:] != ["oneshot"]:
        raise ValueError("native NVIDIA service must remain oneshot: " + unit)
    conditions = fields.get(("Service", "ExecCondition"), [])
    if len(conditions) != 1:
        raise ValueError("native notifier ExecCondition changed: " + unit)
    shell = shlex.split(conditions[0])
    if len(shell) != 3 or shell[0] not in ("sh", "/bin/sh", "/usr/bin/sh") or shell[1] != "-c":
        raise ValueError("native notifier condition is not the reviewed shell/grep: " + unit)
    grep = shlex.split(shell[2])
    if grep != ["/usr/bin/grep", "-qs", "UseKernelSuspendNotifiers: 0", "/proc/driver/nvidia/params"]:
        raise ValueError("native notifier-zero grep changed: " + unit)
    action = {"nvidia-suspend.service": "suspend", "nvidia-resume.service": "resume",
              "nvidia-hibernate.service": "hibernate"}[unit]
    tag = "hibernate" if action == "hibernate" else "suspend"
    starts = [shlex.split(value) for value in fields.get(("Service", "ExecStart"), [])]
    expected = [["/usr/bin/logger", "-t", tag, "-s", unit], [str(NATIVE_SCRIPT), action]]
    if starts != expected:
        raise ValueError("native logger/sleep commands changed: " + unit)
    targets = set(NATIVE_TARGETS[unit])
    wanted = {word for value in fields.get(("Install", "WantedBy"), []) for word in value.split()}
    if wanted != targets:
        raise ValueError("native WantedBy integration changed: " + unit)
    ordering = "After" if action == "resume" else "Before"
    ordered = {word for value in fields.get(("Unit", ordering), []) for word in value.split()}
    if not targets.issubset(ordered):
        raise ValueError("native sleep/resume ordering changed: " + unit)


def native_integration():
    """Read and pin native units/script/enablement; never mutate or start them."""
    snapshot = {"schema": 1, "units": {}, "script": fingerprint(NATIVE_SCRIPT)}
    for unit in NATIVE_UNITS:
        if command(["/usr/bin/systemctl", "is-enabled", unit], timeout=10).strip() != "enabled":
            raise ValueError("native NVIDIA unit must already be enabled: " + unit)
        text = command(["/usr/bin/systemctl", "--no-pager", "cat", unit], timeout=10)
        validate_native_unit(unit, text)
        paths = re.findall(r"^# (/[^\n]+)$", text, re.M)
        fragments = [Path(path) for path in paths if Path(path).name == unit]
        if len(fragments) != 1:
            raise ValueError("native unit fragment identity absent: " + unit)
        fragment = fragments[0].resolve(strict=True)
        inputs = {path: fingerprint(path, links=True) for path in paths}
        for target in NATIVE_TARGETS[unit]:
            link = Path("/etc/systemd/system") / (target + ".wants") / unit
            if not link.is_symlink() or link.resolve(strict=True) != fragment:
                raise ValueError("native NVIDIA target enablement missing: " + str(link))
            inputs[str(link)] = fingerprint(link, links=True)
        snapshot["units"][unit] = {"enabled": "enabled", "cat_sha256": hashlib.sha256(text.encode()).hexdigest(),
                                   "inputs": inputs}
    return snapshot


def verify_native_integration(expected):
    if not expected or expected.get("schema") != 1 or native_integration() != expected:
        raise ValueError("native NVIDIA suspend/resume integration changed")


def attempt(plan, boot, record):
    validate_plan(plan, boot, os.uname().release, Path("/proc/cmdline").read_text(),
                  Path("/sys/module/nvidia").exists())
    if any(Path("/sys/module", name).exists() for name in ("gpu_unlock", "sw_ada_hold")):
        raise ValueError("foreign experiment loaded; preserve it")
    if kernel_id(command(["/usr/bin/perf", "buildid-list", "--kernel"], timeout=5)) != KERNEL_ID:
        raise ValueError("running kernel Build ID changed")
    verify_inputs(plan["runtime_inputs"], runtime=True)
    if config_inventory() != plan["config_inventory"]:
        raise ValueError("modprobe configuration inventory changed")
    if PROFILE == "legacy":
        verify_native_integration(plan.get("native_integration"))
    args = modprobe_args()
    current = preview(args)
    validate_preview(current)
    if current != plan["modprobe_preview"]:
        raise ValueError("native module preview changed")
    record["status"] = "load_attempted"
    done = subprocess.run(args, capture_output=True, text=True, timeout=45)
    record.update(returncode=done.returncode, stdout=done.stdout[-4000:], stderr=done.stderr[-4000:])
    if done.returncode:
        raise RuntimeError("candidate load failed; stock autoload remains available")
    record["loaded_build_id"] = note_build_id(Path("/sys/module/nvidia/notes/.note.gnu.build-id").read_bytes())
    record["actual_params"] = params(Path("/proc/driver/nvidia/params").read_text())
    if record["loaded_build_id"] != CORE_ID:
        raise ValueError("loaded driver identity differs; preserve it")
    check_actual(record["actual_params"])
    if PROFILE == "legacy":
        interface = Path("/proc/driver/nvidia/suspend")
        record["procfs_suspend_interface"] = interface.is_file()
        if not record["procfs_suspend_interface"]:
            raise ValueError("legacy NVIDIA procfs suspend interface absent; preserve the loaded driver")
    record["status"] = "loaded_unqualified_" + PROFILE.replace("-", "_")


def main(profile=None):
    if profile is not None:
        configure_profile(profile)
    if os.getuid() != 0 or Path(__file__).absolute() != LIB / "load-canary.py":
        raise SystemExit("reviewed root-owned installed copy required")
    os.umask(0o077)
    secure_path(LIB, directory=True)
    secure_path(__file__)
    secure_path(STATE, directory=True)
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    if not re.fullmatch(r"[a-f0-9-]{36}", boot):
        raise SystemExit("invalid boot identity")
    receipt = STATE / (boot + ".loader.json")
    # Reserve the first receipt before reading the armed plan; failures are visible.
    create(receipt, b"")
    record = {"schema": 1, "profile": PROFILE, "boot_id": boot, "mono_start_s": time.monotonic(),
              "daily_qualified": False, "source_sha256": sha(__file__), "status": "failed_or_partial"}
    result = 2
    try:
        marker = STATE / "loader-armed"
        secure_path(marker)
        claimed = STATE / (boot + ".loader-claimed")
        if claimed.exists() or claimed.is_symlink():
            raise ValueError("preserve prior claimed attempt")
        # Consume BEFORE parsing/validation/loading, including stale or wrong-boot
        # plans. Dependencies must not retry a partially failed insertion.
        marker.rename(claimed)
        plan = json.loads(claimed.read_text())
        attempt(plan, boot, record)
        result = 0
    except Exception as error:
        record.update(status="failed_or_partial", error=str(error))
    finally:
        record["mono_end_s"] = time.monotonic()
        secure_path(receipt)
        with receipt.open("w") as stream:
            json.dump(record, stream, indent=2, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
    # Nonzero is visible in systemd; the unit has no Requires relationship to
    # stock autoload. It never unloads a partial/foreign driver.
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=tuple(PROFILES), default="s0ix-zero")
    raise SystemExit(main(parser.parse_args().profile))
