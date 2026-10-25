"""Native Git migration rehearsal, only disposable repositories and worktrees."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from test_experience import git, synthetic_repository


def commit_fixture(root, parent, message):
    # Synthetic Git objects only, never a real task commit or signing override.
    tree = git(root, 'write-tree').decode().strip()
    raw = (f'tree {tree}\nparent {parent}\nauthor Fixture <fixture@example.invalid> 2 +0000\n'
           f'committer Fixture <fixture@example.invalid> 2 +0000\n\n{message}\n').encode()
    revision = git(root, 'hash-object', '-t', 'commit', '-w', '--stdin', input=raw).decode().strip()
    git(root, 'update-ref', 'HEAD', revision)
    return revision


class CheckoutAdoptionTests(unittest.TestCase):
    def test_exact_staged_migration_becomes_clean_at_recorded_commit_then_release_without_force(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            canonical, task = base / 'canonical', base / 'task'
            canonical.mkdir()
            (canonical / 'migration').write_text('before\n')
            parent = synthetic_repository(canonical, ['migration'])
            git(canonical, 'worktree', 'add', '-b', 'ux/fixture', str(task), parent)
            for root in (canonical, task):
                (root / 'migration').write_text('reviewed migration\n')
                git(root, 'add', '--', 'migration')
            before_index = git(canonical, 'ls-files', '--stage', '-z')
            migration = commit_fixture(task, parent, 'Record reviewed migration')
            (task / 'entry').write_text('reviewed UI\n')
            git(task, 'add', '--', 'entry')
            release = commit_fixture(task, migration, 'UI fixture release')
            (canonical / 'personal').write_text('untouched\n')
            self.assertEqual(git(canonical, 'ls-files', '--stage', '-z'), before_index)
            # Native checkout recognizes the exact previously staged tree.
            git(canonical, 'checkout', '--detach', migration)
            self.assertEqual(git(canonical, 'diff', '--cached', '--name-only'), b'')
            git(canonical, 'switch', '-c', 'delivery/fixture-ui', release)
            self.assertEqual((canonical / 'entry').read_text(), 'reviewed UI\n')
            self.assertEqual((canonical / 'personal').read_text(), 'untouched\n')
            self.assertEqual(git(task, 'rev-parse', 'HEAD').decode().strip(), release)
            # Rollback is another normal checkout; private/untracked data remains.
            git(canonical, 'checkout', '--detach', migration)
            self.assertFalse((canonical / 'entry').exists())
            self.assertEqual((canonical / 'migration').read_text(), 'reviewed migration\n')
            self.assertEqual((canonical / 'personal').read_text(), 'untouched\n')

    def test_concurrent_canonical_edit_blocks_transition_and_remains_intact(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            canonical, task = base / 'canonical', base / 'task'
            canonical.mkdir()
            (canonical / 'migration').write_text('before\n')
            parent = synthetic_repository(canonical, ['migration'])
            git(canonical, 'worktree', 'add', '-b', 'ux/fixture', str(task), parent)
            for root in (canonical, task):
                (root / 'migration').write_text('reviewed migration\n')
                git(root, 'add', '--', 'migration')
            migration = commit_fixture(task, parent, 'Record reviewed migration')
            (canonical / 'migration').write_text('another session\n')
            before_index = git(canonical, 'ls-files', '--stage', '-z')
            git(canonical, 'checkout', '--detach', migration)
            # Staged proposal was recorded, but the new worktree edit survives.
            self.assertTrue(git(canonical, 'diff', '--name-only'))
            self.assertEqual((canonical / 'migration').read_text(), 'another session\n')
            self.assertEqual(git(canonical, 'ls-files', '--stage', '-z'), before_index)
            # Adoption's clean-checkout precondition must stop here, without reset.
            self.assertNotEqual(git(canonical, 'status', '--porcelain', '--untracked-files=no'), b'')
