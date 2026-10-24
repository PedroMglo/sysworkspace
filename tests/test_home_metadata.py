"""Real temporary inode metadata and mocked SELinux policy; no native account writes."""
import base64
import contextlib
import errno
import io
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import manage
from workstation_core import home_metadata as metadata, home_transactions as tx

# Generated with setfacl -m u:65534:r-- on a mode0600 fixture, then chmod0600.
# Kernel fixtures, not an ACL parser/serializer in production.
ACL_BEFORE = 'AgAAAAEABgD/////AgAEAP7/AAAEAAAA/////xAABAD/////IAAAAP////8='
ACL_MASKED = 'AgAAAAEABgD/////AgAEAP7/AAAEAAAA/////xAAAAD/////IAAAAP////8='
ATTRIBUTE = 'user.sysworkspace-note'
PRIVATE = b'PRIVATE_FIXTURE_ATTRIBUTE'


class HomeMetadataTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='sysworkspace-metadata-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo, self.home = self.root / 'repo', self.root / 'home'
        self.a, self.b = self.home / '.config/a', self.home / '.config/b'
        self.a.parent.mkdir(parents=True)
        self.a.write_bytes(b'original')
        self.a.chmod(0o600)
        source = self.repo / 'domains/test/files'
        source.mkdir(parents=True)
        entries = []
        for name in ('a', 'b'):
            (source / name).write_text('desired-' + name)
            entries.append(dict(target='.config/' + name, source='domains/test/files/' + name, mode='0o600', capture=True))
        manifest = self.repo / 'manifests/files.json'
        manifest.parent.mkdir()
        manifest.write_text(json.dumps(dict(files=entries, symlinks=[])))
        for name, value in (('ROOT', self.repo), ('MANIFEST', manifest)):
            handle = patch.object(manage, name, value)
            handle.start()
            self.addCleanup(handle.stop)
        self.output = io.StringIO()
        redirect = contextlib.redirect_stdout(self.output)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)

    def attribute(self, path, value=PRIVATE):
        try:
            os.setxattr(path, ATTRIBUTE, value, follow_symlinks=False)
        except OSError as error:
            if error.errno in metadata.UNSUPPORTED:
                self.skipTest('Temporary filesystem has no user xattrs')
            raise

    def test_private_attributes_and_ownership_survive_apply_and_exact_rollback(self):
        self.attribute(self.a)
        before = metadata.snapshot(self.a)
        backup = manage.apply(self.home, 'portable')
        journal = tx.load(self.home, backup)
        self.assertEqual(journal['schema'], 3)
        self.assertEqual(metadata.snapshot(self.a), before)
        self.assertEqual(os.getxattr(self.a, ATTRIBUTE), PRIVATE)
        self.assertNotIn(PRIVATE.decode(), self.output.getvalue())
        self.assertNotIn(base64.b64encode(PRIVATE).decode(), self.output.getvalue())
        self.assertEqual((backup / 'transaction.json').stat().st_mode & 0o777, 0o600)
        self.assertIsNone(manage.apply(self.home, 'portable'))
        manage.rollback(self.home, backup)
        self.assertEqual(self.a.read_bytes(), b'original')
        self.assertEqual(metadata.snapshot(self.a), before)
        self.assertFalse(self.b.exists())

    def test_acl_named_entries_survive_mask_change_and_original_acl_is_recovered(self):
        try:
            os.setxattr(self.a, metadata.ACL, base64.b64decode(ACL_BEFORE))
        except OSError as error:
            if error.errno in metadata.UNSUPPORTED:
                self.skipTest('Temporary filesystem has no POSIX ACL')
            raise
        self.assertEqual(self.a.stat().st_mode & 0o777, 0o640)
        backup = manage.apply(self.home, 'portable')
        self.assertEqual(base64.b64encode(os.getxattr(self.a, metadata.ACL)).decode(), ACL_MASKED)
        manage.rollback(self.home, backup)
        self.assertEqual(self.a.stat().st_mode & 0o777, 0o640)
        self.assertEqual(base64.b64encode(os.getxattr(self.a, metadata.ACL)).decode(), ACL_BEFORE)

    def test_later_metadata_only_edit_blocks_whole_restore_until_reviewed_force(self):
        self.attribute(self.a)
        backup = manage.apply(self.home, 'portable')
        self.attribute(self.a, b'later independent attribute')
        with self.assertRaisesRegex(ValueError, 'Changed after installation'):
            manage.rollback(self.home, backup)
        self.assertEqual(self.a.read_bytes(), b'desired-a')
        self.assertEqual(self.b.read_bytes(), b'desired-b')
        manage.rollback(self.home, backup, force=True)
        self.assertEqual(self.a.read_bytes(), b'original')
        self.assertEqual(os.getxattr(self.a, ATTRIBUTE), PRIVATE)

    def test_failed_staging_metadata_preserves_unpublished_target_and_reverts_earlier_write(self):
        self.attribute(self.a)
        before = metadata.snapshot(self.a)
        original = metadata.install
        def fail_second(path, *args, **kwargs):
            if path.name.startswith('.b.'):
                raise PermissionError('Fixture denied context transition')
            return original(path, *args, **kwargs)
        with patch.object(metadata, 'install', side_effect=fail_second), self.assertRaises(PermissionError):
            manage.apply(self.home, 'portable')
        self.assertEqual(self.a.read_bytes(), b'original')
        self.assertEqual(metadata.snapshot(self.a), before)
        self.assertFalse(self.b.exists())
        self.assertFalse(any(row['incomplete'] for row in manage.history(self.home)))

    def test_metadata_change_during_backup_is_preserved_and_blocks_publication(self):
        self.attribute(self.a)
        original = manage.atomic_file
        def change_during_backup(path, *args, **kwargs):
            result = original(path, *args, **kwargs)
            if path.parts[-3:] == ('files', '.config', 'a'):
                self.attribute(self.a, b'independent edit before publication')
            return result
        with patch.object(manage, 'atomic_file', side_effect=change_during_backup), self.assertRaisesRegex(ValueError, 'changed since preview'):
            manage.apply(self.home, 'portable')
        self.assertEqual(self.a.read_bytes(), b'original')
        self.assertEqual(os.getxattr(self.a, ATTRIBUTE), b'independent edit before publication')
        self.assertFalse(self.b.exists())

    def test_corrupted_metadata_checksum_is_not_ignored_even_by_force(self):
        self.attribute(self.a)
        backup = manage.apply(self.home, 'portable')
        journal = tx.load(self.home, backup)
        journal['records'][0]['metadata']['before']['xattrs'][ATTRIBUTE] = base64.b64encode(b'corrupt').decode()
        manage.atomic_file(backup / 'transaction.json', json.dumps(journal).encode(), 0o600)
        with self.assertRaisesRegex(ValueError, 'metadata checksum'):
            manage.rollback(self.home, backup, force=True)
        self.assertEqual(self.a.read_bytes(), b'desired-a')
        self.assertEqual(self.b.read_bytes(), b'desired-b')

    def test_security_capabilities_or_integrity_attrs_are_not_copied_or_read(self):
        for name in ('security.capability', 'security.ima', 'trusted.example'):
            with self.subTest(name=name), patch.object(metadata.os, 'listxattr', return_value=[name]), \
                    patch.object(metadata.os, 'getxattr', side_effect=AssertionError('No capability/signature value read')), \
                    self.assertRaisesRegex(ValueError, 'manual review'):
                manage.plan(self.home, 'portable')
        self.assertEqual(self.a.read_bytes(), b'original')

    def test_symlink_snapshot_does_not_read_its_private_target(self):
        private = self.root / 'private'
        private.write_bytes(b'PRIVATE_TARGET_DATA')
        self.attribute(private)
        link = self.home / 'link'
        link.symlink_to(private)
        captured = metadata.snapshot(link)
        self.assertNotIn(ATTRIBUTE, captured['xattrs'] or {})
        self.assertNotIn(base64.b64encode(PRIVATE).decode(), json.dumps(captured))
        self.assertEqual(private.read_bytes(), b'PRIVATE_TARGET_DATA')

    def test_unsupported_xattrs_and_permission_denial_are_distinct(self):
        with patch.object(metadata.os, 'listxattr', side_effect=OSError(errno.ENOTSUP, 'unsupported')):
            self.assertIsNone(metadata.snapshot(self.a)['xattrs'])
        with patch.object(metadata.os, 'listxattr', side_effect=PermissionError('denied')), self.assertRaises(PermissionError):
            metadata.snapshot(self.a)

    def test_legacy_schema_two_restores_bytes_and_preserves_current_metadata_with_warning(self):
        self.attribute(self.a)
        backup = manage.apply(self.home, 'portable')
        journal = tx.load(self.home, backup)
        journal['schema'] = 2
        for row in journal['records']:
            row.pop('metadata')
            row.pop('metadata_sha256')
        manage.atomic_file(backup / 'transaction.json', json.dumps(journal).encode(), 0o600)
        self.attribute(self.a, b'current legacy metadata, history unknown')
        self.assertEqual(manage.rollback(self.home, backup, dry_run=True)['metadata_scope'], 'historical-metadata-not-recorded')
        manage.rollback(self.home, backup)
        self.assertEqual(self.a.read_bytes(), b'original')
        self.assertEqual(os.getxattr(self.a, ATTRIBUTE), b'current legacy metadata, history unknown')
        self.assertTrue(tx.load(self.home, backup)['metadata_warnings'])

    def test_capture_does_not_promote_private_attributes_into_the_repository(self):
        self.attribute(self.a)
        self.a.write_bytes(b'reviewed content')
        manage.capture(self.home, True, ['.config/a'])
        source = self.repo / 'domains/test/files/a'
        self.assertEqual(source.read_bytes(), b'reviewed content')
        self.assertNotIn(ATTRIBUTE, os.listxattr(source))

    def test_policy_lookup_is_lexical_typed_and_never_uses_matchpathcon(self):
        private = self.root / 'not-inspected'
        link = self.home / 'new-link'
        link.symlink_to(private)
        lookup = Mock(return_value=[0, 'unconfined_u:object_r:home_bin_t:s0'])
        close = Mock()
        backend = SimpleNamespace(is_selinux_enabled=lambda: 1, SELABEL_CTX_FILE=0,
            selabel_open=lambda *args: 'fixture-handle', selabel_lookup_raw=lookup, selabel_close=close)
        with patch.dict(sys.modules, selinux=backend):
            result = metadata.default_context(link, 'symlink')
        lookup.assert_called_once_with('fixture-handle', str(link), stat.S_IFLNK)
        close.assert_called_once_with('fixture-handle')
        self.assertEqual(base64.b64decode(result), b'unconfined_u:object_r:home_bin_t:s0\0')
        self.assertFalse(private.exists())

    def test_no_policy_match_is_explicit_creation_context_but_io_failures_block(self):
        for code in (errno.ENOENT, errno.EACCES):
            backend = SimpleNamespace(is_selinux_enabled=lambda: 1, SELABEL_CTX_FILE=0,
                selabel_open=lambda *args: 'fixture-handle', selabel_lookup_raw=Mock(side_effect=OSError(code, 'fixture')),
                selabel_close=Mock())
            with self.subTest(code=code), patch.dict(sys.modules, selinux=backend):
                if code == errno.ENOENT:
                    self.assertIsNone(metadata.default_context(self.b, 'file'))
                else:
                    with self.assertRaisesRegex(ValueError, 'lookup unavailable'):
                        metadata.default_context(self.b, 'file')
            backend.selabel_close.assert_called_once()

    def test_type_change_refuses_loss_of_existing_user_attributes(self):
        self.attribute(self.a)
        with self.assertRaisesRegex(ValueError, 'Changing HOME inode type'):
            metadata.prepare(self.a, manage.state(self.a), dict(type='symlink', link='/not-followed'))
        self.assertEqual(self.a.read_bytes(), b'original')

    def test_isolated_python_uses_fixed_typed_raw_cli_without_verifying_or_following_links(self):
        backend = SimpleNamespace(returncode=0, stdout='unconfined_u:object_r:home_bin_t:s0\n')
        with patch.dict(sys.modules, selinux=None), patch.object(Path, 'exists', return_value=True), \
                patch.object(metadata.subprocess, 'run', return_value=backend) as command:
            result = metadata.default_context(self.b, 'symlink')
        self.assertIsNotNone(result)
        self.assertEqual(command.call_args.args[0], ['/usr/sbin/matchpathcon', '-n', '-N', '-m', 'lnk_file', str(self.b)])
        self.assertEqual(command.call_args.kwargs['timeout'], 5)

    def test_cli_failure_is_unknown_but_explicit_no_match_is_inherited_creation(self):
        for code, output in ((0, '<<none>>\n'), (1, 'PRIVATE_ERROR')):
            backend = SimpleNamespace(returncode=code, stdout=output)
            with self.subTest(code=code), patch.dict(sys.modules, selinux=None), \
                    patch.object(Path, 'exists', return_value=True), patch.object(metadata.subprocess, 'run', return_value=backend):
                if code:
                    with self.assertRaisesRegex(ValueError, 'lookup unavailable'):
                        metadata.default_context(self.b, 'file')
                else:
                    self.assertIsNone(metadata.default_context(self.b, 'file'))

    def test_metadata_snapshot_rejects_symbolic_ancestry_before_reading_private_attributes(self):
        alias = self.root / 'alias'
        alias.symlink_to(self.a.parent, target_is_directory=True)
        with patch.object(metadata.os, 'listxattr', side_effect=AssertionError('No external metadata read')), \
                self.assertRaisesRegex(ValueError, 'symlink parent'):
            metadata.snapshot(alias / self.a.name)

    def test_edit_during_earlier_restore_is_checked_again_before_later_target_is_replaced(self):
        self.attribute(self.a)
        backup = manage.apply(self.home, 'portable')
        original = manage.restore_one
        def edit_after_first(*args):
            original(*args)
            if args[2]['target'] == '.config/b':
                self.attribute(self.a, b'edit after global preflight')
        with patch.object(manage, 'restore_one', side_effect=edit_after_first), self.assertRaisesRegex(ValueError, 'Changed after installation'):
            manage.rollback(self.home, backup)
        self.assertEqual(self.a.read_bytes(), b'desired-a')
        self.assertEqual(os.getxattr(self.a, ATTRIBUTE), b'edit after global preflight')
        self.assertFalse(self.b.exists())
        manage.recover(self.home, force=True)
        self.assertEqual(self.a.read_bytes(), b'original')
        self.assertEqual(os.getxattr(self.a, ATTRIBUTE), PRIVATE)

    def test_metadata_edit_while_staging_restore_is_preserved_before_publication(self):
        self.attribute(self.a)
        backup = manage.apply(self.home, 'portable')
        original = manage.atomic_file
        def edit_before_staging(path, *args, **kwargs):
            if path == self.a:
                self.attribute(self.a, b'independent metadata while staging')
            return original(path, *args, **kwargs)
        with patch.object(manage, 'atomic_file', side_effect=edit_before_staging), \
                self.assertRaisesRegex(ValueError, 'Changed during HOME restoration'):
            manage.rollback(self.home, backup)
        self.assertEqual(self.a.read_bytes(), b'desired-a')
        self.assertEqual(os.getxattr(self.a, ATTRIBUTE), b'independent metadata while staging')
        manage.recover(self.home, force=True)
        self.assertEqual(self.a.read_bytes(), b'original')
        self.assertEqual(os.getxattr(self.a, ATTRIBUTE), PRIVATE)
