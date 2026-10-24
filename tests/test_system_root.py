"""system_root.py numa raiz fictícia com systemctl/semodule simulados: transação,
falhas injetadas, interrupções, recover e rollback."""
import base64
import contextlib
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system_root as sr


class R:
    def __init__(self, rc=0, out='', err=''):
        self.returncode, self.stdout, self.stderr = rc, out, err


class Runner:
    """systemctl e semodule em memória; `fail` contém fragmentos de comandos que falham."""

    def __init__(self):
        self.calls, self.fail = [], set()
        self.enabled = {'greetd.service': 'disabled', 'gdm.service': 'enabled'}
        self.active = {'gdm.service'}
        self.runtime = set()
        self.modules = {}

    def __call__(self, cmd, cwd=None, timeout=None):
        self.calls.append(cmd)
        line = ' '.join(cmd)
        if any(f in line for f in self.fail):
            return R(1, '', 'falha simulada')
        c = cmd
        if c[:2] == ['systemctl', 'is-enabled']:
            st = self.enabled.get(c[2])
            return R(0 if st in ('enabled', 'enabled-runtime') else 1, f'{st}\n' if st else '')
        if c[:3] == ['systemctl', 'is-active', '-q']:
            return R(0 if c[3] in self.active else 3)
        if c[:2] == ['systemctl', 'list-unit-files']:
            return R(0, f'{c[2]} {self.enabled[c[2]]}\n' if c[2] in self.enabled else '')
        if c[:2] == ['systemctl', 'enable']:
            unit = c[-1]
            if '--runtime' in c:
                self.runtime.add(unit)
                if self.enabled.get(unit) != 'enabled':
                    self.enabled[unit] = 'enabled-runtime'
            else:
                self.enabled[unit] = 'enabled'
        if c[:2] == ['systemctl', 'disable']:
            unit = c[-1]
            if '--runtime' in c:
                self.runtime.discard(unit)
                if self.enabled.get(unit) == 'enabled-runtime':
                    self.enabled[unit] = 'disabled'
            elif self.enabled.get(unit) != 'enabled-runtime':
                self.enabled[unit] = 'enabled-runtime' if unit in self.runtime else 'disabled'
            if '--now' in c:
                self.active.discard(c[-1])
        if c[:2] == ['systemctl', 'mask']:
            self.enabled[c[2]] = 'masked'
        if c[:2] == ['systemctl', 'start']:
            self.active.add(c[2])
        if c[:2] == ['semodule', '-l']:
            return R(0, '\n'.join(self.modules) + '\n')
        if c[:4] == ['semodule', '-X', '300', '-E']:
            Path(cwd, f'{c[4]}.pp').write_bytes(self.modules[c[4]])
        if c[:4] == ['semodule', '-X', '300', '-i']:
            self.modules[Path(c[4]).name.split('.')[0]] = Path(c[4]).read_bytes()
        if c[:4] == ['semodule', '-X', '300', '-r']:
            del self.modules[c[4]]
        return R()

    def ran(self, *fragment):
        return [c for c in self.calls if all(f in c for f in fragment)]


class Crash(BaseException):
    """Simula kill -9 / corte de energia: nada no processo a apanha."""


def entry(path, data, mode='0o644', group='g'):
    return {'path': path, 'group': group, 'mode': mode, 'owner': 'root:root',
            'sha256': hashlib.sha256(data).hexdigest(), 'content_b64': base64.b64encode(data).decode()}


class RootTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.run_ = Runner()
        self.out = io.StringIO()
        self.env = sr.Env(self.root, run=self.run_, ids=lambda _o: (os.getuid(), os.getgid()), out=self.out)
        etc = self.root / 'etc'
        (etc / 'app').mkdir(parents=True)
        self.a, self.b = etc / 'app/a.conf', etc / 'app/b.conf'
        self.a.write_bytes(b'old a\n')
        self.a.chmod(0o600)
        self.b.write_bytes(b'same b\n')
        self.b.chmod(0o644)
        os.symlink('a.conf', etc / 'app/link')

    def tearDown(self):
        self.tmp.cleanup()

    def p(self, path):
        return self.root / path.lstrip('/')

    def tx(self, files=None, actions=()):
        files = files if files is not None else [
            entry('/etc/app/a.conf', b'new a\n'),                  # conteúdo + modo
            entry('/etc/app/b.conf', b'same b\n'),                 # igual
            entry('/etc/new/dir/c.conf', b'c\n', '0o755'),         # criado em pastas novas
            entry('/etc/app/link', b'real\n'),                     # symlink passa a ficheiro
        ]
        return {'version': 2, 'user': 'u', 'groups': ['g'], 'files': files, 'actions': list(actions)}

    def snapshot(self):
        out = {}
        for p in sorted(self.root.rglob('*')):
            rel = '/' + str(p.relative_to(self.root))
            if rel.split('/')[1] in ('var', 'run'):
                continue
            st = os.lstat(p)
            kind = 'link:' + os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() else 'dir'
            out[rel] = (kind, st.st_mode & 0o7777)
        return out

    def journal(self):
        last = json.loads((self.root / 'var/lib/fedora-hyprland/last.json').read_text())
        return last, json.loads((self.root / last['dir'].lstrip('/') / 'journal.json').read_text())

    # ── caminho feliz ──
    def test_apply_writes_backs_up_and_is_idempotent(self):
        before = self.snapshot()
        self.assertEqual(sr.apply(self.env, self.tx()), 0)
        self.assertEqual(self.a.read_bytes(), b'new a\n')
        self.assertEqual(self.a.stat().st_mode & 0o777, 0o644)
        self.assertEqual(self.p('/etc/new/dir/c.conf').stat().st_mode & 0o777, 0o755)
        self.assertFalse(self.p('/etc/app/link').is_symlink())
        last, j = self.journal()
        self.assertEqual(last['status'], 'done')
        changes = {f['path']: f['change'] for f in j['files']}
        self.assertEqual(changes, {'/etc/app/a.conf': 'atualizado', '/etc/app/b.conf': None,
                                   '/etc/new/dir/c.conf': 'criado', '/etc/app/link': 'atualizado'})
        copy = self.root / last['dir'].lstrip('/') / 'files/etc/app/a.conf'
        self.assertEqual(copy.read_bytes(), b'old a\n')
        self.assertEqual(copy.stat().st_mode & 0o777, 0o600)
        self.assertNotIn('content_b64', json.dumps(j))
        # segunda vez: nada a fazer
        after = self.snapshot()
        self.assertEqual(sr.apply(self.env, self.tx()), 0)
        self.assertEqual(self.snapshot(), after)
        self.assertTrue(all(f['status'] == 'unchanged' for f in self.journal()[1]['files']))
        # rollback da primeira transação devolve tudo como estava (modo, symlink, pastas novas)
        self.assertEqual(sr.rollback(self.env, last['dir']), 0)
        self.assertEqual(self.snapshot(), before)

    def test_mode_only_change_is_detected(self):
        self.b.chmod(0o600)
        sr.apply(self.env, self.tx([entry('/etc/app/b.conf', b'same b\n')]))
        self.assertEqual(self.journal()[1]['files'][0]['change'], 'permissões')
        self.assertEqual(self.b.stat().st_mode & 0o777, 0o644)

    # ── falhas ──
    def test_failure_in_files_phase_restores_everything(self):
        before = self.snapshot()
        real = sr.put_file

        def flaky(env, path, *a, **kwargs):
            if path == '/etc/new/dir/c.conf':
                raise OSError('disco cheio')
            return real(env, path, *a, **kwargs)
        with mock.patch.object(sr, 'put_file', flaky):
            self.assertEqual(sr.apply(self.env, self.tx()), 1)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.journal()[0]['status'], 'rolled_back')
        self.assertIn('disco cheio', self.journal()[0]['error'])

    def test_failure_in_actions_phase_undoes_units_and_files(self):
        before = self.snapshot()
        self.run_.fail.add('systemctl enable greetd')
        actions = [{'kind': 'daemon-reload', 'group': '*', 'watch': ['/etc/']},
                   {'kind': 'disable', 'group': 'g', 'unit': 'gdm.service', 'now': True},
                   {'kind': 'enable', 'group': 'g', 'unit': 'greetd.service'}]
        self.assertEqual(sr.apply(self.env, self.tx(actions=actions)), 1)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.run_.enabled['gdm.service'], 'enabled')
        self.assertIn('gdm.service', self.run_.active)
        self.assertEqual(len(self.run_.ran('daemon-reload')), 2, 'repete o reload com os ficheiros antigos')

    def test_preflight_failure_touches_nothing(self):
        self.run_.fail.add('visudo')
        before = self.snapshot()
        files = [entry('/etc/app/a.conf', b'x\n'), entry('/etc/sudoers.d/90-x', b'bad', '0o440'), entry('/tmp/evil', b'')]
        with self.assertRaises(sr.StepError):
            sr.apply(self.env, self.tx(files))
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.root / 'var/backups/fedora-hyprland').exists())
        self.assertIn('visudo rejeita', self.out.getvalue())
        self.assertIn('caminho recusado: /tmp/evil', self.out.getvalue())

    def test_unknown_unit_fails_preflight(self):
        with self.assertRaises(sr.StepError):
            sr.apply(self.env, self.tx([], [{'kind': 'enable', 'group': 'g', 'unit': 'nada.service'}]))
        self.assertIn('unidade inexistente: nada.service', self.out.getvalue())

    def test_corrupted_payload_fails_preflight(self):
        bad = entry('/etc/app/a.conf', b'x\n')
        bad['sha256'] = '0' * 64
        with self.assertRaises(sr.StepError):
            sr.apply(self.env, self.tx([bad]))

    # ── interrupções ──
    def test_sigterm_mid_transaction_rolls_back(self):
        before = self.snapshot()
        real = sr.put_file

        def killed(env, path, *a, **kwargs):
            if path == '/etc/new/dir/c.conf':
                os.kill(os.getpid(), signal.SIGTERM)
            return real(env, path, *a, **kwargs)
        with mock.patch.object(sr, 'put_file', killed):
            self.assertEqual(sr.apply(self.env, self.tx()), 1)
        self.assertEqual(self.snapshot(), before)
        self.assertIn('SIGTERM', self.journal()[0]['error'])
        self.assertIs(signal.getsignal(signal.SIGTERM), signal.SIG_DFL)

    def test_crash_leaves_journal_then_recover_restores(self):
        before = self.snapshot()
        real = sr.put_file

        def crash(env, path, *a, **kwargs):
            if path == '/etc/new/dir/c.conf':
                raise Crash()
            return real(env, path, *a, **kwargs)
        with mock.patch.object(sr, 'put_file', crash), self.assertRaises(Crash):
            sr.apply(self.env, self.tx())
        self.assertEqual(self.journal()[0]['status'], 'files')
        self.assertEqual(self.a.read_bytes(), b'new a\n')
        with self.assertRaisesRegex(sr.StepError, 'recover'):
            sr.apply(self.env, self.tx())
        self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.journal()[0]['status'], 'recovered')
        self.assertEqual(sr.apply(self.env, self.tx()), 0)

    def test_recovery_after_new_boot_refreshes_only_restored_watches(self):
        first = '00000000-0000-4000-8000-000000000001'
        second = '00000000-0000-4000-8000-000000000002'
        actions = [{'kind': 'restart', 'group': 'g', 'unit': 'x.service', 'watch': ['/etc/app/']},
                   {'kind': 'restart', 'group': 'g', 'unit': 'other.service', 'watch': ['/etc/unrelated/']}]
        with mock.patch.object(self.env, 'boot_id', return_value=first), \
                mock.patch.object(sr.Transaction, 'apply_actions', side_effect=Crash), self.assertRaises(Crash):
            sr.apply(self.env, self.tx(actions=actions))
        self.assertEqual(self.journal()[1]['boot_id'], first)
        self.assertFalse(self.run_.ran('try-restart'))
        with mock.patch.object(self.env, 'boot_id', return_value=second):
            self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(self.a.read_bytes(), b'old a\n')
        self.assertTrue(self.run_.ran('try-restart', 'x.service'))
        self.assertFalse(self.run_.ran('try-restart', 'other.service'))
        self.assertTrue(self.journal()[1]['actions'][0]['reapplied_after_boot'])

    def test_same_boot_recovery_does_not_invent_pending_runtime_actions(self):
        actions = [{'kind': 'restart', 'group': 'g', 'unit': 'x.service', 'watch': ['/etc/app/']}]
        with mock.patch.object(self.env, 'boot_id', return_value='00000000-0000-4000-8000-000000000001'):
            with mock.patch.object(sr.Transaction, 'apply_actions', side_effect=Crash), self.assertRaises(Crash):
                sr.apply(self.env, self.tx(actions=actions))
            self.assertEqual(sr.recover(self.env), 0)
        self.assertFalse(self.run_.ran('try-restart'))
        self.assertEqual(self.a.read_bytes(), b'old a\n')

    def test_new_boot_without_any_written_file_does_not_refresh_pending_actions(self):
        actions = [{'kind': 'restart', 'group': 'g', 'unit': 'x.service', 'watch': ['/etc/app/']}]
        with mock.patch.object(self.env, 'boot_id', return_value='00000000-0000-4000-8000-000000000001'), \
                mock.patch.object(sr.Transaction, 'apply_files', side_effect=Crash), self.assertRaises(Crash):
            sr.apply(self.env, self.tx(actions=actions))
        with mock.patch.object(self.env, 'boot_id', return_value='00000000-0000-4000-8000-000000000002'):
            self.assertEqual(sr.recover(self.env), 0)
        self.assertFalse(self.run_.ran('try-restart'))
        self.assertEqual(self.a.read_bytes(), b'old a\n')

    def test_legacy_journal_recovers_files_and_warns_without_assuming_boot_history(self):
        actions = [{'kind': 'restart', 'group': 'g', 'unit': 'x.service', 'watch': ['/etc/app/']}]
        with mock.patch.object(sr.Transaction, 'apply_actions', side_effect=Crash), self.assertRaises(Crash):
            sr.apply(self.env, self.tx(actions=actions))
        last, journal = self.journal()
        journal.pop('boot_id')
        sr.write_json(self.p(last['dir']) / 'journal.json', journal)
        with mock.patch.object(self.env, 'boot_id', return_value='00000000-0000-4000-8000-000000000002'):
            self.assertEqual(sr.recover(self.env), 0)
        self.assertFalse(self.run_.ran('try-restart'))
        self.assertTrue(self.journal()[0]['recovery_warnings'])
        self.assertEqual(self.a.read_bytes(), b'old a\n')

    def test_failed_refresh_after_reboot_remains_recoverable(self):
        actions = [{'kind': 'restart', 'group': 'g', 'unit': 'x.service', 'watch': ['/etc/app/']}]
        with mock.patch.object(self.env, 'boot_id', return_value='00000000-0000-4000-8000-000000000001'), \
                mock.patch.object(sr.Transaction, 'apply_actions', side_effect=Crash), self.assertRaises(Crash):
            sr.apply(self.env, self.tx(actions=actions))
        with mock.patch.object(self.env, 'boot_id', return_value='00000000-0000-4000-8000-000000000002'):
            self.run_.fail.add('try-restart x.service')
            self.assertEqual(sr.recover(self.env), 1)
            self.assertEqual(self.journal()[0]['status'], 'rollback_incomplete')
            self.assertEqual(self.journal()[1]['actions'][0]['status'], 'running')
            self.run_.fail.clear()
            self.assertEqual(sr.recover(self.env), 0)
            self.assertEqual(self.journal()[0]['status'], 'recovered')

    def test_manual_edits_kept_after_reboot_do_not_trigger_pending_refresh(self):
        actions = [{'kind': 'restart', 'group': 'g', 'unit': 'x.service', 'watch': ['/etc/app/']}]
        with mock.patch.object(self.env, 'boot_id', return_value='00000000-0000-4000-8000-000000000001'), \
                mock.patch.object(sr.Transaction, 'apply_actions', side_effect=Crash), self.assertRaises(Crash):
            sr.apply(self.env, self.tx([entry('/etc/app/a.conf', b'new a\n')], actions))
        self.a.write_bytes(b'manual edit\n')
        with mock.patch.object(self.env, 'boot_id', return_value='00000000-0000-4000-8000-000000000002'):
            self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(self.a.read_bytes(), b'manual edit\n')
        self.assertFalse(self.run_.ran('try-restart'))

    def test_crash_during_action_recovers_unit(self):
        actions = [{'kind': 'disable', 'group': 'g', 'unit': 'gdm.service', 'now': True},
                   {'kind': 'enable', 'group': 'g', 'unit': 'greetd.service'}]
        real = self.run_.__call__

        def crash(cmd, cwd=None):
            res = real(cmd, cwd)
            if cmd[:2] == ['systemctl', 'enable']:
                raise Crash()
            return res
        self.env.run = crash
        with self.assertRaises(Crash):
            sr.apply(self.env, self.tx(actions=actions))
        self.env.run = self.run_
        self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(self.run_.enabled, {'greetd.service': 'disabled', 'gdm.service': 'enabled'})
        self.assertIn('gdm.service', self.run_.active)

    def test_lock_blocks_concurrent_runs(self):
        lock = self.root / 'run/lock/fedora-hyprland-system.lock'
        lock.parent.mkdir(parents=True)
        with open(lock, 'w') as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            with self.assertRaisesRegex(sr.StepError, 'outra instalação'):
                sr.apply(self.env, self.tx())

    # ── rollback ──
    def test_rollback_keeps_later_edits_unless_forced(self):
        sr.apply(self.env, self.tx())
        self.a.write_bytes(b'edited later\n')
        self.assertEqual(sr.rollback(self.env), 0)
        self.assertEqual(self.a.read_bytes(), b'edited later\n')
        self.assertFalse(self.p('/etc/new').exists())
        self.assertIn('mantido', self.out.getvalue())
        _, j = self.journal()
        self.assertEqual({f['path']: f['status'] for f in j['files']}['/etc/app/a.conf'], 'kept')

    def test_forced_rollback_restores_later_edits(self):
        sr.apply(self.env, self.tx())
        last = self.journal()[0]['dir']
        self.a.write_bytes(b'edited later\n')
        sr.rollback(self.env, last)
        self.assertEqual(self.a.read_bytes(), b'edited later\n')
        with self.assertRaisesRegex(sr.StepError, 'já desfeita'):
            sr.rollback(self.env, last)
        self.assertEqual(sr.rollback(self.env, last, force=True), 0)
        self.assertEqual(self.a.read_bytes(), b'old a\n')
        self.assertEqual(self.a.stat().st_mode & 0o777, 0o600)

    def test_legacy_backup_without_journal(self):
        legacy = self.root / 'var/backups/fedora-hyprland/20261012-212930'
        legacy.mkdir(parents=True)
        with self.assertRaisesRegex(sr.StepError, 'legada'):
            sr.rollback(self.env, '/var/backups/fedora-hyprland/20261012-212930')

    # ── SELinux e unidades ──
    def test_runtime_disable_and_rollback_preserve_temporary_enablement(self):
        self.run_.enabled['gdm.service'] = 'enabled-runtime'
        self.run_.runtime.add('gdm.service')
        action = dict(kind='disable', group='g', unit='gdm.service', now=True)
        self.assertEqual(sr.apply(self.env, self.tx([], [action])), 0)
        self.assertEqual(self.run_.enabled['gdm.service'], 'disabled')
        self.assertNotIn('gdm.service', self.run_.active)
        self.assertEqual(sr.rollback(self.env), 0)
        self.assertEqual(self.run_.enabled['gdm.service'], 'enabled-runtime')
        self.assertIn('gdm.service', self.run_.active)
        self.assertTrue(self.run_.ran('disable', '--runtime', 'gdm.service'))
        self.assertTrue(self.run_.ran('enable', '--runtime', 'gdm.service'))

    def test_legacy_running_runtime_action_recovers_without_persistent_enablement(self):
        self.run_.enabled['gdm.service'] = 'enabled-runtime'
        self.run_.runtime.add('gdm.service')
        original = self.run_
        def crash(command, cwd=None, timeout=None):
            result = original(command, cwd, timeout)
            if command[:2] == ['systemctl', 'disable']:
                raise Crash()
            return result
        self.env.run = crash
        with self.assertRaises(Crash):
            sr.apply(self.env, self.tx([], [dict(kind='disable', group='g', unit='gdm.service', now=True)]))
        directory = self.env.p(sr.last(self.env)['dir'])
        path = directory / 'journal.json'
        journal = json.loads(path.read_text())
        journal['version'] = 1  # Existing before fields, no new journal schema or migration.
        path.write_text(json.dumps(journal))
        self.env.run = self.run_
        self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(self.run_.enabled['gdm.service'], 'enabled-runtime')
        self.assertIn('gdm.service', self.run_.active)

    def test_mixed_enablement_refuses_completion_and_restores_both_scopes(self):
        self.run_.runtime.add('gdm.service')
        self.assertEqual(sr.apply(self.env, self.tx([], [dict(kind='disable', group='g', unit='gdm.service', now=True)])), 1)
        self.assertEqual(self.run_.enabled['gdm.service'], 'enabled')
        self.assertIn('gdm.service', self.run_.runtime)
        self.assertIn('gdm.service', self.run_.active)
        self.assertIn('ativações persistentes/runtime', self.out.getvalue())

    def selinux(self, sha='novo'):
        return {'kind': 'selinux', 'group': 'g', 'name': 'local-x', 'te_sha256': sha,
                'pp_b64': base64.b64encode(b'pp ' + sha.encode()).decode()}

    def test_selinux_new_module_is_removed_on_rollback(self):
        sr.apply(self.env, self.tx([], [self.selinux()]))
        self.assertEqual(self.run_.modules, {'local-x': b'pp novo'})
        mark = self.root / 'var/lib/fedora-hyprland/selinux/local-x.sha256'
        self.assertEqual(mark.read_text().strip(), 'novo')
        sr.rollback(self.env)
        self.assertEqual(self.run_.modules, {})
        self.assertFalse(mark.exists())

    def test_selinux_previous_module_is_extracted_and_restored(self):
        self.run_.modules['local-x'] = b'pp antigo'
        sr.apply(self.env, self.tx([], [self.selinux()]))
        self.assertEqual(self.run_.modules['local-x'], b'pp novo')
        sr.rollback(self.env)
        self.assertEqual(self.run_.modules['local-x'], b'pp antigo')

    def test_selinux_unchanged_module_is_skipped(self):
        sr.apply(self.env, self.tx([], [self.selinux()]))
        self.run_.calls.clear()
        sr.apply(self.env, self.tx([], [self.selinux()]))
        self.assertFalse(self.run_.ran('-i'))
        self.assertEqual(self.journal()[1]['actions'][0]['status'], 'skipped')

    def test_failed_selinux_install_keeps_previous_module(self):
        self.run_.modules['local-x'] = b'pp antigo'
        self.run_.fail.add('-i /')
        self.assertEqual(sr.apply(self.env, self.tx([], [self.selinux()])), 1)
        self.assertEqual(self.run_.modules['local-x'], b'pp antigo')

    def test_watch_limits_reloads_and_restarts(self):
        actions = [{'kind': 'daemon-reload', 'group': '*', 'watch': ['/etc/systemd/']},
                   {'kind': 'restart', 'group': 'g', 'unit': 'x.service', 'watch': ['/etc/app/']}]
        sr.apply(self.env, self.tx(actions=actions))
        self.assertFalse(self.run_.ran('daemon-reload'))
        self.assertTrue(self.run_.ran('try-restart', 'x.service'))
        self.assertEqual([a['status'] for a in self.journal()[1]['actions']], ['skipped', 'done'])

    def test_enable_of_masked_unit_is_masked_again(self):
        self.run_.enabled['greetd.service'] = 'masked'
        sr.apply(self.env, self.tx([], [{'kind': 'enable', 'group': 'g', 'unit': 'greetd.service'}]))
        sr.rollback(self.env)
        self.assertEqual(self.run_.enabled['greetd.service'], 'masked')


class CliTests(unittest.TestCase):
    def test_refuses_without_root(self):
        if os.geteuid() == 0:
            self.skipTest('a correr como root')
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            sr.main(['recover'])


if __name__ == '__main__':
    unittest.main()
