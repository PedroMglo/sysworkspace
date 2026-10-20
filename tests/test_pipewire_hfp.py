"""Backport installation stays confined and never overwrites an unknown plugin."""

import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("hfp_install", ROOT / "domains/hardware/recipes/pipewire-hfp/install.py")
hfp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hfp)


class PluginInstall(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.library = self.root / "plugin.so"
        self.library.write_bytes(b"reviewed test library")
        self.spa = self.root / "system-spa"
        (self.spa / "bluez5").mkdir(parents=True)
        (self.spa / "bluez5/codec.so").write_bytes(b"distribution codec")
        (self.spa / "support").mkdir()
        self.spec = {"install_dir": "lib/test", "build_sha256": hashlib.sha256(self.library.read_bytes()).hexdigest()}

    def test_plan_does_not_create_destination(self):
        hfp.install(self.library, self.home, self.spa, self.spec)
        self.assertFalse((self.home / "lib").exists())

    def test_installation_cannot_escape_home_even_with_a_modified_recipe(self):
        for destination in ('../other', '/tmp/outside', ''):
            with self.subTest(destination=destination), self.assertRaisesRegex(ValueError, 'within HOME'):
                hfp.install(self.library, self.home, self.spa, dict(self.spec, install_dir=destination), True)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_install_preserves_distribution_codecs_and_is_idempotent(self):
        hfp.install(self.library, self.home, self.spa, self.spec, True)
        target = self.home / "lib/test/spa"
        self.assertEqual((target / "bluez5/libspa-bluez5.so").read_bytes(), self.library.read_bytes())
        self.assertEqual((target / "bluez5/codec.so").resolve(), self.spa / "bluez5/codec.so")
        self.assertEqual((target / "support").resolve(), self.spa / "support")
        before = (target / "bluez5/libspa-bluez5.so").stat().st_mtime_ns
        hfp.install(self.library, self.home, self.spa, self.spec, True)
        self.assertEqual((target / "bluez5/libspa-bluez5.so").stat().st_mtime_ns, before)

    def test_bad_hash_and_existing_collision_are_rejected(self):
        self.library.write_bytes(b"unreviewed")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            hfp.install(self.library, self.home, self.spa, self.spec, True)
        self.assertFalse((self.home / "lib").exists())
        self.library.write_bytes(b"reviewed test library")
        (self.home / "lib/test").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "Existing installation"):
            hfp.install(self.library, self.home, self.spa, self.spec, True)

    def test_symlink_destination_is_rejected_without_touching_target(self):
        other = self.root / "other"
        other.mkdir()
        (self.home / "lib").symlink_to(other)
        with self.assertRaisesRegex(ValueError, "symlink"):
            hfp.install(self.library, self.home, self.spa, self.spec, True)
        self.assertEqual(list(other.iterdir()), [])
