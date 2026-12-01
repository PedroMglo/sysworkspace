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
PROBE_SPEC = importlib.util.spec_from_file_location("rtd3_probe", ROOT / "scripts/benchmarks/rtd3-boot/probe-config.py")
PROBE = importlib.util.module_from_spec(PROBE_SPEC)
PROBE_SPEC.loader.exec_module(PROBE)
INIT_SPEC = importlib.util.spec_from_file_location("rtd3_init", ROOT / "scripts/benchmarks/rtd3-boot/trace-init.py")
INIT = importlib.util.module_from_spec(INIT_SPEC)
INIT_SPEC.loader.exec_module(INIT)
LOAD_SPEC = importlib.util.spec_from_file_location("rtd3_load", ROOT / "scripts/benchmarks/rtd3-boot/load-initfs.py")
LOAD = importlib.util.module_from_spec(LOAD_SPEC)
LOAD_SPEC.loader.exec_module(LOAD)
QUAL_SPEC = importlib.util.spec_from_file_location("rtd3_qualified", ROOT / "scripts/benchmarks/rtd3-boot/load-qualified.py")
QUAL = importlib.util.module_from_spec(QUAL_SPEC)
QUAL_SPEC.loader.exec_module(QUAL)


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

    def test_first_sample_is_counted_and_included_in_mode_coverage(self):
        rows = [{"mono_s": i, "boot_s": i, "module_mode": mode, "module_version": "fixture",
                 "pci": {CAPTURE.BDFS[0]: {"runtime_status": state}}}
                for i, mode, state in ((1, "3", "suspended"), (2, "2", "active"))]
        clocks = [{"mono_s": i, "boot_s": i} for i in (0, 1, 2, 11, 12)]
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "capture.jsonl"
            with patch.object(CAPTURE.os, "getuid", return_value=1000), \
                    patch.object(CAPTURE, "read", return_value="fixture"), \
                    patch.object(CAPTURE, "clocks", side_effect=clocks), \
                    patch.object(CAPTURE, "snapshot", side_effect=rows), \
                    patch.object(CAPTURE, "notify_ready") as notify, \
                    patch.object(CAPTURE.os, "umask"), \
                    patch.object(CAPTURE.time, "sleep"), patch.object(CAPTURE.signal, "signal"), \
                    patch("sys.argv", ["capture", "--seconds", "10", "--output", str(output)]):
                self.assertEqual(CAPTURE.main(), 0)
            data = [json.loads(line) for line in output.read_text().splitlines()]
        notify.assert_called_once()
        self.assertEqual(data[-1]["samples"], 2)
        self.assertEqual(data[-1]["suspended_samples"], 1)
        self.assertEqual(data[-1]["observed_modes"], ["2", "3"])

    def test_file_layout_comparisons_redact_pointers_and_preserve_faults(self):
        # Synthetic addresses, never addresses from the machine.
        line = ('file=0xf000 priv=0xe000 fs="sysfs" sf_file=0xf000 sf_op=0x0 '
                'of_file=0x0 of_seq=0x0 sf_of_file=0xf000 sf_of_seq=0xe000')
        result = PROBE.redact_file(line)
        self.assertTrue(result["seq_private_kernfs_seq_matches"])
        self.assertTrue(result["private_as_seq_file_matches"])
        self.assertFalse(result["private_as_kernfs_file_matches"])
        self.assertNotIn("0x", json.dumps(result))
        faults = PROBE.redact_file(line.replace("sf_of_seq=0xe000", "sf_of_seq=(fault)"))
        self.assertIsNone(faults["seq_private_kernfs_seq_matches"])
        null = PROBE.redact_file('file=0x0 priv=0x0 sf_file=0x0 sf_of_seq=0x0')
        self.assertIsNone(null["private_as_seq_file_matches"])
        self.assertIsNone(null["seq_private_kernfs_seq_matches"])

    def test_open_error_pointer_is_errno_not_an_address_or_file(self):
        self.assertEqual(INIT.redact_open("file=0xfffffffffffffffe", PROBE),
                         {"result": "error", "errno": 2, "error": "ENOENT"})
        self.assertEqual(INIT.redact_open("file=(fault)", PROBE), {"result": "unreadable"})
        self.assertEqual(INIT.redact_open("file=0x0", PROBE), {"result": "unexpected_null"})
        self.assertEqual(INIT.redact_open('file=0xf000 fs="sysfs"', PROBE)["result"], "file")

    def test_init_capture_requires_next_stock_boot(self):
        plan = {"prepared_boot_id": "old", "kernel": "fixture"}
        INIT.validate_plan(plan, "new", "fixture", "root=PRIVATE ro")
        for boot, kernel, cmdline in (("old", "fixture", ""), ("new", "other", ""),
                                     ("new", "fixture", "nvidia.NVreg_DynamicPowerManagement=0x02")):
            with self.assertRaises(ValueError):
                INIT.validate_plan(plan, boot, kernel, cmdline)

    def test_candidate_loader_never_overrides_loaded_driver_or_other_boot(self):
        plan = {"prepared_boot_id": "old", "kernel": "fixture"}
        LOAD.validate(plan, "new", "fixture", LOAD.ARGUMENT, False)
        for boot, kernel, cmdline, loaded in (
                ("old", "fixture", LOAD.ARGUMENT, False),
                ("new", "other", LOAD.ARGUMENT, False),
                ("new", "fixture", "", False),
                ("new", "fixture", LOAD.ARGUMENT + " " + LOAD.ARGUMENT, False),
                ("new", "fixture", LOAD.ARGUMENT, True),
                ("new", "fixture", LOAD.ARGUMENT + " nvidia.NVreg_DynamicPowerManagement=0x02", False)):
            with self.assertRaises(ValueError):
                LOAD.validate(plan, boot, kernel, cmdline, loaded)

    def test_mode_three_capture_requires_exact_experimental_entry(self):
        plan = {"prepared_boot_id": "old", "kernel": "fixture", "expected_mode": 3, "driver": "fixture"}
        with patch.object(CAPTURE, "read", return_value=LOAD.ARGUMENT):
            CAPTURE.validate_plan(plan, "new", "fixture")
        self.assertTrue(CAPTURE.qualified({"3"}, {"fixture"}, plan))
        self.assertFalse(CAPTURE.qualified({"2"}, {"fixture"}, plan))
        for cmdline in ("", LOAD.ARGUMENT + " " + LOAD.ARGUMENT,
                        LOAD.ARGUMENT + " nvidia.NVreg_DynamicPowerManagement=3"):
            with patch.object(CAPTURE, "read", return_value=cmdline), self.assertRaises(ValueError):
                CAPTURE.validate_plan(plan, "new", "fixture")

    def test_early_loader_rejects_boot_filesystem_dependency_without_reading_it(self):
        with patch.object(LOAD, "sha") as digest:
            with self.assertRaisesRegex(ValueError, "preboot"):
                LOAD.verify_runtime_inputs({"/boot/loader/entries/fixture.conf": "expected"}, digest)
        digest.assert_not_called()

    def test_early_loader_never_skips_changed_or_unavailable_root_input(self):
        LOAD.verify_runtime_inputs({"/usr/lib/fixture": "expected"}, lambda p: "expected")
        with self.assertRaisesRegex(ValueError, "changed"):
            LOAD.verify_runtime_inputs({"/usr/lib/fixture": "expected"}, lambda p: "different")
        def absent(path):
            raise FileNotFoundError(path)
        with self.assertRaises(FileNotFoundError):
            LOAD.verify_runtime_inputs({"/usr/lib/fixture": "expected"}, absent)

    def test_persistent_qualification_preserves_recovery_updates_and_loaded_driver(self):
        plan = {"schema": 1, "qualification": "physical_pass", "kernel": "fixture"}
        QUAL.eligible(plan, "fixture", "root=PRIVATE ro", False)
        for kernel, cmdline, loaded in (
                ("new-kernel", "", False), ("fixture", QUAL.DISABLE, False),
                ("fixture", LOAD.ARGUMENT, False), ("fixture", "", True),
                ("fixture", "nvidia.NVreg_DynamicPowerManagement=2", False)):
            with self.assertRaises(ValueError):
                QUAL.eligible(plan, kernel, cmdline, loaded)
        for unqualified in ({}, {**plan, "schema": 2}, {**plan, "qualification": "prepared"}):
            with self.assertRaises(ValueError):
                QUAL.eligible(unqualified, "fixture", "", False)


if __name__ == "__main__":
    unittest.main()
