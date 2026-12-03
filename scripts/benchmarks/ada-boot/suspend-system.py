"""Bounded s2idle controls or a distinct partial diagnostic of device callbacks.

Native root authentication is required. Preserve foreign RTC alarms, inhibitors
and workloads. Never reset/unload the GPU or run a firmware transaction here.
"""
import argparse
import contextlib
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import time

HERE = Path(__file__).resolve().parent
GUARD_SHA = "f80320c7ac66da6534066e14f55fb1ec6a8dffa31e58be6a59ca9f10827685a1"
TRACE_SHA = "0b43cd26ddbbefd247c584ec4301fab9ad446cd1420605c48e2ded9099eb0975"
FAIL_COUNTERS = ("fail", "failed_freeze", "failed_prepare", "failed_resume", "failed_resume_early",
                 "failed_resume_noirq", "failed_suspend", "failed_suspend_late", "failed_suspend_noirq")


def native_checks(owned, normal_control=False):
    if os.getuid() != 0 or os.uname().release != "7.3.6-200.fc44.x86_64":
        raise ValueError("native root and exact kernel required")
    options = Path("/proc/cmdline").read_text().split()
    if normal_control:
        if (any(x.startswith(("sysworkspace.ada", "gpu_unlock.")) for x in options)
                or Path("/sys/module/gpu_unlock").exists()):
            raise ValueError("normal control requires baseline without Ada helper")
    elif "sysworkspace.ada_d3hot=1" not in options:
        raise ValueError("D3hot canary required")
    if Path("/sys/class/dmi/id/product_name").read_text().strip() != "ProArt PX13 HN7306WV_HN7306WV":
        raise ValueError("wrong SKU")
    if Path("/sys/power/mem_sleep").read_text().strip() != "[s2idle]":
        raise ValueError("unreviewed sleep mode")
    device = Path("/sys/bus/pci/devices/0000:c4:00.0")
    if (device.joinpath("vendor").read_text().strip() != "0x10de"
            or device.joinpath("device").read_text().strip() != "0x28a0"
            or device.joinpath("d3cold_allowed").read_text().strip() != ("1" if normal_control else "0")
            or device.joinpath("power/control").read_text().strip() != "auto"
            or Path("/sys/module/sw_ada_hold").exists()):
        raise ValueError("D3hot candidate policy changed")
    note = Path("/sys/module/nvidia/notes/.note.gnu.build-id").read_bytes()
    names, size, _ = struct.unpack_from("<III", note)
    offset = 12 + (names + 3) // 4 * 4
    if note[offset:offset + size].hex() != "b0580187453e44f4e7e0d1725bd2adfc2967135e":
        raise ValueError("NVIDIA baseline changed")
    if (Path("/sys/class/power_supply/AC0/online").read_text().strip() != "1"
            or int(Path("/sys/class/power_supply/BAT0/capacity").read_text()) < 50):
        raise ValueError("AC and sufficient battery required")
    path = HERE / "workload_guard.py"
    if hashlib.sha256(path.read_bytes()).hexdigest() != GUARD_SHA:
        raise ValueError("workload guard changed")
    spec = importlib.util.spec_from_file_location("sw_suspend_guard", path)
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    rows = guard.processes()
    owner = rows.get(owned[0], {})
    if (owner.get("starttime") != owned[1] or owner.get("uid") != int(os.environ.get("PKEXEC_UID", "-1"))
            or owner.get("uid", -1) < 1000 or not guard.owned_descendant(os.getpid(), rows, owned)):
        raise ValueError("root helper is not a child of the exact ordinary controller")
    busy = guard.external_workloads(owned=owned)
    if busy:
        raise ValueError("external workload preserved: " + json.dumps(busy))
    return owner["uid"]


def completed_resume(rows, since, unit="nvidia-resume.service"):
    # SD_MESSAGE_UNIT_STARTED from the installed sd-messages.h. For a oneshot
    # this is emitted only after its ExecStart commands finish successfully.
    return any(row.get("MESSAGE_ID") == "39f53479d3a045ac8e11786248231fbf"
               and row.get("UNIT") == unit and row.get("_PID") == "1"
               and int(row.get("__MONOTONIC_TIMESTAMP", "0")) >= int(since * 1_000_000) for row in rows)


def wait_unit_completion(unit, since):
    if unit not in ("systemd-suspend.service", "nvidia-resume.service"):
        raise ValueError("unreviewed unit completion target")
    deadline = time.monotonic() + 60
    attempts = 0
    last_error = ""
    while True:
        attempts += 1
        try:
            result = subprocess.run(
                ["/usr/bin/journalctl", "-b", "--no-pager", "-o", "json", "-n", "8", "_PID=1",
                 "UNIT=" + unit, "MESSAGE_ID=39f53479d3a045ac8e11786248231fbf"],
                capture_output=True, text=True, timeout=5)
            rows = [json.loads(row) for row in result.stdout.splitlines() if row.strip()]
            if result.returncode == 0 and completed_resume(rows, since, unit):
                return {"completed": True, "unit": unit, "attempts": attempts, "provider": "fresh native oneshot completion"}
            last_error = result.stderr[-1000:]
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            last_error = str(error)
        if time.monotonic() >= deadline:
            return {"completed": False, "unit": unit, "attempts": attempts,
                    "error": last_error or "native unit completion deadline exceeded"}
        time.sleep(.5)


def wait_legacy_resume(since):
    return wait_unit_completion("nvidia-resume.service", since)


def safe_to_restore_policy(record, legacy):
    if (record.get("requires_native_completion") and record.get("system_suspend_requested")
            and not record.get("systemd_suspend_completed", {}).get("completed")):
        return False
    return not (legacy and record.get("system_suspend_requested") and not record.get("resume_complete"))


def block_devices(root=Path("/sys/class/block")):
    # Whole physical devices only. No serials, data reads or mount changes.
    return {path.name: {"sysfs": str(path.resolve()), "dev": (path / "dev").read_text().strip()}
            for path in root.iterdir() if (path / "device").exists() and not (path / "partition").exists()}


def kernel_cursor():
    value = subprocess.check_output(
        ["/usr/bin/journalctl", "-k", "-b", "-n", "1", "--show-cursor", "--no-pager", "-o", "json"],
        text=True, timeout=5)
    match = re.search(r"^-- cursor: (\S+)$", value, re.M)
    if not match:
        raise ValueError("kernel journal cursor unavailable; no suspension attempted")
    return match[1]


def platform_health(before, after, messages):
    changed = sorted(name for name, identity in before.items() if after.get(name) != identity)
    pattern = (r"USB disconnect|device offline error|I/O error|shut down requested|Aborting journal|"
               r"NVRM:.*Xid|(?:EXT4-fs|BTRFS).*error")
    errors = [message[:500] for message in messages if re.search(pattern, message, re.I)]
    return {"passed": not (changed or errors), "missing_or_changed_block_devices": changed,
            "kernel_errors": errors[:16], "kernel_error_count": len(errors),
            "devices_wait_seen": "PM: suspend debug: Waiting for 5 second(s)." in messages,
            "suspend_exit_seen": "PM: suspend exit" in messages,
            "devices_wait_count": messages.count("PM: suspend debug: Waiting for 5 second(s)."),
            "suspend_entry_count": messages.count("PM: suspend entry (s2idle)"),
            "suspend_exit_count": messages.count("PM: suspend exit"),
            "coverage": "physical block identity and fresh selected kernel errors; not a filesystem integrity check"}


def check_platform_resume(before, cursor):
    result = subprocess.run(
        ["/usr/bin/journalctl", "-k", "-b", "--after-cursor=" + cursor, "--no-pager", "-o", "json"],
        capture_output=True, text=True, timeout=5)
    if result.returncode or len(result.stdout) > 1024 * 1024:
        raise ValueError("post-resume kernel evidence unavailable or exceeds bounded coverage")
    rows = [json.loads(row) for row in result.stdout.splitlines() if row.strip()]
    return platform_health(before, block_devices(), [row.get("MESSAGE", "") for row in rows])


def mounted_usb_storage(block=Path("/sys/class/block"), mountinfo=Path("/proc/self/mountinfo"),
                        devroot=Path("/dev"), btrfs=Path("/sys/fs/btrfs")):
    usb = {path.name: (path / "dev").read_text().strip() for path in block.iterdir()
           if re.search(r"/usb\d+/", str(path.resolve()))}
    nodes = {devroot / name for name in usb}
    mounted = []
    btrfs_mounts = []
    for row in mountinfo.read_text().splitlines():
        fields = row.split()
        separator = fields.index("-")
        if fields[2] in usb.values():
            mounted.append(fields[4])
        elif fields[separator + 1] == "btrfs":
            btrfs_mounts.append(fields[4])
        elif fields[separator + 1] == "fuseblk":
            # ntfs-3g has a FUSE major/minor, not the USB partition number.
            # Resolve only its backing-device metadata; never open disk data.
            source = Path(fields[separator + 2])
            if not source.is_absolute():
                raise ValueError("unresolved FUSE block source; preserve mounted filesystem")
            if source.resolve(strict=True) in nodes:
                mounted.append(fields[4])
    if btrfs_mounts:
        # Btrfs mountinfo uses an anonymous device number. Its source alone
        # also misses a USB member when another member supplies the mount name.
        # sysfs UUID/devices describes all backing devices of mounted Btrfs.
        groups = []
        for fs in btrfs.iterdir():
            if not re.fullmatch(r"[0-9a-fA-F-]{36}", fs.name):
                continue
            members = {(member / "dev").read_text().strip() for member in (fs / "devices").iterdir()}
            if not members or any(not re.fullmatch(r"\d+:\d+", number) for number in members):
                raise ValueError("incomplete Btrfs backing-device metadata; preserve mounted filesystems")
            groups.append(members)
        if not groups:
            raise ValueError("mounted Btrfs without backing-device metadata; preserve mounted filesystems")
        if any(members & set(usb.values()) for members in groups):
            # Conservatively block all Btrfs mount targets: sysfs is global,
            # and this mount namespace may not expose the particular USB mount.
            mounted.extend(btrfs_mounts)
    return mounted


def failure_counters(root=Path("/sys/power/suspend_stats")):
    return {name: int((root / name).read_text()) for name in FAIL_COUNTERS}


def callback_evidence(raw):
    stages = re.findall(r"\bsuspend_resume:\s+(\w+)\[(\d+)\]\s+(begin|end)\b", raw)
    required = {(stage, value, edge) for stage, value in (("dpm_prepare", "2"), ("dpm_suspend", "2"),
                ("dpm_resume", "16"), ("dpm_complete", "16")) for edge in ("begin", "end")}
    required.add(("console_resume_all", "1", "end"))
    pending = {}
    errors = []
    unmatched = 0
    for line in raw.splitlines():
        start = re.search(r"\bdevice_pm_callback_start:\s+(\S+) (\S+), parent:", line)
        end = re.search(r"\bdevice_pm_callback_end:\s+(\S+) (\S+), err=(-?\d+)\b", line)
        if start:
            key = start.groups()
            pending[key] = pending.get(key, 0) + 1
        if end:
            driver, device, error = end.groups()
            key = (driver, device)
            if not pending.get(key, 0):
                unmatched += 1
            else:
                pending[key] -= 1
            if int(error):
                errors.append({"driver": driver, "device": device, "error": int(error)})
    unfinished = sum(pending.values())
    missing = sorted(required - set(stages))
    repeated = sorted(stage for stage in required if stages.count(stage) > 1)
    deeper = sorted({stage for stage, _, _ in stages
                     if stage in ("dpm_suspend_late", "dpm_suspend_noirq", "machine_suspend")})
    return {"passed": not (missing or repeated or errors or unfinished or unmatched), "missing_stages": missing,
            "repeated_stages": repeated, "deeper_stages_seen": deeper,
            "callback_errors": errors, "unfinished_callbacks": unfinished, "unmatched_ends": unmatched,
            "coverage": "observed callback pairs only; legitimately omitted callbacks are not required"}


def devices_test_confirmed(record):
    return bool(record.get("returncode") == 0 and record.get("systemd_suspend_completed", {}).get("completed")
                and record.get("selected_pm_test") == "devices" and record.get("suspended_seconds", 999) < 2
                and record.get("platform_health", {}).get("devices_wait_seen")
                and record.get("platform_health", {}).get("suspend_exit_seen")
                and all(record.get("platform_health", {}).get(key) == 1 for key in (
                    "devices_wait_count", "suspend_entry_count", "suspend_exit_count"))
                and record.get("pm_trace", {}).get("coverage_complete")
                and record.get("callbacks", {}).get("passed")
                and not record.get("callbacks", {}).get("deeper_stages_seen"))


def load_capture():
    path = HERE / "pm-trace.py"
    if hashlib.sha256(path.read_bytes()).hexdigest() != TRACE_SHA:
        raise ValueError("callback trace collector not reviewed at this revision")
    spec = importlib.util.spec_from_file_location("sw_pm_trace", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    platform = module.admit_platform()
    capture = module.Capture()
    capture.report["identity"]["verified_platform"] = {
        key: platform[key] for key in ("sku", "kernel_build_id")}
    return capture


def suspend_with_alarm(alarm, owner_uid, *, legacy=False, record=None, test_devices=False, wait_native=False):
    if alarm.read_text().strip():
        raise ValueError("foreign RTC alarm preserved; no suspension attempted")
    # systemctl's client-side user check treats root as distinct from the
    # authorized console owner. Check sessions explicitly, then use logind's
    # documented ROOT_CHECK_INHIBITORS flag (1), never SKIP_INHIBITORS.
    # https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.login1.html
    sessions = json.loads(subprocess.check_output(
        ["/usr/bin/busctl", "--system", "--json=short", "call", "org.freedesktop.login1",
         "/org/freedesktop/login1", "org.freedesktop.login1.Manager", "ListSessions"], text=True, timeout=5))
    if sessions.get("type") != "a(susso)" or any(row[1] not in (owner_uid, 0) for row in sessions["data"][0]):
        raise ValueError("foreign session preserved; no suspension attempted")
    if any(row[1] == 0 for row in sessions["data"][0]):
        # pkexec/PAM registers a temporary root session for this very helper.
        # Permit that exact object, never arbitrary root login sessions.
        own_session = json.loads(subprocess.check_output(
            ["/usr/bin/busctl", "--system", "--json=short", "call", "org.freedesktop.login1",
             "/org/freedesktop/login1", "org.freedesktop.login1.Manager", "GetSessionByPID", "u", str(os.getpid())],
            text=True, timeout=5))
        if (own_session.get("type") != "o"
                or any(row[1] == 0 and row[4] != own_session["data"][0] for row in sessions["data"][0])):
            raise ValueError("foreign root session preserved; no suspension attempted")
    # The legacy units save VRAM before kernel entry. Give that supported path
    # more time before the wake alarm; never authenticate after arming it.
    stamp = str(int(time.time()) + (45 if legacy else 25))
    mono = time.monotonic()
    boot = time.clock_gettime(time.CLOCK_BOOTTIME)
    record = {} if record is None else record
    record.update(own_alarm=stamp, mono_start=mono, boot_start=boot, legacy_mode=legacy,
                  requires_native_completion=test_devices or wait_native)
    alarm.write_text(stamp)
    try:
        record["system_suspend_requested"] = True
        result = subprocess.run(["/usr/bin/busctl", "--system", "--allow-interactive-authorization=no", "call",
                                 "org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager",
                                 "SuspendWithFlags", "t", "1"],
                                capture_output=True, text=True, timeout=30)
        record.update(returncode=result.returncode, stdout=result.stdout, stderr=result.stderr)
        if result.returncode == 0 and not test_devices:
            while time.monotonic() - mono < 55:
                delta = (time.clock_gettime(time.CLOCK_BOOTTIME) - boot) - (time.monotonic() - mono)
                if delta >= 10:
                    break
                time.sleep(.2)
        if result.returncode == 0 and (test_devices or wait_native):
            record["systemd_suspend_completed"] = wait_unit_completion("systemd-suspend.service", mono)
        record["suspended_seconds"] = (time.clock_gettime(time.CLOCK_BOOTTIME) - boot) - (time.monotonic() - mono)
    finally:
        if alarm.read_text().strip() == stamp:
            alarm.write_text("0")
        record["mono_end"] = time.monotonic()
    record["actual_suspend_confirmed"] = record["returncode"] == 0 and record["suspended_seconds"] >= 10
    if legacy and record["returncode"] == 0:
        record["legacy_resume"] = wait_legacy_resume(mono)
        record["resume_complete"] = record["legacy_resume"]["completed"]
    else:
        record["resume_complete"] = True
    record["mono_end"] = time.monotonic()
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--controller", type=int, nargs=2, required=True, metavar=("PID", "STARTTIME"))
    parser.add_argument("--normal-d3hot-control", action="store_true", help="temporarily test D3hot without Ada helper")
    parser.add_argument("--normal-s2idle-control", action="store_true", help="test the unchanged normal baseline")
    parser.add_argument("--trace-callbacks", action="store_true",
                        help="private callback trace; requires daily baseline and unmounted USB storage")
    parser.add_argument("--pm-test-devices", action="store_true",
                        help="partial callback test; does not qualify actual s2idle")
    args = parser.parse_args()
    if args.normal_d3hot_control and args.normal_s2idle_control:
        parser.error("choose one normal control")
    if (args.pm_test_devices or args.trace_callbacks) and not (args.normal_d3hot_control or args.normal_s2idle_control):
        parser.error("callback diagnostics require a normal control without Ada")
    if args.pm_test_devices:
        args.trace_callbacks = True
    with Path("/run/lock/sysworkspace-ada-experiment.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        owner_uid = native_checks(tuple(args.controller), normal_control=(
            args.normal_d3hot_control or args.normal_s2idle_control))
        legacy = bool(re.search(r"^UseKernelSuspendNotifiers:\s*0\s*$",
                                Path("/proc/driver/nvidia/params").read_text(), re.M))
        policy = Path("/sys/bus/pci/devices/0000:c4:00.0/d3cold_allowed")
        record = {"legacy_mode": legacy, "pm_test_devices": args.pm_test_devices,
                  "requires_native_completion": args.trace_callbacks}
        pm_test = Path("/sys/power/pm_test")
        owns_pm_test = False
        try:
            if args.trace_callbacks:
                params = dict(re.findall(
                    r"^(EnableS0ixPowerManagement|PreserveVideoMemoryAllocations|UseKernelSuspendNotifiers|DynamicPowerManagement):\s*(\S+)",
                    Path("/proc/driver/nvidia/params").read_text(), re.M))
                if params != {"EnableS0ixPowerManagement": "1", "PreserveVideoMemoryAllocations": "2",
                              "UseKernelSuspendNotifiers": "1", "DynamicPowerManagement": "3"}:
                    raise ValueError("initial callback diagnostics require the daily notifier/S0ix baseline")
            if "[none]" not in pm_test.read_text().split():
                raise ValueError("foreign PM test mode preserved")
            if args.trace_callbacks:
                mounted = mounted_usb_storage()
                if mounted:
                    raise ValueError("cleanly unmount USB storage before diagnostics; preserve: " + json.dumps(mounted))
            trace = load_capture() if args.trace_callbacks else None
            with trace if trace is not None else contextlib.nullcontext():
                if trace is not None:
                    record["pm_trace"] = trace.report
                    if not trace.report.get("setup_complete"):
                        raise ValueError("callback trace setup incomplete; no suspension attempted")
                devices_before = block_devices()
                cursor = kernel_cursor()
                record["journal_cursor_before"] = cursor
                record["failure_counters_before"] = failure_counters()
                if args.pm_test_devices:
                    if Path("/sys/module/suspend/parameters/pm_test_delay").read_text().strip() != "5":
                        raise ValueError("unreviewed PM test delay preserved")
                    owns_pm_test = True
                    pm_test.write_text("devices")
                    if "[devices]" not in pm_test.read_text().split():
                        raise ValueError("devices selection not confirmed")
                    record["selected_pm_test"] = "devices"
                if args.normal_d3hot_control:
                    policy.write_text("0")
                suspend_with_alarm(Path("/sys/class/rtc/rtc0/wakealarm"), owner_uid, legacy=legacy,
                                   record=record, test_devices=args.pm_test_devices, wait_native=args.trace_callbacks)
                record["failure_counters_after"] = failure_counters()
                record["failure_counters_unchanged"] = record["failure_counters_before"] == record["failure_counters_after"]
                record["platform_health"] = check_platform_resume(devices_before, cursor)
                if trace is not None:
                    record["pm_trace"] = trace.snapshot()
                    record["callbacks"] = callback_evidence(record["pm_trace"].get("raw_trace", ""))
                if owns_pm_test and "[devices]" not in pm_test.read_text().split():
                    raise ValueError("PM test mode changed concurrently; result unqualified")
        except Exception as error:
            record["error"] = str(error)
        finally:
            if owns_pm_test:
                try:
                    if not safe_to_restore_policy(record, legacy):
                        record["pm_test_restore_deferred_until_normal_boot"] = True
                    elif "[devices]" in pm_test.read_text().split():
                        pm_test.write_text("none")
                    else:
                        record["pm_test_restore_skipped_foreign_change"] = True
                    if not record.get("pm_test_restore_deferred_until_normal_boot"):
                        record["pm_test_restored_none"] = "[none]" in pm_test.read_text().split()
                except OSError as error:
                    record["error"] = "PM test restoration failed: " + str(error)
            if args.normal_d3hot_control and policy.read_text().strip() == "0":
                if safe_to_restore_policy(record, legacy):
                    policy.write_text("1")
                else:
                    record["policy_restore_deferred_until_normal_boot"] = True
        record.update(normal_d3hot_control=args.normal_d3hot_control,
                      normal_s2idle_control=args.normal_s2idle_control,
                      final_d3cold_allowed=policy.read_text().strip())
    record["devices_test_confirmed"] = devices_test_confirmed(record) if args.pm_test_devices else False
    trace_ok = not args.trace_callbacks or (record.get("pm_trace", {}).get("coverage_complete")
                                          and record.get("callbacks", {}).get("passed")
                                          and record.get("systemd_suspend_completed", {}).get("completed"))
    mode_ok = record["devices_test_confirmed"] if args.pm_test_devices else record.get("actual_suspend_confirmed")
    print(json.dumps(record), flush=True)
    raise SystemExit(0 if mode_ok and trace_ok and record.get("resume_complete")
                     and record.get("failure_counters_unchanged") and record.get("platform_health", {}).get("passed")
                     and not record.get("error") and not record.get("pm_test_restore_skipped_foreign_change") else 2)


if __name__ == "__main__":
    main()
