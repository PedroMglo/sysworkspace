"""Owned sysctl intent and effective values remain separate; all reads use fixtures."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, drift, sysctl_checks as checks, verification


class SysctlChecksTests(unittest.TestCase):
    def source(self, root, name, text, group='performance'):
        path = root / 'domains/hardware/files/etc/sysctl.d' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return dict(path='/etc/sysctl.d/' + name, source=str(path.relative_to(root)), group=group, domain='hardware')

    def test_numeric_scalar_syntax_preserves_evidence_lines_without_shell_evaluation(self):
        self.assertEqual(checks.assignments('# comment\n ; comment\n vm.swappiness = 020\n\nvm.test=-1\n'),
                         [dict(key='vm.swappiness', value=20, line=3), dict(key='vm.test', value=-1, line=5)])

    def test_unsupported_source_features_are_explicit_errors(self):
        for text in ('-vm.swappiness=20', 'vm/test=20', 'vm.*=20', 'vm.test=1 2', 'vm.test=20 # comment',
                     'vm.test=$(PRIVATE_COMMAND)', 'vm.test=PRIVATE_VALUE', 'vm..test=20', 'vm.test',
                     'vm.test=' + '1' * 65, '#' * (1024 * 1024 + 1)):
            with self.subTest(text=text[:70]), self.assertRaises(ValueError):
                checks.assignments(text)

    def test_duplicate_assignments_are_rejected_even_when_values_are_identical(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = self.source(root, '90-one.conf', 'vm.swappiness=20\n')
            second = self.source(root, '99-two.conf', '# selected\nvm.swappiness=20\n')
            with self.assertRaisesRegex(ValueError, 'Duplicate'):
                checks.definitions(root, {'files': [first, second]})
            first = self.source(root, '90-one.conf', 'vm.swappiness=20\nvm.swappiness=20\n')
            with self.assertRaisesRegex(ValueError, 'Duplicate'):
                checks.definitions(root, {'files': [first]})

    def test_each_parameter_has_one_authoritative_source_and_can_change_independently(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = self.source(root, '99-swappiness.conf', 'vm.swappiness=37\n')
            second = self.source(root, '99-performance.conf', 'vm.vfs_cache_pressure=100\n')
            result = checks.definitions(root, {'files': [first, second]})
        self.assertEqual({r['key']: r['desired'] for r in result},
                         {'vm.swappiness': 37, 'vm.vfs_cache_pressure': 100})
        self.assertTrue(all(len(r['evidence']) == 1 for r in result))

    def test_conflicting_values_or_group_owners_fail_before_any_native_query(self):
        for text, group in [('vm.swappiness=30', 'performance'), ('vm.swappiness=20', 'other')]:
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                entries = [self.source(root, '90-one.conf', 'vm.swappiness=20'),
                           self.source(root, '99-two.conf', text, group)]
                with self.assertRaisesRegex(ValueError, 'Conflicting'):
                    checks.definitions(root, {'files': entries})

    def test_catalog_relates_checks_to_exact_sources_without_observing_kernel(self):
        real_open = os.open
        def repository_only(path, *args, **kwargs):
            self.assertTrue(Path(path).is_relative_to(ws.ROOT), 'Offline query must not open host metadata')
            return real_open(path, *args, **kwargs)
        with patch.object(os, 'open', side_effect=repository_only):
            data = catalog.build()
        rows = [r for r in data['resources'] if r.get('verifier') == 'sysctl-scalar']
        self.assertEqual({r['key'] for r in rows}, {'vm.swappiness', 'vm.vfs_cache_pressure'})
        for resource in rows:
            self.assertEqual(resource['domain'], 'hardware')
            self.assertEqual(resource['comparison_scope'], 'effective-kernel-parameter')
            self.assertEqual(len(resource['evidence']), 1)
            for item in resource['evidence']:
                self.assertIn(resource['id'], catalog.members(data, item['resource']))
                text = (ws.ROOT / item['path']).read_text().splitlines()[item['line'] - 1]
                self.assertIn(resource['key'], text)

    def test_effective_values_match_or_differ_without_writing_fixture(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / 'vm/swappiness'
            target.parent.mkdir()
            target.write_text('20\n')
            resource = dict(key='vm.swappiness', desired=20)
            self.assertEqual(checks.observe(resource, proc_root=root)['status'], 'ok')
            resource['desired'] = 30
            result = checks.observe(resource, proc_root=root)
            self.assertEqual((result['status'], result['current']), ('drift', 20))
            self.assertEqual(target.read_text(), '20\n')

    def test_missing_symlink_parent_leaf_and_fifo_are_unknown_without_following(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'vm').mkdir()
            target = root / 'vm/swappiness'
            resource = dict(key='vm.swappiness', desired=20)
            self.assertEqual(checks.observe(resource, proc_root=root)['status'], 'unknown')
            target.symlink_to(root / 'PRIVATE_TARGET')
            self.assertEqual(checks.observe(resource, proc_root=root)['status'], 'unknown')
            target.unlink()
            os.mkfifo(target)
            self.assertEqual(checks.observe(resource, proc_root=root)['status'], 'unknown')
            target.unlink()
            (root / 'vm').rmdir()
            (root / 'vm').symlink_to(root / 'PRIVATE_DIRECTORY')
            self.assertEqual(checks.observe(resource, proc_root=root)['status'], 'unknown')

    def test_non_scalar_oversized_and_invalid_responses_never_leak_raw_values(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / 'vm/test'
            target.parent.mkdir()
            for value in (b'PRIVATE_VALUE\n', b'20 30\n', b'x' * 4097, b'\xff', b''):
                target.write_bytes(value)
                result = checks.observe(dict(key='vm.test', desired=20), proc_root=root)
                self.assertEqual(result['status'], 'unknown')
                self.assertNotIn('PRIVATE', str(result))

    def test_unsafe_parameter_names_fail_before_opening_procfs(self):
        with patch.object(os, 'open', side_effect=AssertionError('No open')):
            for key in ('../private', 'kernel/hostname', '-a', 'vm.test=1', 'vm.*'):
                self.assertEqual(checks.observe(dict(key=key, desired=20))['status'], 'unknown')

    def test_dispatch_is_explicit_and_does_not_load_a_network_adapter_for_sysctl(self):
        with patch.object(verification.network_checks, 'observe', side_effect=AssertionError('No network')), \
                patch.object(checks, 'observe', return_value={'status': 'ok'}) as observe:
            self.assertEqual(verification.observe({'verifier': 'sysctl-scalar'}, ws.ROOT), {'status': 'ok'})
            observe.assert_called_once()
            self.assertEqual(verification.observe({'verifier': 'unsupported'}, ws.ROOT)['status'], 'unknown')

    def test_drift_obeys_group_selection_and_separates_effective_kernel_difference(self):
        with patch.object(verification, 'observe', return_value=dict(status='drift', current=60, reason='fixture')) as observe, \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('No command')):
            data = drift.collect(ws, Path('/unused'), 'portable', system_groups=['journald'], component='check:sysctl:vm.swappiness')
            self.assertEqual(data['resources'][0]['status'], 'excluded')
            observe.assert_not_called()
            data = drift.collect(ws, Path('/unused'), 'portable', system_groups=['performance'], component='check:sysctl:vm.swappiness')
        self.assertEqual(data['summary']['runtime_differences'], 1)
        self.assertEqual(data['summary']['persistent_drift'], 0)
        observe.assert_called_once()
