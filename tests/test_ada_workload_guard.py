"""Guard ownership, PID reuse and CPU-side TESY loading without GPU access."""
import importlib.util
from pathlib import Path
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("ada_guard", ROOT / "scripts/benchmarks/ada-boot/workload_guard.py")
GUARD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GUARD)


def row(pid, ppid=1, start=10, comm="worker", cwd="/tmp", exe="/usr/bin/worker"):
    return {"pid": pid, "ppid": ppid, "starttime": start, "uid": 1000, "comm": comm, "cwd": cwd, "exe": exe}


class AdaWorkloadGuardTests(unittest.TestCase):
    def test_only_exact_owned_tree_is_excluded(self):
        rows = {10: row(10, start=22), 11: row(11, ppid=10), 12: row(12, ppid=11),
                20: row(20, comm="gemm_bench")}
        self.assertEqual(GUARD.classify(rows, {12, 20}, owned=(10, 22), uid=1000),
                         [{"pid": 20, "kind": "external_gpu_context"}])

    def test_reused_supervisor_pid_does_not_authorize_another_gpu_process(self):
        rows = {10: row(10, start=99), 11: row(11, ppid=10)}
        self.assertEqual(GUARD.classify(rows, {11}, owned=(10, 22), uid=1000)[0]["pid"], 11)

    def test_cpu_side_tesy_model_loading_is_detected_before_cuda_context(self):
        rows = {30: row(30, comm="python3", cwd="/mnt/sdisk-ssd-ext/Tesy/repo", exe="/usr/bin/python3")}
        self.assertEqual(GUARD.classify(rows, set(), uid=1000)[0]["kind"], "tesy_native_process")

    def test_tooling_exclusion_never_hides_an_active_gpu_context(self):
        rows = {40: row(40, comm="MainThread", cwd="/mnt/sdisk-ssd-ext/Tesy/repo", exe="/usr/bin/node")}
        self.assertEqual(GUARD.classify(rows, set(), uid=1000), [])
        self.assertEqual(GUARD.classify(rows, {40}, uid=1000)[0]["kind"], "external_gpu_context")

    def test_uninspectable_gpu_owner_still_blocks(self):
        self.assertEqual(GUARD.classify({}, {50}, uid=1000), [{"pid": 50, "kind": "external_gpu_context"}])

    def test_idle_ollama_listener_does_not_hide_its_cpu_loading_runner(self):
        rows = {60: row(60, comm="ollama", exe="/usr/bin/ollama"),
                61: row(61, ppid=60, comm="ollama", exe="/usr/bin/ollama")}
        self.assertEqual([x["pid"] for x in GUARD.classify(rows, set(), uid=-1)], [61])
        self.assertEqual([x["pid"] for x in GUARD.classify(rows, {60}, uid=-1)], [60, 61])

    def test_default_guard_protects_service_uid_runner_before_cuda_initialization(self):
        rows = {60: row(60, comm="ollama", exe="/usr/bin/ollama"),
                61: row(61, ppid=60, comm="ollama", exe="/usr/bin/ollama")}
        rows[60]["uid"] = rows[61]["uid"] = 987
        with mock.patch.object(GUARD, "processes", return_value=rows), \
                mock.patch.object(GUARD.subprocess, "check_output", return_value=""):
            self.assertEqual([x["pid"] for x in GUARD.external_workloads()], [61])
