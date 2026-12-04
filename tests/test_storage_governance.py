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
from storage_governance import build_inventory, builds, discovery, history, internalize, mounts, policy, producers, remediation, retention, runtime_trace, transactions
import storage_mount_guard_admin as mount_admin
from storage_governance.common import command, lock, private_directory, write_json


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def test_underlay_recovery_uses_persistent_identity_across_boots(self):
        from argparse import Namespace
        current = {'uid': 0, 'gid': 0, 'mode': 0, 'inode': 42, 'device': 56}
        saved = dict(current, device=40)
        self.assertTrue(mount_admin.same_metadata(current, saved))
        self.assertFalse(mount_admin.same_metadata(dict(current, inode=43), saved))
        identity = {'uuid': 'internal-id', 'fstype': 'btrfs', 'fsroot': '/root'}
        args = Namespace(uuid='external-id', adopt_underlay_uuid=None)
        prior = {'schema': 2, 'uuid': args.uuid, 'target': '/mnt/ssd', 'underlay_identity': identity}
        mount_admin.verify_journal(prior, Path('/mnt/ssd'), args, identity)
        with self.assertRaises(ValueError):
            mount_admin.verify_journal(prior, Path('/mnt/ssd'), args, dict(identity, uuid='other'))
        prior['schema'] = 1
        with self.assertRaises(ValueError):
            mount_admin.verify_journal(prior, Path('/mnt/ssd'), args, identity)
        args.adopt_underlay_uuid = identity['uuid']
        mount_admin.verify_journal(prior, Path('/mnt/ssd'), args, identity)

    def test_native_unhealthy_backup_is_valid_metadata_and_alerts(self):
        path = self.root / '.config/containers/Postgres/postgres-ops/scripts/postgresctl.py'
        path.parent.mkdir(parents=True)
        path.touch()
        probe = {'ok': False, 'returncode': 2, 'error': None,
                 'stdout': json.dumps({'status': 'STALE', 'age_hours': 180, 'independent_copy': 'MISSING'})}
        with patch.object(producers, 'command', return_value=probe):
            result = producers.postgres(self.root)
        self.assertTrue(result['ok'])
        self.assertEqual(result['status'], 'STALE')
        report = {'internal': {'free_bytes': 100}, 'resources': [], 'critical_paths': [], 'services': {},
                  'producers': {'postgres-ops': result}}
        notices = history.alerts(report, {'internal_free_warning_gib': 0})
        self.assertEqual({row['id'] for row in notices}, {'backup:postgres-ops', 'backup-copy:postgres-ops'})

    def test_syncthing_metadata_refuses_entities_and_keeps_folders(self):
        config = self.root / 'config.xml'
        probe = {'ok': True, 'stdout': f'Configuration file:\n\t{config}\n'}
        config.write_text('<configuration><folder path="/data/a" type="sendreceive" paused="false"/>'
                          '<device id="SECRET"/></configuration>')
        with patch.object(producers, 'command', return_value=probe):
            result = producers.syncthing(self.root)
        self.assertEqual(result['folders'], [{'path': '/data/a', 'paused': 'false', 'type': 'sendreceive'}])
        config.write_text('<!DOCTYPE c [<!ENTITY x "y">]><configuration>&x;</configuration>')
        with patch.object(producers, 'command', return_value=probe), self.assertRaises(ValueError):
            producers.syncthing(self.root)

    def test_transaction_report_never_proposes_recovery_or_current_rollback(self):
        home = self.root / 'home'
        backups = home / '.local/state/hyprland-setup/backups'
        backups.mkdir(parents=True, mode=0o700)
        for path in (home, home / '.local', home / '.local/state', backups.parent):
            path.chmod(0o700)
        state = {'type': 'file', 'sha256': '0' * 64, 'mode': 0o644}

        def journal(name, status, target='.a'):
            directory = backups / name
            directory.mkdir(mode=0o700)
            record = {'target': target, 'before': {'type': 'absent'}, 'after': state}
            (directory / 'transaction.json').write_text(json.dumps(
                {'schema': 1, 'home': str(home), 'status': status, 'records': [record]}))
            (directory / 'transaction.json').chmod(0o600)

        journal('repo-20260101-000000-old', 'applied')
        journal('repo-20260102-000000-new', 'applied')
        journal('repo-20260103-000000-int', 'prepared', '.b')
        (backups / 'manual-snapshot').mkdir(mode=0o700)
        system = self.root / 'system'
        for name, status, path in (('20260101-a', 'done', '/etc/x'), ('20260102-b', 'done', '/etc/x'),
                                   ('20260103-c', 'files', '/etc/y')):
            (system / name).mkdir(parents=True)
            (system / name / 'journal.json').write_text(json.dumps(
                {'status': status, 'files': [{'path': path, 'change': True}], 'actions': []}))
        (system / '20251001-legacy').mkdir()
        spec = {'transaction_retention': {'home': {'keep_latest': 0, 'min_age_days': 0},
                                          'system': {'keep_latest': 0, 'min_age_days': 0}}}
        result = transactions.report(spec, home=home, system_base=system, now=time.time() + 400 * 86400)
        classes = {Path(r['path']).name: r['class'] for scope in result['entries'].values() for r in scope}
        self.assertEqual(classes, {
            'repo-20260101-000000-old': 'expirable-candidate', 'repo-20260102-000000-new': 'current-rollback',
            'repo-20260103-000000-int': 'required-for-recovery', 'manual-snapshot': 'unrecognized',
            '20260101-a': 'expirable-candidate', '20260102-b': 'current-rollback',
            '20260103-c': 'required-for-recovery', '20251001-legacy': 'unrecognized'})
        self.assertFalse(result['deletes'])
        self.assertFalse(result['survives_internal_disk_loss'])
        strict = {'transaction_retention': {'home': {'keep_latest': 5, 'min_age_days': 0},
                                            'system': {'keep_latest': 0, 'min_age_days': 1000}}}
        result = transactions.report(strict, home=home, system_base=system, now=time.time() + 400 * 86400)
        self.assertEqual(result['summary']['home']['candidates'], [])
        self.assertEqual(result['summary']['system']['candidates'], [])

    def retention_tree(self):
        home = self.root / 'home'
        rootdir = home / 'scratch'
        rootdir.mkdir(parents=True)
        spec = {'critical_paths': [str(home / '.cargo')], 'resources': []}
        old = time.time() - 72 * 3600

        def make(name, data=b'x' * 4096, mtime=old):
            path = rootdir / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            os.utime(path, (mtime, mtime))
            return path
        return home, rootdir, spec, make

    def test_retention_age_rule_keeps_recent_in_use_links_and_hardlinks(self):
        home, rootdir, spec, make = self.retention_tree()
        expired = make('a/old.log')
        fresh = make('new.log', mtime=time.time())
        held = make('held.log')
        linked = make('linked.log')
        os.link(linked, home / 'outside-hardlink')
        outside = home / 'outside.txt'
        outside.write_text('keep')
        os.utime(outside, (0, 0))
        (rootdir / 'link').symlink_to(outside)
        rule = {'id': 'scratch', 'path': str(rootdir), 'enabled': True, 'max_age_seconds': 48 * 3600}
        with open(held, 'rb'):
            receipt = retention.run(rule, spec, self.root / 'state', home=home)
        self.assertEqual([r['path'] for r in receipt['removed']], [str(expired)])
        self.assertTrue(fresh.exists() and held.exists() and linked.exists() and outside.exists())
        self.assertEqual(receipt['preserved'], {'recent-write': 1, 'in-use': 1, 'hardlink': 1, 'symlink': 1})
        log = self.root / 'state/retention/scratch/receipts.jsonl'
        self.assertEqual(len(log.read_text().splitlines()), 1)
        self.assertFalse(retention.due(rule, self.root / 'state', time.time() + 60))
        self.assertTrue(retention.due(rule, self.root / 'state', time.time() + 3601))
        self.assertFalse(retention.due(dict(rule, enabled=False), self.root / 'state', time.time() + 7200))

    def test_retention_size_rule_removes_oldest_and_reports_protected_excess(self):
        home, rootdir, spec, make = self.retention_tree()
        first = make('1', mtime=time.time() - 3 * 3600)
        make('2', mtime=time.time() - 2 * 3600)
        make('3', mtime=time.time() - 60)
        rule = {'id': 's', 'path': str(rootdir), 'enabled': True, 'max_bytes': 2 * 4096}
        plan = retention.evaluate(rule, spec, home=home)
        self.assertEqual([r['path'] for r in plan['remove']], [str(first)])
        plan = retention.evaluate(dict(rule, max_bytes=1), spec, home=home)
        self.assertEqual(len(plan['remove']), 2)
        self.assertEqual(plan['bytes_over_limit'], 4096 - 1)

    def test_retention_release_and_verified_copy_conditions(self):
        home, rootdir, spec, make = self.retention_tree()
        done = make('campaign-a/result.bin', b'payload')
        make('campaign-a/RELEASED')
        pending = make('campaign-b/result.bin', b'payload')
        copy = self.root / 'ssd/copy'
        (copy / 'campaign-a').mkdir(parents=True)
        (copy / 'campaign-a/result.bin').write_bytes(b'payload')
        rule = {'id': 't', 'path': str(rootdir), 'enabled': True, 'max_age_seconds': 3600,
                'release_marker': 'RELEASED', 'verified_copy': str(copy)}
        external = {'mountpoint': str(self.root / 'ssd'), 'uuid': 'u', 'fstype': 'ext4'}
        plan = retention.evaluate(rule, spec, home=home, external=None)
        self.assertEqual(plan['remove'], [])
        self.assertEqual(plan['preserved'], {'external-copy-unavailable': 1, 'release-marker': 1, 'not-released': 1})
        with patch.object(retention.mounts, 'validate'):
            plan = retention.evaluate(rule, spec, home=home, external=external)
            self.assertEqual([r['path'] for r in plan['remove']], [str(done)])
            (copy / 'campaign-a/result.bin').write_bytes(b'different')
            self.assertEqual(retention.evaluate(rule, spec, home=home, external=external)['remove'], [])
        self.assertTrue(pending.exists())
        make('RELEASED')
        make('loose.bin', b'payload')
        (copy / 'loose.bin').write_bytes(b'payload')
        with patch.object(retention.mounts, 'validate'):
            plan = retention.evaluate(rule, spec, home=home, external=external)
        self.assertNotIn(str(rootdir / 'loose.bin'), [r['path'] for r in plan['remove']])
        self.assertNotIn(str(pending), [r['path'] for r in plan['remove']])

    def test_retention_refuses_home_and_protected_roots(self):
        home, rootdir, spec, make = self.retention_tree()
        (home / '.cargo/registry').mkdir(parents=True)
        for path in (home, home / '.cargo/registry', home / '.local/state/x', self.root):
            path.mkdir(parents=True, exist_ok=True)
            rule = {'id': 'x', 'path': str(path), 'enabled': True, 'max_age_seconds': 60}
            with self.assertRaises(ValueError):
                retention.evaluate(rule, spec, home=home)
        with self.assertRaises(ValueError):
            retention.validate_rule({'id': 'x', 'path': '/tmp', 'enabled': True})
        self.assertEqual(retention.duration('48h'), 48 * 3600)
        self.assertEqual(retention.size('10G'), 10 * 1024 ** 3)
        self.assertEqual(retention.human_size(retention.size('2M')), '2 MiB')
        self.assertEqual(retention.human_duration(retention.duration('48h')), '2d')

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

    def test_runtime_environment_is_a_path_allowlist(self):
        raw = b'PIF_TOKEN=hidden\0PIP_CACHE_DIR=/internal/pip\0VIRTUAL_ENV=/project/.venv\0OTHER_SECRET=hidden\0UV_CACHE_DIR=relative\0'
        result = discovery.path_environment(raw)
        self.assertEqual(result, {'PIP_CACHE_DIR': '/internal/pip', 'VIRTUAL_ENV': '/project/.venv'})
        self.assertNotIn('hidden', json.dumps(result))

    def test_container_mount_lookup_is_lexical_and_uses_longest_prefix(self):
        rows = [{'target': '/', 'fstype': 'overlay'}, {'target': '/config', 'fstype': 'btrfs'}]
        self.assertEqual(discovery.lexical_mount('/config/data.sqlite', rows)['fstype'], 'btrfs')
        self.assertEqual(discovery.lexical_mount('/configuration/data.sqlite', rows)['fstype'], 'overlay')

    def test_native_trace_parse_keeps_open_operation_distinct_from_written_bytes(self):
        text = 'TIME(s)       UID   PID    COMM               FD ERR FLAGS    MODE PATH\n'
        text += f"0.001000000   1000  1234   {'worker with gap':16s}    9   0 0000002 n/a  /project/file with spaces\n"
        result = runtime_trace.parse(text)
        self.assertEqual(result['unparsed_lines'], 0)
        event = result['events'][0]
        self.assertEqual(event['path'], '/project/file with spaces')
        self.assertEqual(event['operation'], 'open')
        self.assertTrue(event['write_capable'])
        self.assertNotIn('write_bytes', event)
        limited = runtime_trace.parse(text, max_events=0)
        self.assertEqual(limited['omitted_by_retention_limit'], 1)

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

    def shader_fixture(self):
        project = self.root / 'project'
        profile = project / '.build/task/profile'
        shader = profile / 'cache/mesa_shader_cache'
        (shader / '00').mkdir(parents=True)
        (shader / '00/generated').write_text('synthetic generated shader')
        (profile / 'private-source').write_text('preserve source and other profile data')
        target = project / '.build/task/sdk/windows/target'
        target.mkdir(parents=True)
        (target / 'native-sdk').write_text('preserve SDK input in target')
        state = private_directory(self.root / 'state')
        write_json(state / 'build-inventory.json', {'project': str(project), 'nodes': [
            {'path': str(profile), 'kind': 'protected-test-profile'}]})
        runtime = {'processes': [], 'complete': True}
        return project, profile, shader, target, state, runtime

    def test_shader_prune_needs_exact_plan_and_preserves_non_cache_data(self):
        project, profile, shader, target, state, runtime = self.shader_fixture()
        with patch.object(remediation, 'process_snapshot', return_value=runtime):
            plan = remediation.shader_plan(project, state, {})
            with self.assertRaises(ValueError):
                remediation.shader_prune(state, 'wrong-plan', {})
            self.assertTrue(shader.exists())
            result = remediation.shader_prune(state, plan['sha256'], {})
        self.assertEqual(result['phase'], 'complete')
        self.assertEqual(result['deleted'], 1)
        self.assertFalse(shader.exists())
        self.assertTrue((profile / 'private-source').is_file())
        self.assertTrue((target / 'native-sdk').is_file())

    def test_shader_prune_refuses_changed_identity_and_active_environment(self):
        project, profile, shader, target, state, runtime = self.shader_fixture()
        with patch.object(remediation, 'process_snapshot', return_value=runtime):
            plan = remediation.shader_plan(project, state, {})
        active = {'processes': [{'pid': 12, 'start_ticks': 34, 'comm': 'coucou',
                                 'path_environment': {'XDG_CACHE_HOME': str(profile / 'cache')}}], 'complete': True}
        with patch.object(remediation, 'process_snapshot', return_value=active):
            with self.assertRaises(ValueError):
                remediation.shader_prune(state, plan['sha256'], {})
        (shader / 'another-shard').mkdir()
        with patch.object(remediation, 'process_snapshot', return_value=runtime):
            with self.assertRaises(ValueError):
                remediation.shader_prune(state, plan['sha256'], {})
        self.assertTrue((shader / '00/generated').exists())

    def test_shader_plan_refuses_incomplete_process_scope_and_target_names(self):
        project, profile, shader, target, state, runtime = self.shader_fixture()
        with patch.object(remediation, 'process_snapshot', return_value={'processes': [], 'complete': False}):
            with self.assertRaises(ValueError):
                remediation.shader_plan(project, state, {})
        with self.assertRaises(ValueError):
            remediation.allowed_shader(project, target)
        alias = profile / 'cache/mesa_shader_cache_db'
        alias.symlink_to(shader)
        with self.assertRaises(ValueError):
            remediation.allowed_shader(project, alias)


if __name__ == '__main__':
    unittest.main()
