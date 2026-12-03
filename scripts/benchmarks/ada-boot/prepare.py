"""Stage/arm the owner-authorized exact PX13 Ada one-boot experiment.

No package installation, live module loading, default entry change or stock
initramfs/index rewrite. Private state and build outputs are retained.
"""
import argparse
import fcntl
import hashlib
import json
import lzma
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import time

REPO = Path(__file__).resolve().parents[3]
BASE = REPO / ".build/px13-gpu-unlock-d28c4854"
STATE = Path("/var/lib/sysworkspace-ada-experiment")
DEVICE = Path("/sys/bus/pci/devices/0000:c4:00.0")
KERNEL = "7.3.6-200.fc44.x86_64"
VARIANT = "base"
STOCK = Path("/usr/lib/modules") / KERNEL
ENTRY = "sysworkspace-ada-20261202"
BLS = Path("/boot/loader/entries") / (ENTRY + ".conf")
IMAGE = Path("/boot") / ("initramfs-" + KERNEL + "-sysworkspace-ada-20261202.img")
HOOK = Path(__file__).with_name("00-sysworkspace-ada.sh")
MODULE_SHA = "c477e9d5dc19b383baffb5f5ff4a2a795fa360bcb26edf638a14acd9c1da0ec1"
HOLD_SHA = "69cb42d3b3fe864d10ffb3bfa86e55131ca96497fa6586c0c531f71eedd00611"
ASSETS = {
    "gsp_ga10x.bin": "572373620a37418f24dc16b5031c39338778c3257e48e8408de9a57291b24f3a",
    "v67-ga102-610.43.03.bin": "2a0aa1f86d0b6afff5214d641d87d46dc98ef06ed908ff05d0ddbad5ffb7e197",
    "v67-ad102-610.43.03-four-plm.bin": "44c36b2d6b3424e53e18f3e55db85c833655de071ce66ce42749588a4a7dc8cb",
    "booter_load_ga102.bin": "056cbc064a888f80717726c54d7f64fcd68044d123870c95a74f37f4975dcaa4",
    "gsp_boot_ga102.bin": "3df651acb174fd5f5561a1996965b192f50c5d763168446ed0d4ead19d895768",
    "gsp_boot_desc_ga102.bin": "cc5a3fc1f4c47f2fe107b1b68f0176d8a448e6dec84b575e5560ccef5262bf15",
    "booter_load_ad102.bin": "6ee05b20e1dc244c08c052f36ef28469b8d09f4955d1fe33e48a179e11a7fd49",
    "gsp_boot_ad102.bin": "45d6335a8185d6ff13e8d1484cea73f68d3d13aa1c19dc080ed1c3482dd5bac0",
    "gsp_boot_desc_ad102.bin": "83f8f3f1f5f9496e0ea8fc7103c2beb64d0b6de2f5ffe725f13514de5a95fa42",
    "NVIDIA-LICENSE": "c692fb14ad4f499c6aee1b9e144e6905148c420e6225b17cb2937366c1e507ad",
}
ARGS = ("sysworkspace.ada_canary=1", "gpu_unlock.targets=0000:c4:00.0",
        "gpu_unlock.ad107_experimental=1")


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def command(args, **kwargs):
    return subprocess.check_output(args, text=True, timeout=30, **kwargs).strip()


def grubenv():
    return dict(line.split("=", 1) for line in command(
        ["/usr/bin/grub2-editenv", "/boot/grub2/grubenv", "list"]).splitlines() if "=" in line)


def native_checks():
    if os.getuid() != 0 or os.uname().release != KERNEL:
        raise ValueError("root and exact running kernel required")
    if Path("/sys/class/dmi/id/product_name").read_text().strip() != "ProArt PX13 HN7306WV_HN7306WV":
        raise ValueError("wrong SKU")
    if Path("/sys/class/power_supply/AC0/online").read_text().strip() != "1":
        raise ValueError("AC required")
    if int(Path("/sys/class/power_supply/BAT0/capacity").read_text()) < 50:
        raise ValueError("battery below experiment threshold")
    if Path("/sys/module/gpu_unlock").exists():
        if VARIANT != "held" or "sysworkspace.ada_canary=1" not in Path("/proc/cmdline").read_text().split():
            raise ValueError("do not modify an experiment already running")
    if Path("/sys/module/sw_ada_hold").exists():
        raise ValueError("preserve an active held experiment")
    if command(["/usr/bin/perf", "buildid-list", "--kernel"]).split()[0] != "5e01708db7500dec84d4fd9ba3d1be168095c012":
        raise ValueError("running kernel Build ID changed")
    raw = Path("/sys/module/nvidia/notes/.note.gnu.build-id").read_bytes()
    names, size, _ = struct.unpack_from("<III", raw)
    start = 12 + (names + 3) // 4 * 4
    if raw[start:start + size].hex() != "b0580187453e44f4e7e0d1725bd2adfc2967135e":
        raise ValueError("baseline NVIDIA identity changed")
    if any(Path(p).exists() for p in ("/system-update", "/etc/system-update")):
        raise ValueError("offline update pending")
    if list(Path("/sys/firmware/efi/efivars").glob("BootNext-*")):
        raise ValueError("another EFI next boot is pending")


def candidate_bls(text):
    rows = text.splitlines()
    fields = {}
    for row in rows:
        pair = row.split(None, 1)
        if len(pair) == 2:
            fields.setdefault(pair[0], []).append(pair[1])
    for key in ("title", "linux", "initrd", "options"):
        if len(fields.get(key, [])) != 1:
            raise ValueError("ambiguous BLS " + key)
    if fields["linux"][0] not in ("/vmlinuz-" + KERNEL, "/boot/vmlinuz-" + KERNEL):
        raise ValueError("wrong source kernel")
    initrd = fields["initrd"][0].split()
    if initrd not in (["/initramfs-" + KERNEL + ".img"],
                       ["/initramfs-" + KERNEL + ".img", "$tuned_initrd"]):
        raise ValueError("unreviewed stock initrd")
    options = fields["options"][0].split()
    if any(arg.startswith(("gpu_unlock.", "sysworkspace.", "init=")) for arg in options):
        raise ValueError("experiment/override already in source options")
    label = {"base": "runtime PM normal", "held": "GPU held active", "d3hot": "D3hot idle"}[VARIANT]
    return "\n".join(
        "title Sysworkspace Tensor trial: " + label + " (" + KERNEL + ")" if row.startswith("title ") else
        "initrd /" + IMAGE.name + (" $tuned_initrd" if len(initrd) == 2 else "") if row.startswith("initrd ") else
        row + " " + " ".join(ARGS) if row.startswith("options ") else row
        for row in rows) + "\n"


def verify_inputs(inputs):
    for name, expected in inputs.items():
        if sha(name) != expected:
            raise ValueError("input changed: " + name)


def embedded_sha(folder, relative):
    target = folder / relative
    if not target.resolve().is_relative_to(folder.resolve()):
        raise ValueError("embedded path escapes image")
    return sha(target)


def prepare(retry_failed=False):
    native_checks()
    if BLS.exists() or IMAGE.exists():
        raise ValueError("preserve already published candidate")
    if grubenv().get("next_entry"):
        raise ValueError("another GRUB next entry is pending")
    default = command(["/usr/sbin/grubby", "--info=DEFAULT"])
    entry_id = re.search(r'^id="([A-Za-z0-9._+-]+)"$', default, re.M).group(1)
    source_bls = BLS.with_name(entry_id + ".conf")
    candidate = candidate_bls(source_bls.read_text())
    if STATE.exists():
        previous = json.loads((STATE / "prepared.json").read_text())
        if (not retry_failed or STATE.is_symlink() or STATE.stat().st_uid
                or previous.get("owner") != "Sysworkspace #50"
                or previous.get("status") != "failed" or (STATE / "armed.json").exists()):
            raise ValueError("preserve existing attempt; explicit failed-attempt retry required")
        archived = STATE.with_name(STATE.name + ".failed-" + str(time.time_ns()))
        STATE.rename(archived)
        print("Previous failed preparation retained at " + str(archived), flush=True)
    module = BASE / "source/kernel/gpu_unlock/gpu_unlock.ko"
    if sha(module) != MODULE_SHA:
        raise ValueError("unreviewed module")
    verify_inputs({str(BASE / "assets-v2" / name): value for name, value in ASSETS.items()})
    qualification = json.loads(Path("/var/lib/sysworkspace-rtd3-experiment/qualified.json").read_text())
    verify_inputs(qualification["input_hashes"])
    STATE.mkdir(mode=0o700)
    plan = {"schema": 1, "owner": "Sysworkspace #50", "authorization": "explicit owner decision in session",
            "variant": VARIANT,
            "recipe_sha256": sha(__file__), "hook_sha256": sha(HOOK),
            "kernel": KERNEL, "prepared_boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            "prepared_ns": time.time_ns(), "source_revision": "d28c485418c3d9d034cd4bac19200bc33dd3453b",
            "input_hashes": qualification["input_hashes"], "saved_entry": grubenv().get("saved_entry"),
            "source_tier": "T1", "outputs_tier": "T2", "review_days": 14, "auto_delete": False,
            "status": "preparing", "hardware_code_executed": False}
    for path in (source_bls, Path("/boot/vmlinuz-" + KERNEL), Path("/boot/initramfs-" + KERNEL + ".img")):
        plan["input_hashes"][str(path)] = sha(path)
    manifest = STATE / "prepared.json"
    try:
        signed = STATE / "gpu_unlock.ko"
        shutil.copyfile(module, signed)
        subprocess.run(["/usr/src/kernels/" + KERNEL + "/scripts/sign-file", "sha256",
                        "/etc/pki/akmods/private/private_key.priv", "/etc/pki/akmods/certs/public_key.der",
                        str(signed)], check=True, timeout=30)
        if not command(["/usr/sbin/modinfo", "-F", "signer", str(signed)]):
            raise ValueError("missing native module signature")
        key = command(["/usr/sbin/modinfo", "-F", "sig_key", str(signed)])
        if key != command(["/usr/sbin/modinfo", "-F", "sig_key", str(STOCK / "extra/nvidia/nvidia.ko.xz")]):
            raise ValueError("native signing identity differs from official NVIDIA module")
        tree = STATE / "root"
        modules = tree / "lib/modules" / KERNEL
        modules.mkdir(parents=True)
        for name in ("kernel", "updates", "weak-updates", "systemtap", "vdso"):
            if (STOCK / name).exists():
                (modules / name).symlink_to(STOCK / name, target_is_directory=True)
        for name in ("modules.order", "modules.builtin", "modules.builtin.modinfo", "modules.block",
                     "modules.drm", "modules.modesetting", "modules.networking"):
            if (STOCK / name).exists():
                shutil.copyfile(STOCK / name, modules / name)
        extra = modules / "extra"
        extra.mkdir()
        for child in (STOCK / "extra").iterdir():
            (extra / child.name).symlink_to(child)
        own = extra / "gpu_unlock"
        own.mkdir()
        compressed = own / "gpu_unlock.ko.xz"
        compressed.write_bytes(lzma.compress(signed.read_bytes(), format=lzma.FORMAT_XZ,
                                           check=lzma.CHECK_CRC32,
                                           filters=[{"id": lzma.FILTER_LZMA2, "dict_size": 2**20}]))
        if VARIANT == "held":
            hold_source = BASE / "hold/sw_ada_hold.ko"
            if sha(hold_source) != HOLD_SHA:
                raise ValueError("unreviewed PM hold module")
            hold_signed = STATE / "sw_ada_hold.ko"
            shutil.copyfile(hold_source, hold_signed)
            if sha(hold_signed) != HOLD_SHA:
                raise ValueError("PM hold copy differs")
            subprocess.run(["/usr/src/kernels/" + KERNEL + "/scripts/sign-file", "sha256",
                            "/etc/pki/akmods/private/private_key.priv", "/etc/pki/akmods/certs/public_key.der",
                            str(hold_signed)], check=True, timeout=30)
            if command(["/usr/sbin/modinfo", "-F", "sig_key", str(hold_signed)]) != key:
                raise ValueError("PM hold signing identity differs")
            hold_directory = extra / "sw_ada_hold"
            hold_directory.mkdir()
            hold_compressed = hold_directory / "sw_ada_hold.ko.xz"
            hold_compressed.write_bytes(lzma.compress(hold_signed.read_bytes(), format=lzma.FORMAT_XZ,
                                                     check=lzma.CHECK_CRC32,
                                                     filters=[{"id": lzma.FILTER_LZMA2, "dict_size": 2**20}]))
        subprocess.run(["/usr/sbin/depmod", "-b", str(tree), KERNEL], check=True, timeout=60)
        if any(p.is_symlink() for p in modules.glob("modules.*")):
            raise ValueError("private generated indices must not write through links")
        fw = STATE / "firmware/gpu-unlock/610.43.03"
        fw.mkdir(parents=True)
        for name in ASSETS:
            shutil.copyfile(BASE / "assets-v2" / name, fw / name)
        hook = STATE / HOOK.name
        shutil.copyfile(HOOK, hook)
        tmp = STATE / "tmp"
        tmp.mkdir()
        image = STATE / IMAGE.name
        args = ["/usr/bin/dracut", "--hostonly", "--hostonly-mode", "sloppy", "--nostrip", "--keep",
                "--tmpdir", str(tmp), "--kmoddir", str(modules),
                "--add-drivers", "gpu_unlock sw_ada_hold" if VARIANT == "held" else "gpu_unlock",
                "--omit-drivers", "nvidia nvidia_modeset nvidia_uvm nvidia_drm",
                "--install", "/usr/bin/dmesg /usr/bin/grep /usr/bin/false",
                "--include", str(STATE / "firmware"), "/usr/lib/firmware",
                "--include", str(hook), "/usr/lib/dracut/hooks/pre-udev/00-sysworkspace-ada.sh",
                str(image), KERNEL]
        with (STATE / "dracut.log").open("x") as log:
            subprocess.run(args, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=240)
        inspect = STATE / "image-inspection"
        inspect.mkdir()
        subprocess.run(["/usr/bin/lsinitrd", "--unpack", str(image)], cwd=inspect, check=True, timeout=60)
        embedded_modules = inspect / "usr/lib/modules" / KERNEL
        if embedded_sha(inspect, "usr/lib/modules/" + KERNEL + "/extra/gpu_unlock/gpu_unlock.ko.xz") != sha(compressed):
            raise ValueError("embedded signed module changed")
        if (VARIANT == "held" and embedded_sha(inspect, "usr/lib/modules/" + KERNEL +
                                               "/extra/sw_ada_hold/sw_ada_hold.ko.xz") != sha(hold_compressed)):
            raise ValueError("embedded PM hold changed")
        for name, expected in ASSETS.items():
            if name != "NVIDIA-LICENSE" and embedded_sha(inspect, "usr/lib/firmware/gpu-unlock/610.43.03/" + name) != expected:
                raise ValueError("embedded firmware changed: " + name)
        if list(embedded_modules.rglob("nvidia*.ko*")):
            raise ValueError("NVIDIA must load after switch_root, not in this image")
        if embedded_sha(inspect, "usr/lib/dracut/hooks/pre-udev/00-sysworkspace-ada.sh") != sha(hook):
            raise ValueError("early gate changed")
        verify_inputs(plan["input_hashes"])
        if shutil.disk_usage("/boot").free < image.stat().st_size + 32 * 2**20:
            raise ValueError("insufficient boot space; no deletion authorized")
        with IMAGE.open("xb") as out, image.open("rb") as inp:
            shutil.copyfileobj(inp, out)
        with BLS.open("x") as out:
            out.write(candidate)
        subprocess.run(["/usr/sbin/restorecon", str(IMAGE), str(BLS)], check=True, timeout=15)
        artifacts = [IMAGE, BLS, signed, compressed, hook]
        if VARIANT == "held":
            artifacts.extend((hold_signed, hold_compressed))
        plan.update(status="prepared_not_armed", dracut_command=args,
                    artifact_hashes={str(p): sha(p) for p in artifacts},
                    signed_module_sha256=sha(signed))
    except Exception as error:
        plan.update(status="failed", error=str(error))
        raise
    finally:
        manifest.write_text(json.dumps(plan, indent=2))
    print(json.dumps({"status": plan["status"], "entry": ENTRY, "image_bytes": IMAGE.stat().st_size}))


def arm():
    native_checks()
    if (STATE / "retired.json").exists():
        raise ValueError("retired experiment; review qualification before any new preparation")
    plan = json.loads((STATE / "prepared.json").read_text())
    if plan["status"] != "prepared_not_armed" or grubenv().get("next_entry"):
        raise ValueError("not an unarmed prepared candidate")
    if grubenv().get("saved_entry") != plan["saved_entry"]:
        raise ValueError("default changed; preserve concurrent work")
    verify_inputs({**plan["input_hashes"], **plan["artifact_hashes"]})
    subprocess.run(["/usr/bin/grub2-reboot", ENTRY], check=True, timeout=15)
    if grubenv().get("next_entry") != ENTRY or grubenv().get("saved_entry") != plan["saved_entry"]:
        raise ValueError("one-shot selection not confirmed")
    (STATE / "armed.json").write_text(json.dumps({"entry": ENTRY, "armed_ns": time.time_ns(),
                                                "default_preserved": True}, indent=2))
    print("One-shot selected; default preserved. Cold power-on required; no shutdown performed.")


def retire():
    """Hide only the exact own BLS entry, retaining image, source and receipts."""
    plan = json.loads((STATE / "prepared.json").read_text())
    env = grubenv()
    if env.get("saved_entry") == ENTRY or env.get("next_entry") == ENTRY:
        raise ValueError("selected entry must be deselected before retirement")
    if env.get("saved_entry") != plan["saved_entry"]:
        raise ValueError("default changed; preserve concurrent work")
    receipt = STATE / "retired.json"
    target = BLS.with_suffix(".conf.retired-sysworkspace")
    if receipt.exists() or target.exists():
        raise ValueError("preserve existing retirement record")
    verify_inputs(plan["artifact_hashes"])
    BLS.rename(target)
    receipt.write_text(json.dumps({"entry": ENTRY, "retired_ns": time.time_ns(),
                                   "original_bls": str(BLS), "retained_bls": str(target),
                                   "sha256": sha(target), "image_retained": str(IMAGE),
                                   "reason": "qualification incomplete; D3hot system resume not suitable for daily adoption",
                                   "default_preserved": True}, indent=2))
    print(json.dumps({"status": "retired_not_deleted", "entry": ENTRY, "retained_bls": str(target)}))


def status():
    """Report prepared, stale and loaded separately without waking the GPU."""
    manifest = STATE / "prepared.json"
    plan = json.loads(manifest.read_text()) if manifest.exists() else None
    changed = []
    if plan:
        for name, expected in {**plan.get("input_hashes", {}), **plan.get("artifact_hashes", {})}.items():
            try:
                same = sha(name) == expected
            except OSError:
                same = False
            if not same:
                changed.append(name)
    live = {"kernel": os.uname().release,
            "bootstrap_module_loaded": Path("/sys/module/gpu_unlock").exists(),
            "hold_module_loaded": Path("/sys/module/sw_ada_hold").exists(),
            "unlock_state": "not_measured", "daily_qualified": False}
    for field in ("power_state", "power/runtime_status", "power/control", "d3cold_allowed"):
        path = DEVICE / field
        live[field] = path.read_text().strip() if path.exists() else None
    return {"variant": VARIANT, "preparation": plan, "retired": (STATE / "retired.json").exists(),
            "prepared_inputs_current": bool(plan) and not changed,
            "changed_or_missing_inputs": changed, "grubenv": grubenv(), "live": live,
            "warning": "Loaded module and RM cached getter do not establish live hardware unlock."}


def main():
    global STATE, ENTRY, BLS, IMAGE, ARGS, VARIANT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "arm", "disarm", "status", "retire"))
    parser.add_argument("--retry-failed", action="store_true", help="retain a failed unpublished attempt by rename")
    parser.add_argument("--arm-after", action="store_true", help="arm only after all image/input checks pass")
    parser.add_argument("--variant", choices=("base", "held", "d3hot"), default="base")
    args = parser.parse_args()
    if (args.retry_failed or args.arm_after) and args.action != "prepare":
        parser.error("preparation flags require prepare")
    VARIANT = args.variant
    if VARIANT != "base":
        STATE = STATE / VARIANT
        ENTRY = "sysworkspace-ada-" + VARIANT + "-20261202"
        BLS = BLS.with_name(ENTRY + ".conf")
        IMAGE = IMAGE.with_name("initramfs-" + KERNEL + "-sysworkspace-ada-" + VARIANT + "-20261202.img")
        ARGS = (*ARGS, "sysworkspace.ada_hold=1" if VARIANT == "held" else "sysworkspace.ada_d3hot=1")
    if os.getuid() != 0:
        raise SystemExit("native root authentication required")
    os.umask(0o077)
    with Path("/run/lock/sysworkspace-ada-experiment.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "prepare":
            prepare(retry_failed=args.retry_failed)
            if args.arm_after:
                arm()
        elif args.action == "arm":
            arm()
        elif args.action == "retire":
            retire()
        elif args.action == "disarm":
            if grubenv().get("next_entry") != ENTRY:
                raise ValueError("no own next entry to cancel")
            subprocess.run(["/usr/bin/grub2-editenv", "/boot/grub2/grubenv", "unset", "next_entry"], check=True)
        else:
            print(json.dumps(status(), indent=2))


if __name__ == "__main__":
    main()
