"""Native account rehearsal has fixed synthetic targets and refuses this host."""
import contextlib
import errno
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_accounts as fixture
import vm_guest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws


class AccountVMTests(unittest.TestCase):
    def test_every_phase_refuses_host_before_identity_data_state_or_commands(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-a-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No host command')), patch.object(
                vm_guest, 'save', side_effect=AssertionError('No state')), patch.object(
                fixture, 'identities', side_effect=AssertionError('No identity table')), patch.object(
                fixture, 'files', side_effect=AssertionError('No data')):
            for phase in ('apply', 'rollback', 'verify', 'reboot', 'poweroff',
                          'apply-root', 'rollback-root', 'verify-root', 'interrupt-root'):
                with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, 'only runs'):
                    fixture.check('a' * 32, phase)

    def test_preview_and_central_cli_do_not_launch_vm_or_touch_account_tools(self):
        with patch.object(fedora_vm.vm, 'run', side_effect=AssertionError('Preview')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), patch.object(
                fedora_vm.subprocess, 'Popen', side_effect=AssertionError('No VM')), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(fedora_vm.main(['--scenario', 'accounts']), 0)
        report = json.loads(out.getvalue())
        self.assertFalse(report['execute'])
        self.assertEqual(report['boots'], 3)
        self.assertEqual(report['power_cuts'], 0)
        with patch.object(ws.subprocess, 'run') as invoke, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'accounts', '--json']), 0)
        invoke.assert_not_called()
        self.assertEqual(json.loads(out.getvalue())['command'][-2:], ['--scenario', 'accounts'])

    def test_fixed_recipe_is_idempotent_and_never_replaces_existing_data_or_privileges(self):
        empty = dict(subuid=[], subgid=[])
        planned = fixture.commands([], [], empty)
        self.assertEqual([row[0] for row in planned], ['groupadd', 'groupadd', 'useradd', 'usermod', 'usermod', 'usermod'])
        create = planned[2]
        self.assertIn('--no-create-home', create)
        self.assertIn('--no-log-init', create)
        self.assertEqual(create[create.index('--password') + 1], '!')
        self.assertNotIn('wheel', str(planned))
        self.assertNotIn('--remove', str(planned))
        self.assertNotIn('--force', str(planned))
        users = [[fixture.USER, 'x', str(fixture.UID), str(fixture.GID), '', str(fixture.HOME), '/usr/sbin/nologin']]
        groups = [[fixture.PRIMARY, 'x', str(fixture.GID), ''], [fixture.EXTRA, 'x', str(fixture.EXTRA_GID), fixture.USER]]
        subids = {name: [dict(start=fixture.SUB_START, count=fixture.SUB_COUNT)] for name in empty}
        self.assertEqual(fixture.commands(users, groups, subids), [])
        groups[-1][-1] = ''
        self.assertTrue(all(row[0] == 'usermod' for row in fixture.commands(users, groups, empty)))
        self.assertEqual(fixture.commands(users, groups, empty, creation_only=True), [])

    def test_colliding_uid_gid_membership_and_ranges_refuse_before_any_write(self):
        empty = dict(subuid=[], subgid=[])
        cases = [([['other', 'x', str(fixture.UID), str(fixture.GID), '', '/unused', '/usr/sbin/nologin']], [], empty),
                 ([], [['other', 'x', str(fixture.EXTRA_GID), '']], empty),
                 ([], [[fixture.EXTRA, 'x', str(fixture.EXTRA_GID), 'other']], empty),
                 ([], [], dict(subuid=[dict(start=1, count=2)], subgid=[]))]
        with patch.object(vm_guest, 'execute', side_effect=AssertionError('No native write')):
            for users, groups, subids in cases:
                with self.subTest(users=users, groups=groups, subids=subids), self.assertRaises(ValueError):
                    fixture.commands(users, groups, subids)

    def test_permission_probe_drops_capabilities_and_reads_only_exact_fixture_file(self):
        result = dict(uid=fixture.UID, groups=[fixture.GID, fixture.EXTRA_GID], readable=True)
        with patch.object(vm_guest, 'execute', return_value=json.dumps(result)) as invoke:
            fixture.access(True)
        argv = invoke.call_args.args[0]
        self.assertEqual(argv[0], 'setpriv')
        self.assertTrue({'--no-new-privs', '--bounding-set=-all', '--inh-caps=-all', '--ambient-caps=-all'} <= set(argv))
        self.assertIn(str(fixture.RESTRICTED), argv[-1])
        self.assertIn('read_bytes()', argv[-1])
        self.assertNotIn('sudo', argv)

    def test_synthetic_metadata_reader_is_bounded_nofollow_and_keeps_only_selected_attributes(self):
        with tempfile.TemporaryDirectory() as temp:
            first, second = Path(temp) / 'a', Path(temp) / 'b'
            for path in (first, second):
                path.write_bytes(fixture.DATA)
            def attribute(fd, name):
                if name == fixture.ACL:
                    raise OSError(errno.ENODATA, 'Absent fixture ACL')
                return b'fixture metadata'
            with patch.object(fixture, 'OWNED', first), patch.object(fixture, 'RESTRICTED', second), patch.object(
                    fixture.os, 'getxattr', side_effect=attribute):
                data = fixture.files()
                self.assertEqual(set(data[str(first)]['attributes']),
                                 {'security.selinux', fixture.ACL, 'user.sysworkspace-fixture'})
                self.assertIsNone(data[str(first)]['attributes'][fixture.ACL])
                first.write_bytes(b'x' * 4097)
                with self.assertRaises(ValueError):
                    fixture.files()
                first.unlink()
                first.symlink_to(second)
                with self.assertRaises(OSError):
                    fixture.files()


if __name__ == '__main__':
    unittest.main()
