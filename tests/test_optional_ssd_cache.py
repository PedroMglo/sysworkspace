import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('optional_ssd_cache', Path(__file__).resolve().parents[1] / 'scripts/optional_ssd_cache.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class OptionalSsdCacheTest(unittest.TestCase):
    def test_preserves_known_link_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / '.npm').mkdir()
            (home / '.cache').mkdir()
            path = home / '.npm/_npx'
            path.symlink_to(module.LINKS['.npm/_npx'])
            self.assertTrue(module.run(home, True))
            self.assertTrue(path.is_dir())
            self.assertEqual((home / '.npm/_npx.external-ssd-link').readlink(), Path(module.LINKS['.npm/_npx']))
            self.assertEqual(module.run(home, True), [])

    def test_unknown_link_and_existing_backup_are_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / '.npm').mkdir()
            (home / '.cache').mkdir()
            path = home / '.cache/pip'
            path.symlink_to('/elsewhere')
            self.assertTrue(module.run(home, True))
            self.assertEqual(str(path.readlink()), '/elsewhere')
            path.unlink()
            path.symlink_to(module.LINKS['.cache/pip'])
            (home / '.cache/pip.external-ssd-link').touch()
            with self.assertRaises(RuntimeError):
                module.run(home, True)
            self.assertTrue(path.is_symlink())
