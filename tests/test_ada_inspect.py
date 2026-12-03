"""Verify policy restoration around successful and failed child BAR readers."""
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("ada_inspect", ROOT / "scripts/benchmarks/ada-boot/inspect-live.py")
INSPECT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(INSPECT)


class AdaInspectTests(unittest.TestCase):
    def test_d3hot_trial_restores_deep_sleep_policy_after_workload_blocks_release(self):
        with tempfile.TemporaryDirectory() as name:
            device = Path(name)
            policy = device / "d3cold_allowed"
            policy.write_text("1")
            record = {}
            with mock.patch.object(INSPECT, "DEVICE", device), \
                    mock.patch.object(INSPECT, "release_hold", side_effect=RuntimeError("external work")), \
                    mock.patch.object(INSPECT, "bar_snapshot") as reader:
                with self.assertRaisesRegex(RuntimeError, "external work"):
                    INSPECT.runtime_comparison(record, "D3hot")
            reader.assert_not_called()
            self.assertEqual(policy.read_text(), "1")
            self.assertEqual(record["final_d3cold_allowed"], "1")

    def test_d3hot_read_is_delimited_by_temporary_policy_and_restores_it(self):
        with tempfile.TemporaryDirectory() as name:
            device = Path(name)
            policy = device / "d3cold_allowed"
            policy.write_text("1")

            def released(target):
                self.assertEqual(target, "D3hot")
                self.assertEqual(policy.read_text(), "0")
                return {"target_confirmed": True}

            def read(*args, **kwargs):
                self.assertEqual(policy.read_text(), "0")
                return {"coverage": "partial"}

            with mock.patch.object(INSPECT, "DEVICE", device), \
                    mock.patch.object(INSPECT, "release_hold", side_effect=released), \
                    mock.patch.object(INSPECT, "bar_snapshot", side_effect=read):
                record = {}
                INSPECT.runtime_comparison(record, "D3hot")
            self.assertEqual(record["bar_after_runtime_resume"]["coverage"], "partial")
            self.assertEqual(policy.read_text(), "1")

    def test_kernel_reader_uses_only_current_journal_window_and_preserves_partial_coverage(self):
        with tempfile.TemporaryDirectory() as name:
            state = Path(name)
            folder = state / "readout"
            folder.mkdir()
            (folder / "sw_ada_readout.ko").write_bytes(b"fixture")
            (folder / "signed.json").write_text(json.dumps(
                {"unsigned_sha256": INSPECT.READER_SHA, "signed_sha256": INSPECT.READER_SHA}))
            with mock.patch.object(INSPECT, "STATE", state), \
                    mock.patch.object(INSPECT, "sha", return_value=INSPECT.READER_SHA), \
                    mock.patch.object(INSPECT.subprocess, "run") as run, \
                    mock.patch.object(INSPECT.subprocess, "check_output", side_effect=[
                        "-- cursor: current-invocation\n", "sw_ada_readout: FEAT_PLM=0xffffffff offset=0x823804\n"
                    ]) as output:
                record = INSPECT.kernel_reader()
            self.assertEqual(record["coverage"], "partial")
            self.assertEqual(record["registers"], {"FEAT_PLM": "0xffffffff"})
            self.assertIn("--after-cursor=current-invocation", output.call_args.args[0])
            self.assertEqual(run.call_args.args[0], ["/usr/sbin/rmmod", "sw_ada_readout"])

    def test_read_only_mapping_and_original_power_policy_restored(self):
        with tempfile.TemporaryDirectory() as name:
            device = Path(name)
            (device / "power").mkdir()
            (device / "power/control").write_text("auto")
            (device / "power_state").write_text("D0")
            resource = device / "resource0"
            with resource.open("wb") as stream:
                stream.truncate(0x824000)
                for offset, value in ((0x823804, 0xffffffff), (0x823818, 0),
                                      (0x82381c, 0x88888888), (0x823820, 8)):
                    stream.seek(offset)
                    stream.write(struct.pack("<I", value))
            before = resource.read_bytes()
            record = INSPECT.bar_snapshot(device)
            self.assertEqual(record["registers"]["SS0"], "0x88888888")
            self.assertEqual(resource.read_bytes(), before)
            self.assertEqual(record["final_control"], "auto")

    def test_child_failure_preserves_coverage_error_and_restores_auto(self):
        with tempfile.TemporaryDirectory() as name:
            device = Path(name)
            (device / "power").mkdir()
            (device / "power/control").write_text("auto")
            (device / "power_state").write_text("D0")
            record = INSPECT.bar_snapshot(device)
            self.assertEqual(record["coverage"], "unavailable")
            self.assertNotEqual(record["returncode"], 0)
            self.assertEqual(record["final_control"], "auto")

    def test_existing_pm_reference_allows_read_without_power_policy_writes(self):
        with tempfile.TemporaryDirectory() as name:
            device = Path(name)
            (device / "power").mkdir()
            (device / "power/control").write_text("auto")
            (device / "power_state").write_text("D0")
            original_exists = Path.exists
            original_write = Path.write_text
            writes = []

            def exists(path):
                return str(path) == "/sys/module/sw_ada_hold" or original_exists(path)

            def write(path, data, *args, **kwargs):
                writes.append(str(path))
                return original_write(path, data, *args, **kwargs)

            with mock.patch.object(INSPECT, "DEVICE", device), mock.patch.object(Path, "exists", exists), \
                    mock.patch.object(Path, "write_text", write), \
                    mock.patch.object(INSPECT, "kernel_reader", return_value={"coverage": "read"}):
                result = INSPECT.bar_snapshot(device, use_kernel_reader=True)
            self.assertEqual(writes, [])
            self.assertFalse(result["power_control_written"])
            self.assertEqual(result["final_control"], "auto")

    def test_external_workload_prevents_releasing_reference(self):
        with mock.patch.object(Path, "read_text", return_value="sysworkspace.ada_hold=1"), \
                mock.patch.object(INSPECT, "workload_activity", return_value=[{"pid": 999}]), \
                mock.patch.object(INSPECT.subprocess, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "PM reference not released"):
                INSPECT.release_hold()
        run.assert_not_called()
