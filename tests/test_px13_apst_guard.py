import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.benchmarks import px13_apst_guard as guard


class APSTRestoration(unittest.TestCase):
    def test_feature_header_accepts_zero_and_nonzero(self):
        for field, expected in (("00000000", 0), ("0", 0), ("0x00000040", 64)):
            with patch.object(
                guard, "nvme", return_value=f"get-feature:0x02, Current value:{field}\n"
            ):
                self.assertEqual(guard.power_feature(0), expected)

    def test_unparseable_candidate_still_restores_after_verified_baseline(self):
        writes = []

        def feature(*args):
            if args[0] == "set-feature":
                writes.append(args[-1])
                self.assertNotIn("--save", args)
                return ""
            if writes == ["0"] and args[-1] == "0":
                return "bad readback"
            return "Current value:0x00000040"

        with (
            patch.object(guard, "nvme", feature),
            patch.object(guard, "identity", return_value="fixture"),
            patch.object(guard, "verified", return_value=guard.BASE),
            patch.object(guard, "command"),
            patch("builtins.print"),
            self.assertRaisesRegex(RuntimeError, "unrecognized"),
        ):
            guard.hint_trial("fixture")
        self.assertEqual(writes, ["0", "64"])

    def test_candidate_failures_restore_and_read_back_original_table(self):
        failures = {
            "eof": "parent disconnected or cancelled",
            "deadline": "APST trial deadline",
            "readback": "APST readback mismatch",
            "ac-loss": "AC detached",
        }
        for fault, message in failures.items():
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as work:
                qos = Path(work) / "latency"
                ac = Path(work) / "online"
                qos.write_text("100000")
                ac.write_text("1")
                observed = []

                def table():
                    budget = qos.read_text()
                    observed.append(budget)
                    if budget == "15000":
                        if fault == "ac-loss":
                            ac.write_text("0")
                        if fault != "readback":
                            return guard.CANDIDATE
                    return guard.BASE

                def poll(readers, *args):
                    if fault == "deadline" and qos.read_text() == "15000":
                        return [], [], []
                    return readers, [], []

                with (
                    patch.multiple(
                        guard, QOS=qos, AC=ac, table=table, identity=lambda: "test"
                    ),
                    patch.object(guard.socket, "socket"),
                    patch.object(guard.signal, "signal"),
                    patch.object(guard.os, "geteuid", return_value=0),
                    patch.dict(guard.os.environ, {"PKEXEC_UID": "1000"}),
                    patch.object(guard.sys, "argv", ["guard"]),
                    patch.object(guard.sys, "stdin", io.StringIO("candidate\n")),
                    patch.object(guard.select, "select", poll),
                    patch.object(guard.time, "monotonic", side_effect=range(1000)),
                    patch.object(guard, "send") as send,
                    self.assertRaisesRegex((RuntimeError, TimeoutError), message),
                ):
                    guard.main()
                self.assertEqual(observed, ["100000", "100000", "15000", "100000"])
                self.assertEqual(qos.read_text(), "100000")
                send.assert_called_with("A2", 100000, guard.BASE)
