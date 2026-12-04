"""One-boot BOT entry for the exact PX13/SanDisk diagnostic; never reboot here.

Reuse the daily kernel/initramfs and NVIDIA baseline. Preserve saved_entry,
foreign next selections and every existing file. Retire only the owned entry
by rename; retain receipts. Root authentication is external to this program.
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

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("usb_boot_common", HERE / "nvidia-s0ix/prepare.py")
P = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(P)
C = P.C
ENTRY = "sysworkspace-sandisk-bot-20261203"
BLS = Path("/boot/loader/entries") / (ENTRY + ".conf")
STATE = Path("/var/lib/sysworkspace-usb-transport-test")
ARG = "usb-storage.quirks=0781:55ae:u"


def identity():
    paths = (Path(__file__), HERE / "nvidia-s0ix/prepare.py", HERE / "nvidia-s0ix/load-canary.py")
    hashes = {str(path.relative_to(HERE)): C.sha(path) for path in paths}
    return hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()


def check_env(env, expected=None, *, own_next=False, efi_pending=None):
    saved = env.get("saved_entry", "")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,160}", saved) or saved == ENTRY:
        raise ValueError("reviewed normal default required")
    if expected is not None and P.boot_fields(env) != expected:
        raise ValueError("normal boot fields changed; preserve concurrent work")
    if env.get("next_entry") and not (own_next and env["next_entry"] == ENTRY):
        raise ValueError("pending next entry preserved")
    if efi_pending is None:
        efi_pending = bool(list(Path("/sys/firmware/efi/efivars").glob("BootNext-*")))
    if efi_pending:
        raise ValueError("pending EFI selection preserved")


def render(text, env):
    rows = text.splitlines(keepends=True)
    fields = {}
    for row in rows:
        pair = row.split(None, 1)
        if len(pair) == 2 and not pair[0].startswith("#"):
            fields.setdefault(pair[0], []).append(pair[1].strip())
    for key in ("title", "linux", "initrd", "options"):
        if len(fields.get(key, [])) != 1:
            raise ValueError("ambiguous BLS " + key)
    if fields["linux"][0] not in ("/vmlinuz-" + C.KERNEL, "/boot/vmlinuz-" + C.KERNEL):
        raise ValueError("wrong source kernel")
    image = "/initramfs-" + C.KERNEL + ".img"
    if fields["initrd"][0].split() not in ([image], [image, "$tuned_initrd"]) or env.get("tuned_initrd"):
        raise ValueError("unreviewed initramfs")
    expanded = fields["options"][0]
    for variable in re.findall(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?", expanded):
        if variable not in ("kernelopts", "tuned_params") or "$" in env.get(variable, ""):
            raise ValueError("unreviewed boot option expansion")
        expanded = expanded.replace("${" + variable + "}", env.get(variable, "")).replace(
            "$" + variable, env.get(variable, ""))
    if "$" in expanded:
        raise ValueError("unresolved boot option expansion")
    C.check_cmdline(expanded, experiment=False)
    if any(arg.startswith(("usb-storage.quirks=", "usb_storage.quirks=", "usbcore.quirks="))
           for arg in expanded.split()):
        raise ValueError("existing USB override requires separate review")
    result = []
    for row in rows:
        if re.match(r"^\s*title\s", row):
            result.append("title Sysworkspace SanDisk BOT one-boot diagnostic (" + C.KERNEL + ")\n")
        elif re.match(r"^\s*options\s", row):
            result.append(row.rstrip("\r\n") + " " + ARG + "\n")
        else:
            result.append(row)
    return "".join(result)


def read_plan(*, partial=False):
    C.secure_path(STATE, directory=True)
    path = STATE / "prepared.json"
    if partial and not path.exists():
        path = STATE / "intent.json"
    C.secure_path(path)
    plan = json.loads(path.read_text())
    if (plan.get("schema") != 1 or plan.get("entry") != ENTRY or plan.get("kernel") != C.KERNEL
            or plan.get("sources_sha256") != identity()):
        raise ValueError("foreign or changed preparation preserved")
    return plan


def verify_inputs(plan):
    for path, digest in plan["input_hashes"].items():
        C.secure_path(path)
        if C.sha(path) != digest:
            raise ValueError("boot input changed: " + path)
    C.secure_path(BLS)
    if C.sha(BLS) != plan["candidate_sha256"]:
        raise ValueError("owned entry changed; preserve it")


def prepare(reviewed):
    if reviewed != identity():
        raise ValueError("exact reviewed source identity required")
    P.native_checks()
    if (Path("/sys/module/usb_storage/parameters/quirks").read_text().strip()
            or Path("/sys/module/usbcore/parameters/quirks").read_text().strip()):
        raise ValueError("existing USB quirks preserved")
    env = P.grubenv()
    check_env(env)
    if STATE.exists() or STATE.is_symlink() or BLS.exists() or BLS.is_symlink():
        raise ValueError("preserve prior preparation")
    source = BLS.with_name(env["saved_entry"] + ".conf")
    C.secure_path(source)
    candidate = render(source.read_text(), env).encode()
    inputs = (source, Path("/boot/vmlinuz-" + C.KERNEL), Path("/boot/initramfs-" + C.KERNEL + ".img"))
    for path in inputs:
        C.secure_path(path)
    plan = {"schema": 1, "entry": ENTRY, "kernel": C.KERNEL,
            "sources_sha256": reviewed, "boot_fields": P.boot_fields(env),
            "input_hashes": {str(path): C.sha(path) for path in inputs},
            "candidate_sha256": hashlib.sha256(candidate).hexdigest(),
            "prepared_boot": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            "created_ns": time.time_ns(), "status": "prepared_not_armed", "argument": ARG}
    C.secure_path(STATE.parent, directory=True)
    STATE.mkdir(mode=0o700)
    C.create(STATE / "intent.json", C.json_bytes(plan))
    C.create(BLS, candidate)
    subprocess.run(["/usr/sbin/restorecon", str(BLS)], check=True, timeout=15)
    C.create(STATE / "prepared.json", C.json_bytes(plan))
    if P.boot_fields(P.grubenv()) != plan["boot_fields"]:
        raise ValueError("default changed concurrently; entry retained but never armed")
    print(json.dumps({"status": plan["status"], "entry": ENTRY, "sources_sha256": reviewed,
                      "argument": ARG, "new_image": False, "default_preserved": True}))


def arm():
    P.native_checks()
    plan = read_plan()
    verify_inputs(plan)
    check_env(P.grubenv(), plan["boot_fields"])
    subprocess.run(["/usr/bin/grub2-reboot", ENTRY], check=True, timeout=15)
    after = P.grubenv()
    check_env(after, plan["boot_fields"], own_next=True)
    if after.get("next_entry") != ENTRY:
        raise ValueError("one-shot selection not confirmed")
    C.create(STATE / ("armed-" + str(time.time_ns()) + ".json"),
             C.json_bytes({"entry": ENTRY, "status": "armed_once", "default_preserved": True}))
    print(json.dumps({"status": "armed_once", "entry": ENTRY, "default_preserved": True}))


def disarm():
    plan = read_plan(partial=True)
    env = P.grubenv()
    if P.boot_fields(env) != plan["boot_fields"]:
        raise ValueError("default changed; preserve concurrent work")
    if env.get("next_entry") == ENTRY:
        subprocess.run(["/usr/bin/grub2-editenv", "/boot/grub2/grubenv", "unset", "next_entry"],
                       check=True, timeout=15)
        if P.grubenv().get("next_entry"):
            raise ValueError("disarm not confirmed")
    print(json.dumps({"status": "own_selection_disarmed", "foreign_selection_preserved":
                      bool(env.get("next_entry") and env["next_entry"] != ENTRY)}))


def retire():
    plan = read_plan(partial=True)
    env = P.grubenv()
    if P.boot_fields(env) != plan["boot_fields"] or env.get("next_entry") == ENTRY:
        raise ValueError("normal default and disarmed own selection required")
    C.secure_path(BLS)
    if C.sha(BLS) != plan["candidate_sha256"]:
        raise ValueError("entry changed; preserve it")
    target = BLS.with_suffix(".conf.retired-sysworkspace")
    if target.exists() or target.is_symlink():
        raise ValueError("preserve previous retirement")
    BLS.rename(target)
    C.create(STATE / "retired.json", C.json_bytes({"entry": ENTRY, "retired_ns": time.time_ns(),
                                                 "retained_path": str(target)}))
    print(json.dumps({"status": "retired_not_deleted", "entry": ENTRY}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("identity", "prepare", "arm", "disarm", "retire"))
    parser.add_argument("--reviewed-sources-sha256")
    args = parser.parse_args()
    if args.action == "identity":
        print(identity())
        return
    if os.getuid() != 0:
        raise SystemExit("native root required")
    os.umask(0o077)
    with Path("/run/lock/sysworkspace-usb-transport-test.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "prepare":
            prepare(args.reviewed_sources_sha256)
        else:
            {"arm": arm, "disarm": disarm, "retire": retire}[args.action]()


if __name__ == "__main__":
    main()
