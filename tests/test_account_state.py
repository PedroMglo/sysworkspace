"""Identity metadata cannot become account policy, credentials or workload reads."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import account_state as accounts
from workstation_core import catalog, coverage


def fixture(root):
    (root / 'etc').mkdir()
    (root / 'etc/passwd').write_text('operator:PRIVATE_PASSWORD:1000:1000:PRIVATE_GECOS:/PRIVATE_HOME:/PRIVATE_SHELL\n')
    (root / 'etc/group').write_text('operator:PRIVATE_PASSWORD:1000:\nwheel:x:10:operator\ndocker:x:963:operator,other\n')
    (root / 'etc/subuid').write_text('operator:100000:65536\nother:300000:65536\n1000:500000:65536\n')
    (root / 'etc/subgid').write_text('operator:100000:65536\n')


class AccountStateTests(unittest.TestCase):
    def test_local_membership_and_selected_ranges_keep_runtime_and_desired_state_separate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fixture(root)
            with patch.object(accounts.os, 'getuid', return_value=1000), patch.object(
                    accounts.os, 'getgid', return_value=1000), patch.object(accounts.os, 'getgroups', return_value=[10, 955]):
                data = accounts.collect(root)
        selected = data['current_account']
        self.assertTrue(data['complete_in_supported_scope'])
        self.assertEqual({r['name'] for r in selected['local_groups']}, {'operator', 'wheel', 'docker'})
        self.assertEqual(selected['runtime_groups']['ids'], [10, 955, 1000])
        self.assertEqual(selected['subordinate_ids']['subuid']['ranges'],
                         [dict(start=100000, count=65536), dict(start=500000, count=65536)])
        self.assertNotIn('PRIVATE', json.dumps(data))
        self.assertFalse(data['desired_state_adopted'])
        self.assertFalse(data['nss_or_subid_backend_verified'])
        self.assertFalse(data['global_subid_overlap_checked'])

    def test_absent_empty_unavailable_and_malformed_subid_sources_remain_distinct(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fixture(root)
            (root / 'etc/subuid').unlink()
            (root / 'etc/subgid').write_text('')
            data = accounts.collect(root, 1000)['current_account']['subordinate_ids']
            self.assertEqual(data['subuid'], dict(available=True, exists=False, ranges=None))
            self.assertEqual(data['subgid'], dict(available=True, exists=True, ranges=[]))
            for text in ('PRIVATE_MALFORMED\n', 'operator:1:0\n', 'operator:4294967294:2\n'):
                (root / 'etc/subgid').write_text(text)
                data = accounts.collect(root, 1000)
                self.assertFalse(data['complete_in_supported_scope'])
                self.assertFalse(data['current_account']['subordinate_ids']['subgid']['available'])
                self.assertNotIn('PRIVATE', json.dumps(data))

    def test_ambiguous_uid_has_no_invented_account_or_subordinate_lookup(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fixture(root)
            with (root / 'etc/passwd').open('a') as stream:
                stream.write('alias:x:1000:1000::/unused:/unused\n')
            with patch.object(accounts, 'subordinate', side_effect=AssertionError('ambiguous UID')):
                data = accounts.collect(root, 1000)
        self.assertFalse(data['current_account']['available'])
        self.assertFalse(data['complete_in_supported_scope'])

    def test_bounded_regular_tables_reject_links_fifo_oversize_and_private_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fixture(root)
            private = root / 'private'
            private.write_text('PRIVATE_DATA')
            (root / 'etc/subuid').unlink()
            (root / 'etc/subuid').symlink_to(private)
            self.assertFalse(accounts.collect(root, 1000)['current_account']['subordinate_ids']['subuid']['available'])
            (root / 'etc/subuid').unlink()
            os.mkfifo(root / 'etc/subuid')
            self.assertFalse(accounts.collect(root, 1000)['current_account']['subordinate_ids']['subuid']['available'])
            (root / 'etc/subuid').unlink()
            (root / 'etc/subuid').write_bytes(b'x' * (accounts.LIMIT + 1))
            self.assertFalse(accounts.collect(root, 1000)['current_account']['subordinate_ids']['subuid']['available'])
            with self.assertRaises(ValueError):
                accounts.table(root, 'shadow', 9)
            (root / 'etc/passwd').unlink()
            (root / 'etc/passwd').symlink_to(private)
            with self.assertRaises(OSError):
                accounts.collect(root, 1000)

    def test_core_table_ambiguity_fails_without_echoing_payload_or_using_nss(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fixture(root)
            for text in ('PRIVATE_INVALID\n', 'operator:x:1000:1000::/:/bin/sh\noperator:x:1001:1001::/:/bin/sh\n'):
                (root / 'etc/passwd').write_text(text)
                with self.assertRaises(ValueError) as error:
                    accounts.collect(root, 1000)
                self.assertNotIn('PRIVATE', str(error.exception))

    def test_account_paths_are_external_and_create_no_deployment_or_identity_source(self):
        root = Path(__file__).resolve().parents[1]
        with patch('subprocess.run', side_effect=AssertionError('Offline catalog only')):
            data = catalog.build(root)
            paths = coverage.paths(root, data, resource='accounts')
        self.assertEqual(catalog.members(data, 'component:accounts'), {'component:accounts'})
        self.assertEqual(paths['resources'], [])
        self.assertEqual({p['target'] for p in paths['external_locations']},
                         {'/etc/passwd', '/etc/group', '/etc/subuid', '/etc/subgid',
                          '/etc/login.defs', '/etc/nsswitch.conf'})
        self.assertTrue(all(p['source'] is None and p['manager'] == 'external' for p in paths['external_locations']))
        self.assertFalse(catalog.resolve(data, 'accounts')['declarative'])
