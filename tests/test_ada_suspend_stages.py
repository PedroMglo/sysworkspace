"""Exercise partial PM evidence and rollback without host devices or suspension."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("sw_suspend_stages", ROOT / "scripts/benchmarks/ada-boot/suspend-system.py")
S = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(S)


def trace_fixture():
    rows = [f"fixture-42 [000] .... 1.0: suspend_resume: {stage}[{value}] {edge}"
            for stage, value in (("dpm_prepare", 2), ("dpm_suspend", 2), ("dpm_resume", 16), ("dpm_complete", 16))
            for edge in ("begin", "end")]
    rows += ["fixture-42 [000] .... 1.1: device_pm_callback_start: nvidia 0000:c4:00.0, parent: root, pci_pm_suspend[suspend]",
             "fixture-42 [000] .... 1.2: device_pm_callback_end: nvidia 0000:c4:00.0, err=0",
             "fixture-42 [000] .... 1.3: suspend_resume: console_resume_all[1] end"]
    return "\n".join(rows)


def health():
    return {"passed": True, "devices_wait_seen": True, "suspend_exit_seen": True,
            "devices_wait_count": 1, "suspend_entry_count": 1, "suspend_exit_count": 1}


class PMTestControl:
    def __init__(self):
        self.selected = "none"
        self.writes = []

    def read_text(self):
        return " ".join("[" + mode + "]" if mode == self.selected else mode
                        for mode in ("none", "devices", "freezer"))

    def write_text(self, value):
        self.writes.append(value)
        self.selected = value


class StagesTests(unittest.TestCase):
    def test_partial_test_needs_complete_stages_and_callback_pairs_without_errors(self):
        raw = trace_fixture()
        self.assertTrue(S.callback_evidence(raw)["passed"])
        for bad in (raw.replace("err=0", "err=-5"), raw.replace("dpm_complete[16] end", "other[16] end"),
                    raw + "\n" + raw, raw.replace("device_pm_callback_end:", "lost_event:")):
            with self.subTest(trace=bad):
                self.assertFalse(S.callback_evidence(bad)["passed"])
        self.assertFalse(S.callback_evidence("suspend_resume: suspend_enter[1] end")["passed"])

    def test_wait_message_or_zero_status_alone_never_qualifies_devices_or_real_sleep(self):
        record = {"returncode": 0, "systemd_suspend_completed": {"completed": True},
                  "selected_pm_test": "devices", "suspended_seconds": 0, "platform_health": health(),
                  "pm_trace": {"coverage_complete": True}, "callbacks": S.callback_evidence(trace_fixture())}
        self.assertTrue(S.devices_test_confirmed(record))
        for key in ("systemd_suspend_completed", "selected_pm_test", "platform_health", "pm_trace", "callbacks"):
            with self.subTest(key=key):
                self.assertFalse(S.devices_test_confirmed({**record, key: None if key == "selected_pm_test" else {}}))
        self.assertFalse(S.devices_test_confirmed({**record, "suspended_seconds": 21}))
        self.assertFalse(S.devices_test_confirmed({**record, "platform_health": {**health(), "devices_wait_count": 2}}))
        deeper = S.callback_evidence(trace_fixture() + "\nsuspend_resume: dpm_suspend_late[2] begin")
        self.assertFalse(S.devices_test_confirmed({**record, "callbacks": deeper}))

    def test_usb_mount_guard_uses_block_device_identity_including_partitions(self):
        with tempfile.TemporaryDirectory() as name:
            base = Path(name)
            block = base / "class-block"
            block.mkdir()
            for dev, relative, number in (("sda2", "devices/usb6/6-1/block/sda/sda2", "8:2"),
                                          ("nvme0n1p3", "devices/pci/nvme0n1p3", "259:3")):
                target = base / relative
                target.mkdir(parents=True)
                (target / "dev").write_text(number)
                (block / dev).symlink_to(target, target_is_directory=True)
            mounts = base / "mountinfo"
            mounts.write_text("1 0 259:3 / / rw - btrfs /dev/nvme0n1p3 rw\n"
                              "2 1 8:2 / /mnt/protected rw - ext4 /dev/sda2 rw\n")
            btrfs = base / "btrfs"
            members = btrfs / "11111111-1111-1111-1111-111111111111" / "devices"
            members.mkdir(parents=True)
            (members / "nvme0n1p3").symlink_to(block / "nvme0n1p3", target_is_directory=True)
            self.assertEqual(S.mounted_usb_storage(block, mounts, btrfs=btrfs), ["/mnt/protected"])

    def test_fuse_ntfs_on_usb_is_not_hidden_by_its_virtual_mount_device_number(self):
        with tempfile.TemporaryDirectory() as name:
            base = Path(name)
            block, devroot = base / "block", base / "dev"
            block.mkdir()
            devroot.mkdir()
            target = base / "devices/usb6/6-1/block/sda/sda3"
            target.mkdir(parents=True)
            (target / "dev").write_text("8:3")
            (block / "sda3").symlink_to(target, target_is_directory=True)
            (devroot / "sda3").touch()
            alias = devroot / "by-uuid"
            alias.symlink_to(devroot / "sda3")
            mounts = base / "mountinfo"
            mounts.write_text(f"2 1 0:42 / /media/gaming rw - fuseblk {alias} rw\n")
            self.assertEqual(S.mounted_usb_storage(block, mounts, devroot), ["/media/gaming"])

    def test_btrfs_anonymous_mount_number_includes_usb_members_beyond_mount_source(self):
        with tempfile.TemporaryDirectory() as name:
            base = Path(name)
            block, btrfs = base / "block", base / "btrfs"
            block.mkdir()
            members = btrfs / "11111111-1111-1111-1111-111111111111" / "devices"
            members.mkdir(parents=True)
            for dev, relative, number in (("sda1", "devices/usb6/6-1/block/sda/sda1", "8:1"),
                                          ("nvme0n1p3", "devices/pci/nvme0n1p3", "259:3")):
                target = base / relative
                target.mkdir(parents=True)
                (target / "dev").write_text(number)
                (block / dev).symlink_to(target, target_is_directory=True)
                (members / dev).symlink_to(target, target_is_directory=True)
            mounts = base / "mountinfo"
            for source in ("/dev/sda1", "/dev/nvme0n1p3"):
                with self.subTest(source=source):
                    mounts.write_text(f"2 1 0:42 / /media/btrfs rw - btrfs {source} rw\n")
                    self.assertEqual(S.mounted_usb_storage(block, mounts, btrfs=btrfs), ["/media/btrfs"])

    def test_btrfs_missing_or_unreadable_backing_metadata_never_passes_the_guard(self):
        with tempfile.TemporaryDirectory() as name:
            base = Path(name)
            block, btrfs = base / "block", base / "btrfs"
            block.mkdir()
            btrfs.mkdir()
            mounts = base / "mountinfo"
            mounts.write_text("2 1 0:42 / /media/btrfs rw - btrfs /dev/sda1 rw\n")
            with self.assertRaisesRegex(ValueError, "without backing-device metadata"):
                S.mounted_usb_storage(block, mounts, btrfs=btrfs)
            members = btrfs / "11111111-1111-1111-1111-111111111111" / "devices"
            members.mkdir(parents=True)
            (members / "missing").symlink_to(base / "absent", target_is_directory=True)
            with self.assertRaises(OSError):
                S.mounted_usb_storage(block, mounts, btrfs=btrfs)

    def run_main(self, *, mounted=False, setup=True, cleanup=True, foreign_change=False, fail_counter=False,
                 native_complete=True):
        pm_test = PMTestControl()
        calls = []

        class Capture:
            def __init__(self):
                self.report = {"setup_complete": setup, "coverage_complete": True, "raw_trace": trace_fixture()}

            def __enter__(self):
                return self

            def snapshot(self):
                return self.report

            def __exit__(self, *exc):
                self.report.update(instance_removed=cleanup, coverage_complete=cleanup)

        with tempfile.TemporaryDirectory() as name:
            temp = Path(name)
            params = temp / "params"
            params.write_text("UseKernelSuspendNotifiers: 1\nPreserveVideoMemoryAllocations: 2\n"
                              "EnableS0ixPowerManagement: 1\nDynamicPowerManagement: 3\n")
            policy = temp / "policy"
            policy.write_text("1")
            delay = temp / "delay"
            delay.write_text("5")
            paths = {"/run/lock/sysworkspace-ada-experiment.lock": temp / "lock",
                     "/proc/driver/nvidia/params": params,
                     "/sys/bus/pci/devices/0000:c4:00.0/d3cold_allowed": policy,
                     "/sys/power/pm_test": pm_test, "/sys/module/suspend/parameters/pm_test_delay": delay,
                     "/sys/class/rtc/rtc0/wakealarm": temp / "alarm"}

            def path(value):
                self.assertIn(value, paths, "test must not access the host filesystem")
                return paths[value]

            def suspend(*args, **kwargs):
                calls.append(kwargs)
                kwargs["record"].update(returncode=0, systemd_suspend_completed={"completed": native_complete},
                                        system_suspend_requested=True, suspended_seconds=0,
                                        actual_suspend_confirmed=False, resume_complete=True)
                if foreign_change:
                    pm_test.selected = "freezer"

            out = io.StringIO()
            counters = {field: 0 for field in S.FAIL_COUNTERS}
            after = {**counters, "failed_resume": int(fail_counter)}
            with mock.patch.object(sys, "argv", ["suspend-system.py", "--controller", "42", "1",
                                                  "--normal-d3hot-control", "--pm-test-devices"]), \
                    mock.patch.object(S, "Path", side_effect=path), \
                    mock.patch.object(S, "native_checks", return_value=1000), \
                    mock.patch.object(S, "mounted_usb_storage", return_value=["/mnt/protected"] if mounted else []), \
                    mock.patch.object(S, "load_capture", return_value=Capture()), \
                    mock.patch.object(S, "block_devices", return_value={}), \
                    mock.patch.object(S, "kernel_cursor", return_value="fresh-cursor"), \
                    mock.patch.object(S, "failure_counters", side_effect=[counters, after]), \
                    mock.patch.object(S, "check_platform_resume", return_value=health()), \
                    mock.patch.object(S, "suspend_with_alarm", side_effect=suspend), \
                    contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as result:
                S.main()
            record = json.loads(out.getvalue())
            return result.exception.code, record, pm_test, policy.read_text(), calls

    def test_device_test_restores_only_owned_mode_and_veto_without_claiming_s2idle(self):
        code, record, pm, policy, calls = self.run_main()
        self.assertEqual(code, 0)
        self.assertEqual(pm.writes, ["devices", "none"])
        self.assertEqual(policy, "1")
        self.assertTrue(record["devices_test_confirmed"])
        self.assertFalse(record["actual_suspend_confirmed"])
        self.assertTrue(calls[0]["test_devices"])

    def test_mounted_usb_and_incomplete_instrument_prevent_any_policy_change_or_pause(self):
        for option in ({"mounted": True}, {"setup": False}):
            with self.subTest(option=option):
                code, record, pm, policy, calls = self.run_main(**option)
                self.assertEqual(code, 2)
                self.assertIn("error", record)
                self.assertEqual(pm.writes, [])
                self.assertEqual(policy, "1")
                self.assertEqual(calls, [])

    def test_concurrent_foreign_mode_is_preserved_and_trial_cannot_pass(self):
        code, record, pm, policy, _ = self.run_main(foreign_change=True)
        self.assertEqual(code, 2)
        self.assertEqual(pm.selected, "freezer")
        self.assertEqual(pm.writes, ["devices"])
        self.assertTrue(record["pm_test_restore_skipped_foreign_change"])
        self.assertEqual(policy, "1")

    def test_failure_counters_or_trace_cleanup_error_cannot_pass(self):
        for option in ({"cleanup": False}, {"fail_counter": True}):
            with self.subTest(option=option):
                code, _, pm, policy, _ = self.run_main(**option)
                self.assertEqual(code, 2)
                self.assertEqual(pm.selected, "none")
                self.assertEqual(policy, "1")

    def test_incomplete_native_resume_defers_global_mode_and_gpu_policy_until_recovery(self):
        code, record, pm, policy, _ = self.run_main(native_complete=False)
        self.assertEqual(code, 2)
        self.assertEqual(pm.writes, ["devices"])
        self.assertEqual(pm.selected, "devices")
        self.assertEqual(policy, "0")
        self.assertTrue(record["pm_test_restore_deferred_until_normal_boot"])
        self.assertTrue(record["policy_restore_deferred_until_normal_boot"])


if __name__ == "__main__":
    unittest.main()
