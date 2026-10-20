"""A rebuild must export reviewed Git sources without mounting host/private state."""
import contextlib
import importlib.util
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('fedora_rebuild', ROOT / 'automation/testing/fedora_rebuild.py')
rebuild = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rebuild)


class FedoraRebuildTests(unittest.TestCase):
    def test_default_only_plans_and_sandbox_has_no_host_mounts_network_or_privileges(self):
        with patch.object(rebuild, 'execute', side_effect=AssertionError('No commands in plan')), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rebuild.main(['--build']), 0)
        command = rebuild.create_command(rebuild.environment(), 'test')
        for flag in ('--read-only', '--network=none', '--http-proxy=false', '--user=1000:1000', '--cap-drop=all', '--security-opt=no-new-privileges'):
            self.assertIn(flag, command)
        self.assertFalse(any(x.startswith(('--volume', '--mount', '--privileged', '--device', '--pid=host')) for x in command))

    def test_export_contains_only_index_and_rejects_symlinks(self):
        with tempfile.TemporaryDirectory() as temp:
            root, exported = Path(temp) / 'repo', Path(temp) / 'export'
            root.mkdir()
            exported.mkdir()
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            (root / '.gitignore').write_text('local/\n')
            (root / 'source.py').write_text('print("reviewed")\n')
            (root / 'local').mkdir()
            (root / 'local/private').write_text('PRIVATE')
            subprocess.run(['git', 'add', '.gitignore', 'source.py'], cwd=root, check=True)
            tree = rebuild.export_index(root, exported)
            self.assertEqual(len(tree), 40)
            self.assertEqual((exported / 'source.py').read_text(), 'print("reviewed")\n')
            self.assertFalse((exported / 'local').exists())
            self.assertFalse((exported / '.git').exists())
            (root / 'link').symlink_to(root / 'local/private')
            subprocess.run(['git', 'add', 'link'], cwd=root, check=True)
            with self.assertRaisesRegex(ValueError, 'symlinks'):
                rebuild.export_index(root, Path(temp) / 'refused')

    def test_unstaged_changes_cannot_be_tested_as_if_they_were_the_index(self):
        with patch.object(rebuild, 'execute', return_value='changed.py\n'), self.assertRaisesRegex(ValueError, 'differs from index'):
            rebuild.export_index(ROOT, Path('/never-created'))
