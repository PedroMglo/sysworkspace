import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location(
    "coucou_user_install", Path(__file__).resolve().parents[1] / "scripts/coucou_user_install.py"
)
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)


def entry(name, data=b"", mode=0o100755, links=1):
    name = name.encode() + b"\0"
    fields = [1, mode, 0, 0, links, 0, len(data), 0, 0, 0, 0, len(name), 0]
    header = b"070701" + b"".join(f"{n:08x}".encode() for n in fields)
    header += name
    header += b"\0" * (-len(header) % 4)
    return header + data + b"\0" * (-len(data) % 4)


def archive(extra=b""):
    return (entry("./usr/bin/coucou", b"app")
            + entry("./usr/lib/Coucou/coucou-hook", b"trusted")
            + extra + entry("TRAILER!!!", mode=0))


class CoucouUserInstallTests(unittest.TestCase):
    def setUp(self):
        self.files = installer.unpack(archive())
        self.metadata = {
            "version": "test.7", "artifact": {"sha256": "pinned-rpm"},
            "trusted_relay_sha256": installer.digest(b"trusted"),
        }

    def test_plan_does_not_write_and_apply_is_verified_and_idempotent(self):
        with tempfile.TemporaryDirectory() as temp:
            prefix = Path(temp) / "opt/test.7"
            self.assertIn("no writes", installer.install(self.files, prefix, self.metadata))
            self.assertFalse(prefix.parent.exists())
            self.assertEqual(installer.install(self.files, prefix, self.metadata, True), "installed")
            self.assertEqual(installer.install(self.files, prefix, self.metadata, True), "already verified")
            receipt = json.loads((prefix / "receipt.json").read_text())
            self.assertEqual(receipt["files"]["usr/bin/coucou"]["mode"], "0o755")
            (prefix / "usr/bin/coucou").write_text("changed")
            with self.assertRaisesRegex(ValueError, "differs"):
                installer.install(self.files, prefix, self.metadata, True)
            self.assertEqual((prefix / "usr/bin/coucou").read_text(), "changed")

    def test_rejects_traversal_links_privilege_duplicates_and_foreign_files(self):
        for extra in [entry("./../../outside"), entry("/absolute"),
                      entry("./usr/bin/coucou"), entry("usr/lib/Coucou", mode=0o120777),
                      entry("usr/lib/Coucou", mode=0o40755, links=2),
                      entry("foreign", mode=0o104755), entry("usr/bin/other")]:
            with self.subTest(extra=extra[:30]), self.assertRaises(ValueError):
                installer.unpack(archive(extra))

    def test_rejects_missing_truncated_or_invalid_payload(self):
        for payload in [b"", archive()[:100], archive()[:-114], entry("TRAILER!!!", mode=0)]:
            with self.assertRaises(ValueError):
                installer.unpack(payload)

    def test_rejects_wrong_relay_before_creating_anything(self):
        with tempfile.TemporaryDirectory() as temp:
            prefix = Path(temp) / "version"
            self.metadata["trusted_relay_sha256"] = "wrong"
            with self.assertRaisesRegex(ValueError, "relay"):
                installer.install(self.files, prefix, self.metadata, True)
            self.assertFalse(prefix.exists())

    def test_rejects_symlink_parent_without_writing_through_it(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            (base / "real").mkdir()
            (base / "link").symlink_to(base / "real", target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symlink"):
                installer.install(self.files, base / "link/version", self.metadata, True)
            self.assertEqual(list((base / "real").iterdir()), [])

    def test_existing_receipt_does_not_allow_extra_files(self):
        with tempfile.TemporaryDirectory() as temp:
            prefix = Path(temp) / "version"
            installer.install(self.files, prefix, self.metadata, True)
            (prefix / "extra").write_text("keep")
            with self.assertRaisesRegex(ValueError, "differs"):
                installer.install(self.files, prefix, self.metadata, True)

    def test_bridge_must_be_complete_and_only_reviewed_runtime_files_are_accepted(self):
        runtime = b"".join(entry(name, b"runtime", mode=0o100644)
                           for name in sorted(installer.COPILOT_FILES))
        files = installer.unpack(archive(runtime))
        self.assertTrue(installer.COPILOT_FILES <= files.keys())
        self.assertTrue(all(files[name][1] == 0o644 for name in installer.COPILOT_FILES))
        with self.assertRaisesRegex(ValueError, "Incomplete Copilot"):
            installer.unpack(archive(entry("usr/lib/Coucou/copilot/extension.mjs")))
        with self.assertRaisesRegex(ValueError, "Unexpected CPIO"):
            installer.unpack(archive(runtime + entry("usr/lib/Coucou/copilot/token.json")))


if __name__ == "__main__":
    unittest.main()
