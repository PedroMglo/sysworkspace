import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = (Path(__file__).resolve().parents[1]
          / "scripts/benchmarks/nvidia-experiment-preflight.py")
SPEC = importlib.util.spec_from_file_location("nvidia_preflight", SCRIPT)
preflight = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(preflight)


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.sys = self.root / "sys"
        self.proc = self.root / "proc"
        self.write(self.proc / "sys/kernel/tainted", "0")
        (self.sys / "bus/pci/devices").mkdir(parents=True)

    def write(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)

    def gpu(self, address="0000:01:00.0", vendor="0x10de", device="0x28a0", pci_class="0x030200"):
        directory = self.sys / "bus/pci/devices" / address
        for name, value in {"vendor": vendor, "device": device, "class": pci_class}.items():
            self.write(directory / name, value)
        # A full 8 GiB BAR, deliberately using nonzero physical addresses.
        self.write(directory / "resource", "0 0 0\n2000000000 21ffffffff 200\n")
        return directory

    def collect(self):
        return preflight.collect(self.sys, self.proc)

    def test_28a0_is_candidate_with_full_bar_but_never_validated(self):
        self.gpu()
        with patch.object(preflight.subprocess, "run", side_effect=AssertionError("No command allowed")):
            result = self.collect()
        gpu = result["gpus"][0]
        self.assertEqual(gpu["pci_id"], "10de:28a0")
        self.assertEqual(gpu["bar1_bytes"], 8 * 1024**3)
        self.assertEqual(gpu["assessment"]["status"], "experimental_candidate")
        self.assertFalse(gpu["assessment"]["hardware_validated"])
        self.assertFalse(result["experiment"]["automatic_apply"])
        self.assertNotIn("2000000000", json.dumps(result))

    def test_filters_audio_and_amd_and_does_not_infer_support_from_gpu_name(self):
        self.gpu(device="0xffff")
        self.gpu("0000:01:00.1", pci_class="0x040300")
        self.gpu("0000:02:00.0", vendor="0x1002")
        result = self.collect()
        self.assertEqual(len(result["gpus"]), 1)
        self.assertEqual(result["gpus"][0]["assessment"]["status"], "not_assessed")

    def test_missing_enumeration_is_unavailable(self):
        result = preflight.collect(self.root / "missing", self.proc)
        self.assertEqual(result["pci_enumeration"], "unavailable")
        self.assertEqual(result["gpus"], [])

    def test_cpu_budget_and_ac_are_observed_without_changing_policy(self):
        maximum = self.sys / "devices/system/cpu/cpufreq/policy0/scaling_max_freq"
        self.write(maximum, "2000000")
        self.write(self.sys / "class/power_supply/AC0/type", "Mains")
        self.write(self.sys / "class/power_supply/AC0/online", "1")
        result = self.collect()
        self.assertEqual(result["cpu_policies"][0]["scaling_max_freq"], "2000000")
        self.assertEqual(result["power_supplies"], [{"type": "Mains", "online": "1"}])
        self.assertEqual(maximum.read_text(), "2000000")

    def test_unreadable_health_prevents_driver_query(self):
        self.gpu()
        (self.proc / "sys/kernel/tainted").unlink()
        with patch.object(preflight.subprocess, "run") as run:
            self.assertEqual(preflight.probe_driver(self.collect())["status"], "skipped")
        run.assert_not_called()

    def test_oops_and_blocked_driver_thread_prevent_device_opens(self):
        self.gpu()
        self.write(self.proc / "sys/kernel/tainted", "128")
        self.assertEqual(self.collect()["health"]["status"], "blocked")
        self.write(self.proc / "sys/kernel/tainted", "0")
        self.write(self.proc / "10/task/11/status", "Name:\tnv_open_q\nState:\tD (disk sleep)\n")
        report = self.collect()
        self.assertEqual(report["health"]["status"], "blocked")
        with patch.object(preflight.subprocess, "run") as run:
            self.assertEqual(preflight.probe_driver(report)["status"], "skipped")
        run.assert_not_called()

    def test_malformed_task_health_is_not_a_clear_result(self):
        self.write(self.proc / "10/task/10/status", "unexpected")
        self.assertEqual(self.collect()["health"]["status"], "unknown")

    def test_smi_rows_are_matched_by_full_pci_address_with_mobile_na_preserved(self):
        self.gpu()
        self.gpu("0001:01:00.0", device="0x28e0")
        output = ("00000001:01:00.0, 620.70.06, B, 8188, 40, 2, [N/A], 1, 4, 8, 8\n"
                  "00000000:01:00.0, 620.70.06, A, 8188, 41, 3, [N/A], 1, 4, 8, 8\n")
        response = subprocess.CompletedProcess([], 0, output)
        with patch.object(preflight.subprocess, "run", return_value=response) as run:
            result = preflight.probe_driver(self.collect())
        self.assertEqual(result["status"], "observed")
        self.assertEqual(result["gpus"]["0001:01:00.0"]["vbios_version"], "B")
        self.assertEqual(result["gpus"]["0000:01:00.0"]["power.limit"], "[N/A]")
        self.assertEqual(run.call_args.kwargs["timeout"], 5)
        command = run.call_args.args[0]
        self.assertNotIn("uuid", " ".join(command))
        self.assertNotIn("serial", " ".join(command))

    def test_unexpected_or_duplicate_identity_does_not_pass(self):
        self.gpu()
        row = "00000000:01:00.0, 620.70.06, A, 8188, 41, 3, [N/A], 1, 4, 8, 8\n"
        for output in (row.replace("01:00.0", "02:00.0"), row + row, "", "wrong,columns"):
            with self.subTest(output=output), patch.object(
                    preflight.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, output)):
                self.assertEqual(preflight.probe_driver(self.collect())["status"], "unavailable")

    def test_timeout_is_reported_without_retry(self):
        self.gpu()
        with patch.object(preflight.subprocess, "run",
                          side_effect=subprocess.TimeoutExpired("nvidia-smi", 5)) as run:
            self.assertEqual(preflight.probe_driver(self.collect())["status"], "timeout")
        self.assertEqual(run.call_count, 1)

    def test_domain_normalization_does_not_alias_large_domains(self):
        self.assertEqual(preflight.pci_address("00000001:01:00.0"), "0001:01:00.0")
        for value in ("00010000:01:00.0", "01:00.0", "all", "0000:01:00.9"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                preflight.pci_address(value)

    def test_literal_audit_is_observation_and_handles_missing_evidence(self):
        nv = self.root / "nv"
        gu = self.root / "gu"
        self.assertEqual(preflight.audit_sources(nv, gu)["status"], "unknown")
        self.write(nv / "src/nvidia/src/gpu/ada_tensor_unlock.rs", "\n".join([
            "pub const ADA_SM_SPEED_SELECT_0: u32 = 0x0041_9a00;",
            "pub const ADA_SM_SPEED_SELECT_1: u32 = 0x0041_9a04;",
            "pub const ADA_FEAT_PLM: u32 = 0x0011_8040;",
        ]))
        self.write(gu / "kernel/gpu_unlock/gfw_eval.h", "\n".join([
            "#define GU_FEAT_SS0_OFFSET 0x0082381cu",
            "#define GU_FEAT_SS1_OFFSET 0x00823820u",
            "#define GU_FEAT_PLM_OFFSET 0x00823804u",
        ]))
        result = preflight.audit_sources(nv, gu)
        self.assertEqual(result["status"], "divergent")
        self.assertEqual(len(result["sha256"]), 2)
        self.assertEqual(result["comparisons"][0]["gpu_unlock"], "0x0082381c")


if __name__ == "__main__":
    unittest.main()
