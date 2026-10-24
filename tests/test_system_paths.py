"""Managed system targets must not expose external data through symlink parents."""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import system_root as sr
from test_system_root import Runner, entry


class SystemPathTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.runner = Runner()
        self.env = sr.Env(self.root, run=self.runner, ids=lambda owner: (os.getuid(), os.getgid()), out=io.StringIO())
        self.path = '/etc/app/data.conf'
        self.target = self.env.p(self.path)
        self.target.parent.mkdir(parents=True)
        self.outside = self.root / 'outside'
        self.outside.mkdir()
        self.private = self.outside / 'data.conf'
        self.private.write_bytes(b'external fixture')

    def payload(self):
        return dict(version=2, user='fixture', groups=['test'],
                    files=[entry(self.path, b'reviewed data')], actions=[])

    def forbid_external_bytes(self):
        read = Path.read_bytes
        outside = self.outside
        def guarded(path):
            if path.resolve().is_relative_to(outside):
                raise AssertionError('External file contents were read')
            return read(path)
        return patch.object(Path, 'read_bytes', guarded)

    def test_privileged_preflight_does_not_follow_a_symbolic_parent(self):
        self.target.parent.rmdir()
        self.target.parent.symlink_to(self.outside, target_is_directory=True)
        with self.forbid_external_bytes():
            errors, _ = sr.preflight(self.env, self.payload())
        self.assertTrue(any('symlink' in error for error in errors))
        self.assertFalse((self.root / 'var/backups').exists())

    def test_failed_file_restoration_is_retried_by_recover(self):
        self.target.write_bytes(b'original data')
        self.target.chmod(0o600)
        self.assertEqual(sr.apply(self.env, self.payload()), 0)
        with patch.object(sr.Transaction, 'restore_one', side_effect=OSError('temporary restore failure')):
            self.assertEqual(sr.rollback(self.env), 1)
        self.assertEqual(sr.last(self.env)['status'], 'rollback_incomplete')
        self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(self.target.read_bytes(), b'original data')
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o600)

    def test_failed_service_undo_is_retried_by_recover(self):
        payload = self.payload()
        payload['actions'] = [dict(kind='enable', group='test', unit='greetd.service')]
        self.assertEqual(sr.apply(self.env, payload), 0)
        with patch.object(sr.Transaction, 'undo', side_effect=OSError('temporary undo failure')):
            self.assertEqual(sr.rollback(self.env), 1)
        self.assertEqual(sr.last(self.env)['status'], 'rollback_incomplete')
        self.assertEqual(self.runner.enabled['greetd.service'], 'enabled')
        self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(self.runner.enabled['greetd.service'], 'disabled')

    def test_restore_preserves_a_changed_parent_and_recovers_after_review(self):
        self.target.write_bytes(b'original data')
        self.assertEqual(sr.apply(self.env, self.payload()), 0)
        parked = self.root / 'parked'
        self.target.parent.rename(parked)
        self.target.parent.symlink_to(self.outside, target_is_directory=True)
        with self.forbid_external_bytes():
            self.assertEqual(sr.rollback(self.env), 1)
        self.assertEqual(sr.last(self.env)['status'], 'rollback_incomplete')
        self.assertEqual(self.private.read_bytes(), b'external fixture')
        self.target.parent.unlink()
        parked.rename(self.target.parent)
        self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(self.target.read_bytes(), b'original data')

    def test_leaf_link_is_backed_up_and_restored_without_reading_its_target(self):
        self.target.symlink_to(self.private)
        with self.forbid_external_bytes():
            self.assertEqual(sr.apply(self.env, self.payload()), 0)
            self.assertFalse(self.target.is_symlink())
            self.assertEqual(sr.rollback(self.env), 0)
        self.assertTrue(self.target.is_symlink())
        self.assertEqual(self.private.read_bytes(), b'external fixture')

    def test_unsafe_restore_topology_is_rejected_before_service_state_is_undone(self):
        payload = self.payload()
        payload['actions'] = [dict(kind='enable', group='test', unit='greetd.service')]
        self.assertEqual(sr.apply(self.env, payload), 0)
        self.assertEqual(self.runner.enabled['greetd.service'], 'enabled')
        parked = self.root / 'parked'
        self.target.parent.rename(parked)
        self.target.parent.symlink_to(self.outside, target_is_directory=True)
        with self.forbid_external_bytes():
            self.assertEqual(sr.rollback(self.env), 1)
        self.assertEqual(self.runner.enabled['greetd.service'], 'enabled')
        self.target.parent.unlink()
        parked.rename(self.target.parent)
        self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(self.runner.enabled['greetd.service'], 'disabled')

    def test_frontend_reports_leaf_type_drift_and_capture_preserves_the_link(self):
        self.target.symlink_to(self.private)
        manifest = dict(files=[dict(path=str(self.target), group='fixture', mode='0o644', owner='root:root')],
                        groups={'fixture': {}})
        source = self.root / 'source.conf'
        source.write_bytes(b'reviewed data')
        with patch.object(system, 'MANIFEST', manifest), patch.object(
                system, 'wanted', return_value=b'reviewed data'), patch.object(
                system, 'repo_file', return_value=source), self.forbid_external_bytes():
            rows = system.diff(['fixture'])
            self.assertEqual(rows[0][0], 'SYMLINK')
            with contextlib.redirect_stdout(io.StringIO()):
                system.capture(['fixture'], write=True)
        self.assertEqual(source.read_bytes(), b'reviewed data')
        self.assertTrue(self.target.is_symlink())

    def test_frontend_rejects_symbolic_parents_before_reading_or_requesting_privilege(self):
        self.target.parent.rmdir()
        self.target.parent.symlink_to(self.outside, target_is_directory=True)
        manifest = dict(files=[dict(path=str(self.target), group='fixture')], groups={'fixture': {}})
        with patch.object(system, 'MANIFEST', manifest), patch.object(
                system.subprocess, 'run', side_effect=AssertionError('No privilege request')), self.forbid_external_bytes():
            with self.assertRaises(ValueError):
                system.diff(['fixture'], privileged=True)

    def test_frontend_rejects_special_files_before_opening_them(self):
        os.mkfifo(self.target)
        with patch.object(system, 'open', create=True, side_effect=AssertionError('FIFO must not be opened')):
            with self.assertRaises(ValueError):
                system.live(str(self.target), {})

    def test_privileged_reader_is_isolated_and_independently_rejects_links(self):
        public = self.root / 'public.conf'
        public.write_bytes(b'public fixture')
        self.target.symlink_to(self.private)
        manifest = dict(files=[dict(path=str(public)), dict(path=str(self.target))])
        original_run = subprocess.run
        def without_sudo(command, **kwargs):
            self.assertEqual(command[0], 'sudo')
            self.assertIn('-I', command)
            return original_run(command[1:], **kwargs)
        with patch.object(system, 'MANIFEST', manifest), patch.object(
                system.subprocess, 'run', side_effect=without_sudo):
            self.assertEqual(system.read_privileged([str(public)]), {str(public): b'public fixture'})
            with self.assertRaises(subprocess.CalledProcessError) as rejected:
                system.read_privileged([str(public), str(self.target)])
            self.assertNotIn('public fixture', rejected.exception.stdout or '')
            self.target.unlink()
            self.target.parent.rmdir()
            self.target.parent.symlink_to(self.outside, target_is_directory=True)
            with patch.object(sr, 'no_symlink_parents', side_effect=PermissionError('Protected parent')), self.assertRaises(
                    subprocess.CalledProcessError):
                system.read_privileged([str(self.target)])
        self.assertEqual(self.private.read_bytes(), b'external fixture')

    def test_privileged_reader_rejects_paths_outside_the_manifest_before_sudo(self):
        with patch.object(system.subprocess, 'run', side_effect=AssertionError('No sudo')):
            with self.assertRaises(ValueError):
                system.read_privileged([str(self.private)])


if __name__ == '__main__':
    unittest.main()
