"""Regress the actual descriptor/buffer mismatch in .run extraction."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("ada_offline", ROOT / "scripts/benchmarks/ada-prepare-offline.py")
PREPARE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PREPARE)


class AdaOfflineTests(unittest.TestCase):
    def test_child_receives_archive_boundary_not_buffer_end(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "fixture"
            path.write_bytes(b"header!" + bytes.fromhex("28b52ffd") + b"padding" * 1000)
            with path.open("rb") as stream:
                stream.read(20)
                stream.seek(7)
                self.assertEqual(stream.tell(), 7)
                self.assertNotEqual(os.lseek(stream.fileno(), 0, os.SEEK_CUR), 7)
                PREPARE.position_for_child(stream, 7)
                result = subprocess.check_output(
                    [sys.executable, "-c", "import sys; sys.stdout.buffer.write(sys.stdin.buffer.read(4))"],
                    stdin=stream, timeout=5,
                )
            self.assertEqual(result, bytes.fromhex("28b52ffd"))
