import importlib.util
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("rtd3_capture", ROOT / "scripts/benchmarks/rtd3-boot/capture.py")
CAPTURE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CAPTURE)
ENTRY_SPEC = importlib.util.spec_from_file_location("rtd3_candidate", ROOT / "scripts/benchmarks/rtd3-boot/candidate.py")
ENTRY = importlib.util.module_from_spec(ENTRY_SPEC)
ENTRY_SPEC.loader.exec_module(ENTRY)


class RTD3CaptureTests(unittest.TestCase):
    def test_missing_or_changed_driver_never_reports_candidate_qualified(self):
        plan = {"driver": "fixture"}
        self.assertTrue(CAPTURE.qualified({"2"}, {"fixture"}, plan))
        for modes, versions in ((set(), set()), ({"3"}, {"fixture"}),
                                ({"2"}, {"other"}), ({"2", "3"}, {"fixture"})):
            self.assertFalse(CAPTURE.qualified(modes, versions, plan))

    def test_candidate_preserves_all_fields_except_title(self):
        text = ("title Stock\nversion fixture\nlinux /vmlinuz-fixture\n"
                "initrd /initramfs-fixture.img $tuned_initrd\n"
                "options root=PRIVATE ro $tuned_params " + ENTRY.ARGUMENT + "\n"
                "grub_arg --unrestricted\n")
        result = ENTRY.retitle(text, "fixture")
        self.assertEqual(result.splitlines()[1:], text.splitlines()[1:])
        self.assertIn("title Sysworkspace RTD3 test (fixture)", result)
        for invalid in (text.replace("/vmlinuz-fixture", "/vmlinuz-other"),
                        text.replace(ENTRY.ARGUMENT, ENTRY.ARGUMENT + " " + ENTRY.ARGUMENT),
                        text.replace(ENTRY.ARGUMENT, ""),
                        text.replace("initrd /initramfs-fixture.img", "initrd /other")):
            with self.assertRaises(ValueError):
                ENTRY.retitle(invalid, "fixture")

    def test_suspend_gap_excludes_time_spent_awake(self):
        self.assertAlmostEqual(CAPTURE.suspend_gap({"mono_s": 10, "boot_s": 30},
                                                 {"mono_s": 11, "boot_s": 51}), 20)
        self.assertEqual(CAPTURE.suspend_gap({"mono_s": 10, "boot_s": 30},
                                            {"mono_s": 15, "boot_s": 35}), 0)

    def test_wrong_boot_kernel_or_missing_argument_never_consumes_plan(self):
        plan = {"prepared_boot_id": "old", "kernel": "fixture", "expected_mode": 2}
        with patch.object(CAPTURE, "read", return_value="nvidia.NVreg_DynamicPowerManagement=0x02"):
            CAPTURE.validate_plan(plan, "new", "fixture")
            for boot, kernel in (("old", "fixture"), ("new", "other")):
                with self.assertRaises(ValueError):
                    CAPTURE.validate_plan(plan, boot, kernel)
        with patch.object(CAPTURE, "read", return_value="nvidia.NVreg_DynamicPowerManagement=0x03"):
            with self.assertRaises(ValueError):
                CAPTURE.validate_plan(plan, "new", "fixture")

    def test_ready_is_one_notify_datagram(self):
        with tempfile.TemporaryDirectory() as folder, socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as receiver:
            target = str(Path(folder) / "notify")
            receiver.bind(target)
            receiver.settimeout(1)
            with patch.dict(CAPTURE.os.environ, {"NOTIFY_SOCKET": target}):
                CAPTURE.notify_ready()
            self.assertTrue(receiver.recv(256).startswith(b"READY=1\n"))

    def test_snapshot_uses_only_selected_sysfs_reads(self):
        paths = []

        def reading(path):
            paths.append(str(path))
            return None

        with patch.object(CAPTURE, "read", side_effect=reading):
            data = CAPTURE.snapshot()
        self.assertIsNone(data["module_mode"])
        self.assertEqual(set(data["pci"]), set(CAPTURE.BDFS))
        self.assertTrue(all(path.startswith("/sys/") for path in paths))
        self.assertNotIn("nvidia-smi", json.dumps(data))


if __name__ == "__main__":
    unittest.main()
