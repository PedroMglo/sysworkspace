"""Exercise RTC ownership and actual sleep evidence without suspending hardware."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("ada_suspend", ROOT / "scripts/benchmarks/ada-boot/suspend-system.py")
SUSPEND = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SUSPEND)


class Clock:
    def __init__(self):
        self.mono = self.boot = 0

    def monotonic(self):
        return self.mono

    def clock_gettime(self, _):
        return self.boot

    def sleep(self, seconds):
        self.mono += seconds
        self.boot += seconds


class AdaSuspendTests(unittest.TestCase):
    def test_vram_resume_does_not_make_usb_storage_loss_a_platform_success(self):
        disks = {"sda": {"sysfs": "/devices/usb6/6-1/block/sda", "dev": "8:0"}}
        messages = ["usb 6-1: USB disconnect, device number 2",
                    "EXT4-fs (sda2): shut down requested (2)", "Buffer I/O error on dev sda2"]
        health = SUSPEND.platform_health(disks, {}, messages)
        self.assertFalse(health["passed"])
        self.assertEqual(health["missing_or_changed_block_devices"], ["sda"])
        self.assertEqual(health["kernel_error_count"], 3)
        # A reconnected disk with the same name must not hide a fresh error.
        self.assertFalse(SUSPEND.platform_health(disks, disks, messages)["passed"])
        self.assertTrue(SUSPEND.platform_health(disks, disks, ["PM: suspend exit"])["passed"])

    def test_a_failed_platform_trial_blocks_following_trials_in_the_same_boot(self):
        spec = importlib.util.spec_from_file_location("ada_vram", ROOT / "scripts/benchmarks/ada-boot/suspend-vram.py")
        module = importlib.util.module_from_spec(spec)
        guard = mock.Mock()
        with mock.patch.dict("sys.modules", {"workload_guard": guard}):
            spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as name:
            boot = Path(name)
            self.assertIsNone(module.previous_platform_failure(boot))
            trial = boot / "control"
            trial.mkdir()
            receipt = trial / "receipt.json"
            receipt.write_text(json.dumps({"suspend_result": {"platform_health": {"passed": False}}}))
            self.assertEqual(module.previous_platform_failure(boot), "control")
            receipt.write_text(json.dumps({"suspend_result": {"platform_health": {"passed": True}}}))
            self.assertIsNone(module.previous_platform_failure(boot))

    def test_only_fresh_pid1_completion_of_the_native_resume_service_counts(self):
        row = {"MESSAGE_ID": "39f53479d3a045ac8e11786248231fbf", "UNIT": "nvidia-resume.service",
               "_PID": "1", "__MONOTONIC_TIMESTAMP": "2000000"}
        self.assertTrue(SUSPEND.completed_resume([row], 1))
        self.assertFalse(SUSPEND.completed_resume([row], 3))
        for field in ("MESSAGE_ID", "UNIT", "_PID"):
            self.assertFalse(SUSPEND.completed_resume([{**row, field: "other"}], 1))

    def test_legacy_policy_is_not_touched_while_native_resume_is_unconfirmed(self):
        self.assertFalse(SUSPEND.safe_to_restore_policy({"system_suspend_requested": True}, True))
        self.assertTrue(SUSPEND.safe_to_restore_policy({}, True))
        self.assertTrue(SUSPEND.safe_to_restore_policy({"system_suspend_requested": True,
                                                       "resume_complete": True}, True))
        self.assertTrue(SUSPEND.safe_to_restore_policy({"system_suspend_requested": True}, False))
    def test_foreign_alarm_prevents_suspend_and_is_not_modified(self):
        with tempfile.TemporaryDirectory() as name:
            alarm = Path(name) / "alarm"
            alarm.write_text("9999")
            with mock.patch.object(SUSPEND.subprocess, "run") as run:
                with self.assertRaisesRegex(ValueError, "foreign RTC alarm"):
                    SUSPEND.suspend_with_alarm(alarm, 1000)
            run.assert_not_called()
            self.assertEqual(alarm.read_text(), "9999")

    def trial(self, suspended, concurrent_alarm=False, error=False, own_root_session=False,
              legacy=False, resume_complete=True):
        with tempfile.TemporaryDirectory() as name:
            alarm = Path(name) / "alarm"
            alarm.write_text("")
            clock = Clock()

            def execute(argv, **kwargs):
                self.assertIn("--allow-interactive-authorization=no", argv)
                self.assertEqual(argv[-3:], ["SuspendWithFlags", "t", "1"])
                clock.mono = 2
                clock.boot = 2 + suspended
                if concurrent_alarm:
                    alarm.write_text("9999")
                if error:
                    raise OSError("suspend command failed")
                return subprocess.CompletedProcess(argv, 0, "", "")

            replies = ['{"type":"a(susso)","data":[[["owner",1000,"fixture","","/session"]]]}']
            if own_root_session:
                replies = ['{"type":"a(susso)","data":[[["owner",1000,"fixture","","/session"],'
                           '["helper",0,"root","","/helper"]]]}', '{"type":"o","data":["/helper"]}']
            with mock.patch.object(SUSPEND.subprocess, "run", side_effect=execute), \
                    mock.patch.object(SUSPEND.subprocess, "check_output", side_effect=replies), \
                    mock.patch.object(SUSPEND.time, "monotonic", side_effect=clock.monotonic), \
                    mock.patch.object(SUSPEND.time, "clock_gettime", side_effect=clock.clock_gettime), \
                    mock.patch.object(SUSPEND.time, "sleep", side_effect=clock.sleep), \
                    mock.patch.object(SUSPEND, "wait_legacy_resume", return_value={"completed": resume_complete}) as resume:
                if error:
                    with self.assertRaisesRegex(OSError, "command failed"):
                        SUSPEND.suspend_with_alarm(alarm, 1000, legacy=legacy)
                    result = None
                else:
                    result = SUSPEND.suspend_with_alarm(alarm, 1000, legacy=legacy)
                    if legacy:
                        resume.assert_called_once_with(0)
            return result, alarm.read_text()

    def test_zero_command_status_without_sleep_is_not_success(self):
        record, alarm = self.trial(0)
        self.assertFalse(record["actual_suspend_confirmed"])
        self.assertEqual(record["suspended_seconds"], 0)
        self.assertEqual(alarm, "0")

    def test_clock_delta_proves_suspend_and_own_alarm_is_cleared(self):
        record, alarm = self.trial(21)
        self.assertTrue(record["actual_suspend_confirmed"])
        self.assertEqual(record["suspended_seconds"], 21)
        self.assertEqual(alarm, "0")

    def test_failure_does_not_clear_a_replacement_foreign_alarm(self):
        record, alarm = self.trial(0, concurrent_alarm=True, error=True)
        self.assertIsNone(record)
        self.assertEqual(alarm, "9999")

    def test_failure_clears_only_the_own_alarm(self):
        _, alarm = self.trial(0, error=True)
        self.assertEqual(alarm, "0")

    def test_exact_pkexec_helper_session_is_allowed_without_ignoring_other_users(self):
        record, alarm = self.trial(21, own_root_session=True)
        self.assertTrue(record["actual_suspend_confirmed"])
        self.assertEqual(alarm, "0")

    def test_legacy_requires_native_resume_completion_after_actual_sleep(self):
        record, alarm = self.trial(21, legacy=True, resume_complete=False)
        self.assertTrue(record["actual_suspend_confirmed"])
        self.assertFalse(record["resume_complete"])
        self.assertFalse(SUSPEND.safe_to_restore_policy(record, True))
        self.assertEqual(alarm, "0")
        ready, _ = self.trial(21, legacy=True, resume_complete=True)
        self.assertTrue(SUSPEND.safe_to_restore_policy(ready, True))

    def test_foreign_login_session_prevents_suspension_without_arming_rtc(self):
        with tempfile.TemporaryDirectory() as name:
            alarm = Path(name) / "alarm"
            alarm.write_text("")
            with mock.patch.object(SUSPEND.subprocess, "run") as run, \
                    mock.patch.object(SUSPEND.subprocess, "check_output", return_value=
                                      '{"type":"a(susso)","data":[[["foreign",1001,"other","","/session"]]]}'):
                with self.assertRaisesRegex(ValueError, "foreign session"):
                    SUSPEND.suspend_with_alarm(alarm, 1000)
            run.assert_not_called()
            self.assertEqual(alarm.read_text(), "")
