"""Fedora's local sbin alias is an exact mapping, never permission to follow links."""
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import system_root as sr
from test_system_root import Runner, entry


class SystemAliasTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.local = self.root / 'usr/local'
        self.bin = self.local / 'bin'
        self.bin.mkdir(parents=True)
        self.alias = self.local / 'sbin'
        self.alias.symlink_to('bin')
        self.path = '/usr/local/sbin/fixture-helper'
        self.file = self.bin / 'fixture-helper'
        self.file.write_bytes(b'previous fixture')
        self.file.chmod(0o640)
        self.runner = Runner()
        self.env = sr.Env(self.root, run=self.runner, ids=lambda owner: (os.getuid(), os.getgid()), out=io.StringIO())
        self.tx = dict(version=2, groups=['fixture'], files=[entry(self.path, b'new fixture')], actions=[])
        self.owners = {p: 0 for p in (self.root, self.root / 'usr', self.local, self.bin, self.alias)}
        original = Path.lstat
        def root_metadata(path, *args, **kwargs):
            result = original(path, *args, **kwargs)
            if path in self.owners:
                values = list(result)
                values[4] = self.owners[path]
                result = os.stat_result(values)
            return result
        patcher = patch.object(Path, 'lstat', root_metadata)
        patcher.start()
        self.addCleanup(patcher.stop)

    def transaction(self):
        return sr.Transaction.load(self.env, self.env.p(sr.last(self.env)['dir']))

    def test_exact_alias_maps_without_resolving_a_leaf_link_or_loosening_general_guard(self):
        self.assertEqual(self.env.target(self.path), self.file)
        self.alias.unlink()
        self.alias.symlink_to('/usr/local/bin')
        self.assertEqual(self.env.target(self.path), self.file)
        with self.assertRaises(sr.StepError):
            sr.no_symlink_parents(self.env.p(self.path))
        private = self.root / 'private'
        private.write_bytes(b'private fixture must not be read')
        self.file.unlink()
        self.file.symlink_to(private)
        with patch.object(Path, 'read_bytes', side_effect=AssertionError('no target content')):
            self.assertEqual(sr.file_state(self.env, self.path)['type'], 'symlink')

    def test_untrusted_alias_destinations_ownership_and_directory_modes_are_rejected(self):
        for link in ('../outside', '/tmp', '../local/bin', 'bin/../bin'):
            self.alias.unlink()
            self.alias.symlink_to(link)
            with self.subTest(link=link), self.assertRaises(sr.StepError):
                self.env.target(self.path)
        self.alias.unlink()
        self.alias.symlink_to('bin')
        for directory in self.owners:
            self.owners[directory] = 1
            with self.subTest(owner=directory), self.assertRaises(sr.StepError):
                self.env.target(self.path)
            self.owners[directory] = 0
        self.bin.chmod(0o777)
        with self.assertRaises(sr.StepError):
            self.env.target(self.path)

    def test_symlinked_destination_or_extra_parent_is_rejected_before_file_reads(self):
        parked = self.local / 'parked'
        self.bin.rename(parked)
        self.bin.symlink_to(parked)
        with patch.object(Path, 'read_bytes', side_effect=AssertionError('no content')):
            with self.assertRaises(sr.StepError):
                sr.file_state(self.env, self.path)
        self.bin.unlink()
        parked.rename(self.bin)
        (self.bin / 'nested').symlink_to(self.root)
        with self.assertRaises(sr.StepError):
            self.env.target('/usr/local/sbin/nested/private')

    def test_symbolic_ancestor_is_refused_before_reading_the_alias(self):
        outside = self.root / 'outside'
        outside.mkdir()
        (outside / 'sbin').symlink_to('bin')
        self.local.rename(self.root / 'parked-local')
        self.local.symlink_to(outside)
        with patch.object(sr.os, 'readlink', side_effect=AssertionError('no alias metadata through external parent')):
            with self.assertRaises(sr.StepError):
                self.env.target(self.path)

    def test_nested_alias_parents_must_be_trusted_before_inspecting_children(self):
        nested = self.bin / 'nested'
        nested.mkdir()
        secret_child = nested / 'private'
        original = Path.lstat
        def no_private_metadata(path, *args, **kwargs):
            if path == secret_child:
                raise AssertionError('no metadata below an untrusted parent')
            return original(path, *args, **kwargs)
        with patch.object(Path, 'lstat', no_private_metadata):
            self.owners[nested] = 1
            with self.assertRaisesRegex(sr.StepError, 'não confiável'):
                self.env.target('/usr/local/sbin/nested/private/helper')
            self.owners[nested] = 0
            for mode in (0o775, 0o757):
                nested.chmod(mode)
                with self.subTest(mode=mode), self.assertRaisesRegex(sr.StepError, 'não confiável'):
                    self.env.target('/usr/local/sbin/nested/private/helper')
        nested.chmod(0o755)
        self.assertEqual(self.env.target('/usr/local/sbin/nested/private/helper'), secret_child / 'helper')

    def test_nested_missing_parents_are_revalidated_after_creation(self):
        nested = self.bin / 'nested'
        path = '/usr/local/sbin/nested/helper'
        self.tx['files'] = [entry(path, b'nested fixture')]
        self.owners[nested] = 0
        self.assertEqual(sr.apply(self.env, self.tx), 0)
        self.assertEqual((nested / 'helper').read_bytes(), b'nested fixture')
        self.assertEqual(sr.rollback(self.env), 0)
        self.assertFalse(nested.exists())

    def test_ordinary_sbin_directory_keeps_its_own_path(self):
        self.alias.unlink()
        self.alias.mkdir()
        self.assertEqual(self.env.target(self.path), self.alias / 'fixture-helper')
        self.assertEqual(sr.apply(self.env, self.tx), 0)
        self.assertEqual(self.transaction().j['files'][0]['resolved_path'], self.path)
        self.assertEqual(sr.rollback(self.env), 0)
        self.assertFalse((self.alias / 'fixture-helper').exists())
        self.assertEqual(self.file.read_bytes(), b'previous fixture')

    def test_new_journal_pins_physical_destination_and_keeps_legacy_backup_path(self):
        self.assertEqual(sr.apply(self.env, self.tx), 0)
        tx = self.transaction()
        record = tx.j['files'][0]
        self.assertEqual(record['path'], self.path)
        self.assertEqual(record['resolved_path'], '/usr/local/bin/fixture-helper')
        self.assertEqual(tx.backup_path(self.path).read_bytes(), b'previous fixture')
        self.assertFalse(tx.backup_path('/usr/local/bin/fixture-helper').exists())
        self.assertEqual(sr.rollback(self.env), 0)
        self.assertEqual(self.file.read_bytes(), b'previous fixture')
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o640)

    def test_legacy_journal_without_resolution_can_recover_with_explicit_warning(self):
        problems, wanted = sr.preflight(self.env, self.tx)
        self.assertFalse(problems)
        tx = sr.begin(self.env, self.tx, wanted)
        del tx.j['files'][0]['resolved_path']
        tx.apply_files(wanted)
        self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(self.file.read_bytes(), b'previous fixture')
        self.assertTrue(any('legado' in w for w in sr.last(self.env)['recovery_warnings']))

    def test_changed_resolution_blocks_force_before_service_undo_and_can_be_retried(self):
        self.tx['actions'] = [dict(kind='enable', group='fixture', unit='greetd.service')]
        self.assertEqual(sr.apply(self.env, self.tx), 0)
        self.alias.unlink()
        self.alias.mkdir()
        decoy = self.alias / 'fixture-helper'
        decoy.write_bytes(b'new fixture')
        self.assertEqual(sr.rollback(self.env, force=True), 1)
        self.assertEqual(self.runner.enabled['greetd.service'], 'enabled')
        self.assertEqual(self.file.read_bytes(), b'new fixture')
        self.assertEqual(decoy.read_bytes(), b'new fixture')
        decoy.unlink()
        self.alias.rmdir()
        self.alias.symlink_to('bin')
        self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(self.file.read_bytes(), b'previous fixture')
        self.assertEqual(self.runner.enabled['greetd.service'], 'disabled')

    def test_alias_collisions_and_preflight_resolution_changes_fail_before_a_journal(self):
        duplicate = dict(self.tx, files=[*self.tx['files'], entry('/usr/local/bin/fixture-helper', b'other')])
        with self.assertRaisesRegex(sr.StepError, 'preflight'):
            sr.apply(self.env, duplicate)
        self.assertFalse(self.env.p(sr.BACKUPS).exists())
        problems, wanted = sr.preflight(self.env, self.tx)
        self.assertFalse(problems)
        self.alias.unlink()
        self.alias.mkdir()
        with self.assertRaisesRegex(sr.StepError, 'após preflight'):
            sr.begin(self.env, self.tx, wanted)
        self.assertFalse(self.env.p(sr.BACKUPS).exists())

    def test_frontend_reuses_the_same_mapping_without_requesting_privilege(self):
        policy = sr.managed_target
        with patch.object(system.root_helper, 'managed_target', side_effect=lambda path: policy(path, self.root)), \
                patch.object(system.subprocess, 'run', side_effect=AssertionError('no privilege')):
            self.assertEqual(system.live(self.path, {}), b'previous fixture')

    def test_resolution_is_revalidated_at_write_after_parent_preparation(self):
        original = sr.make_parents
        def changed_after_prepare(env, directory):
            created = original(env, directory)
            self.alias.unlink()
            self.alias.mkdir()
            return created
        with patch.object(sr, 'make_parents', side_effect=changed_after_prepare):
            self.assertEqual(sr.apply(self.env, self.tx), 1)
        self.assertEqual(sr.last(self.env)['status'], 'rollback_incomplete')
        self.assertEqual(self.file.read_bytes(), b'previous fixture')
        self.assertFalse((self.alias / 'fixture-helper').exists())
        self.alias.rmdir()
        self.alias.symlink_to('bin')
        self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(self.file.read_bytes(), b'previous fixture')
