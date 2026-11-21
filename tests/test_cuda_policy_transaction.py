"""Exercise policy transaction state changes with an in-memory fake module store."""
from collections import deque
import io
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / 'scripts/benchmarks/cuda-container-check'
SUPERVISOR = runpy.run_path(str(SOURCE / 'transaction_supervisor.py'))
LAUNCHER = runpy.run_path(str(SOURCE / 'transaction.py'))
HASH = '6' * 64
PASS = 'PASS ' + HASH
COMMIT = 'COMMIT ' + HASH


class TransactionTest(unittest.TestCase):
    def trial(self, mode='remove', messages=(PASS,), existing=(), partial=False,
              removal_error=False, cancelled=False, broken_ready=False, collision_on_install=False,
              replaced=False):
        store = list(existing)
        commands = []
        events = []
        incoming = deque(messages)

        def execute(kind, path):
            commands.append(kind)
            if kind == 'install':
                if collision_on_install:
                    store.append('400')
                    raise SUPERVISOR['PolicyConflict']('concurrent install')
                store.append('400')
                if partial:
                    raise ValueError('install reported failure')
            if kind in ('remove', 'verify') and replaced:
                raise SUPERVISOR['PolicyConflict']('replaced module')
            if kind == 'remove':
                if removal_error:
                    raise ValueError('module store failure')
                store.remove('400')

        def read(deadline, interrupted):
            value = incoming.popleft()
            if isinstance(value, Exception):
                raise value
            return value

        def send(data):
            if broken_ready:
                raise BrokenPipeError()
            events.append(data['event'])

        result = SUPERVISOR['transact'](mode, Path('/private/fake.cil'), lambda: list(store),
                                         execute, lambda: None, read, send, lambda: cancelled)
        return result, store, commands, events

    def test_remove_by_default(self):
        res, store, commands, _ = self.trial()
        self.assertTrue(res['verified'])
        self.assertEqual((res['outcome'], store, commands), ('removed', [], ['install', 'remove']))

    def test_keep_requires_checksum_and_second_acknowledgement(self):
        res, store, cmds, events = self.trial('keep', (PASS, COMMIT))
        self.assertEqual((res['outcome'], store, cmds, events),
                         ('kept', ['400'], ['install', 'verify'], ['ready', 'confirm_keep']))
        for final in ['COMMIT ' + 'b' * 64, 'FAIL', EOFError(), TimeoutError()]:
            with self.subTest(final=final):
                res, store, _, _ = self.trial('keep', (PASS, final))
                self.assertEqual((res['outcome'], store), ('removed', []))
                self.assertIn('reason', res)

    def test_failing_missing_or_interrupted_child_rolls_back(self):
        for verdict in ['FAIL', 'PASS dubious', EOFError(), TimeoutError(), InterruptedError()]:
            with self.subTest(verdict=verdict):
                res, store, _, _ = self.trial('keep', (verdict,))
                self.assertFalse(res['verified'])
                self.assertEqual((res['outcome'], store), ('removed', []))

    def test_partial_install_and_disconnected_client(self):
        for opts in [{'partial': True}, {'broken_ready': True}]:
            with self.subTest(opts=opts):
                res, store, cmds, _ = self.trial(**opts)
                self.assertEqual((res['outcome'], store, cmds), ('removed', [], ['install', 'remove']))

    def test_external_replacement_is_preserved(self):
        res, store, cmds, _ = self.trial(collision_on_install=True)
        self.assertEqual((res['outcome'], store, cmds), ('aborted_before_install', ['400'], ['install']))
        for mode, messages in [('remove', (PASS,)), ('keep', (PASS, COMMIT))]:
            res, store, _, _ = self.trial(mode, messages, replaced=True)
            self.assertEqual((res['outcome'], store), ('rollback_conflict', ['400']))

    def test_collision_at_any_priority_and_early_cancel_preserve_store(self):
        for opts in [{'existing': ['200']}, {'existing': ['400']}, {'cancelled': True}]:
            with self.subTest(opts=opts):
                res, store, cmds, _ = self.trial(**opts)
                self.assertEqual((res['outcome'], store, cmds),
                                 ('aborted_before_install', opts.get('existing', []), []))

    def test_rollback_failure_is_visible(self):
        res, store, _, _ = self.trial(removal_error=True)
        self.assertEqual((res['outcome'], store), ('rollback_unverified', ['400']))
        self.assertIn('rollback_error', res)

    def test_input_eof_signal_deadline_and_token(self):
        receive = SUPERVISOR['receive']
        with patch('select.select', return_value=([0], [], [])), patch('os.read', return_value=b''):
            with self.assertRaises(EOFError):
                receive(float('inf'), lambda: False)
        for deadline, interrupted in [(0, False), (float('inf'), True)]:
            with self.assertRaises(TimeoutError):
                receive(deadline, lambda: interrupted)
        with patch('select.select', return_value=([0], [], [])), patch('os.read', return_value=b'FAIL\n'):
            self.assertEqual(receive(float('inf'), lambda: False), 'FAIL')

    def test_fixed_sources_and_privileged_arguments(self):
        for name in LAUNCHER['HASHES']:
            LAUNCHER['checked'](name)
        args = LAUNCHER['root_command']('remove', LAUNCHER['checked']('px13_cuda.cil'))
        self.assertEqual(args[:5], ['/usr/bin/sudo', '--', '/usr/bin/python3', '-ISB', '-c'])
        self.assertNotIn(str(SOURCE), ' '.join(args))
        self.assertNotIn('run.py', args[5])

    def test_invalid_supervisor_receipt(self):
        class Link:
            stdout = io.StringIO('')
        with self.assertRaises(RuntimeError):
            LAUNCHER['event'](Link())

    @unittest.skipUnless(Path('/etc/selinux/semanage.conf').is_file(), 'requires Fedora libsemanage')
    def test_native_libsemanage_private_store(self):
        if subprocess.run(['/usr/bin/python3', '-IB', '-c', 'import semanage'], capture_output=True).returncode:
            self.skipTest('Fedora SELinux Python bindings unavailable')
        command = ['/usr/bin/python3', '-IB', str(Path(__file__).resolve()), '--private-store']
        result = subprocess.run(command, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)


def private_store():
    import semanage as api

    # Only this subprocess changes the library's global root. Abort all test transactions.
    with tempfile.TemporaryDirectory(prefix='px13-private-selinux-') as name:
        root = Path(name)
        (root / 'etc/selinux/station').mkdir(parents=True)
        (root / 'var/lib/selinux/station/active/modules').mkdir(parents=True)
        shutil.copyfile('/etc/selinux/semanage.conf', root / 'etc/selinux/semanage.conf')
        api.semanage_set_root(name)
        h = api.semanage_handle_create()
        try:
            api.semanage_select_store(h, 'station', api.SEMANAGE_CON_DIRECT)
            api.semanage_set_create_store(h, 1)
            api.semanage_set_reload(h, 0)
            ok = SUPERVISOR['lib_result']
            ok(api.semanage_connect(h))
            ok(api.semanage_begin_transaction(h))
            update = SUPERVISOR['update_locked']
            original = SOURCE / 'px13_cuda.cil'
            update(api, h, 'install', original)
            update(api, h, 'verify', original)
            different = root / 'px13_cuda.cil'
            different.write_bytes(original.read_bytes() + b'\n; external revision\n')
            ok(api.semanage_module_install_file(h, str(different)))
            try:
                update(api, h, 'remove', original)
            except SUPERVISOR['PolicyConflict']:
                pass
            else:
                raise AssertionError('Replacement was removed')
            _, _, count = ok(api.semanage_module_list_all(h))
            assert count == 1
            ok(api.semanage_module_install_file(h, str(original)))
            update(api, h, 'remove', original)
            assert ok(api.semanage_module_list_all(h))[2] == 0
        finally:
            api.semanage_disconnect(h)
            api.semanage_handle_destroy(h)


if __name__ == '__main__' and sys.argv[1:] == ['--private-store']:
    private_store()
