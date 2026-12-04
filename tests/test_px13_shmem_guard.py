from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.benchmarks import px13_shmem_guard as guard


class ShmemTrial(unittest.TestCase):
    def test_return_and_reader_failures_restore_only_the_selected_size(self):
        for error in (None, EOFError(), TimeoutError(), BrokenPipeError()):
            with self.subTest(error=error), tempfile.TemporaryDirectory() as work:
                root = Path(work)
                for kib, original in ((8, "never"), (2048, "inherit")):
                    folder = root / f"hugepages-{kib}kB"
                    folder.mkdir()
                    (folder / "shmem_enabled").write_text(original)

                def check(stage, timeout):
                    self.assertEqual(
                        guard.state(),
                        {"hugepages-8kB": "within_size", "hugepages-2048kB": "inherit"},
                    )
                    if error is not None:
                        raise error

                with (
                    patch.object(guard, "ROOT", root),
                    patch.object(guard, "selected", lambda node: node.read_text()),
                    patch.object(guard, "handshake", check),
                ):
                    initial = guard.state()
                    if error is None:
                        guard.cycle(8, initial, "phase")
                    else:
                        with self.assertRaises(type(error)):
                            guard.cycle(8, initial, "phase")
                    self.assertEqual(guard.state(), initial)
