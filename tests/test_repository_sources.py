"""Component repository/key seeds remain opt-in and use the existing root journal."""
import base64
import copy
import io
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import packages
import system_root as sr
from workstation_core import repository_bootstrap as bootstrap, repository_sources


class Crash(BaseException):
    pass


class RepositorySourceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.directories = {k: 'domains/packages/' + v for k, v in (
            ('repositories', 'repos'), ('optional_repositories', 'optional-repos'), ('keys', 'keys'))}
        for directory in self.directories.values():
            (self.root / directory).mkdir(parents=True)
        (self.root / 'manifests').mkdir()
        (self.root / 'manifests/assets.json').write_text('[]')
        self.repo = self.write('domains/development/files/etc/yum.repos.d/app.repo', b'[app]\ngpgcheck=1\n')
        self.key = self.write('domains/development/files/etc/pki/rpm-gpg/APP-PUBLIC-KEY', b'public fixture key\n')
        self.manifest = dict(sources=self.directories, installed=[], manual_packages=[], grupos={
            'base': dict(omissao=True, pacotes=['base-package']),
            'app': dict(omissao=False, manual=True, pacotes=['app-package'], repos=['app.repo'])},
            repository_sources={'app.repo': dict(source=str(self.repo.relative_to(self.root)),
                keys={'APP-PUBLIC-KEY': str(self.key.relative_to(self.root))})})
        self.calls = []
        self.env = sr.Env(self.root / 'guest', run=self.run_command,
                          ids=lambda owner: (os.getuid(), os.getgid()), out=io.StringIO())

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def run_command(self, argv, **kwargs):
        self.calls.append(argv)
        if argv[0] in ('rpm', 'rpmkeys', 'dnf', 'gpg', 'gpgv', 'systemctl'):
            raise AssertionError('No package, key-import or service action')
        return SimpleNamespace(returncode=0, stdout='', stderr='')

    def plan(self, groups, manifest=None):
        with patch.object(packages, 'ROOT', self.root), patch.object(packages.subprocess, 'run',
                side_effect=AssertionError('Offline plan only')):
            return packages.plan(manifest or self.manifest, groups, False)[0]

    def payload(self):
        commands = [c for c in self.plan(['app']) if c[1] == 'install']
        return bootstrap.transaction(self.root, commands)

    def test_default_and_all_nonmanual_plans_never_add_optional_repo_key_or_package(self):
        for groups in (packages.select(self.manifest, [], False), packages.select(self.manifest, [], True)):
            plan = self.plan(groups)
            self.assertFalse(any(c[1] == 'install' for c in plan))
            self.assertNotIn('app-package', plan[-1])
        plan = self.plan(packages.select(self.manifest, ['app'], False))
        self.assertEqual([c[-1] for c in plan if c[1] == 'install'],
                         ['/etc/pki/rpm-gpg/APP-PUBLIC-KEY', '/etc/yum.repos.d/app.repo'])
        self.assertIn('app-package', plan[-1])
        self.assertIn('base-package', plan[-1])  # The established --grupo additive contract remains.

    def test_same_key_source_can_be_shared_but_is_deployed_only_once(self):
        other = self.write('domains/development/files/etc/yum.repos.d/other.repo', b'[other]\ngpgcheck=1\n')
        manifest = copy.deepcopy(self.manifest)
        manifest['grupos']['app']['repos'].append('other.repo')
        manifest['repository_sources']['other.repo'] = dict(source=str(other.relative_to(self.root)),
            keys=dict(manifest['repository_sources']['app.repo']['keys']))
        commands = self.plan(['app'], manifest)
        self.assertEqual(sum(c[-1] == '/etc/pki/rpm-gpg/APP-PUBLIC-KEY' for c in commands), 1)

    def test_shadow_sources_or_conflicting_key_definitions_are_rejected_before_planning(self):
        for relative in ('domains/packages/optional-repos/app.repo', 'domains/packages/repos/app.repo',
                         'domains/packages/keys/APP-PUBLIC-KEY'):
            path = self.write(relative, b'conflicting source')
            with self.subTest(relative=relative), self.assertRaises(ValueError):
                self.plan(['base'])
            path.unlink()
        manifest = copy.deepcopy(self.manifest)
        other = self.write('domains/development/files/etc/yum.repos.d/other.repo', b'[other]\n')
        key = self.write('domains/other/files/APP-PUBLIC-KEY', b'other public key')
        manifest['grupos']['app']['repos'].append('other.repo')
        manifest['repository_sources']['other.repo'] = dict(source=str(other.relative_to(self.root)),
            keys={'APP-PUBLIC-KEY': str(key.relative_to(self.root))})
        with self.assertRaises(ValueError):
            self.plan(['base'], manifest)

    def test_unsafe_source_links_types_and_oversize_inputs_are_not_read(self):
        secret = self.write('private', b'PRIVATE_VALUE')
        self.key.unlink()
        self.key.symlink_to(secret)
        with self.assertRaises(ValueError):
            self.plan(['base'])
        self.key.unlink()
        os.mkfifo(self.key)
        with self.assertRaises(ValueError):
            self.plan(['base'])
        self.key.unlink()
        self.key.write_bytes(b'x' * (bootstrap.LIMIT + 1))
        with self.assertRaises(ValueError):
            self.plan(['base'])
        self.assertEqual(secret.read_bytes(), b'PRIVATE_VALUE')

    def test_invalid_metadata_or_missing_owner_group_fails_closed(self):
        variants = []
        for value in ('../app.repo', '/etc/app.repo', None, True):
            m = copy.deepcopy(self.manifest)
            m['repository_sources']['app.repo']['source'] = value
            variants.append(m)
        m = copy.deepcopy(self.manifest)
        m['grupos']['app'].pop('repos')
        variants.append(m)
        m = copy.deepcopy(self.manifest)
        m['repository_sources']['app.repo']['keys'] = []
        variants.append(m)
        for manifest in variants:
            with self.subTest(manifest=manifest), self.assertRaises(ValueError):
                self.plan(['base'], manifest)

    def test_legacy_manifest_without_component_sources_preserves_directory_behavior(self):
        manifest = copy.deepcopy(self.manifest)
        manifest.pop('repository_sources')
        source = self.write('domains/packages/optional-repos/app.repo', b'[legacy]\ngpgcheck=1\n')
        plan = self.plan(['app'], manifest)
        self.assertEqual([c[-2] for c in plan if c[1] == 'install'], [str(source)])
        self.assertEqual(repository_sources.declarations(self.root, manifest), {})

    def test_file_only_apply_backup_rollback_and_interrupted_recovery_use_shared_engine(self):
        payload = self.payload()
        self.assertEqual(payload['version'], 3)
        self.assertEqual(payload['actions'], [])
        self.assertTrue(all(f['install_policy'] == 'create-or-verify' for f in payload['files']))
        self.assertEqual(sr.apply(self.env, payload), 0)
        first = sr.last(self.env)
        for entry in payload['files']:
            self.assertEqual(self.env.p(entry['path']).read_bytes(), base64.b64decode(entry['content_b64']))
        self.assertEqual(sr.rollback(self.env, first['dir']), 0)
        self.assertTrue(all(not self.env.p(f['path']).exists() for f in payload['files']))
        with patch.object(sr.Transaction, 'apply_actions', side_effect=Crash), self.assertRaises(Crash):
            sr.apply(self.env, payload)
        self.assertEqual(sr.recover(self.env), 0)
        self.assertTrue(all(not self.env.p(f['path']).exists() for f in payload['files']))

    def test_foreign_existing_file_blocks_before_any_key_or_journal_is_written(self):
        target = self.env.p('/etc/yum.repos.d/app.repo')
        target.parent.mkdir(parents=True)
        target.write_bytes(b'FOREIGN_PRIVATE_VALUE')
        with self.assertRaises(sr.StepError):
            sr.apply(self.env, self.payload())
        self.assertEqual(target.read_bytes(), b'FOREIGN_PRIVATE_VALUE')
        self.assertFalse(self.env.p('/etc/pki/rpm-gpg/APP-PUBLIC-KEY').exists())
        self.assertFalse(self.env.p(sr.BACKUPS).exists())


if __name__ == '__main__':
    unittest.main()
