"""Repository bootstrap shares root journals without claiming vendor updates."""
import base64
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import packages
import system_root as sr
from workstation_core import repository_bootstrap as bootstrap
from workstation_core import catalog
from workstation_core import drift
import workstation as ws
from test_system_root import Crash, R, Runner, entry


class RepositoryBootstrapTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.run = Runner()
        self.env = sr.Env(self.root, run=self.run, ids=lambda owner: (os.getuid(), os.getgid()), out=io.StringIO())
        self.path = '/etc/yum.repos.d/example.repo'
        self.target = self.env.p(self.path)
        self.target.parent.mkdir(parents=True)
        self.data = b'[example]\nbaseurl=https://example.invalid/repo\ngpgcheck=1\n'

    def payload(self, paths=None):
        files = [dict(entry(p, self.data), install_policy='create-or-verify') for p in (paths or [self.path])]
        return dict(version=3, user='fixture', groups=['package-repositories'], files=files, actions=[])

    def journal(self):
        return sr.Transaction.load(self.env, self.env.p(sr.last(self.env)['dir']))

    def source_command(self):
        p = self.root / 'domains/packages/repos/example.repo'
        p.parent.mkdir(parents=True)
        p.write_bytes(self.data)
        return ['sudo', 'install', '-m', '0644', str(p), self.path]

    def key_fixture(self):
        path = '/etc/pki/rpm-gpg/PUBLIC-ALIAS'
        alias = self.env.p(path)
        alias.parent.mkdir(parents=True, exist_ok=True)
        canonical = alias.parent / 'PUBLIC-CANONICAL'
        canonical.write_bytes(self.data)
        canonical.chmod(0o644)
        alias.symlink_to(canonical.name)
        payload = self.payload([path])
        payload['files'][0]['existing_key_link'] = canonical.name
        return payload, alias, canonical

    def test_adapter_reads_only_reviewed_sources_and_preserves_plan_python_api(self):
        command = self.source_command()
        with patch.object(bootstrap.subprocess, 'run', side_effect=AssertionError('offline preview')):
            payload = bootstrap.transaction(self.root, [command])
            with contextlib.redirect_stdout(io.StringIO()) as output:
                bootstrap.describe(payload)
        self.assertEqual(payload['version'], 3)
        self.assertEqual(payload['actions'], [])
        row = payload['files'][0]
        self.assertEqual(base64.b64decode(row['content_b64']), self.data)
        self.assertEqual(row['install_policy'], 'create-or-verify')
        self.assertIn('does not inspect targets', output.getvalue())
        commands, _ = packages.plan(packages.load(), ['desktop-base', 'rede'], False)
        self.assertTrue(any(cmd[:4] == ['sudo', 'install', '-m', '0644'] for cmd in commands))

    def test_adapter_refuses_unsafe_sources_destinations_duplicates_and_bounds(self):
        command = self.source_command()
        for changed in [command[:-1] + ['/etc/passwd'], command[:3] + ['0777'] + command[4:],
                        command[:-1] + ['/etc/yum.repos.d/../private.repo']]:
            with self.subTest(command=changed), self.assertRaises(ValueError):
                bootstrap.transaction(self.root, [changed])
        with self.assertRaises(ValueError):
            bootstrap.transaction(self.root, [command, command])
        p = Path(command[-2])
        private = self.root / 'private'
        private.write_bytes(b'PRIVATE_FIXTURE')
        p.unlink()
        p.symlink_to(private)
        with self.assertRaises(ValueError):
            bootstrap.transaction(self.root, [command])
        p.unlink()
        os.mkfifo(p)
        with self.assertRaises(ValueError):
            bootstrap.transaction(self.root, [command])
        p.unlink()
        p.write_bytes(b'x' * (bootstrap.LIMIT + 1))
        with self.assertRaises(ValueError):
            bootstrap.transaction(self.root, [command])
        self.assertEqual(private.read_bytes(), b'PRIVATE_FIXTURE')

    def test_creates_missing_files_and_recovers_using_shared_journal_without_actions(self):
        payload = self.payload([self.path, '/etc/pki/rpm-gpg/EXAMPLE-key'])
        self.assertEqual(sr.apply(self.env, payload), 0)
        first = self.journal()
        self.assertEqual(first.j['version'], 3)
        for item in payload['files']:
            target = self.env.p(item['path'])
            self.assertEqual(target.read_bytes(), self.data)
            self.assertEqual(target.stat().st_mode & 0o777, 0o644)
        self.assertFalse(self.run.ran('systemctl', 'daemon-reload'))
        self.assertFalse(self.run.ran('systemctl', 'restart'))
        self.assertEqual(sr.apply(self.env, payload), 0)
        self.assertEqual(self.journal().changed(), [])
        self.assertEqual(sr.rollback(self.env, '/' + str(first.dir.relative_to(self.root))), 0)
        self.assertFalse(self.target.exists())
        self.assertFalse(self.env.p('/etc/pki/rpm-gpg/EXAMPLE-key').exists())

    def test_catalog_exposes_bootstrap_and_recovery_without_claiming_vendor_history(self):
        with patch.object(packages.subprocess, 'run', side_effect=AssertionError('offline catalog')):
            resource = catalog.resolve(catalog.build(), 'repository:protonvpn-stable.repo')
        self.assertEqual(resource['manager'], 'packages')
        self.assertEqual(resource['transaction_manager'], 'system')
        self.assertEqual(resource['install_policy'], bootstrap.POLICY)
        self.assertIn('bootstrap-and-verification', resource['management_scope'])
        self.assertEqual(resource['observed'], 'unknown')
        self.assertNotIn('origin_owner', resource)

    def test_existing_identical_file_preserves_inode_and_has_no_publication(self):
        self.target.write_bytes(self.data)
        self.target.chmod(0o644)
        inode = self.target.stat().st_ino
        self.assertEqual(sr.apply(self.env, self.payload()), 0)
        self.assertEqual(self.target.stat().st_ino, inode)
        record = self.journal().j['files'][0]
        self.assertEqual(record['status'], 'unchanged')
        self.assertNotIn('publication', record)
        self.assertFalse(self.run.ran('restorecon'))

    def test_reviewed_public_key_sibling_alias_is_verified_without_replacement(self):
        payload, alias, canonical = self.key_fixture()
        before = (alias.lstat().st_ino, canonical.stat().st_ino)
        self.assertEqual(sr.apply(self.env, payload), 0)
        self.assertEqual((alias.lstat().st_ino, canonical.stat().st_ino), before)
        self.assertEqual(self.journal().changed(), [])
        state = self.journal().j['files'][0]['before']
        self.assertEqual(state['type'], 'symlink')
        self.assertEqual(state['key_target']['sha256'], payload['files'][0]['sha256'])
        self.assertFalse(self.run.ran('restorecon'))
        self.assertEqual(sr.rollback(self.env), 0)
        self.assertTrue(alias.is_symlink())

    def test_key_alias_metadata_never_creates_a_link_when_target_is_absent(self):
        path = '/etc/pki/rpm-gpg/PUBLIC-ALIAS'
        payload = self.payload([path])
        payload['files'][0]['existing_key_link'] = 'PUBLIC-CANONICAL'
        self.assertEqual(sr.apply(self.env, payload), 0)
        self.assertFalse(self.env.p(path).is_symlink())
        self.assertEqual(self.env.p(path).read_bytes(), self.data)
        self.assertFalse(self.env.p('/etc/pki/rpm-gpg/PUBLIC-CANONICAL').exists())

    def test_public_alias_rejects_chains_unexpected_links_bad_metadata_and_different_key(self):
        private = self.root / 'private'
        private.write_bytes(b'PRIVATE_FIXTURE')
        for kind in ('unexpected-link', 'chain', 'mode', 'writable-parent', 'content'):
            payload, alias, canonical = self.key_fixture()
            if kind == 'unexpected-link':
                alias.unlink()
                alias.symlink_to(private)
            elif kind == 'chain':
                canonical.unlink()
                canonical.symlink_to(private)
            elif kind == 'mode':
                canonical.chmod(0o600)
            elif kind == 'writable-parent':
                canonical.parent.chmod(0o777)
            else:
                canonical.write_bytes(b'different public key')
            original_open = os.open
            def guarded(path, *args, **kwargs):
                if Path(path) == private or (Path(path) == canonical and kind != 'content'):
                    raise AssertionError('Untrusted key bytes must not be opened')
                return original_open(path, *args, **kwargs)
            with self.subTest(kind=kind), patch.object(sr.os, 'open', guarded), self.assertRaises(sr.StepError):
                sr.apply(self.env, payload)
            self.assertFalse(self.env.p(sr.BACKUPS).exists())
            alias.unlink()
            canonical.unlink()
            canonical.parent.chmod(0o755)
        self.assertEqual(private.read_bytes(), b'PRIVATE_FIXTURE')

    def test_privileged_alias_contract_is_key_only_and_accepts_no_paths_or_self_links(self):
        for link in ('../private', '/etc/shadow', 'PUBLIC-ALIAS', None, 1):
            payload = self.payload(['/etc/pki/rpm-gpg/PUBLIC-ALIAS'])
            payload['files'][0]['existing_key_link'] = link
            with self.subTest(link=link), self.assertRaises(sr.StepError):
                sr.apply(self.env, payload)
        payload = self.payload()
        payload['files'][0]['existing_key_link'] = 'CANONICAL'
        with self.assertRaises(sr.StepError):
            sr.apply(self.env, payload)

    def test_alias_metadata_is_authoritative_in_package_manifest_and_validated_offline(self):
        manifest = packages.load()
        links = bootstrap.key_links(packages.ROOT, manifest)
        self.assertEqual(len(links), 2)
        for value in ([], {'missing': 'CANONICAL'}, {'ALIAS':'../private'}, {'ALIAS':'/etc/shadow'},
                      {'ALIAS':'ALIAS'}, {'ALIAS':'OTHER','OTHER':'ALIAS'}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                bootstrap.key_links(packages.ROOT, dict(manifest, repository_key_links=value))
        with self.assertRaises(ValueError):
            bootstrap.transaction(self.root, [], key_links=[])

    def test_drift_uses_the_same_read_only_public_alias_parser(self):
        payload, alias, _ = self.key_fixture()
        with patch.object(sr, 'Env', return_value=self.env):
            actual = drift.repository_state(payload['files'][0]['path'], 'PUBLIC-CANONICAL')
        self.assertEqual(actual['type'], 'symlink')
        self.assertEqual(actual['link'], 'PUBLIC-CANONICAL')
        self.assertEqual(actual['key_target']['sha256'], payload['files'][0]['sha256'])
        self.assertTrue(alias.is_symlink())

    def test_repository_comparison_ignores_only_trailing_blank_lines(self):
        self.target.write_bytes(self.data + b'\n\n')
        self.target.chmod(0o644)
        with patch.object(drift, 'safe_path', return_value=self.target):
            current = drift.repository_state(self.path)
        desired = dict(type='file', sha256=bootstrap.repository_content_hash(self.data),
                       mode=0o644, uid=current['uid'], gid=current['gid'])
        self.assertEqual(drift.file_difference(current, desired), [])

        self.target.write_bytes(self.data.replace(b'gpgcheck=1', b'gpgcheck=0') + b'\n\n')
        with patch.object(drift, 'safe_path', return_value=self.target):
            changed = drift.repository_state(self.path)
        self.assertEqual(drift.file_difference(changed, desired), ['content'])

        self.target.write_bytes(self.data + b'\n\n')
        with patch.object(drift, 'safe_path', return_value=self.target):
            non_repo = drift.repository_state('/etc/example.conf')
        self.assertEqual(non_repo['sha256'], hashlib.sha256(self.data + b'\n\n').hexdigest())

    def test_drift_preserves_alias_type_and_compares_canonical_content_without_false_type_drift(self):
        name = 'rpm-key:RPM-GPG-KEY-rpmfusion-free-fedora-44'
        resource = catalog.resolve(catalog.build(), name)
        current = dict(type='symlink', link=resource['existing_key_link'], mode=0o777, uid=0, gid=0,
                       key_target=dict(type='file', **resource['desired']))
        for matching in (True, False):
            if not matching:
                current['key_target']['sha256'] = '0' * 64
            with patch.object(drift, 'repository_state', return_value=current), patch.object(
                    ws.subprocess, 'run', side_effect=AssertionError('No native query')):
                rows = drift.collect(ws, self.root, 'portable', component=name)['resources']
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['status'], 'ok' if matching else 'drift')
            self.assertEqual(rows[0]['current']['type'], 'symlink')
            self.assertEqual(rows[0]['comparison_scope'], 'reviewed-public-key-alias')
            if not matching:
                self.assertEqual(rows[0]['difference_fields'], ['content'])

    def test_normal_v2_journals_keep_the_existing_write_and_backup_contract(self):
        self.target.write_bytes(b'original legacy configuration')
        self.target.chmod(0o600)
        payload = self.payload()
        payload['version'] = 2
        del payload['files'][0]['install_policy']
        self.assertEqual(sr.apply(self.env, payload), 0)
        journal = self.journal()
        self.assertEqual(journal.j['version'], 2)
        self.assertNotIn('install_policy', journal.j['files'][0])
        self.assertEqual(journal.backup_path(self.path).read_bytes(), b'original legacy configuration')
        self.assertEqual(sr.rollback(self.env), 0)
        self.assertEqual(self.target.read_bytes(), b'original legacy configuration')
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o600)

    def test_all_targets_are_validated_before_any_backup_or_publication(self):
        second = self.env.p('/etc/yum.repos.d/second.repo')
        second.write_bytes(b'local choice')
        for same_bytes_bad_mode in (False, True):
            second.write_bytes(self.data if same_bytes_bad_mode else b'local choice')
            second.chmod(0o600 if same_bytes_bad_mode else 0o644)
            with self.subTest(mode=oct(second.stat().st_mode)), self.assertRaises(sr.StepError):
                sr.apply(self.env, self.payload([self.path, '/etc/yum.repos.d/second.repo']))
            self.assertFalse(self.target.exists())
            self.assertFalse(self.env.p(sr.BACKUPS).exists())

    def test_privileged_reader_refuses_symlinks_fifo_large_files_and_external_parents(self):
        private = self.root / 'private'
        private.write_bytes(b'PRIVATE_FIXTURE')
        for kind in ('symlink', 'dangling', 'fifo', 'large', 'parent'):
            if os.path.lexists(self.target):
                self.target.unlink()
            if kind == 'symlink':
                self.target.symlink_to(private)
            elif kind == 'dangling':
                self.target.symlink_to(self.root / 'absent')
            elif kind == 'fifo':
                os.mkfifo(self.target)
            elif kind == 'large':
                self.target.write_bytes(b'x' * (sr.BOOTSTRAP_LIMIT + 1))
            else:
                outside = self.root / 'outside'
                outside.mkdir()
                self.target.parent.rmdir()
                self.target.parent.symlink_to(outside, target_is_directory=True)
            with self.subTest(kind=kind), self.assertRaises(sr.StepError):
                sr.apply(self.env, self.payload())
            self.assertFalse(self.env.p(sr.BACKUPS).exists())
        self.assertEqual(private.read_bytes(), b'PRIVATE_FIXTURE')

    def test_bootstrap_contract_cannot_change_other_paths_metadata_or_execute_actions(self):
        variants = []
        for change in [dict(install_policy='replace'), dict(path='/etc/app/config'), dict(mode='0o600'),
                       dict(owner='other'), dict(validation='systemd-unit')]:
            tx = self.payload()
            tx['files'][0].update(change)
            variants.append(tx)
        tx = self.payload()
        tx['version'] = 2
        variants.append(tx)
        tx = self.payload()
        tx['actions'] = [dict(kind='daemon-reload')]
        variants.append(tx)
        tx = self.payload()
        tx['files'].append(entry('/etc/other.conf', b'other'))
        variants.append(tx)
        for tx in variants:
            with self.subTest(tx=tx), self.assertRaises(sr.StepError):
                sr.apply(self.env, tx)
            self.assertFalse(self.env.p(sr.BACKUPS).exists())

    def test_begin_rechecks_a_file_changed_after_preflight(self):
        real = sr.preflight
        def preflight(env, tx):
            result = real(env, tx)
            self.target.write_bytes(b'concurrent modification')
            return result
        with patch.object(sr, 'preflight', preflight), self.assertRaises(sr.StepError):
            sr.apply(self.env, self.payload())
        self.assertEqual(self.target.read_bytes(), b'concurrent modification')
        self.assertFalse(self.env.p(sr.BACKUPS).exists())

    def test_concurrent_identical_foreign_creation_is_never_overwritten_or_rolled_back(self):
        link = os.link
        def concurrent(source, target, **kwargs):
            target.write_bytes(self.data)
            target.chmod(0o644)
            return link(source, target, **kwargs)
        with patch.object(sr.os, 'link', concurrent):
            self.assertEqual(sr.apply(self.env, self.payload()), 1)
        self.assertEqual(self.target.read_bytes(), self.data)
        self.assertEqual(self.journal().j['files'][0]['status'], 'kept')
        self.assertEqual(sr.rollback(self.env, force=True), 0)
        self.assertEqual(self.target.read_bytes(), self.data)

    def test_interruption_after_exclusive_publication_has_owned_recovery_and_blocks_new_work(self):
        link = os.link
        def crash(source, target, **kwargs):
            link(source, target, **kwargs)
            raise Crash()
        with patch.object(sr.os, 'link', crash), self.assertRaises(Crash):
            sr.apply(self.env, self.payload())
        self.assertEqual(self.target.read_bytes(), self.data)
        self.assertEqual(self.journal().j['files'][0]['status'], 'writing')
        with self.assertRaises(sr.StepError):
            sr.apply(self.env, self.payload())
        self.assertEqual(sr.recover(self.env), 0)
        self.assertFalse(self.target.exists())

    def test_real_process_exit_before_and_after_publication_recovers_claim_and_staging(self):
        code = '''
import json, os, sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, sys.argv[1])
import system_root as sr
def run(*args, **kwargs):
    return SimpleNamespace(returncode=0, stdout='', stderr='')
env = sr.Env(Path(sys.argv[2]), run=run, ids=lambda owner: (os.getuid(),os.getgid()))
link = os.link
def cut(source, target, **kwargs):
    if sys.argv[3] == 'after':
        link(source, target, **kwargs)
    os._exit(77)
sr.os.link = cut
sr.apply(env, json.loads(sys.stdin.read()))
'''
        for when in ('before', 'after'):
            result = subprocess.run([sys.executable, '-c', code, str(Path(sr.__file__).parent), str(self.root), when],
                input=json.dumps(self.payload()), text=True, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 77, result.stderr)
            self.assertTrue(list(self.target.parent.glob('.fh-*')))
            self.assertEqual(self.target.exists(), when == 'after')
            self.assertEqual(sr.recover(self.env), 0)
            self.assertFalse(self.target.exists())
            self.assertEqual(list(self.target.parent.glob('.fh-*')), [])

    def test_failure_after_first_file_rolls_back_only_this_transaction(self):
        link = os.link
        def failed(source, target, **kwargs):
            if target.name == 'second.repo':
                raise OSError('synthetic publication failure')
            return link(source, target, **kwargs)
        with patch.object(sr.os, 'link', failed):
            self.assertEqual(sr.apply(self.env, self.payload([self.path, '/etc/yum.repos.d/second.repo'])), 1)
        self.assertFalse(self.target.exists())
        self.assertEqual(self.journal().j['status'], 'rolled_back')

    def test_context_application_failure_rolls_back_our_new_file(self):
        run = self.env.run
        def failed(command, **kwargs):
            return R(1, '', 'synthetic label failure') if command[0] == 'restorecon' else run(command, **kwargs)
        with patch.object(self.env, 'run', failed):
            self.assertEqual(sr.apply(self.env, self.payload()), 1)
        self.assertFalse(self.target.exists())
        self.assertEqual(self.journal().j['status'], 'rolled_back')

    def test_later_vendor_replacement_with_same_bytes_is_preserved_even_with_force(self):
        self.assertEqual(sr.apply(self.env, self.payload()), 0)
        other = self.target.with_suffix('.replacement')
        other.write_bytes(self.data)
        other.chmod(0o644)
        other.replace(self.target)
        inode = self.target.stat().st_ino
        self.assertEqual(sr.rollback(self.env, force=True), 0)
        self.assertEqual(self.target.stat().st_ino, inode)
        self.assertEqual(self.journal().j['files'][0]['status'], 'kept')

    def test_later_edit_of_our_file_requires_force_and_never_silently_disappears(self):
        self.assertEqual(sr.apply(self.env, self.payload()), 0)
        self.target.write_bytes(b'local edit')
        self.assertEqual(sr.rollback(self.env), 0)
        self.assertEqual(self.target.read_bytes(), b'local edit')
        self.assertEqual(sr.rollback(self.env, force=True), 0)
        self.assertFalse(self.target.exists())

    def test_wrapper_uses_private_temporary_payload_and_cleans_it_on_failure(self):
        payload = bootstrap.transaction(self.root, [self.source_command()])
        seen = []
        def failed(command, **kwargs):
            self.assertEqual(command[:3], ['sudo', sys.executable, str(self.root / 'scripts/system_root.py')])
            self.assertTrue(kwargs['check'])
            p = Path(command[-1])
            seen.append(p)
            self.assertEqual(p.stat().st_mode & 0o777, 0o600)
            self.assertEqual(json.loads(p.read_text()), payload)
            raise subprocess.CalledProcessError(1, command)
        with patch.object(bootstrap.subprocess, 'run', failed), self.assertRaises(subprocess.CalledProcessError):
            bootstrap.apply(self.root, payload)
        self.assertTrue(seen)
        self.assertFalse(seen[0].exists())

    def test_cli_repository_failure_stops_before_download_or_dnf(self):
        from argparse import Namespace
        manifest = packages.load()
        args = Namespace(grupo=['perifericos'], todos=False, locked=False)
        with patch.object(packages.platform, 'freedesktop_os_release', return_value={'ID':'fedora','VERSION_ID':str(manifest['fedora'])}), \
                patch.object(packages.platform, 'machine', return_value=manifest['architecture']), \
                patch.object(bootstrap, 'apply', side_effect=subprocess.CalledProcessError(1, ['sudo'])), \
                patch.object(packages, 'fetch') as fetch, patch.object(packages.subprocess, 'run') as run, \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as error:
            self.assertEqual(packages.cmd_plan(manifest, args, apply=True), 1)
        self.assertIn('DNF não foram executados', error.getvalue())
        fetch.assert_not_called()
        run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
