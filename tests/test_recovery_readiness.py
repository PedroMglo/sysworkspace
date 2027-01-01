import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from workstation_core import recovery_readiness  # noqa: E402

ENV = dict(os.environ, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@example.invalid', GIT_COMMITTER_NAME='t',
           GIT_COMMITTER_EMAIL='t@example.invalid', GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1')


def git(cwd, *args):
    return subprocess.run(['git', '-C', str(cwd), *args], env=ENV, check=True, capture_output=True, text=True).stdout


class RecoveryReadinessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        base = Path(self.temp.name)
        self.repo, self.home, remote = base / 'repo', base / 'home', base / 'remote.git'
        self.home.mkdir()
        git(base, 'init', '-q', '--bare', '-b', 'main', str(remote))
        git(base, 'init', '-q', '-b', 'main', str(self.repo))
        files = [dict(target=f'.config/{name}', source=f'domains/test/home/.config/{name}', mode='0o644', capture=True)
                 for name in ('published', 'local', 'lost', 'absent', 'mode')]
        self.write('manifests/files.json', json.dumps(dict(schema=1, files=files, symlinks=[])))
        for name in ('published', 'local', 'lost', 'absent', 'mode'):
            self.write(f'domains/test/home/.config/{name}', f'{name}=1\n')
        git(self.repo, 'add', '.')
        git(self.repo, 'commit', '-q', '--no-gpg-sign', '-m', 'base')
        git(self.repo, 'remote', 'add', 'origin', str(remote))
        git(self.repo, 'push', '-q', 'origin', 'main')
        git(self.repo, 'remote', 'set-head', 'origin', 'main')
        # Live HOME: one published, one only in the unpushed checkout, one in no source.
        for name, text in (('published', 'published=1\n'), ('local', 'local=2\n'), ('lost', 'lost=edited\n'),
                           ('mode', 'mode=1\n')):
            path = self.home / '.config' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
            path.chmod(0o644)
        (self.home / '.config/mode').chmod(0o600)
        self.write('domains/test/home/.config/local', 'local=2\n')
        git(self.repo, 'commit', '-q', '--no-gpg-sign', '-am', 'local only')
        git(self.repo, 'branch', 'side')

    def tearDown(self):
        self.temp.cleanup()

    def write(self, relative, text):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def test_classifies_what_a_reinstall_from_the_remote_would_recover(self):
        report = recovery_readiness.collect(self.repo, self.home)
        states = {row['target']: row['state'] for row in report['home']}
        self.assertEqual(states, {'.config/published': 'published', '.config/local': 'checkout-only',
                                  '.config/lost': 'unrecorded', '.config/absent': 'absent', '.config/mode': 'mode-only'})
        self.assertEqual(report['checkout']['published_ref'], 'origin/main')
        self.assertEqual((report['checkout']['behind_published'], report['checkout']['unpublished_commits']), (0, 1))
        self.assertEqual(report['unpublished_branches'], [dict(branch='main', unpublished_commits=1),
                                                          dict(branch='side', unpublished_commits=1)])
        self.assertEqual(report['summary']['verdict'], 'at-risk')
        self.assertTrue(report['summary']['complete'])
        self.assertNotIn('lost=edited', json.dumps(report))

    def test_published_state_is_clean_and_read_only(self):
        git(self.repo, 'push', '-q', 'origin', 'main')
        git(self.repo, 'branch', '-q', '-D', 'side')
        (self.home / '.config/lost').write_text('lost=1\n')
        (self.home / '.config/mode').chmod(0o644)
        before = git(self.repo, 'status', '--porcelain', '--ignored')
        report = recovery_readiness.collect(self.repo, self.home)
        self.assertEqual(report['summary']['risks'], [])
        self.assertEqual(report['summary']['verdict'], 'published')
        self.assertEqual(git(self.repo, 'status', '--porcelain', '--ignored'), before)
        self.assertFalse((self.home / '.config/absent').exists())

    def test_local_unpublished_commit_cannot_be_called_published(self):
        with self.assertRaisesRegex(ValueError, 'not proven published'):
            recovery_readiness.collect(self.repo, self.home, ref='HEAD')
        git(self.repo, 'push', '-q', 'origin', 'main')
        report = recovery_readiness.collect(self.repo, self.home, ref='HEAD')
        self.assertEqual(report['publication_evidence'], 'local-remote-tracking-refs-only')
        self.assertEqual(report['full_recovery'], 'not-assessed')

    def test_missing_published_ref_is_reported_not_guessed(self):
        with self.assertRaisesRegex(ValueError, 'git fetch'):
            recovery_readiness.collect(self.repo, self.home, ref='origin/missing')


if __name__ == '__main__':
    unittest.main()
