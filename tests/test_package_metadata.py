"""Published package metadata is evidence, never an installation declaration."""
import contextlib
import copy
import hashlib
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import packages
import workstation as ws
from workstation_core import catalog, package_metadata as metadata

HEADER = 'name\tevra\tarch\trepository\treason\tdisposition\n'
ROW = 'example\t0:1.2-1.fc44.x86_64\tx86_64\tupdates\tExternal User\texternal-native\n'


class PackageMetadataTests(unittest.TestCase):
    def test_existing_package_api_reexports_the_same_pure_parsers_and_reason_tuple(self):
        self.assertIs(packages.origin_rows, metadata.origin_rows)
        self.assertIs(packages.observed_repository, metadata.observed_repository)
        self.assertIs(packages.DEPENDENCY_REASONS, metadata.DEPENDENCY_REASONS)
        self.assertEqual(packages.origin_rows('example\t1.2-1.x86_64\tupdates\tExternal User\n', True),
                         [('example', '1.2-1.x86_64', 'updates', 'External User')])
        with self.assertRaises(ValueError):
            packages.origin_rows('example\t1.2-1.x86_64\tupdates\nexample\t1.2-1.x86_64\tother\n')

    def test_snapshot_keeps_all_versions_architectures_and_unknown_reasons_without_latest_choice(self):
        second = ROW.replace('1.2-1.fc44', '1.10-1.fc44').replace('External User', 'User')
        other_arch = ROW.replace('x86_64', 'aarch64').replace('External User', 'unrecognized-value')
        rows = metadata.rpm_snapshot(HEADER + ROW + second + other_arch)['example']
        self.assertEqual(len(rows), 3)
        self.assertEqual({r['installation_reason'] for r in rows}, {'External User', 'User', 'unknown'})
        self.assertEqual({r['arch'] for r in rows}, {'x86_64', 'aarch64'})
        self.assertTrue(all(r['snapshot_disposition'] == 'external-native' for r in rows))

    def test_conflicts_bad_headers_records_and_architecture_inconsistency_fail_closed(self):
        for text in [HEADER.replace('evra', 'version') + ROW, HEADER + ROW + ROW.replace('updates', 'other'),
                     HEADER + ROW + ROW.replace('external-native', 'review'), HEADER + ROW.replace('x86_64\t', 'aarch64\t', 1),
                     HEADER + ROW.replace('example', '../private', 1), HEADER + ROW.replace('external-native', '../private'),
                     HEADER + ROW + 'malformed', '']:
            with self.subTest(text=text[:80]), self.assertRaises(ValueError):
                metadata.rpm_snapshot(text)
        self.assertEqual(len(metadata.rpm_snapshot(HEADER + ROW + ROW)['example']), 1)

    def test_repository_labels_are_sanitized_and_rpm_key_pseudorecords_stay_distinct(self):
        text = HEADER + ROW.replace('updates', 'anaconda')
        text += 'gpg-pubkey\t0:deadbeef-12345678.(none)\t(none)\tunknown\tunknown\treview\n'
        parsed = metadata.rpm_snapshot(text)
        self.assertEqual(parsed['example'][0]['repository'], 'installer-origin-unconfirmed')
        self.assertEqual(parsed['gpg-pubkey'][0]['arch'], '(none)')
        self.assertEqual(metadata.rpm_snapshot(HEADER + ROW.replace('updates', 'https://private.invalid/token'))
                         ['example'][0]['repository'], 'unknown')
        for text in [HEADER + ROW.replace('x86_64', '(none)'),
                     HEADER + 'gpg-pubkey\t0:invalid-12345678.(none)\t(none)\tunknown\tUser\treview\n']:
            with self.assertRaises(ValueError):
                metadata.rpm_snapshot(text)
        # The DNF API remains strict; RPM's pseudo architecture is not a DNF package EVRA.
        with self.assertRaises(ValueError):
            metadata.origin_rows('gpg-pubkey\t0:deadbeef-12345678.(none)\tunknown\n')

    def test_loader_missing_file_is_unknown_and_regular_input_has_stable_source_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.assertFalse(metadata.load_rpm_snapshot(root)['available'])
            path = root / metadata.RPM_SNAPSHOT
            path.parent.mkdir(parents=True)
            path.write_text(HEADER + ROW)
            value = metadata.load_rpm_snapshot(root)
            self.assertTrue(value['available'])
            self.assertEqual(value['sha256'], hashlib.sha256(path.read_bytes()).hexdigest())
            path.write_text(HEADER)
            self.assertEqual(metadata.load_rpm_snapshot(root)['records'], {})

    def test_loader_refuses_symlink_parent_final_fifo_and_oversized_inputs_without_following(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / metadata.RPM_SNAPSHOT
            path.parent.mkdir(parents=True)
            private = root / 'private'
            private.write_text('PRIVATE_FIXTURE')
            path.symlink_to(private)
            with self.assertRaises(ValueError):
                metadata.load_rpm_snapshot(root)
            path.unlink()
            os.mkfifo(path)
            with self.assertRaises(ValueError):
                metadata.load_rpm_snapshot(root)
            path.unlink()
            path.write_bytes(b' ' * (metadata.MAX_SNAPSHOT_BYTES + 1))
            with self.assertRaises(ValueError):
                metadata.load_rpm_snapshot(root)
            alias = root / 'alias'
            alias.symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                metadata.load_rpm_snapshot(alias)
            self.assertEqual(private.read_text(), 'PRIVATE_FIXTURE')

    def test_catalog_queries_use_published_records_without_changing_manager_or_desired_state(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('No native query')):
            data = catalog.build()
        item = catalog.resolve(data, 'observed-package:kernel')
        observed = item['published_rpm']
        self.assertGreater(len(observed['records']), 1)
        self.assertFalse(observed['current_presence_verified'])
        self.assertFalse(observed['installer_verified'])
        self.assertIsNone(observed['snapshot_date'])
        self.assertEqual(item['manager'], 'none')
        self.assertNotIn('desired', item)
        resources = {'pkg': copy.deepcopy(item)}
        metadata.project(resources, dict(available=False, records={}))
        self.assertEqual(resources['pkg']['published_rpm']['status'], 'not-published')
        self.assertFalse(resources['pkg']['published_rpm']['snapshot_available'])
        self.assertNotIn('installed', resources['pkg']['published_rpm'])
        self.assertEqual(resources['pkg']['manager'], item['manager'])

    def test_cli_json_inspection_is_offline_and_does_not_adopt_manual_rpm(self):
        import json
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('No native query')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['inspect', 'observed-package:dbeaver-ce', '--json']), 0)
        result = json.loads(output.getvalue())['resource']
        self.assertTrue(result['published_rpm']['records'])
        self.assertEqual(result['manager'], 'none')
        self.assertEqual(result['classification'], 'MANUAL')
        self.assertNotIn('desired', result)


if __name__ == '__main__':
    unittest.main()
