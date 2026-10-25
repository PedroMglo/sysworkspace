"""Public native journals are selected explicitly; no logs, sudo or RPM writes."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import package_history as native, package_records


class PackageHistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.uid = os.getuid()
        self.older, self.newer = self.record('a' * 32, 'applied', '2026-10-24T12:00:00+00:00'), self.record(
            'b' * 32, 'needs-review', '2026-10-25T12:00:00+00:00')

    def record(self, identifier, status, updated):
        directory = self.root / native.STATE.lstrip('/') / identifier
        directory.mkdir(parents=True)
        path = directory / 'journal.json'
        row = dict(schema=1, kind='native-rpm-operation', operation_id=identifier,
            status=status, user_uid=self.uid, verified=status == 'applied', intent='permanent', profile='original',
            source_revision='c' * 40, token='d' * 64, package='example', candidate='example-0:1-1.noarch',
            repository='fixture', started=updated, updated=updated,
            rows=[dict(name='example', nevra='example-0:1-1.noarch', action='Install')],
            unexpected_private_field='must-not-appear-in-projection')
        path.write_text(json.dumps(row))
        (directory / 'logs').mkdir(mode=0o700)
        (directory / 'logs/native-output.log').write_text('private-output-must-not-be-read')
        return path

    def test_order_exact_selection_and_only_public_metadata_are_read(self):
        with patch.object(package_records, 'regular_bytes', wraps=package_records.regular_bytes) as read:
            result = native.history(self.uid, root=self.root)
        self.assertTrue(result['available'])
        self.assertEqual([row['journal'] for row in result['operations']], [str(self.newer), str(self.older)])
        self.assertEqual(read.call_count, 2)
        self.assertTrue(all(call.args[1] == 'journal.json' for call in read.call_args_list))
        self.assertNotIn('must-not', json.dumps(result))
        selected = native.operation(self.older, self.uid, root=self.root)
        self.assertEqual(selected['status'], 'applied')
        self.assertIsNone(selected['backup'])
        self.assertFalse(selected['automatic_rollback'])
        self.assertTrue(native.operation(self.newer, self.uid, root=self.root)['requires_review'])
        with self.assertRaises(ValueError):
            native.operation(self.older.parent / 'logs/native-output.log', self.uid, root=self.root)

    def test_links_writable_ancestors_corrupt_and_other_owner_are_unavailable(self):
        for variant in ('symlink', 'hardlink', 'writable-parent', 'corrupt', 'other-user'):
            with self.subTest(variant=variant), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                path = root / native.STATE.lstrip('/') / ('a' * 32) / 'journal.json'
                path.parent.mkdir(parents=True)
                path.write_bytes(self.older.read_bytes())
                if variant == 'symlink':
                    path.unlink()
                    path.symlink_to(self.older)
                elif variant == 'hardlink':
                    path.unlink()
                    os.link(self.older, path)
                elif variant == 'writable-parent':
                    path.parent.chmod(0o777)
                elif variant == 'corrupt':
                    path.write_text('{')
                else:
                    data = json.loads(path.read_text())
                    data['user_uid'] += 1
                    path.write_text(json.dumps(data))
                result = native.history(self.uid, root=root)
                self.assertEqual(result['unavailable'], 1)
                self.assertEqual(result['operations'], [])

    def test_pending_unknown_and_absent_are_distinct_and_limit_is_explicit(self):
        marker = self.root / native.ACTIVE.lstrip('/')
        marker.write_text(json.dumps(dict(operation_id='b' * 32, status='needs-review')))
        result = native.history(self.uid, root=self.root, limit=1)
        self.assertTrue(result['truncated'])
        self.assertTrue(result['active']['blocked'])
        marker.write_text('{')
        self.assertIsNone(native.history(self.uid, root=self.root)['active']['blocked'])
        with patch.object(native.os, 'scandir', side_effect=PermissionError):
            unavailable = native.history(self.uid, root=self.root)
        self.assertFalse(unavailable['available'])
        self.assertIsNone(unavailable['operations'])
        with tempfile.TemporaryDirectory() as empty:
            absent = native.history(self.uid, root=Path(empty))
        self.assertTrue(absent['available'])
        self.assertFalse(absent['active']['present'])
        self.assertEqual(absent['operations'], [])
