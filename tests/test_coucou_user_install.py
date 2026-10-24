import importlib.util
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace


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

    def test_concurrent_empty_destination_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            prefix = Path(temp) / 'version'
            publish = installer.publish_directory
            def competing(stage, target):
                target.mkdir()
                return publish(stage, target)
            with patch.object(installer, 'publish_directory', side_effect=competing), self.assertRaises(FileExistsError):
                installer.install(self.files, prefix, self.metadata, True)
            self.assertEqual(list(prefix.iterdir()), [])
            self.assertEqual(list(prefix.parent.iterdir()), [prefix])

    def test_failure_before_publication_cleans_only_its_stage_and_can_be_retried(self):
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp)
            independent = parent / 'independent'
            independent.write_text('keep')
            prefix = parent / 'version'
            with patch.object(installer, 'sync_directory', side_effect=OSError('fixture interruption')), self.assertRaises(OSError):
                installer.install(self.files, prefix, self.metadata, True)
            self.assertEqual(list(parent.iterdir()), [independent])
            self.assertEqual(independent.read_text(), 'keep')
            self.assertEqual(installer.install(self.files, prefix, self.metadata, True), 'installed')

    def test_existing_tree_rejects_unknown_subtree_before_entering_it(self):
        with tempfile.TemporaryDirectory() as temp:
            prefix = Path(temp) / 'version'
            installer.install(self.files, prefix, self.metadata, True)
            private = prefix / 'private'
            private.mkdir()
            (private / 'PRIVATE_NAME').write_text('PRIVATE_VALUE')
            iterator = Path.iterdir
            def bounded(path):
                if path == private:
                    self.fail('Must not enter an unknown private subtree')
                return iterator(path)
            with patch.object(Path, 'iterdir', bounded), self.assertRaises(ValueError) as error:
                installer.install(self.files, prefix, self.metadata)
            self.assertNotIn('PRIVATE', str(error.exception))
            self.assertEqual((private / 'PRIVATE_NAME').read_text(), 'PRIVATE_VALUE')

    def test_existing_leaf_symlink_and_special_inputs_are_not_read(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            secret = root / 'private'
            secret.write_text('PRIVATE_VALUE')
            link = root / 'input'
            link.symlink_to(secret)
            fifo = root / 'fifo'
            os.mkfifo(fifo)
            for path in (link, fifo, secret):
                with self.subTest(path=path.name), self.assertRaises(ValueError):
                    installer.read_regular(path, 1)

    def test_main_decodes_exact_hashed_bytes_and_keeps_plan_read_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root, home = Path(temp) / 'repo', Path(temp) / 'home'
            artifact = Path(temp) / 'package.rpm'
            artifact.write_bytes(b'pinned')
            recipe = dict(self.metadata, version='test.7', artifact={'sha256': installer.digest(b'pinned')},
                          install={'mode': 'versioned-user-prefix', 'prefix': '.local/opt/coucou/test.7'})
            path = root / 'domains/desktop/recipes/coucou-fork.json'
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(recipe))
            with patch.object(installer, 'ROOT', root), patch.object(installer.os, 'geteuid', return_value=1000), \
                    patch.object(installer.subprocess, 'run', return_value=SimpleNamespace(stdout=archive())) as run, \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                installer.main(['--rpm', str(artifact), '--target-home', str(home)])
            self.assertFalse(home.exists())
            self.assertIn('no writes', json.loads(output.getvalue())['status'])
            run.assert_called_once_with(['/usr/bin/rpm2cpio'], input=b'pinned', check=True,
                                        capture_output=True, timeout=30)
            artifact.write_bytes(b'different')
            with patch.object(installer, 'ROOT', root), patch.object(installer.os, 'geteuid', return_value=1000), \
                    patch.object(installer.subprocess, 'run') as run, self.assertRaisesRegex(ValueError, 'hash mismatch'):
                installer.main(['--rpm', str(artifact), '--target-home', str(home), '--apply'])
            run.assert_not_called()
            self.assertFalse(home.exists())


if __name__ == "__main__":
    unittest.main()
