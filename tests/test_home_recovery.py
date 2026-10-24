"""Real child-process crashes and legacy journals must preserve unowned HOME data."""
import contextlib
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
import manage
import workstation as ws
from workstation_core import home_transactions as tx

ROOT = Path(__file__).resolve().parents[1]
A, B = '.config/test/a', '.config/test/b'
CHILD = '''import os,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import manage
from workstation_core import home_transactions as tx
manage.ROOT=Path(sys.argv[2]); manage.MANIFEST=manage.ROOT/'manifests/files.json'
home=Path(sys.argv[3]); mode=sys.argv[4]
if mode=='published':
    original=manage.atomic_file
    def write(path,*args,**kwargs):
        original(path,*args,**kwargs)
        if path==home/'.config/test/a': os._exit(99)
    manage.atomic_file=write
elif mode in ('prepared','done','restored'):
    original=tx.save
    def save(api,backup,data):
        original(api,backup,data)
        if ((mode=='prepared' and data['status']=='prepared') or
            (mode=='done' and any(r['phase']=='done' for r in data['records'])) or
            (mode=='restored' and any(r['phase']=='restored' for r in data['records']))): os._exit(99)
    tx.save=save
elif mode in ('restore-write','restore-before-write'):
    original=manage.restore_one
    def restore(*args):
        if mode=='restore-before-write' and args[2]['target']=='.config/test/a': os._exit(99)
        original(*args)
        if mode=='restore-write': os._exit(99)
    manage.restore_one=restore
if mode in ('restored','restore-write','restore-before-write'):
    manage.rollback(home,Path(sys.argv[5]),force=mode=='restore-before-write')
else: manage.apply(home,'portable')
'''


class HomeRecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo, self.home = self.root / 'repo', self.root / 'account'
        self.a, self.b = self.home / A, self.home / B
        self.a.parent.mkdir(parents=True)
        self.a.write_bytes(b'original')
        self.a.chmod(0o600)
        source = self.repo / 'domains/test/files'
        source.mkdir(parents=True)
        entries = []
        for name, data in (('a', 'desired-a'), ('b', 'desired-b')):
            (source / name).write_text(data)
            entries.append(dict(target='.config/test/' + name, source='domains/test/files/' + name,
                                capture=True, mode='0o644'))
        self.manifest = self.repo / 'manifests/files.json'
        self.manifest.parent.mkdir()
        self.manifest.write_text(json.dumps(dict(files=entries, symlinks=[])))
        for name, value in (('ROOT', self.repo), ('MANIFEST', self.manifest)):
            handle = patch.object(manage, name, value)
            handle.start()
            self.addCleanup(handle.stop)
        output = contextlib.redirect_stdout(io.StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)

    def child(self, mode, backup=None, expected=99):
        result = subprocess.run([sys.executable, '-I', '-c', CHILD, str(ROOT / 'scripts'),
            str(self.repo), str(self.home), mode, *([str(backup)] if backup else [])],
            capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=20)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result

    def backup(self):
        backup, = tx.location(self.home, 'backups').iterdir()
        return backup

    def test_crash_after_publication_recovers_owned_file_and_preserves_identical_pending_external_file(self):
        self.child('published')
        backup = self.backup()
        data = tx.load(self.home, backup)
        self.assertEqual([row['phase'] for row in data['records']], ['writing', 'pending'])
        self.b.write_bytes(b'desired-b')
        self.b.chmod(0o644)
        with self.assertRaisesRegex(ValueError, 'Unfinished'):
            manage.apply(self.home, 'portable')
        with self.assertRaisesRegex(ValueError, 'Unfinished'):
            manage.capture(self.home, True)
        manage.recover(self.home)
        self.assertEqual(self.a.read_bytes(), b'original')
        self.assertEqual(self.a.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.b.read_bytes(), b'desired-b')
        self.assertEqual(tx.load(self.home, backup)['status'], 'recovered')
        self.assertIsNone(manage.recover(self.home))

    def test_prepared_without_writes_preserves_all_independent_files_even_with_force(self):
        self.child('prepared')
        self.a.write_bytes(b'desired-a')
        self.a.chmod(0o644)
        self.b.write_bytes(b'desired-b')
        self.b.chmod(0o644)
        with self.assertRaisesRegex(ValueError, 'Unfinished'):
            manage.apply(self.home, 'portable')  # no-op plan must not bypass pending state
        manage.recover(self.home, force=True)
        self.assertEqual(self.a.read_bytes(), b'desired-a')
        self.assertEqual(self.b.read_bytes(), b'desired-b')

    def test_writing_identity_mismatch_is_not_promoted_to_ownership_by_checksum_or_force(self):
        self.child('published')
        replacement = self.home / 'replacement'
        replacement.write_bytes(b'desired-a')
        replacement.chmod(0o644)
        os.replace(replacement, self.a)
        for force in (False, True):
            with self.assertRaisesRegex(ValueError, 'Unconfirmed'):
                manage.recover(self.home, force=force)
        self.assertEqual(self.a.read_bytes(), b'desired-a')
        # Explicit manual review/restoration resolves uncertainty without guessing.
        self.a.write_bytes(b'original')
        self.a.chmod(0o600)
        manage.recover(self.home)

    def test_crash_after_durable_done_and_later_edit_require_explicit_force(self):
        self.child('done')
        self.a.write_bytes(b'later user edit')
        with self.assertRaisesRegex(ValueError, 'Changed after installation'):
            manage.recover(self.home)
        manage.recover(self.home, force=True)
        self.assertEqual(self.a.read_bytes(), b'original')

    def test_interrupted_restore_after_write_is_retired_without_repeating_the_write(self):
        backup = manage.apply(self.home, 'portable')
        self.child('restore-write', backup)
        self.assertFalse(self.b.exists())
        manage.recover(self.home)
        self.assertEqual(self.a.read_bytes(), b'original')
        self.assertFalse(self.b.exists())

    def test_interrupted_unlink_never_adopts_an_independent_identical_replacement(self):
        backup = manage.apply(self.home, 'portable')
        descriptor = os.open(self.b, os.O_RDONLY | os.O_NOFOLLOW)
        self.addCleanup(os.close, descriptor)
        self.child('restore-write', backup)
        self.assertFalse(self.b.exists())
        row = next(row for row in tx.load(self.home, backup)['records'] if row['target'] == B)
        self.assertEqual(row['phase'], 'restoring')
        self.b.write_bytes(b'desired-b')
        self.assertNotEqual(self.b.stat().st_ino, os.fstat(descriptor).st_ino)
        tx.home_metadata.install(self.b, row['metadata']['after'], row['after']['mode'])
        self.assertEqual(manage.state(self.b), row['after'])
        self.assertTrue(tx.home_metadata.at(self.b, row, 'after'))
        for force in (False, True):
            original = (backup / 'transaction.json').read_bytes()
            with self.subTest(force=force, dry_run=True), self.assertRaisesRegex(ValueError, 'Unconfirmed HOME restore'):
                manage.recover(self.home, force=force, dry_run=True)
            self.assertEqual((backup / 'transaction.json').read_bytes(), original)
            with self.subTest(force=force), self.assertRaisesRegex(ValueError, 'Unconfirmed HOME restore'):
                manage.recover(self.home, force=force)
            self.assertEqual(self.b.read_bytes(), b'desired-b')
            self.assertEqual(self.a.read_bytes(), b'desired-a')

    def test_restore_rechecks_the_source_before_publishing_a_staged_backup(self):
        backup = manage.apply(self.home, 'portable')
        original = manage.atomic_file
        def edit_before_staging(path, *args, **kwargs):
            if path == self.a:
                self.a.write_bytes(b'independent while staging restore')
            return original(path, *args, **kwargs)
        with patch.object(manage, 'atomic_file', side_effect=edit_before_staging), \
                self.assertRaisesRegex(ValueError, 'Changed during HOME restoration'):
            manage.rollback(self.home, backup)
        self.assertEqual(self.a.read_bytes(), b'independent while staging restore')
        self.assertFalse(self.b.exists())
        manage.recover(self.home, force=True)
        self.assertEqual(self.a.read_bytes(), b'original')

    def test_legacy_interrupted_restore_uses_its_original_publication_identity(self):
        backup = manage.apply(self.home, 'portable')
        self.child('restore-before-write', backup)
        journal = tx.load(self.home, backup)
        row = next(row for row in journal['records'] if row['target'] == A)
        self.assertEqual(row['phase'], 'restoring')
        del row['restore_source']
        manage.atomic_file(backup / 'transaction.json', json.dumps(journal).encode(), 0o600)
        manage.recover(self.home)
        self.assertEqual(self.a.read_bytes(), b'original')
        self.assertFalse(self.b.exists())

    def test_recorded_absence_can_resume_a_forced_restore_without_adopting_a_new_file(self):
        backup = manage.apply(self.home, 'portable')
        self.a.unlink()
        self.child('restore-before-write', backup)
        row = next(row for row in tx.load(self.home, backup)['records'] if row['target'] == A)
        self.assertEqual(row['phase'], 'restoring')
        self.assertIn('restore_source', row)
        self.assertIsNone(row['restore_source'])
        self.assertFalse(self.a.exists())
        manage.recover(self.home, force=True)
        self.assertEqual(self.a.read_bytes(), b'original')
        self.assertFalse(self.b.exists())

    def test_malformed_restore_identity_blocks_recovery_even_with_force(self):
        backup = manage.apply(self.home, 'portable')
        self.child('restore-before-write', backup)
        journal = tx.load(self.home, backup)
        row = next(row for row in journal['records'] if row['target'] == A)
        for value in ({}, 'not-an-identity', {'inode': True, 'filesystem': 1},
                      {'inode': 1, 'filesystem': 1, 'unexpected': 1}):
            with self.subTest(value=value):
                row['restore_source'] = value
                manage.atomic_file(backup / 'transaction.json', json.dumps(journal).encode(), 0o600)
                with self.assertRaisesRegex(ValueError, 'Invalid recorded HOME restore identity'):
                    manage.recover(self.home, force=True)
                self.assertEqual(self.a.read_bytes(), b'desired-a')

    def test_completed_restore_is_not_repeated_over_an_independent_later_edit(self):
        backup = manage.apply(self.home, 'portable')
        self.child('restored', backup)
        self.b.write_bytes(b'independent after restore')
        manage.recover(self.home)
        self.assertEqual(self.a.read_bytes(), b'original')
        self.assertEqual(self.b.read_bytes(), b'independent after restore')

    def test_checksum_failure_blocks_the_entire_recovery_even_with_force(self):
        self.child('done')
        saved = self.backup() / 'files' / A
        saved.write_bytes(b'corrupt')
        with self.assertRaisesRegex(ValueError, 'checksum'):
            manage.recover(self.home, force=True)
        self.assertEqual(self.a.read_bytes(), b'desired-a')
        saved.write_bytes(b'original')
        manage.recover(self.home)

    def test_restore_error_is_retryable_and_blocks_new_apply(self):
        backup = manage.apply(self.home, 'portable')
        with patch.object(manage, 'restore_one', side_effect=OSError('temporary IO error')):
            with self.assertRaises(OSError):
                manage.rollback(self.home, backup)
        with self.assertRaisesRegex(ValueError, 'Unfinished'):
            manage.apply(self.home, 'portable')
        manage.recover(self.home)
        self.assertEqual(self.a.read_bytes(), b'original')

    def test_lock_is_shared_across_processes_and_released_on_exit(self):
        with tx.locked(self.home):
            result = self.child('plain', expected=1)
        self.assertIn('Another HOME transaction', result.stderr)
        self.assertFalse(tx.location(self.home, 'backups').exists())
        self.child('published')
        manage.recover(self.home)

    def legacy(self, status, schema=None):
        backup = manage.apply(self.home, 'portable')
        data = tx.load(self.home, backup)
        original = dict(home=data['home'], profile=data['profile'], status=status,
                        records=[{key: row[key] for key in ('target', 'before', 'after')} for row in data['records']])
        if schema is not None:
            original['schema'] = schema
        manage.atomic_file(backup / 'transaction.json', json.dumps(original).encode(), 0o600)
        return backup

    def test_old_applied_backup_can_still_be_restored_from_an_explicit_external_directory(self):
        backup = self.legacy('applied', schema=1)
        external = self.root / 'external-backup'
        backup.rename(external)
        manage.rollback(self.home, external)
        self.assertEqual(self.a.read_bytes(), b'original')
        self.assertFalse(self.b.exists())

    def test_old_prepared_requires_review_and_preserves_unselected_matching_output(self):
        backup = self.legacy('prepared')
        original = (backup / 'transaction.json').read_bytes()
        for force in (False, True):
            with self.assertRaisesRegex(ValueError, 'no write evidence'):
                manage.recover(self.home, backup, force)
        manage.recover(self.home, backup, legacy_owned=[A])
        self.assertEqual(self.a.read_bytes(), b'original')
        self.assertEqual(self.b.read_bytes(), b'desired-b')
        self.assertEqual((backup / 'legacy-transaction.json').read_bytes(), original)

    def test_explicit_empty_legacy_review_restores_nothing(self):
        backup = self.legacy('prepared', schema=1)
        manage.recover(self.home, backup, force=True, legacy_owned=[])
        self.assertEqual(self.a.read_bytes(), b'desired-a')
        self.assertEqual(self.b.read_bytes(), b'desired-b')

    def test_corrupt_or_missing_journal_is_unknown_and_never_treated_as_absence(self):
        self.child('done')
        journal = self.backup() / 'transaction.json'
        journal.write_text('{invalid')
        self.assertEqual(manage.history(self.home)[0]['status'], 'unknown')
        with self.assertRaisesRegex(ValueError, 'Unfinished'):
            manage.apply(self.home, 'portable')
        with self.assertRaises(ValueError):
            manage.recover(self.home, force=True)
        self.assertEqual(self.a.read_bytes(), b'desired-a')

    def test_external_reference_is_not_read_implicitly(self):
        with tx.locked(self.home):
            manage.atomic_file(tx.location(self.home, 'active.json'), json.dumps(dict(
                home=str(self.home), backup=str(self.root / 'private-uninspected'))).encode(), 0o600)
        with patch.object(tx, 'load', side_effect=AssertionError('No implicit external journal read')):
            rows = manage.history(self.home)
            self.assertEqual(rows[0]['status'], 'external-or-missing-uninspected')
            with self.assertRaisesRegex(ValueError, 'explicitly'):
                manage.recover(self.home)

    def test_recovery_does_not_require_the_current_manifest_or_sources(self):
        self.child('published')
        with patch.object(manage, 'MANIFEST', self.root / 'unavailable-manifest'):
            manage.recover(self.home)
        self.assertEqual(self.a.read_bytes(), b'original')

    def test_symbolic_backup_cannot_redirect_a_recovery_read(self):
        self.child('done')
        saved = self.backup() / 'files' / A
        saved.unlink()
        private = self.root / 'private'
        private.write_bytes(b'original')
        saved.symlink_to(private)
        with self.assertRaisesRegex(ValueError, 'Unsafe HOME transaction file'):
            manage.recover(self.home, force=True)
        self.assertEqual(self.a.read_bytes(), b'desired-a')

    def test_commit_before_reference_cleanup_is_finalized_without_rollback(self):
        backup = manage.apply(self.home, 'portable')
        with tx.locked(self.home):
            tx.mark_active(manage, self.home, backup)
        self.assertIsNone(manage.recover(self.home))
        self.assertEqual(self.a.read_bytes(), b'desired-a')
        self.assertEqual(self.b.read_bytes(), b'desired-b')
        self.assertIsNone(tx.active(self.home))

    def test_unknown_status_is_not_reinterpreted_as_a_legacy_owned_write(self):
        self.child('done')
        data = tx.load(self.home, self.backup())
        data['status'] = 'unrecognized'
        manage.atomic_file(self.backup() / 'transaction.json', json.dumps(data).encode(), 0o600)
        self.assertEqual(manage.history(self.home)[0]['status'], 'unknown')
        with self.assertRaises(ValueError):
            manage.recover(self.home, force=True)
        self.assertEqual(self.a.read_bytes(), b'desired-a')

    def test_central_recovery_preview_is_explicit_and_preserves_the_system_default(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['recover', '--layer', 'home', '--target-home', str(self.home),
                                      '--backup', '/reviewed/backup', '--legacy-owned', A, '--json']), 0)
        execute.assert_not_called()

        command = json.loads(output.getvalue())['command']
        self.assertEqual(command[1:3], [str(ws.ROOT / 'scripts/manage.py'), 'recover'])
        self.assertEqual(command[-2:], ['--legacy-owned', A])
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['recover', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][1:3], [str(ws.ROOT / 'scripts/system.py'), 'recover'])
        with patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
            ws.main(['recover', '--layer', 'system', '--legacy-owned', '--json'])
        execute.assert_not_called()

    def test_central_history_and_doctor_keep_home_metadata_read_only_and_unknown_explicit(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['history', '--layer', 'home', '--target-home', str(self.home), '--json']), 0)
        execute.assert_not_called()
        self.assertIn('manage.py', json.loads(output.getvalue())['command'][1])
        with patch.object(manage, 'history', side_effect=PermissionError('Protected HOME metadata')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['doctor', '--json']), 0)
        data = json.loads(output.getvalue())
        self.assertFalse(data['home_recovery']['available'])
        self.assertIsNone(data['home_recovery']['pending'])
        self.assertFalse(data['recovery_status_complete'])

    def test_recovery_dry_run_validates_but_never_locks_or_changes_a_journal(self):
        self.child('published')
        backup = self.backup()
        before = (backup / 'transaction.json').read_bytes()
        with patch.object(tx, 'locked', side_effect=AssertionError('Dry run must not mutate lock state')):
            report = manage.recover(self.home, dry_run=True)
        self.assertFalse(report['execute'])
        self.assertEqual([row['action'] for row in report['records']], ['restore-or-confirm-before', 'preserve-unwritten'])
        self.assertEqual((backup / 'transaction.json').read_bytes(), before)
        self.assertEqual(self.a.read_bytes(), b'desired-a')

    def test_doctor_does_not_claim_complete_recovery_status_for_unknown_system_metadata(self):
        import system
        for status, home_rows in (('unknown-format', []), ('done', [dict(status='unknown', incomplete=True)]),
                                  ('done', [dict(status='external-or-missing-uninspected', incomplete=True)])):
            with self.subTest(status=status, home_rows=home_rows), \
                    patch.object(system, 'last_transaction', return_value={'status': status}), \
                    patch.object(manage, 'history', return_value=home_rows), contextlib.redirect_stdout(io.StringIO()) as output:
                ws.main(['doctor', '--json'])
            self.assertFalse(json.loads(output.getvalue())['recovery_status_complete'])


if __name__ == '__main__':
    unittest.main()
