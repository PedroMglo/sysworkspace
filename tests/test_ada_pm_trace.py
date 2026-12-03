"""Synthetic tracefs fixtures only; no root, tracing, GPU or sleep operation."""
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("ada_pm_trace", ROOT / "scripts/benchmarks/ada-boot/pm-trace.py")
PM = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PM)


def stats(**changes):
    values = {"entries": 0, "overrun": 0, "commit overrun": 0, "bytes": 0,
              "oldest event ts": "0", "now ts": "1.000", "dropped events": 0, "read events": 0}
    values.update(changes)
    return "".join(key + ": " + str(value) + "\n" for key, value in values.items())


def event_format(event, number):
    return "name: " + event + "\nID: " + str(number) + "\nformat:\n\tfield:unsigned short common_type;\n"


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value)


class FakeCapture(PM.Capture):
    """Model tracefs auto-created virtual files and kernel instance deletion.

    All real production configuration/read/identity guards stay in use. Only
    fixture population and the virtual rmdir semantics need emulation on disk.
    """

    def __init__(self, trace_root, name=None, *, fail_write=None, missing_cpu=None,
                 available_clocks="local [mono] boot\n", fail_remove=False, buffer_readback="1027"):
        super().__init__(trace_root, name)
        self.fail_write = fail_write
        self.missing_cpu = missing_cpu
        self.available_clocks = available_clocks
        self.fail_remove = fail_remove
        self.buffer_readback = buffer_readback
        self.writes = []
        self.removes = []

    def _validate_root(self):
        # Temp fixtures belong to the unprivileged test user, not root/tracefs.
        if self.root.resolve() != self.root or not (self.root / "instances").is_dir():
            raise ValueError("invalid fixture root")

    def _mkdir_instance(self):
        super()._mkdir_instance()
        for name, value in {"tracing_on": "1\n", "current_tracer": "function\n",
                            "events/enable": "0\n", "buffer_size_kb": "16\n",
                            "options/overwrite": "1\n", "trace_clock": self.available_clocks,
                            "trace": "# tracer: nop\n"}.items():
            write(self.instance / name, value)
        for number, event in enumerate(PM.EVENTS, 101):
            folder = self.instance / "events/power" / event
            write(folder / "enable", "0\n")
            write(folder / "id", str(number) + "\n")
            write(folder / "format", event_format(event, number))
        for cpu in range(PM.CPU_COUNT):
            if cpu != self.missing_cpu:
                write(self.instance / "per_cpu" / ("cpu" + str(cpu)) / "stats", stats())

    def _write(self, relative, value):
        self.writes.append((relative, value))
        if self.fail_write == (relative, value):
            raise OSError("synthetic control failure")
        super()._write(relative, value)
        if relative == "buffer_size_kb" and value == "1024":
            # Candidate request1024 -> readback1027; native admission still gates PM.
            (self.instance / relative).write_text(self.buffer_readback + "\n")

    def _rmdir(self):
        self.removes.append(self.instance)
        if self.fail_remove:
            raise OSError("synthetic kernel rmdir failure")
        # Only the test emulates tracefs removing its own virtual contents.
        shutil.rmtree(self.instance)


class PMTraceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "tracing"
        (self.root / "instances").mkdir(parents=True)
        write(self.root / "tracing_on", "global untouched\n")
        write(self.root / "dynamic_events", "foreign_cpu_frequency_probe\n")
        write(self.root / "events/enable", "global event policy\n")
        write(self.root / "instances/foreign-cpufreq/tracing_on", "1\n")
        write(self.root / "instances/foreign-cpufreq/trace", "foreign capture\n")
        self.foreign = {str(path.relative_to(self.root)): path.read_bytes()
                        for path in self.root.rglob("*") if path.is_file()}
        self.identity = patch.object(PM, "identity", return_value={"kernel": PM.KERNEL,
                                    "boot_id": "fixture", "source_sha256": "fixture", "pid": 11})
        self.identity.start()
        self.addCleanup(self.identity.stop)

    def capture(self, **kwargs):
        return FakeCapture(self.root, PM.PREFIX + "fixture", **kwargs)

    def assert_foreign_preserved(self):
        for name, data in self.foreign.items():
            self.assertEqual((self.root / name).read_bytes(), data, name)

    def test_exact_private_configuration_same_report_and_cleanup(self):
        capture = self.capture()
        with capture as entered:
            self.assertIs(entered, capture)
            self.assertTrue(capture.report["setup_complete"])
            self.assertEqual(capture.writes[0], ("tracing_on", "0"))
            self.assertIn(("buffer_size_kb", "1024"), capture.writes)
            self.assertIn(("options/overwrite", "0"), capture.writes)
            self.assertIn(("trace_clock", "boot"), capture.writes)
            self.assertEqual(capture.writes[-1], ("tracing_on", "1"))
            self.assertFalse(any("dynamic_events" in name for name, value in capture.writes))
            raw = ("# tracer: nop\nworker-11 [000] 1.000: device_pm_callback_start: fixture\n"
                   "worker-11 [000] 1.001: device_pm_callback_end: fixture\n"
                   "worker-11 [000] 1.002: suspend_resume: fixture\n")
            (capture.instance / "trace").write_text(raw)
            report = capture.snapshot()
            self.assertIs(report, capture.report)
            self.assertIs(capture.snapshot(), report)
            self.assertFalse(report["coverage_complete"])
            self.assertFalse(report["instance_removed"])
            self.assertEqual(report["raw_trace"], raw)
            self.assertEqual(len(report["stats"]), 24)
            self.assertEqual(len(report["stats_before"]), 24)
            for number, event in enumerate(PM.EVENTS, 101):
                metadata = report["events"]["power:" + event]
                self.assertEqual(metadata["format_sha256"], hashlib.sha256(event_format(event, number).encode()).hexdigest())
                self.assertEqual(metadata["records_observed"], 1)
            self.assertEqual(report["identity"]["trace_clock"], "boot")
        self.assertTrue(report["coverage_complete"])
        self.assertTrue(report["instance_removed"])
        self.assertEqual(report["errors"], [])
        self.assertFalse(capture.instance.exists())
        self.assertEqual(capture.removes, [capture.instance])
        self.assert_foreign_preserved()

    def test_setup_failure_still_disables_own_resources_and_removes_instance(self):
        capture = self.capture(fail_write=("events/power/device_pm_callback_end/enable", "1"))
        with capture:
            self.assertFalse(capture.report["setup_complete"])
            self.assertIs(capture.snapshot(), capture.report)
        self.assertFalse(capture.report["coverage_complete"])
        self.assertTrue(capture.report["instance_removed"])
        self.assertTrue(any(error["phase"] == "setup" for error in capture.report["errors"]))
        self.assertIn(("events/power/device_pm_callback_start/enable", "0"), capture.writes)
        self.assertIn(("events/power/device_pm_callback_end/enable", "0"), capture.writes)
        self.assert_foreign_preserved()

    def test_page_rounded_buffer_readback_is_distinct_from_requested_size(self):
        capture = self.capture(buffer_readback="1027")
        with capture:
            self.assertTrue(capture.report["setup_complete"])
            metadata = capture.report["identity"]
            self.assertEqual(metadata["buffer_size_kb_requested"], 1024)
            self.assertEqual(metadata["buffer_size_kb_readback"], 1027)
            self.assertEqual(metadata["buffer_size_kb_readback_raw"], "1027")
            self.assertEqual(metadata["buffer_readback_contract_build_id"], PM.KERNEL_BUILD_ID)
            self.assertNotIn("buffer_kb_per_cpu", metadata)
            report = capture.snapshot()
        self.assertTrue(report["coverage_complete"])
        self.assertTrue(report["instance_removed"])
        self.assertIn("not a physical allocation measurement", " ".join(report["limitations"]))
        self.assert_foreign_preserved()

    def test_buffer_guard_rejects_old_64_to_67_contract_and_nonexact_readbacks(self):
        # The real, retained historical admission was request64 -> readback67.
        # Neither value admits the larger request; its old receipts remain valid
        # historical evidence, not proof of this candidate buffer contract.
        for readback in ("64", "67", "1024", "1028", "2048", "01027", "1027 (expanded: 2048)"):
            with self.subTest(readback=readback):
                capture = self.capture(buffer_readback=readback)
                with capture:
                    self.assertFalse(capture.report["setup_complete"])
                    self.assertEqual(capture.report["identity"]["buffer_size_kb_requested"], 1024)
                    self.assertEqual(capture.report["identity"]["buffer_size_kb_readback_raw"], readback)
                self.assertFalse(capture.report["coverage_complete"])
                self.assertTrue(capture.report["instance_removed"])
                self.assertNotIn(("tracing_on", "1"), capture.writes)
                self.assertTrue(any("buffer_size_kb" in error["error"] for error in capture.report["errors"]))
                self.assert_foreign_preserved()

    def test_existing_name_is_refused_without_writes_or_cleanup_of_foreign_data(self):
        capture = self.capture()
        write(capture.instance / "tracing_on", "foreign same name\n")
        with capture:
            self.assertFalse(capture.report["setup_complete"])
        self.assertEqual((capture.instance / "tracing_on").read_text(), "foreign same name\n")
        self.assertEqual(capture.writes, [])
        self.assertEqual(capture.removes, [])
        self.assertFalse(capture.report["instance_removed"])
        self.assert_foreign_preserved()

    def test_boot_clock_is_required_without_global_fallback(self):
        capture = self.capture(available_clocks="[mono] local\n")
        with capture:
            self.assertFalse(capture.report["setup_complete"])
        self.assertTrue(capture.report["instance_removed"])
        self.assertFalse(capture.report["coverage_complete"])
        self.assertFalse(any(name == "trace_clock" for name, value in capture.writes))
        self.assert_foreign_preserved()

    def test_all_24_cpu_stats_are_required_before_admission(self):
        capture = self.capture(missing_cpu=23)
        with capture:
            self.assertFalse(capture.report["setup_complete"])
        self.assertTrue(capture.report["instance_removed"])
        self.assertFalse(capture.report["coverage_complete"])
        self.assertIn("error", capture.report["stats_before"]["cpu23"])
        self.assertNotIn(("tracing_on", "1"), capture.writes)
        self.assert_foreign_preserved()

    def test_missing_stats_after_capture_are_partial_and_cannot_be_zero_loss_pass(self):
        capture = self.capture()
        with capture:
            (capture.instance / "per_cpu/cpu9/stats").unlink()
            report = capture.snapshot()
        self.assertTrue(report["setup_complete"])
        self.assertFalse(report["coverage_complete"])
        self.assertEqual(len(report["stats"]), 24)
        self.assertIn("error", report["stats"]["cpu9"])
        self.assertTrue(report["instance_removed"])

    def test_any_overrun_or_dropped_counter_makes_coverage_partial(self):
        for field, summary in PM.LOSS_FIELDS.items():
            with self.subTest(field=field):
                capture = self.capture()
                with capture:
                    (capture.instance / "per_cpu/cpu3/stats").write_text(stats(**{field: 2}))
                    report = capture.snapshot()
                self.assertEqual(report["loss"][summary], 2)
                self.assertFalse(report["coverage_complete"])
                self.assertTrue(report["instance_removed"])

    def test_raw_trace_cap_and_partial_line_cannot_report_complete(self):
        self.assertEqual(PM.RAW_LIMIT, 4 * 1024 * 1024)
        for raw in (b"x" * 256 + b"\n", b"complete length but missing newline"):
            with self.subTest(length=len(raw)), patch.object(PM, "RAW_LIMIT", 128):
                capture = self.capture()
                with capture:
                    (capture.instance / "trace").write_bytes(raw)
                    report = capture.snapshot()
                self.assertLessEqual(len(report["raw_trace"].encode()), 128)
                self.assertTrue(report["truncated"])
                self.assertFalse(report["coverage_complete"])
                self.assertTrue(report["instance_removed"])

    def test_invalid_utf8_stays_bounded_and_partial(self):
        with patch.object(PM, "RAW_LIMIT", 128):
            capture = self.capture()
            with capture:
                (capture.instance / "trace").write_bytes(b"\xff" * 128 + b"\n")
                report = capture.snapshot()
        self.assertLessEqual(report["raw_trace_bytes"], 128)
        self.assertTrue(report["errors"])
        self.assertFalse(report["coverage_complete"])

    def test_raw_lost_markers_even_unparsed_are_partial(self):
        for marker, count in (("CPU:3 [LOST 7 EVENTS]\n", 7), ("CPU:3 [LOST EVENTS]\n", 0)):
            with self.subTest(marker=marker):
                capture = self.capture()
                with capture:
                    (capture.instance / "trace").write_text(marker)
                    report = capture.snapshot()
                self.assertEqual(report["loss"]["trace_lost_events"], count)
                self.assertFalse(report["coverage_complete"])

    def test_replaced_instance_is_neither_written_nor_removed(self):
        capture = self.capture()
        with capture:
            report = capture.snapshot()
            retained = capture.instance.with_name(capture.name + "-retained")
            capture.instance.rename(retained)
            write(capture.instance / "tracing_on", "replacement untouched\n")
        self.assertEqual((capture.instance / "tracing_on").read_text(), "replacement untouched\n")
        self.assertTrue(retained.exists())
        self.assertEqual(capture.removes, [])
        self.assertFalse(report["instance_removed"])
        self.assertFalse(report["coverage_complete"])
        self.assertTrue(any("identity changed" in error["error"] for error in report["errors"]))
        self.assert_foreign_preserved()

    def test_cleanup_failure_is_visible_and_no_recursive_fallback_occurs(self):
        capture = self.capture(fail_remove=True)
        with capture:
            report = capture.snapshot()
        self.assertTrue(capture.instance.exists())
        self.assertFalse(report["instance_removed"])
        self.assertFalse(report["coverage_complete"])
        self.assertEqual((capture.instance / "tracing_on").read_text().strip(), "0")
        for event in PM.EVENTS:
            self.assertEqual((capture.instance / "events/power" / event / "enable").read_text().strip(), "0")
        self.assertEqual(capture.removes, [capture.instance])
        self.assertTrue(any(error["phase"] == "cleanup:rmdir" for error in report["errors"]))
        self.assert_foreign_preserved()

    def test_body_exception_propagates_after_cleanup_and_missing_snapshot_is_partial(self):
        capture = self.capture()
        with self.assertRaisesRegex(RuntimeError, "caller failure"):
            with capture:
                raise RuntimeError("caller failure")
        self.assertTrue(capture.report["instance_removed"])
        self.assertFalse(capture.report["coverage_complete"])
        self.assertFalse(capture.report["snapshot_taken"])
        self.assertTrue(any(error["phase"] == "context_body" for error in capture.report["errors"]))
        self.assert_foreign_preserved()

    def test_invalid_counters_and_changed_static_event_identity_are_partial(self):
        for invalid in (stats(overrun=-1), stats() + "overrun: 1\n", "entries: 0\noverrun: 0\n"):
            with self.assertRaises(ValueError):
                PM.parse_stats(invalid)
        capture = self.capture()
        with capture:
            format_file = capture.instance / "events/power/device_pm_callback_start/format"
            format_file.write_text(format_file.read_text() + "changed\n")
            report = capture.snapshot()
        self.assertFalse(report["coverage_complete"])
        self.assertTrue(any("static tracepoint changed" in error["error"] for error in report["errors"]))

    def test_admit_main_only_samples_100ms_and_returns_private_json(self):
        capture = self.capture()
        output = io.StringIO()
        with patch.object(PM, "Capture", return_value=capture), \
                patch.object(PM, "admit_platform", return_value={"capture_seconds": 0.1}), \
                patch.object(PM.time, "sleep") as sleep, contextlib.redirect_stdout(output):
            self.assertEqual(PM.main(["admit"]), 0)
        sleep.assert_called_once_with(0.1)
        report = json.loads(output.getvalue())
        self.assertTrue(report["coverage_complete"])
        self.assertTrue(report["instance_removed"])
        self.assertIn("forced power-off", " ".join(report["limitations"]))
        self.assert_foreign_preserved()

    def test_admit_refusal_never_creates_instance_or_waits(self):
        capture = self.capture()
        output = io.StringIO()
        with patch.object(PM, "Capture", return_value=capture), \
                patch.object(PM, "admit_platform", side_effect=ValueError("not admitted")), \
                patch.object(PM.time, "sleep") as sleep, contextlib.redirect_stdout(output):
            self.assertEqual(PM.main(["admit"]), 2)
        sleep.assert_not_called()
        self.assertFalse(capture.instance.exists())
        report = json.loads(output.getvalue())
        self.assertFalse(report["setup_complete"])
        self.assertFalse(report["coverage_complete"])
        self.assertEqual(report["errors"][0]["phase"], "admission")
        self.assert_foreign_preserved()

    def test_platform_admission_requires_root_sku_kernel_and_actual_build_id(self):
        with patch.object(PM.os, "getuid", return_value=0), \
                patch.object(PM.os, "uname", return_value=SimpleNamespace(release=PM.KERNEL)), \
                patch.object(PM.Path, "read_text", return_value=PM.SKU), \
                patch.object(PM.subprocess, "check_output", return_value=PM.KERNEL_BUILD_ID + " [kernel.kallsyms]\n") as command:
            result = PM.admit_platform()
            self.assertEqual(result["capture_seconds"], 0.1)
            command.assert_called_once_with(["/usr/bin/perf", "buildid-list", "--kernel"], text=True, timeout=5)
            with patch.object(PM.os, "getuid", return_value=1000), self.assertRaisesRegex(ValueError, "root"):
                PM.admit_platform()
            with patch.object(PM.os, "uname", return_value=SimpleNamespace(release="other")), self.assertRaisesRegex(ValueError, "kernel"):
                PM.admit_platform()
            with patch.object(PM.Path, "read_text", return_value="other"), self.assertRaisesRegex(ValueError, "SKU"):
                PM.admit_platform()
            with patch.object(PM.subprocess, "check_output", return_value="different"), self.assertRaisesRegex(ValueError, "Build ID"):
                PM.admit_platform()


if __name__ == "__main__":
    unittest.main()
