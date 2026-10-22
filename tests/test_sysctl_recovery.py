"""Numeric kernel state must be recovered with files, without overwriting conflicts."""
import base64
import hashlib
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system_root as sr

TARGET = '/etc/sysctl.d/99-test.conf'
BEFORE = {'vm.swappiness': 60, 'vm.vfs_cache_pressure': 150}
DESIRED = {'vm.swappiness': 20, 'vm.vfs_cache_pressure': 100}


class Crash(BaseException):
    pass


class SysctlRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.calls, self.crash_write, self.fail_restart = [], False, False
        self.out = io.StringIO()
        self.env = sr.Env(self.root, run=self.run_command, ids=lambda _owner: (os.getuid(), os.getgid()), out=self.out)
        for key, value in BEFORE.items():
            self.put_value(key, value)
        boot = self.env.p('/proc/sys/kernel/random/boot_id')
        boot.parent.mkdir(parents=True)
        boot.write_text('00000000-0000-0000-0000-000000000001')

    def put_value(self, key, value):
        path = self.env.p('/proc/sys/' + key.replace('.', '/'))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(value) + '\n')

    def values(self):
        return {key: sr.sysctl_value(self.env, key) for key in BEFORE}

    def run_command(self, command, cwd=None):
        self.calls.append(command)
        code = 0
        if command == ['systemctl', 'try-restart', 'systemd-sysctl.service']:
            # Emulate the actual service: absent assignments do not reset keys.
            if self.env.p(TARGET).exists():
                for line in self.env.p(TARGET).read_text().splitlines():
                    if line.strip() and not line.lstrip().startswith(('#', ';')):
                        key, value = line.split('=', 1)
                        self.put_value(key.strip(), int(value.strip()))
            if self.fail_restart:
                self.fail_restart = False
                code = 1
        elif command[:2] == ['sysctl', '-w']:
            self.assertEqual(command[2], '--')
            key, value = command[3].split('=', 1)
            self.assertIn(key, BEFORE)
            self.put_value(key, int(value))
            if self.crash_write:
                self.crash_write = False
                raise Crash()
        return type('Result', (), dict(returncode=code, stdout='', stderr='simulated failure' if code else ''))()

    def transaction(self, content='# Preferências revistas\nvm.swappiness=20\nvm.vfs_cache_pressure=100\n'):
        content = content.encode()
        return dict(version=2, user='test', groups=['performance'],
            files=[dict(path=TARGET, group='performance', mode='0o644', owner='root:root',
                        sha256=hashlib.sha256(content).hexdigest(), content_b64=base64.b64encode(content).decode())],
            actions=[dict(kind='restart', group='performance', unit='systemd-sysctl.service', watch=['/etc/sysctl.d/'])])

    def journal(self):
        last = sr.last(self.env)
        return sr.Transaction.load(self.env, self.env.p(last['dir']))

    def test_apply_and_rollback_restore_preexisting_runtime_even_when_no_file_defined_it(self):
        self.assertEqual(sr.apply(self.env, self.transaction()), 0)
        self.assertEqual(self.values(), DESIRED)
        snapshot = self.journal().j['actions'][0]['sysctl_runtime']
        self.assertEqual(snapshot['before'], BEFORE)
        self.assertEqual(snapshot['desired'], DESIRED)
        self.assertEqual(snapshot['after'], DESIRED)
        self.assertEqual(sr.rollback(self.env), 0)
        self.assertEqual(self.values(), BEFORE)
        self.assertFalse(self.env.p(TARGET).exists())
        self.assertTrue(all(self.journal().j['actions'][0]['sysctl_runtime']['restored'].values()))

    def test_pending_policy_consumed_by_a_reboot_is_recovered_from_the_prewrite_snapshot(self):
        transaction = self.transaction()
        problems, wanted = sr.preflight(self.env, transaction)
        self.assertEqual(problems, [])
        with sr.locked(self.env):
            journal = sr.begin(self.env, transaction, wanted)
            journal.apply_files(wanted)
        self.assertEqual(journal.j['actions'][0]['status'], 'pending')
        for key, value in DESIRED.items():
            self.put_value(key, value)
        self.env.p('/proc/sys/kernel/random/boot_id').write_text('00000000-0000-0000-0000-000000000002')
        self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(self.values(), BEFORE)
        self.assertFalse(self.env.p(TARGET).exists())
        self.assertEqual(self.journal().j['status'], 'recovered')

    def test_existing_policy_and_distinct_effective_values_are_restored_independently(self):
        target = self.env.p(TARGET)
        target.parent.mkdir(parents=True)
        original = 'vm.swappiness=30\nvm.vfs_cache_pressure=125\n'
        target.write_text(original)
        self.assertEqual(sr.apply(self.env, self.transaction()), 0)
        commands = len(self.calls)
        self.assertEqual(sr.rollback(self.env), 0, self.out.getvalue())
        self.assertEqual(target.read_text(), original)
        self.assertEqual(self.values(), BEFORE)
        self.assertNotIn(['systemctl', 'try-restart', 'systemd-sysctl.service'], self.calls[commands:])

    def test_removed_assignment_keeps_a_snapshot_without_inventing_a_desired_default(self):
        target = self.env.p(TARGET)
        target.parent.mkdir(parents=True)
        target.write_text('vm.swappiness=30\nvm.vfs_cache_pressure=125\n')
        self.assertEqual(sr.apply(self.env, self.transaction('vm.swappiness=20\n')), 0)
        snapshot = self.journal().j['actions'][0]['sysctl_runtime']
        self.assertEqual(snapshot['desired'], {'vm.swappiness': 20})
        self.assertEqual(snapshot['before'], BEFORE)
        self.assertEqual(snapshot['after'], {'vm.swappiness': 20, 'vm.vfs_cache_pressure': 150})
        # A later change to the removed key must also prevent rollback writes.
        self.put_value('vm.vfs_cache_pressure', 137)
        commands = len(self.calls)
        self.assertEqual(sr.rollback(self.env), 1)
        self.assertFalse(any(command[0] in ('sysctl', 'systemctl') for command in self.calls[commands:]))
        self.assertEqual(self.values()['vm.vfs_cache_pressure'], 137)
        self.assertEqual(sr.rollback(self.env, force=True), 0)
        self.assertEqual(self.values(), BEFORE)

    def test_old_inputs_reject_private_links_special_files_and_unsupported_policy(self):
        target = self.env.p(TARGET)
        target.parent.mkdir(parents=True)
        private = self.root / 'private'
        private.write_text('PRIVATE_VALUE')
        for case in ('symlink', 'fifo', 'unsupported'):
            if case == 'symlink':
                target.symlink_to(private)
            elif case == 'fifo':
                os.mkfifo(target)
            else:
                target.write_text('kernel.unknown=PRIVATE_VALUE\n')
            with self.subTest(case=case), self.assertRaises(sr.StepError):
                sr.apply(self.env, self.transaction())
            self.assertIsNone(sr.last(self.env))
            self.assertNotIn('PRIVATE_VALUE', self.out.getvalue())
            target.unlink()
        # Reject a linked ancestor before file_state can follow it.
        target.parent.rename(target.parent.with_name('actual'))
        target.parent.symlink_to(target.parent.with_name('actual'), target_is_directory=True)
        with self.assertRaises(sr.StepError):
            sr.apply(self.env, self.transaction())
        self.assertIsNone(sr.last(self.env))

    def test_existing_policy_recovery_resumes_after_a_partial_kernel_write(self):
        target = self.env.p(TARGET)
        target.parent.mkdir(parents=True)
        target.write_text('vm.swappiness=30\nvm.vfs_cache_pressure=125\n')
        self.assertEqual(sr.apply(self.env, self.transaction()), 0)
        self.crash_write = True
        with self.assertRaises(Crash):
            sr.rollback(self.env)
        self.assertEqual(sr.recover(self.env), 0, self.out.getvalue())
        self.assertEqual(self.values(), BEFORE)

    def test_later_runtime_changes_are_preserved_and_require_explicit_force(self):
        sr.apply(self.env, self.transaction())
        self.put_value('vm.swappiness', 37)
        commands = len(self.calls)
        self.assertEqual(sr.rollback(self.env), 1)
        self.assertEqual(self.values()['vm.swappiness'], 37)
        self.assertEqual(self.calls[commands:], [])
        self.assertEqual(self.journal().j['status'], 'rollback_incomplete')
        self.assertEqual(sr.rollback(self.env, force=True), 0)
        self.assertEqual(self.values(), BEFORE)
        self.assertNotIn('rollback_problems', self.journal().j)

    def test_later_file_changes_prevent_both_reload_and_kernel_restoration(self):
        sr.apply(self.env, self.transaction())
        self.env.p(TARGET).write_text('# externally changed\nvm.swappiness=37\n')
        commands = len(self.calls)
        self.assertEqual(sr.rollback(self.env), 1)
        self.assertEqual(self.values(), DESIRED)
        self.assertEqual(self.calls[commands:], [])
        self.assertIn('externally changed', self.env.p(TARGET).read_text())
        self.assertEqual(sr.rollback(self.env, force=True), 0)
        self.assertEqual(self.values(), BEFORE)

    def test_recovery_resumes_after_interruption_during_a_kernel_restore(self):
        sr.apply(self.env, self.transaction())
        self.crash_write = True
        with self.assertRaises(Crash):
            sr.rollback(self.env)
        self.assertEqual(self.journal().j['status'], 'rolling_back')
        self.assertIn('restoring', self.journal().j['actions'][0]['sysctl_runtime'])
        self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(self.values(), BEFORE)

    def test_failed_restart_after_partial_effects_is_rolled_back(self):
        self.fail_restart = True
        self.assertEqual(sr.apply(self.env, self.transaction()), 1)
        self.assertEqual(self.values(), BEFORE)
        self.assertFalse(self.env.p(TARGET).exists())
        self.assertEqual(self.journal().j['status'], 'rolled_back')

    def test_preflight_rejects_unavailable_non_numeric_conflicting_or_supplied_runtime(self):
        for case in ('unavailable', 'non-numeric', 'conflicting', 'supplied'):
            transaction = self.transaction()
            if case == 'unavailable':
                self.env.p('/proc/sys/vm/swappiness').unlink()
            elif case == 'non-numeric':
                self.put_value('vm.swappiness', 'PRIVATE_VALUE')
            elif case == 'conflicting':
                transaction = self.transaction('vm.swappiness=20\nvm.swappiness=30\n')
            else:
                transaction['actions'][0]['sysctl_runtime'] = dict(before={'kernel.unknown': 1})
            with self.subTest(case=case), self.assertRaises(sr.StepError):
                sr.apply(self.env, transaction)
            self.assertFalse(self.env.p(TARGET).exists())
            self.assertIsNone(sr.last(self.env))
            self.assertNotIn('PRIVATE_VALUE', self.out.getvalue())
            self.put_value('vm.swappiness', BEFORE['vm.swappiness'])

    def test_legacy_journal_keeps_file_recovery_and_warns_that_kernel_history_is_unknown(self):
        sr.apply(self.env, self.transaction())
        journal = self.journal()
        journal.j['actions'][0].pop('sysctl_runtime')
        journal.save()
        self.assertEqual(sr.rollback(self.env), 0)
        self.assertFalse(self.env.p(TARGET).exists())
        self.assertEqual(self.values(), DESIRED)
        self.assertTrue(sr.last(self.env)['recovery_warnings'])

    def test_procfs_metadata_rejects_symlinks_fifo_and_invalid_keys_without_opening_targets(self):
        original = self.env.p('/proc/sys/vm/swappiness')
        original.unlink()
        for kind in ('symlink', 'fifo'):
            if kind == 'symlink':
                original.symlink_to(self.root / 'private')
            else:
                os.mkfifo(original)
            with self.subTest(kind=kind), self.assertRaises(sr.StepError):
                sr.sysctl_value(self.env, 'vm.swappiness')
            original.unlink()
        for key in ('../etc/passwd', 'vm/swappiness', 'vm..swappiness', 'vm.swappiness\n'):
            with self.subTest(key=key), self.assertRaises(sr.StepError):
                sr.sysctl_value(self.env, key)
