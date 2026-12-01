"""Storage safety boundaries and measurement semantics, using synthetic data."""
import copy
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from storage_governance import build_inventory, builds, discovery, history, internalize, mounts, policy
from storage_governance.common import command, lock, private_directory, write_json


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def test_private_state_refuses_redirected_parent_and_hardlink(self):
        target = self.root / 'private'
        private_directory(target)
        (self.root / 'alias').symlink_to(target)
        with self.assertRaises(ValueError):
            write_json(self.root / 'alias' / 'state.json', {})
        original = target / 'original'
        original.write_text('preserve')
        os.link(original, target / 'state.json')
        with self.assertRaises(ValueError):
            write_json(target / 'state.json', {})
        self.assertEqual(original.read_text(), 'preserve')

    def test_existing_world_readable_state_is_rejected(self):
        path = self.root / 'state'
        path.mkdir(mode=0o755)
        path.chmod(0o755)
        with self.assertRaises(ValueError):
            private_directory(path)

    def test_atomic_private_report(self):
        path = self.root / 'state' / 'latest.json'
        write_json(path, {'ok': True})
        write_json(path, {'ok': False})
        self.assertEqual(json.loads(path.read_text()), {'ok': False})
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_exclusive_lock_refuses_second_writer(self):
        path = self.root / 'private' / 'lease.lock'
        with lock(path):
            with self.assertRaises(BlockingIOError):
                with lock(path):
                    self.fail('second writer acquired lease')
        with lock(path):
            pass

    def test_failed_probe_is_not_empty_success_and_timeout_kills_descendants(self):
        result = command([sys.executable, '-c', 'raise SystemExit(4)'])
        self.assertFalse(result['ok'])
        self.assertEqual(result['returncode'], 4)
        result = command([sys.executable, '-c', 'import time; time.sleep(20)'], timeout=0.05)
        self.assertEqual(result['error'], 'timeout')
        result = command([sys.executable, '-c', 'print("x" * 100)'], limit=20)
        self.assertEqual(result['error'], 'output-limit')

    def test_project_discovery_prunes_builds_and_does_not_follow_external(self):
        project = self.root / 'project'
        subprocess.run(['git', 'init', '-q', str(project)], check=True)
        hidden = self.root / '.build' / 'secret-project'
        hidden.mkdir(parents=True)
        (hidden / '.git').mkdir()
        (self.root / 'external').symlink_to(project)
        result = discovery.projects([self.root], 3)
        names = {r['path'] for r in result['projects']}
        self.assertIn(str(project), names)
        self.assertNotIn(str(hidden), names)
        external = next(r for r in result['projects'] if r['path'].endswith('/external'))
        self.assertFalse(external['followed'])

    def test_pid_reuse_does_not_create_spurious_write_delta(self):
        before = {'processes': [{'pid': 12, 'start_ticks': 1, 'comm': 'a', 'io': {'write_bytes': 400}}]}
        after = {'processes': [{'pid': 12, 'start_ticks': 2, 'comm': 'b', 'io': {'write_bytes': 900}}]}
        self.assertEqual(discovery.io_delta(before, after), [])
        after['processes'][0]['start_ticks'] = 1
        delta = discovery.io_delta(before, after)
        self.assertEqual(delta[0]['write_bytes'], 500)
        self.assertNotIn('net_growth', delta[0])

    def test_longest_mount_and_exact_identity_fail_closed(self):
        rows = [{'target': '/', 'fstype': 'btrfs'},
                {'target': '/mnt/external', 'fstype': 'ext4', 'uuid': 'expected', 'options': 'rw,noatime'}]
        self.assertEqual(mounts.for_path('/mnt/external/data', rows)['fstype'], 'ext4')
        self.assertEqual(mounts.for_path('/mnt/external-other/data', rows)['fstype'], 'btrfs')
        config = {'mountpoint': '/mnt/external', 'uuid': 'expected', 'fstype': 'ext4'}
        with self.assertRaises(ValueError):
            mounts.validate(config, rows[:1])
        with self.assertRaises(ValueError):
            mounts.validate(dict(config, uuid='different'), rows)
        with self.assertRaises(ValueError):
            mounts.validate(dict(config, fstype='btrfs'), rows)
        with self.assertRaises(ValueError):
            mounts.validate(dict(config, uuid=None), rows)
        with self.assertRaises(ValueError):
            mounts.validate(config, rows + rows[1:])

    def test_failed_mount_never_runs_child_or_creates_mountpoint(self):
        marker = self.root / 'executed'
        with patch.object(mounts, 'validate', side_effect=ValueError('not mounted')):
            with self.assertRaises(ValueError):
                mounts.external_run({'mountpoint': '/absent', 'uuid': 'x', 'fstype': 'ext4'},
                                    [sys.executable, '-c', f'open({str(marker)!r}, "w").close()'], Path('cli'))
        self.assertFalse(marker.exists())

    def test_no_namespace_fallback(self):
        with patch.object(mounts, 'validate'), patch.object(mounts.subprocess, 'call', return_value=1) as run:
            self.assertEqual(mounts.external_run({'mountpoint': '/mnt/external', 'uuid': 'x', 'fstype': 'ext4'}, ['true'], Path('cli')), 1)
            argv = run.call_args.args[0]
            self.assertIn('--propagation', argv)
            self.assertIn('private', argv)
            self.assertEqual(run.call_count, 1)

    def test_critical_policy_cannot_be_externalized(self):
        spec = json.loads(policy.DEFAULT.read_text())
        spec['resources'][0]['placement'] = 'external'
        path = self.root / 'policy.json'
        path.write_text(json.dumps(spec))
        with self.assertRaises(ValueError):
            policy.load(path)

    def test_history_retention_and_net_growth(self):
        state = self.root / 'state'
        spec = {'history_samples': 2, 'history_days': 14, 'internal_free_warning_gib': 0}
        report = {'timestamp': time.time(), 'boot_id': 'synthetic', 'elapsed_seconds': 0.1,
                  'internal': {'free_bytes': 100}, 'services': {}, 'critical_paths': [],
                  'resources': [{'id': 'example', 'accounted_bytes': 20, 'soft_gib': 1}], 'io_activity': []}
        for size in (20, 50, 25):
            current = copy.deepcopy(report)
            current['resources'][0]['accounted_bytes'] = size
            history.save(state, current, spec)
        self.assertEqual(current['growth'][0]['accounted_net_bytes'], -25)
        db = sqlite3.connect(state / 'history.sqlite3')
        self.addCleanup(db.close)
        self.assertEqual(db.execute('SELECT count(*) FROM samples').fetchone()[0], 2)
        self.assertEqual(db.execute('SELECT count(*) FROM resources').fetchone()[0], 2)
        self.assertEqual((state / 'history.sqlite3').stat().st_mode & 0o777, 0o600)
        self.assertFalse((state / 'history.sqlite3-wal').exists())

    def test_soft_limit_does_not_imply_recovery_or_delete(self):
        report = {'internal': {'free_bytes': 100}, 'services': {}, 'critical_paths': [],
                  'resources': [{'id': 'large', 'accounted_bytes': 2 * 1024**3, 'soft_gib': 1}]}
        result = history.alerts(report, {'internal_free_warning_gib': 0})
        self.assertIn('physical recovery unknown', result[0]['reason'])

    def test_build_rejects_non_cargo_and_networked_commands(self):
        for argv in (['sh', '-c', 'true'], ['cargo', 'clean'], ['cargo', 'build', '--locked']):
            with self.assertRaises(ValueError):
                builds.run(self.root, argv, 'sdk')
        self.assertFalse((self.root / '.build/storage-governance').exists())

    def test_build_identity_changes_with_toolchain_flags_lock_and_sdk(self):
        (self.root / 'Cargo.lock').write_text('one')
        def fake(argv, **kwargs):
            return {'ok': True, 'stdout': 'compiler-A' if '-Vv' in argv else 'identity'}
        with patch.object(builds, 'command', side_effect=fake):
            one, _ = builds.identity(self.root, ['cargo', 'build', '--offline', '--locked'], 'sdk-A')
            two, _ = builds.identity(self.root, ['cargo', 'build', '--release', '--offline', '--locked'], 'sdk-A')
            three, _ = builds.identity(self.root, ['cargo', 'build', '--offline', '--locked'], 'sdk-B')
            (self.root / 'Cargo.lock').write_text('two')
            four, _ = builds.identity(self.root, ['cargo', 'build', '--offline', '--locked'], 'sdk-A')
        self.assertEqual(len({one, two, three, four}), 4)

    def test_build_plan_honors_real_lease_and_never_deletes(self):
        bucket = private_directory(self.root / '.build/storage-governance' / 'example')
        receipt = {'completed': time.time() - 20 * 86400, 'retention_days': 14}
        write_json(bucket / 'receipt.json', receipt)
        with lock(bucket / 'lease.lock'):
            result = builds.plan(self.root)
            self.assertTrue(result[0]['lease_active'])
            self.assertFalse(result[0]['retention_expired'])
        result = builds.plan(self.root)
        self.assertTrue(result[0]['retention_expired'])
        self.assertTrue(result[0]['destructive_approval_required'])
        self.assertTrue(bucket.exists())

    def test_profile_copy_rejects_escape_and_cycles(self):
        source = self.root / 'source'
        source.mkdir()
        (source / 'escape').symlink_to('/etc/passwd')
        with self.assertRaises(ValueError):
            internalize.tree_boundary(source, source)
        (source / 'escape').unlink()
        (source / 'cycle').symlink_to(source)
        with self.assertRaises(ValueError):
            internalize.tree_boundary(source, source)

    def test_build_inventory_prunes_cache_but_retains_source_references(self):
        build = self.root / '.build'
        target = build / 'task/sdk/windows/target'
        target.mkdir(parents=True)
        (build / 'task/prepare.py').write_text("from pathlib import Path\ncache = Path('.build/task/sdk/windows/target')\n")
        profile = build / 'task/profile'
        (profile / 'cache/mesa/00').mkdir(parents=True)
        (profile / 'cache/mesa/00/data').write_text('shader')
        spec = {'max_processes': 1, 'max_fds_per_process': 1, 'build_directory_limit': 100, 'build_node_limit': 100}
        with patch.object(build_inventory, 'process_snapshot', return_value={'processes': [], 'complete': True}):
            result = build_inventory.inspect(self.root, spec)
        self.assertTrue(result['complete'])
        self.assertLess(result['directories_visited'], 10)
        node = next(n for n in result['nodes'] if n['path'] == str(target))
        self.assertTrue(node['references'])
        self.assertEqual(node['classification'], 'protected')

    def test_reversible_profile_migration_materializes_nested_links(self):
        home = self.root / 'home'
        (home / '.config').mkdir(parents=True)
        external = self.root / 'external'
        source = external / 'Tesy/app-state/vscode'
        source.mkdir(parents=True)
        shared = external / 'Tesy/shared-records'
        shared.mkdir()
        (shared / 'settings').write_text('private synthetic settings')
        (source / 'settings').symlink_to(shared / 'settings')
        (home / '.config/Code').symlink_to(source)
        config = {'mountpoint': str(external), 'uuid': 'synthetic', 'fstype': 'ext4'}
        state = self.root / 'state'
        with patch.object(mounts, 'validate'):
            preview = internalize.vscode(home, config, state)
            self.assertFalse(preview['applied'])
            self.assertTrue((home / '.config/Code').is_symlink())
            result = internalize.vscode(home, config, state, apply=True)
        self.assertTrue(result['applied'])
        self.assertFalse((home / '.config/Code').is_symlink())
        self.assertFalse((home / '.config/Code/settings').is_symlink())
        self.assertEqual((home / '.config/Code/settings').read_text(), 'private synthetic settings')
        retained = Path(result['retained_external_link'])
        self.assertTrue(retained.is_symlink())
        self.assertTrue((source / 'settings').is_symlink())
        internalize.exchange(retained, home / '.config/Code')
        self.assertTrue((home / '.config/Code').is_symlink())


if __name__ == '__main__':
    unittest.main()
