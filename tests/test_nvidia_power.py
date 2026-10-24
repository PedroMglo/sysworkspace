"""One declared driver flag can be checked without loading or waking the GPU."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, drift, nvidia_power as checks, verification


class NvidiaPowerTests(unittest.TestCase):
    def source(self, root, text, name='nvidia-s0ix.conf', group='power'):
        path = root / 'domains/hardware/files/etc/modprobe.d' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return dict(path='/etc/modprobe.d/' + name, source=str(path.relative_to(root)),
                    group=group, domain='hardware')

    def resource(self, desired=1):
        return dict(key=checks.KEY, desired=desired)

    def test_source_value_and_evidence_are_derived_without_a_second_desired_setting(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for value in (0, 1):
                entry = self.source(root, '# hardware choice\n options nvidia ' + checks.KEY + '=' + str(value) + '\n')
                definition, = checks.definitions(root, dict(files=[entry]))
                self.assertEqual(definition['desired'], value)
                self.assertEqual(definition['group'], 'power')
                self.assertEqual(definition['evidence'], [dict(resource='system:' + checks.TARGET,
                    path=entry['source'], line=2)])
                self.assertNotIn('source', definition)

    def test_source_absence_does_not_invent_intent_or_read_other_files(self):
        with patch.object(Path, 'read_text', side_effect=AssertionError('No source read')):
            self.assertEqual(checks.definitions(Path('/unused'), dict(files=[])), [])
            self.assertEqual(checks.definitions(Path('/unused'), dict(files=[dict(path='/etc/modprobe.d/other.conf')])), [])

    def test_unsupported_source_syntax_needs_explicit_review_before_any_native_read(self):
        for text in ('', '# only comment', 'options nvidia ' + checks.KEY + '=2',
                     'options nvidia ' + checks.KEY + '=$(PRIVATE_COMMAND)',
                     'options other ' + checks.KEY + '=1', 'options nvidia ' + checks.KEY + '=1 # comment',
                     'options nvidia ' + checks.KEY + '=1 ExtraOption=1',
                     'options nvidia ' + checks.KEY + '=1\noptions nvidia ' + checks.KEY + '=1',
                     'include /etc/private', '#' * (checks.LIMIT + 1)):
            with tempfile.TemporaryDirectory() as temporary, self.subTest(text=text[:70]):
                root = Path(temporary)
                entry = self.source(root, text)
                with self.assertRaises(ValueError):
                    checks.definitions(root, dict(files=[entry]))

    def test_duplicate_managed_targets_or_other_assignment_fail_before_native_queries(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = self.source(root, 'options nvidia ' + checks.KEY + '=1')
            for value, group in ((1, 'power'), (0, 'power'), (1, 'other')):
                second = self.source(root, 'options nvidia ' + checks.KEY + '=' + str(value), '99-other.conf', group)
                with self.subTest(value=value, group=group), self.assertRaisesRegex(ValueError, 'Duplicate'):
                    checks.definitions(root, dict(files=[first, second]))
            with self.assertRaisesRegex(ValueError, 'authoritative'):
                checks.definitions(root, dict(files=[first, dict(first)]))
            comment = self.source(root, '# ' + checks.KEY + '=0', '99-comment.conf')
            self.assertEqual(len(checks.definitions(root, dict(files=[first, comment]))), 1)
            unrelated = self.source(root, '#' * (checks.LIMIT + 1), '99-unrelated.conf')
            self.assertEqual(len(checks.definitions(root, dict(files=[first, unrelated]))), 1)

    def test_loaded_scalar_match_and_difference_preserve_unrelated_private_values_and_fixture(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / 'driver/nvidia/params'
            path.parent.mkdir(parents=True)
            data = b'TemporaryFilePath: /PRIVATE/\xff\nEnableS0ixPowerManagement: 1\nOther: PRIVATE_VALUE\n'
            path.write_bytes(data)
            for desired, status in ((1, 'ok'), (0, 'drift')):
                result = checks.observe(self.resource(desired), proc_root=root)
                self.assertEqual((result['status'], result['current']), (status, 1))
                self.assertNotIn('PRIVATE', str(result))
                self.assertEqual(path.read_bytes(), data)

    def test_missing_unloaded_symlink_parent_leaf_or_fifo_stay_unknown_without_following(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / 'driver/nvidia/params'
            path.parent.mkdir(parents=True)
            self.assertEqual(checks.observe(self.resource(), proc_root=root)['status'], 'unknown')
            path.symlink_to(root / 'PRIVATE_FILE')
            self.assertEqual(checks.observe(self.resource(), proc_root=root)['status'], 'unknown')
            path.unlink()
            os.mkfifo(path)
            self.assertEqual(checks.observe(self.resource(), proc_root=root)['status'], 'unknown')
            path.unlink()
            path.parent.rmdir()
            path.parent.symlink_to(root / 'PRIVATE_DIRECTORY')
            result = checks.observe(self.resource(), proc_root=root)
            self.assertEqual(result['status'], 'unknown')
            self.assertNotIn('PRIVATE', str(result))

    def test_malformed_missing_duplicate_or_oversized_selected_response_has_no_default(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / 'driver/nvidia/params'
            path.parent.mkdir(parents=True)
            for data in (b'', b'Other: PRIVATE_VALUE', b'EnableS0ixPowerManagement: 2',
                         b'EnableS0ixPowerManagement: 0x1', b'EnableS0ixPowerManagement: PRIVATE_VALUE',
                         b'EnableS0ixPowerManagement: \xff', b'EnableS0ixPowerManagement: 1\x00',
                         b'EnableS0ixPowerManagement: 1\nEnableS0ixPowerManagement: 1', b'x' * (checks.LIMIT + 1)):
                path.write_bytes(data)
                result = checks.observe(self.resource(), proc_root=root)
                self.assertEqual(result['status'], 'unknown')
                self.assertIsNone(result['current'])
                self.assertNotIn('PRIVATE', str(result))
            with patch.object(os, 'open', side_effect=PermissionError('PRIVATE_PATH')):
                result = checks.observe(self.resource(), proc_root=root)
            self.assertEqual(result['status'], 'unknown')
            self.assertNotIn('PRIVATE', str(result))

    def test_unsupported_resource_contract_fails_before_procfs_open(self):
        with patch.object(os, 'open', side_effect=AssertionError('No procfs read')):
            for resource in ({}, dict(key='../PRIVATE', desired=1), dict(key=checks.KEY, desired=True),
                             dict(key=checks.KEY, desired='1'), dict(key=checks.KEY, desired=2)):
                self.assertEqual(checks.observe(resource)['status'], 'unknown')

    def test_catalog_and_dispatch_reuse_only_the_declared_source_and_no_commands(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('No processes')):
            data = catalog.build()
        definition = catalog.resolve(data, 'check:nvidia-s0ix')
        self.assertEqual(definition['comparison_scope'], 'effective-driver-parameter')
        self.assertEqual(definition['desired'], 1)
        self.assertEqual(definition['manager'], 'system')
        self.assertIn(definition['id'], catalog.members(data, 'component:hardware'))
        self.assertIn(definition['id'], catalog.members(data, 'system:' + checks.TARGET))
        evidence, = definition['evidence']
        line = (ws.ROOT / evidence['path']).read_text().splitlines()[evidence['line'] - 1]
        self.assertIn(checks.KEY + '=1', line)
        with patch.object(checks, 'observe', return_value=dict(status='ok')) as observe, \
                patch.object(verification.network_checks, 'observe', side_effect=AssertionError('No network')):
            self.assertEqual(verification.observe(definition, ws.ROOT), dict(status='ok'))
        observe.assert_called_once_with(definition, ws.ROOT)

    def test_drift_group_selection_and_runtime_classification_do_not_claim_persistent_change(self):
        with patch.object(verification, 'observe', return_value=dict(status='drift', current=0, reason='fixture')) as observe, \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('No processes')):
            data = drift.collect(ws, Path('/unused'), 'portable', system_groups=['journald'], component='check:nvidia-s0ix')
            self.assertEqual(data['resources'][0]['status'], 'excluded')
            observe.assert_not_called()
            data = drift.collect(ws, Path('/unused'), 'portable', system_groups=['power'], component='check:nvidia-s0ix')
        self.assertEqual(data['summary']['runtime_differences'], 1)
        self.assertEqual(data['summary']['persistent_drift'], 0)
        observe.assert_called_once()


if __name__ == '__main__':
    unittest.main()
