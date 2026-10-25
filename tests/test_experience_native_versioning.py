"""Real native hooks/signatures in disposable repositories, never this checkout."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core.experience import commit_guard, native_versioning, versioning
from workstation_core.experience.model import Context
from workstation_core.experience.read_service import ReadService
from workstation_core.paths import safe_path
from test_experience import git, synthetic_repository

ROOT = Path(__file__).resolve().parents[1]


class NativeCommitEnvironmentTests(unittest.TestCase):
    def test_graphical_default_uses_installed_native_dialog_without_changing_parent_environment(self):
        for display in ('DISPLAY', 'WAYLAND_DISPLAY'):
            with self.subTest(display=display), patch.dict(os.environ, {display: 'fixture-display'}, clear=True), \
                    patch.object(Path, 'is_file', return_value=True), patch.object(os, 'access', return_value=True):
                environment = native_versioning.commit_environment()
                self.assertEqual(environment['SSH_ASKPASS'], '/usr/libexec/seahorse/ssh-askpass')
                self.assertEqual(environment['SSH_ASKPASS_REQUIRE'], 'force')
                self.assertNotIn('SSH_ASKPASS', os.environ)
                self.assertNotIn('SSH_ASKPASS_REQUIRE', os.environ)

    def test_explicit_authentication_preferences_are_preserved(self):
        for preference in ({'SSH_ASKPASS': '/chosen/frontend'}, {'SSH_ASKPASS': ''}, {'SSH_ASKPASS_REQUIRE': 'never'}):
            with self.subTest(preference=preference), patch.dict(os.environ, dict(DISPLAY='fixture', **preference), clear=True), \
                    patch.object(Path, 'is_file', side_effect=AssertionError('Explicit preference must not probe a fallback')):
                environment = native_versioning.commit_environment()
                for key, value in preference.items():
                    self.assertEqual(environment[key], value)

    def test_headless_or_missing_frontend_does_not_install_or_force_a_dialog(self):
        for environment, exists, executable in (({}, True, True), ({'DISPLAY': 'fixture'}, False, True),
                                                 ({'DISPLAY': 'fixture'}, True, False)):
            with self.subTest(environment=environment, exists=exists, executable=executable), \
                    patch.dict(os.environ, environment, clear=True), patch.object(Path, 'is_file', return_value=exists), \
                    patch.object(os, 'access', return_value=executable), \
                    patch.object(subprocess, 'run', side_effect=AssertionError('Preparing an environment must not execute')):
                selected = native_versioning.commit_environment()
                self.assertNotIn('SSH_ASKPASS', selected)
                self.assertNotIn('SSH_ASKPASS_REQUIRE', selected)


def public_fixture_sources(root):
    """Tracked sources plus this feature's explicit public code, never all untracked."""
    names = set(filter(None, subprocess.check_output(['git', '-C', str(root), 'ls-files', '-z']).decode().split('\0')))
    feature = ['scripts/workstation_core/content_policy.py', 'scripts/workstation_core/package_selection.py',
               'scripts/workstation_core/package_preparation.py', 'scripts/workstation_core/package_transactions.py',
               'scripts/workstation_core/package_review.py', 'scripts/workstation_core/package_execution.py',
               'scripts/workstation_core/package_records.py', 'scripts/workstation_core/package_native_locks.py',
               'scripts/workstation_core/package_closure.py', 'scripts/workstation_core/package_history.py',
               'requirements/ui.in', 'requirements/ui.txt']
    safe_path(root, 'scripts/workstation_core/experience/fixture-scope-check')
    feature += [str(path.relative_to(root)) for path in (root / 'scripts/workstation_core/experience').glob('*.py')]
    names.update(name for name in feature if (root / name).is_file())
    return sorted(names)


class NativeVersioningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.security_python = ROOT / '.venv/security/bin/python'
        if not cls.security_python.is_file() or not shutil.which('gpg') or not shutil.which('gpgconf'):
            raise unittest.SkipTest('Native signature integration needs project security env, gpg and gpgconf')
        probe = subprocess.run([str(cls.security_python), '-I', '-c', 'import pre_commit,yaml'], capture_output=True)
        if probe.returncode:
            raise unittest.SkipTest('Install requirements/security.txt in the project security env')
        import security_setup
        try:
            security_setup.checked_binary('gitleaks')
        except ValueError:
            raise unittest.SkipTest('Pinned native scanner unavailable; terminal CI prepares it explicitly') from None
        cls.temp = tempfile.TemporaryDirectory(prefix='sysworkspace-git-integration-')
        cls.addClassCleanup(cls.temp.cleanup)
        cls.base = Path(cls.temp.name)
        cls.gpg_home = cls.base / 'gnupg'
        cls.gpg_home.mkdir(mode=0o700)
        cls.env = dict(os.environ, GNUPGHOME=str(cls.gpg_home), PRE_COMMIT_HOME=str(cls.base / 'pre-commit-cache'))
        cls.addClassCleanup(lambda: subprocess.run(['gpgconf', '--homedir', str(cls.gpg_home), '--kill', 'gpg-agent'],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10))
        # Disposable authentication fixture. The user's YubiKey/keyrings remain untouched.
        subprocess.run(['gpg', '--batch', '--pinentry-mode', 'loopback', '--passphrase', '',
                        '--quick-generate-key', 'Sysworkspace Fixture <fixture@example.invalid>', 'ed25519', 'sign', '0'],
                       env=cls.env, capture_output=True, check=True, timeout=30)
        listing = subprocess.check_output(['gpg', '--batch', '--with-colons', '--list-secret-keys'], env=cls.env,
                                          stderr=subprocess.DEVNULL).decode()
        cls.signing_key = next(row.split(':')[9] for row in listing.splitlines() if row.startswith('fpr:'))
        cls.template = cls.base / 'template'
        cls.template.mkdir()
        copied = []
        for name in public_fixture_sources(ROOT):
            source = safe_path(ROOT, name)
            if not source.exists():
                continue
            if source.is_symlink() or name.split('/')[0] in ('.git', 'local', '.venv', '.cache'):
                raise ValueError('Fixture only accepts public regular repository sources')
            destination = cls.template / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            copied.append(name)
        import security_setup
        leak_check = subprocess.run([security_setup.checked_binary('gitleaks'), 'dir', str(cls.template),
            '--no-banner', '--redact=100', '--no-color', '--ignore-gitleaks-allow', '--config', str(ROOT / '.gitleaks.toml')],
            capture_output=True, timeout=30)
        if leak_check.returncode:
            raise ValueError('Public fixture source check refused before any Git object was created; values omitted')
        cls.baseline = synthetic_repository(cls.template, copied)

    def setUp(self):
        self.workspace = Path(tempfile.mkdtemp(prefix='case-', dir=self.base))
        self.addCleanup(shutil.rmtree, self.workspace)
        self.root = self.workspace / 'repo'
        subprocess.run(['git', 'clone', '--quiet', '--no-hardlinks', str(self.template), str(self.root)],
                       env=self.env, capture_output=True, check=True)
        for key, value in (('user.name', 'Fixture'), ('user.email', 'fixture@example.invalid'),
                           ('commit.gpgsign', 'true'), ('user.signingkey', self.signing_key), ('gpg.format', 'openpgp')):
            git(self.root, 'config', '--local', key, value)
        # Execute the real project security environment without copying environments,
        # installing global dependencies or pointing the user's checkout elsewhere.
        wrapper = self.root / '.venv/security/bin/python'
        wrapper.parent.mkdir(parents=True)
        wrapper.write_text('#!/bin/sh\nexec ' + shlex.quote(str(self.security_python)) + ' "$@"\n')
        wrapper.chmod(0o700)
        scanner = self.root / '.cache/security-bin/gitleaks'
        scanner.parent.mkdir(parents=True)
        import security_setup
        binary = Path(security_setup.checked_binary('gitleaks'))
        shutil.copy2(binary, scanner)
        subprocess.run([str(self.security_python), '-I', '-m', 'pre_commit', 'install', '--hook-type', 'pre-commit'],
                       cwd=self.root, env=self.env, capture_output=True, check=True)
        self.home = self.workspace / 'account'
        self.home.mkdir()
        self.identifier = 'home:.config/kitty/kitty.conf'
        self.relative = 'domains/desktop/home/.config/kitty/kitty.conf'
        self.source = self.root / self.relative
        self.source.write_text(self.source.read_text() + '# reviewed fixture preference\n')
        self.service = ReadService(Context(self.root, self.home))
        self.environment = patch.dict(os.environ, self.env)
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def prepare(self):
        plan = versioning.prepare(self.service, self.identifier)
        if plan['metadata']['needed'] and plan['metadata']['supported'] and plan['metadata']['status'] == 'pending':
            versioning.prepare_metadata(self.service, self.identifier, plan['token'])
            plan = versioning.prepare(self.service, self.identifier)
        return plan

    def test_native_signed_focused_commit_preserves_unrelated_stage_and_worktree(self):
        (self.root / 'tracked').write_text('other staged work\n')
        git(self.root, 'add', '--', 'tracked')
        readme = self.root / 'README.md'
        readme.write_text(readme.read_text() + '\nOther session, still unstaged.\n')
        expected_readme = readme.read_bytes()
        staged = git(self.root, 'show', ':tracked')
        plan = versioning.prepare(self.service, self.identifier)
        self.assertEqual(plan['metadata']['status'], 'pending')
        self.assertTrue(native_versioning.readiness(self.root)['ready'])
        result = native_versioning.commit(self.service, self.identifier, plan['token'], 'Review fixture preference')
        self.assertEqual(result['status'], 'committed')
        self.assertTrue(result['verified'])
        self.assertTrue(result['unrelated_index_preserved'])
        self.assertFalse(result['push'])
        self.assertEqual(git(self.root, 'show', ':tracked'), staged)
        self.assertEqual(readme.read_bytes(), expected_readme)
        self.assertEqual(set(git(self.root, 'diff-tree', '--no-commit-id', '--name-only', '-r', self.baseline,
                             result['revision']).decode().splitlines()), set(plan['paths']))
        self.assertIn('tests/fixtures/reviewed-home-policy-changes.json', plan['paths'])
        git(self.root, 'verify-commit', result['revision'])
        # An intentional preference edit must keep the migration controls green,
        # rather than creating a signed commit which will fail the existing CI.
        proof = subprocess.run([str(self.security_python), '-I', '-m', 'unittest', 'discover', '-s', 'tests',
                                '-p', 'test_source_layout.py'], cwd=self.root, env=self.env,
                               capture_output=True, timeout=30)
        self.assertEqual(proof.returncode, 0, proof.stderr.decode())

    def test_application_adoption_uses_same_signed_native_guard_without_installing(self):
        from workstation_core.experience.applications import Applications
        observed = dict(package='btop', installed=True, manager='dnf-rpm',
            version='0:1.4.6-1.fc44.x86_64', repository='updates', reason='User')
        applications = Applications(self.service, observer=lambda name: observed)
        request = ('btop', 'permanent', 'desktop-base', 'exact', 'Consulta de recursos da estação')
        adoption = applications.evaluate(*request)
        result = applications.adopt(*request, adoption['token'])
        self.assertFalse(result['machine_changed'])
        readme = self.root / 'README.md'
        readme.write_text(readme.read_text() + '\nOther session staged.\n')
        git(self.root, 'add', '--', 'README.md')
        staged_readme = git(self.root, 'show', ':README.md')
        review = applications.version_review('btop')
        result = applications.commit('btop', review['token'], 'Declare reviewed global application')
        self.assertEqual(result['status'], 'committed', result)
        self.assertTrue(result['verified'])
        self.assertFalse(result['machine_changed'])
        self.assertEqual(result['paths'], ['manifests/packages.json'])
        self.assertEqual(git(self.root, 'show', ':README.md'), staged_readme)
        git(self.root, 'verify-commit', result['revision'])
        self.assertIn(b'reviewed fixture preference', self.source.read_bytes())

    def test_signature_failure_keeps_machine_changed_git_pending_and_controls_active(self):
        git(self.root, 'config', '--local', 'gpg.program', '/bin/false')
        (self.root / 'tracked').write_text('other staged work\n')
        git(self.root, 'add', '--', 'tracked')
        before = native_versioning.index_snapshot(self.root, [self.relative])
        plan = versioning.prepare(self.service, self.identifier)
        result = native_versioning.commit(self.service, self.identifier, plan['token'], 'Review failed signing fixture', machine_changed=True)
        self.assertEqual(result['status'], 'git-pending')
        self.assertTrue(result['machine_changed'])
        self.assertIn('Máquina alterada; registo Git pendente', result['message'])
        self.assertEqual(git(self.root, 'config', '--bool', 'commit.gpgsign').decode().strip(), 'true')
        self.assertTrue(native_versioning.git_path(self.root, 'hooks/pre-commit').is_file())
        self.assertEqual(git(self.root, 'rev-parse', 'HEAD').decode().strip(), self.baseline)
        self.assertEqual(native_versioning.index_snapshot(self.root, [self.relative]), before)

    def test_change_after_last_frontend_check_is_refused_by_native_hook(self):
        plan = self.prepare()
        original = subprocess.run
        mutated = False
        def race(argv, *args, **kwargs):
            nonlocal mutated
            if 'commit' in argv and argv[0] == 'git' and not mutated:
                mutated = True
                self.source.write_text(self.source.read_text() + '# concurrent edit must not be committed\n')
            return original(argv, *args, **kwargs)
        with patch('subprocess.run', side_effect=race):
            result = native_versioning.commit(self.service, self.identifier, plan['token'], 'Review raced fixture')
        self.assertTrue(mutated)
        self.assertEqual(result['status'], 'git-pending')
        self.assertIn('concurrent edit', self.source.read_text())
        self.assertEqual(git(self.root, 'rev-parse', 'HEAD').decode().strip(), self.baseline)

    def test_dirty_control_or_missing_native_hook_refuses_before_creating_commit(self):
        plan = self.prepare()
        hook = native_versioning.git_path(self.root, 'hooks/pre-commit')
        hook.unlink()  # Only this disposable negative fixture, never the real hook.
        with self.assertRaisesRegex(ValueError, 'Falta o hook'):
            native_versioning.commit(self.service, self.identifier, plan['token'], 'Review missing hook fixture')
        self.assertEqual(git(self.root, 'rev-parse', 'HEAD').decode().strip(), self.baseline)

    def test_staged_proposal_is_not_replaced_without_specific_review(self):
        original = self.source.read_text()
        self.source.write_text(original + '# another staged proposal\n')
        git(self.root, 'add', '--', self.relative)
        self.source.write_text(original)
        staged = git(self.root, 'show', ':' + self.relative)
        plan = self.prepare()
        self.assertTrue(plan['index_conflict'])
        with self.assertRaisesRegex(ValueError, 'staged diferente'):
            native_versioning.commit(self.service, self.identifier, plan['token'], 'Review competing proposal')
        self.assertEqual(git(self.root, 'show', ':' + self.relative), staged)

    def test_explicitly_reviewed_staged_replacement_still_commits_only_selected_files(self):
        desired = self.source.read_text()
        self.source.write_text(desired + '# staged alternative\n')
        git(self.root, 'add', '--', self.relative)
        self.source.write_text(desired)
        (self.root / 'tracked').write_text('unrelated staged work\n')
        git(self.root, 'add', '--', 'tracked')
        unrelated = git(self.root, 'show', ':tracked')
        plan = self.prepare()
        self.assertTrue(plan['index_conflict'])
        result = native_versioning.commit(self.service, self.identifier, plan['token'], 'Review selected replacement',
                                          acknowledge_index=True)
        self.assertTrue(result['verified'])
        self.assertEqual(git(self.root, 'show', result['revision'] + ':' + self.relative).decode(), desired)
        self.assertEqual(git(self.root, 'show', ':tracked'), unrelated)


class CommitGuardContractTests(unittest.TestCase):
    def test_untracked_personal_files_are_never_added_to_the_native_git_fixture(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            synthetic_repository(root)
            private = root / 'untracked-personal.txt'
            private.write_text('private fixture content')
            selected = public_fixture_sources(root)
            self.assertIn('tracked', selected)
            self.assertNotIn(private.name, selected)

    def test_private_plan_rejects_links_and_malformed_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / 'plan.json'
            data = dict(schema=1, root=str(root), head='a' * 40, nonce='b' * 64,
                        files=[dict(path='safe/source', mode='100644', sha256='c' * 64)])
            path.write_text(json.dumps(data))
            path.chmod(0o600)
            self.assertEqual(commit_guard.read_plan(path), data)
            data['files'][0]['path'] = '../private'
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                commit_guard.read_plan(path)
            link = root / 'link'
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                commit_guard.read_plan(link)

    def test_ordinary_gate_has_no_receipt_or_git_activity(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(commit_guard, 'native_git') as probe:
            self.assertIsNone(commit_guard.verify_environment())
        probe.assert_not_called()
