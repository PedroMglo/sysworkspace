"""Prepare/arm/disarm/status/retire a separate one-boot NVIDIA resume profile.

No reboot, suspend, module loading, firmware, initramfs build, daily-loader write,
update freeze or signing-policy change. Native root authentication is external.
First print/review the source identity, then pass it explicitly to prepare.
"""
import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import time

SOURCE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("s0ix_common", SOURCE / "load-canary.py")
C = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(C)
ENTRY = "sysworkspace-nvidia-s0ix-zero-20261203"
BLS = Path("/boot/loader/entries") / (ENTRY + ".conf")
UNIT_PATH = Path("/etc/systemd/system") / C.UNIT
ENABLED = Path("/etc/systemd/system/sysinit.target.wants") / C.UNIT
DEVICE = Path("/sys/bus/pci/devices/0000:c4:00.0")
BOOT_FIELDS = ("saved_entry", "kernelopts", "tuned_params", "tuned_initrd")


def configure_profile(profile):
    global ENTRY, BLS, UNIT_PATH, ENABLED
    C.configure_profile(profile)
    ENTRY = C.PROFILES[profile]["entry"]
    BLS = Path("/boot/loader/entries") / (ENTRY + ".conf")
    UNIT_PATH = Path("/etc/systemd/system") / C.UNIT
    ENABLED = Path("/etc/systemd/system/sysinit.target.wants") / C.UNIT


def source_bytes():
    return {name: (SOURCE / name).read_bytes() for name in ("prepare.py", "load-canary.py", C.UNIT)}


def source_identity(blobs=None):
    blobs = source_bytes() if blobs is None else blobs
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in blobs.items()}
    return hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()


def grubenv():
    return dict(row.split("=", 1) for row in C.command(
        ["/usr/bin/grub2-editenv", "/boot/grub2/grubenv", "list"]).splitlines() if "=" in row)


def boot_fields(env):
    return {key: env.get(key) for key in BOOT_FIELDS}


def check_selection(env, expected=None, *, own_next=False):
    if not env.get("saved_entry") or env.get("saved_entry") == ENTRY:
        raise ValueError("reviewed normal saved_entry required")
    if expected is not None and boot_fields(env) != expected:
        raise ValueError("default/boot variables changed; preserve concurrent work")
    if env.get("next_entry") and not (own_next and env["next_entry"] == ENTRY):
        raise ValueError("another GRUB next entry is pending")
    if list(Path("/sys/firmware/efi/efivars").glob("BootNext-*")):
        raise ValueError("EFI BootNext pending; preserve it")


def native_checks():
    if os.getuid() != 0 or os.uname().release != C.KERNEL:
        raise ValueError("native root and exact running kernel required")
    if C.kernel_id(C.command(["/usr/bin/perf", "buildid-list", "--kernel"])) != C.KERNEL_ID:
        raise ValueError("running kernel Build ID changed")
    if Path("/sys/class/dmi/id/product_name").read_text().strip() != "ProArt PX13 HN7306WV_HN7306WV":
        raise ValueError("wrong physical SKU")
    if (DEVICE / "vendor").read_text().strip() != "0x10de" or (DEVICE / "device").read_text().strip() != "0x28a0":
        raise ValueError("wrong target PCI function")
    if Path("/sys/class/power_supply/AC0/online").read_text().strip() != "1":
        raise ValueError("AC required")
    if int(Path("/sys/class/power_supply/BAT0/capacity").read_text()) < 50:
        raise ValueError("battery below 50 percent")
    C.check_cmdline(Path("/proc/cmdline").read_text(), experiment=False)
    if any(Path("/sys/module", name).exists() for name in ("gpu_unlock", "sw_ada_hold")):
        raise ValueError("preserve an active foreign experiment")
    if C.note_build_id(Path("/sys/module/nvidia/notes/.note.gnu.build-id").read_bytes()) != C.CORE_ID:
        raise ValueError("normal qualified b058 baseline required")
    C.check_actual(C.params(Path("/proc/driver/nvidia/params").read_text()), s0ix=1)
    if any(path.exists() or path.is_symlink() for path in map(Path, ("/system-update", "/etc/system-update"))):
        raise ValueError("offline update pending")


def candidate_bls(text, env):
    rows = text.splitlines(keepends=True)
    fields = {}
    for row in rows:
        pair = row.split(None, 1)
        if len(pair) == 2 and not pair[0].startswith("#"):
            fields.setdefault(pair[0], []).append(pair[1].strip())
    for name in ("title", "linux", "initrd", "options"):
        if len(fields.get(name, [])) != 1:
            raise ValueError("ambiguous BLS " + name)
    if fields["linux"][0] not in ("/vmlinuz-" + C.KERNEL, "/boot/vmlinuz-" + C.KERNEL):
        raise ValueError("wrong BLS kernel")
    image = "/initramfs-" + C.KERNEL + ".img"
    if fields["initrd"][0].split() not in ([image], [image, "$tuned_initrd"]):
        raise ValueError("unreviewed stock initramfs")
    if env.get("tuned_initrd"):
        raise ValueError("additional tuned initrd requires a separate review")
    options = fields["options"][0]
    variables = re.findall(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?", options)
    if any(name not in ("kernelopts", "tuned_params") for name in variables):
        raise ValueError("unknown boot option variable")
    expanded = options
    for name in variables:
        value = env.get(name, "")
        if "$" in value:
            raise ValueError("nested boot option variable")
        expanded = expanded.replace("${" + name + "}", value).replace("$" + name, value)
    if "$" in expanded:
        raise ValueError("unreviewed boot option expansion")
    C.check_cmdline(expanded, experiment=False)
    result = []
    for row in rows:
        if re.match(r"^\s*title\s", row):
            result.append("title Sysworkspace NVIDIA " + C.PROFILES[C.PROFILE]["title"]
                          + " one-boot trial (" + C.KERNEL + ")\n")
        elif re.match(r"^\s*options\s", row):
            result.append(row.rstrip("\r\n") + " " + " ".join(C.OPT_INS) + "\n")
        else:
            result.append(row)
    return "".join(result)


def inspect_image(image):
    listing = C.command(["/usr/bin/lsinitrd", str(image)], timeout=60)
    if not listing.strip():
        raise ValueError("empty initramfs inspection")
    module = r"(?:^|/)(?:nvidia(?:[-_][\w-]+)?|gpu_unlock|sw_ada_hold)\.ko(?:\.\w+)?(?:\s|$)"
    if re.search(module, listing, re.M) or re.search(r"gpu[-_]unlock|sw_ada|sysworkspace-ada", listing):
        raise ValueError("stock initramfs contains an early NVIDIA/Ada experiment")
    return hashlib.sha256(listing.encode()).hexdigest()


def qualification_inputs():
    C.secure_path(C.QUALIFIED)
    plan = json.loads(C.QUALIFIED.read_text())
    if (plan.get("schema") != 1 or plan.get("qualification") != "physical_pass"
            or plan.get("kernel") != C.KERNEL or C.kernel_id(plan.get("kernel_build_id")) != C.KERNEL_ID
            or plan.get("candidate_build_id") != C.CORE_ID or not plan.get("input_hashes")):
        raise ValueError("exact physically qualified b058 input required")
    inputs = {}
    for path, digest in plan["input_hashes"].items():
        if Path(path).is_relative_to("/boot"):
            raise ValueError("qualification unexpectedly needs early /boot access")
        value = C.fingerprint(path, links=True)
        if value["sha256"] != digest:
            raise ValueError("qualification input changed: " + path)
        inputs[path] = value
    C.secure_path(C.PRIVATE, directory=True)
    C.secure_path(C.CORE)
    if C.sha(C.CORE) != C.CORE_SHA or C.core_file_build_id(C.CORE) != C.CORE_ID:
        raise ValueError("private core identity differs from trusted qualified b058")
    baseline = C.preview(C.modprobe_args(options=False))
    if baseline != plan["modprobe_preview"]:
        raise ValueError("production-qualified native module preview changed")
    current = C.preview(C.modprobe_args())
    paths = C.validate_preview(current)
    configs = C.config_inventory()
    modules = C.PRIVATE / "lib/modules" / C.KERNEL
    paths += [str(path) for path in sorted(modules.glob("modules.*")) if path.is_file()]
    paths += configs + [str(C.QUALIFIED), str(C.CORE), "/usr/sbin/modprobe", "/usr/bin/perf"]
    for path in paths:
        inputs[path] = C.fingerprint(path, links=True)
    return inputs, current, configs


def write_plan(plan):
    target = C.STATE / "prepared.json"
    tmp = C.STATE / ("prepared-" + str(time.time_ns()) + ".json.tmp")
    C.create(tmp, C.json_bytes(plan))
    if target.exists() or target.is_symlink():
        C.secure_path(target)
    tmp.replace(target)


def read_plan():
    C.secure_path(C.STATE, directory=True)
    C.secure_path(C.STATE / "prepared.json")
    plan = json.loads((C.STATE / "prepared.json").read_text())
    if (plan.get("experiment") != C.PROFILES[C.PROFILE]["experiment"] or plan.get("schema") != 1
            or plan.get("profile", "s0ix-zero") != C.PROFILE):
        raise ValueError("foreign prepared state")
    if source_identity() != plan["reviewed_sources_sha256"]:
        raise ValueError("source changed since preparation; review before privileged use")
    return plan


def prepare(reviewed):
    blobs = source_bytes()
    if reviewed != source_identity(blobs):
        raise ValueError("pass the exact reviewed --reviewed-sources-sha256")
    native_checks()
    env = grubenv()
    check_selection(env)
    for path in (C.STATE, C.LIB, BLS, UNIT_PATH, ENABLED):
        if path.exists() or path.is_symlink():
            raise ValueError("preserve existing experiment output: " + str(path))
        C.secure_path(path.parent, directory=True)
    default = C.command(["/usr/sbin/grubby", "--info=DEFAULT"])
    ids = re.findall(r'^id="([A-Za-z0-9._+-]+)"$', default, re.M)
    if len(ids) != 1 or ids[0] != env["saved_entry"]:
        raise ValueError("ambiguous default BLS identity")
    source_bls = BLS.with_name(ids[0] + ".conf")
    C.secure_path(source_bls)
    candidate = candidate_bls(source_bls.read_text(), env)
    image = Path("/boot/initramfs-" + C.KERNEL + ".img")
    preboot = {str(path): C.fingerprint(path) for path in
               (source_bls, image, Path("/boot/vmlinuz-" + C.KERNEL))}
    image_listing = inspect_image(image)
    inputs, module_preview, configs = qualification_inputs()
    native = C.native_integration() if C.PROFILE == "legacy" else None
    # Do not activate an older experiment by reusing its opt-in marker.
    for name in ("load", "inhibit", "passive"):
        unit = "sysworkspace-nvidia-initfs-" + name + ".service"
        enabled = subprocess.run(["/usr/bin/systemctl", "is-enabled", unit], capture_output=True, text=True, timeout=10)
        active = subprocess.run(["/usr/bin/systemctl", "is-active", unit], capture_output=True, text=True, timeout=10)
        if enabled.stdout.strip() not in ("disabled", "static", "not-found", "") or active.stdout.strip() not in ("inactive", "failed", "unknown"):
            raise ValueError("older experiment remains enabled/active: " + unit)
    if source_identity() != reviewed:
        raise ValueError("reviewed source changed during validation")
    C.STATE.mkdir(mode=0o700)
    plan = {"schema": 1, "profile": C.PROFILE, "experiment": C.PROFILES[C.PROFILE]["experiment"],
            "status": "preparing", "native_integration": native,
            "owner": "Sysworkspace PX13 resume investigation", "daily_qualified": False,
            "kernel": C.KERNEL, "kernel_build_id": C.KERNEL_ID, "candidate_build_id": C.CORE_ID,
            "prepared_boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            "prepared_ns": time.time_ns(), "reviewed_sources_sha256": reviewed,
            "boot_fields": boot_fields(env), "source_bls": str(source_bls),
            "runtime_inputs": inputs, "preboot_inputs": preboot,
            "modprobe_preview": module_preview, "config_inventory": configs,
            "image_listing_sha256": image_listing, "artifact_hashes": {},
            "retention": {"tier": "T2", "review_days": 14, "auto_delete": False,
                          "rollback": "disarm/retire own entry; normal qualified boot remains unchanged"}}
    write_plan(plan)
    try:
        C.LIB.mkdir(mode=0o755)
        for path, data in ((C.LIB / "load-canary.py", blobs["load-canary.py"]),
                           (UNIT_PATH, blobs[C.UNIT]), (BLS, candidate.encode())):
            C.create(path, data, mode=0o644)
            plan["artifact_hashes"][str(path)] = C.fingerprint(path)
        plan["runtime_inputs"].update({name: value for name, value in plan["artifact_hashes"].items()
                                        if not Path(name).is_relative_to("/boot")})
        C.verify_inputs(plan["runtime_inputs"], runtime=True)
        if C.PROFILE == "legacy":
            C.verify_native_integration(plan["native_integration"])
        C.verify_inputs(preboot)
        check_selection(grubenv(), plan["boot_fields"])
        subprocess.run(["/usr/sbin/restorecon", str(C.LIB), str(C.LIB / "load-canary.py"),
                        str(UNIT_PATH), str(BLS), str(C.STATE)], check=True, timeout=15)
        subprocess.run(["/usr/bin/systemctl", "daemon-reload"], check=True, timeout=15)
        subprocess.run(["/usr/bin/systemctl", "enable", C.UNIT], check=True, timeout=15)
        if not ENABLED.is_symlink() or ENABLED.resolve() != UNIT_PATH:
            raise ValueError("own early-target enablement not confirmed")
        C.secure_path(ENABLED, links=True)
        plan["enablement_link"] = os.readlink(ENABLED)
        plan["status"] = "prepared_not_armed"
    except Exception as error:
        plan.update(status="failed", error=str(error))
        raise
    finally:
        write_plan(plan)
    print(json.dumps({"status": plan["status"], "profile": C.PROFILE, "entry": ENTRY, "default_preserved": True,
                      "initramfs_rebuilt": False, "daily_qualified": False}))


def arm():
    plan = read_plan()
    native_checks()
    if plan["status"] != "prepared_not_armed" or (C.STATE / "retired.json").exists():
        raise ValueError("not an unarmed prepared candidate")
    if Path("/proc/sys/kernel/random/boot_id").read_text().strip() != plan["prepared_boot_id"]:
        raise ValueError("arm requires the original reviewed preparation boot")
    check_selection(grubenv(), plan["boot_fields"])
    C.verify_inputs(plan["runtime_inputs"], runtime=True)
    C.verify_inputs(plan["preboot_inputs"])
    C.verify_inputs(plan["artifact_hashes"])
    if C.PROFILE == "legacy":
        C.verify_native_integration(plan["native_integration"])
    if C.config_inventory() != plan["config_inventory"] or C.preview(C.modprobe_args()) != plan["modprobe_preview"]:
        raise ValueError("native module inputs changed")
    if not ENABLED.is_symlink() or os.readlink(ENABLED) != plan["enablement_link"] or ENABLED.resolve() != UNIT_PATH:
        raise ValueError("own early-target enablement changed")
    C.secure_path(ENABLED, links=True)
    if C.command(["/usr/bin/systemctl", "is-enabled", C.UNIT]).strip() != "enabled":
        raise ValueError("own service is not enabled")
    if inspect_image(Path("/boot/initramfs-" + C.KERNEL + ".img")) != plan["image_listing_sha256"]:
        raise ValueError("stock initramfs inspection changed")
    armed = {**plan, "armed_ns": time.time_ns(), "runtime_inputs": dict(plan["runtime_inputs"])}
    armed["runtime_inputs"][str(C.STATE / "prepared.json")] = C.fingerprint(C.STATE / "prepared.json")
    C.create(C.STATE / "loader-armed", C.json_bytes(armed))
    try:
        check_selection(grubenv(), plan["boot_fields"])
        subprocess.run(["/usr/bin/grub2-reboot", ENTRY], check=True, timeout=15)
        env = grubenv()
        check_selection(env, plan["boot_fields"], own_next=True)
        if env.get("next_entry") != ENTRY:
            raise ValueError("one-shot selection not confirmed")
    except Exception:
        # Retain the marker and exact state for explicit disarm/review; never
        # erase another writer's GRUB next_entry as automatic error recovery.
        C.create(C.STATE / ("arm-failed-" + str(time.time_ns()) + ".json"),
                 C.json_bytes({"entry": ENTRY, "grubenv": grubenv(), "status": "arm_failed_review_required"}))
        raise
    C.create(C.STATE / ("armed-" + str(time.time_ns()) + ".json"),
             C.json_bytes({"entry": ENTRY, "armed_ns": armed["armed_ns"], "default_preserved": True}))
    print("One-shot selected; default preserved. No reboot performed.")


def disarm():
    plan = read_plan()
    env = grubenv()
    if boot_fields(env) != plan["boot_fields"]:
        raise ValueError("default/boot variables changed; preserve concurrent work")
    changed = False
    if env.get("next_entry") == ENTRY:
        subprocess.run(["/usr/bin/grub2-editenv", "/boot/grub2/grubenv", "unset", "next_entry"], check=True, timeout=15)
        after = grubenv()
        if after.get("next_entry") or boot_fields(after) != plan["boot_fields"]:
            raise ValueError("disarm not confirmed; preserve state for review")
        changed = True
    marker = C.STATE / "loader-armed"
    if marker.exists() or marker.is_symlink():
        C.secure_path(marker)
        marker.rename(C.STATE / ("disarmed-" + str(time.time_ns()) + ".json"))
        changed = True
    print(json.dumps({"status": "disarmed" if changed else "already_not_armed",
                      "foreign_next_entry_preserved": bool(env.get("next_entry") and env["next_entry"] != ENTRY)}))


def retire():
    plan = read_plan()
    env = grubenv()
    if boot_fields(env) != plan["boot_fields"] or env.get("next_entry") == ENTRY:
        raise ValueError("disarm own selection and preserve normal default before retirement")
    if (C.STATE / "loader-armed").exists():
        raise ValueError("disarm own marker before retirement")
    receipt = C.STATE / "retired.json"
    target = BLS.with_suffix(".conf.retired-sysworkspace")
    if receipt.exists() or receipt.is_symlink() or target.exists() or target.is_symlink():
        raise ValueError("preserve existing retirement record")
    if plan["artifact_hashes"]:
        C.verify_inputs(plan["artifact_hashes"])
    if BLS.exists() and str(BLS) not in plan["artifact_hashes"]:
        raise ValueError("BLS identity not recorded; preserve it")
    if UNIT_PATH.exists() and str(UNIT_PATH) not in plan["artifact_hashes"]:
        raise ValueError("unit identity not recorded; preserve it")
    if ENABLED.exists() or ENABLED.is_symlink():
        C.secure_path(ENABLED, links=True)
        if not ENABLED.is_symlink() or ENABLED.resolve() != UNIT_PATH:
            raise ValueError("foreign service enablement; preserve it")
        subprocess.run(["/usr/bin/systemctl", "disable", C.UNIT], check=True, timeout=15)
    if BLS.exists():
        BLS.rename(target)
    C.create(receipt, C.json_bytes({"status": "retired_not_deleted", "retired_ns": time.time_ns(),
                                   "entry": ENTRY, "retained_bls": str(target) if target.exists() else None,
                                   "data_retained": True, "daily_qualified": False,
                                   "default_preserved": True}))
    print(json.dumps({"status": "retired_not_deleted", "entry": ENTRY}))


def status():
    if not C.STATE.exists():
        return {"status": "not_prepared", "profile": C.PROFILE,
                "daily_qualified": False, "source_identity": source_identity()}
    plan = read_plan()
    changed = []
    for name, value in {**plan["runtime_inputs"], **plan["preboot_inputs"], **plan["artifact_hashes"]}.items():
        expected = value
        if name == str(BLS) and (C.STATE / "retired.json").exists():
            name = str(BLS.with_suffix(".conf.retired-sysworkspace"))
            expected = {**value, "resolved": name}
        try:
            if C.fingerprint(name, links=True) != expected:
                changed.append(name)
        except (OSError, ValueError):
            changed.append(name)
    native_current = None
    if C.PROFILE == "legacy":
        try:
            C.verify_native_integration(plan.get("native_integration"))
            native_current = True
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            native_current = False
            changed.append("native NVIDIA integration: " + str(error))
    return {"status": plan["status"], "profile": C.PROFILE, "daily_qualified": False, "entry": ENTRY,
            "armed_marker": (C.STATE / "loader-armed").exists(),
            "retired": (C.STATE / "retired.json").exists(), "grubenv": grubenv(),
            "native_integration_current": native_current,
            "changed_or_missing_inputs": changed,
            "loader_receipts": [path.name for path in sorted(C.STATE.glob("*.loader.json"))]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "arm", "disarm", "status", "retire"), nargs="?")
    parser.add_argument("--print-source-identity", action="store_true")
    parser.add_argument("--reviewed-sources-sha256")
    parser.add_argument("--profile", choices=tuple(C.PROFILES), default="s0ix-zero")
    args = parser.parse_args()
    configure_profile(args.profile)
    if args.print_source_identity:
        if args.action or args.reviewed_sources_sha256:
            parser.error("source identity is a separate read-only operation")
        print(source_identity())
        return
    if not args.action:
        parser.error("action required")
    if args.reviewed_sources_sha256 and args.action != "prepare":
        parser.error("source identity pin applies to prepare")
    if os.getuid() != 0:
        raise SystemExit("native root authentication required")
    os.umask(0o077)
    lock_path = Path("/run/lock/sysworkspace-nvidia-" + C.PROFILES[C.PROFILE]["slug"] + ".lock")
    fd = os.open(lock_path, os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600)
    with os.fdopen(fd, "a") as lock:
        C.secure_path(lock_path)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "prepare":
            prepare(args.reviewed_sources_sha256)
        elif args.action == "arm":
            arm()
        elif args.action == "disarm":
            disarm()
        elif args.action == "retire":
            retire()
        else:
            print(json.dumps(status(), indent=2))


if __name__ == "__main__":
    main()
