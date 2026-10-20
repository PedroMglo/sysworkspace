#!/usr/bin/env python3
"""Lado root do system.py: instalação transacional de /etc e /usr/local.

Corre num único sudo; só biblioteca padrão.

  apply TX.json        preflight, journal, ficheiros e depois ações; numa falha
                       desfaz tudo o que já tinha feito
  recover              desfaz a última transação interrompida (corte de energia,
                       kill -9, terminal fechado a meio)
  rollback [DIR]       desfaz uma transação concluída (por omissão a última);
                       ficheiros alterados depois ficam como estão, salvo --force

Cada transação fica em /var/backups/fedora-hyprland/<data>/: journal.json (0644,
sem conteúdos: estado anterior com tipo, modo, dono, link e sha256; resultado de
cada ação) e files/ com as cópias dos ficheiros substituídos (0600). O resumo da
última transação vai para /var/lib/fedora-hyprland/last.json (lido pelo
system.py e pelo desktop-doctor sem sudo).
"""
import argparse
import base64
import contextlib
import datetime as dt
import fcntl
import grp
import hashlib
import json
import os
from pathlib import Path
import pwd
import signal
import stat
import subprocess
import sys
import tempfile
import uuid

BACKUPS = '/var/backups/fedora-hyprland'
STATE = '/var/lib/fedora-hyprland'
LOCK = '/run/lock/fedora-hyprland-system.lock'
FINAL = ('done', 'rolled_back', 'recovered', 'preflight_failed', 'undone')
STATEFUL = ('enable', 'disable', 'selinux')
REAPPLY = ('daemon-reload', 'firewall-reload', 'restart')


class StepError(Exception):
    pass


class Interrupted(Exception):
    pass


def run_command(cmd, cwd=None):
    return subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)


def resolve_ids(owner):
    user, _, group = owner.partition(':')
    return pwd.getpwnam(user).pw_uid, grp.getgrnam(group or user).gr_gid


def normalized_boot_id(value):
    try:
        return str(uuid.UUID(value)) if isinstance(value, str) else None
    except ValueError:
        return None


class Env:
    """Raiz e comandos substituíveis: os testes usam um diretório e comandos simulados."""

    def __init__(self, root='/', run=None, ids=None, out=None):
        self.root = Path(root)
        self.run = run or run_command
        self.ids = ids or resolve_ids
        self.out = out or sys.stdout

    def p(self, path):
        return self.root / str(path).lstrip('/')

    def boot_id(self):
        try:
            return normalized_boot_id(self.p('/proc/sys/kernel/random/boot_id').read_text().strip())
        except OSError:
            return None

    def say(self, text):
        print(text, file=self.out, flush=True)

    def check(self, cmd, cwd=None):
        res = self.run(cmd, cwd=cwd)
        if res.returncode != 0:
            raise StepError(f'{" ".join(cmd)}: {(res.stderr or res.stdout).strip() or "rc=" + str(res.returncode)}')
        return res


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def file_state(env, path):
    target = env.p(path)
    try:
        st = os.lstat(target)
    except FileNotFoundError:
        return {'type': 'absent'}
    meta = {'mode': stat.S_IMODE(st.st_mode), 'uid': st.st_uid, 'gid': st.st_gid}
    if stat.S_ISLNK(st.st_mode):
        return {'type': 'symlink', 'link': os.readlink(target), **meta}
    if not stat.S_ISREG(st.st_mode):
        return {'type': 'other', **meta}
    return {'type': 'file', 'sha256': sha256(target.read_bytes()), **meta}


def same(state, other):
    keys = ('type', 'sha256', 'link', 'mode', 'uid', 'gid')
    return all(state.get(k) == other.get(k) for k in keys)


def write_json(path, data, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.json-')
    with os.fdopen(fd, 'w') as stream:
        json.dump(data, stream, indent=1, ensure_ascii=False)
        stream.flush()
        os.fchmod(stream.fileno(), mode)
        os.fsync(stream.fileno())
    os.replace(tmp, path)


def make_parents(env, directory):
    created = []
    current = directory
    while not current.exists():
        created.append(current)
        current = current.parent
    for d in reversed(created):
        d.mkdir(mode=0o755)
        # Directory traversal/read only; managed file modes are checked separately.
        os.chmod(d, 0o755)  # nosec B103
    return ['/' + str(d.relative_to(env.root)) for d in created]  # mais funda primeiro


def put_file(env, path, data, mode, uid, gid):
    """Escrita atómica: ficheiro temporário na mesma pasta, modo e dono antes do rename."""
    target = env.p(path)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix='.fh-')
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fchown(stream.fileno(), uid, gid)
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())
        os.replace(tmp, target)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp)
        raise
    env.run(['restorecon', '-F', str(target)])


def put_link(env, path, link, uid, gid):
    target = env.p(path)
    tmp = target.parent / f'.fh-link-{os.getpid()}'
    with contextlib.suppress(FileNotFoundError):
        os.unlink(tmp)
    os.symlink(link, tmp)
    os.lchown(tmp, uid, gid)
    os.replace(tmp, target)


class Transaction:
    def __init__(self, env, directory, journal):
        self.env = env
        self.dir = directory
        self.j = journal

    @classmethod
    def load(cls, env, directory):
        directory = Path(directory)
        return cls(env, directory, json.loads((directory / 'journal.json').read_text()))

    def save(self, status=None):
        if status:
            self.j['status'] = status
        self.j['updated'] = dt.datetime.now().isoformat(timespec='seconds')
        write_json(self.dir / 'journal.json', self.j)
        summary = {k: self.j.get(k) for k in ('status', 'started', 'updated', 'groups', 'error', 'user')}
        summary['dir'] = '/' + str(self.dir.relative_to(self.env.root))
        summary['files_changed'] = sum(1 for f in self.j['files'] if f.get('change'))
        summary['actions_done'] = [describe(a) for a in self.j['actions'] if a['status'] == 'done']
        if self.j.get('recovery_warnings'):
            summary['recovery_warnings'] = self.j['recovery_warnings']
        write_json(self.env.p(STATE) / 'last.json', summary)

    def backup_path(self, path):
        return self.dir / 'files' / path.lstrip('/')

    # ── ficheiros ──
    def apply_files(self, wanted):
        self.save('files')
        for rec in self.j['files']:
            if rec['status'] != 'pending':
                continue
            want = wanted[rec['path']]
            rec['status'] = 'writing'
            rec['dirs_created'] = []
            self.save()
            rec['dirs_created'] = make_parents(self.env, self.env.p(rec['path']).parent)
            self.save()
            put_file(self.env, rec['path'], want['data'], want['mode'], want['uid'], want['gid'])
            rec['after'] = file_state(self.env, rec['path'])
            rec['status'] = 'done'
            self.save()
            self.env.say(f'{rec["change"]:10} {rec["path"]}')

    def restore_files(self, force=False):
        problems = []
        for rec in reversed(self.j['files']):
            if rec['status'] not in ('done', 'writing') + (('kept',) if force else ()):
                continue
            path, before = rec['path'], rec['before']
            current = file_state(self.env, path)
            ours = rec.get('after') or {'type': 'file', 'sha256': rec['want_sha256'], 'mode': rec['want_mode'],
                                        'uid': rec['want_uid'], 'gid': rec['want_gid']}
            if same(current, before):
                self.remove_dirs(rec)
                rec['status'] = 'restored'
            elif not same(current, ours) and not force:
                rec['status'] = 'kept'
                self.env.say(f'mantido    {path} (alterado depois da transação; --force para repor)')
            else:
                try:
                    self.restore_one(rec)
                    rec['status'] = 'restored'
                    self.env.say(f'reposto    {path}')
                except Exception as exc:
                    problems.append(f'{path}: {exc}')
                    rec['status'] = 'restore_failed'
            self.save()
        return problems

    def restore_one(self, rec):
        path, before = rec['path'], rec['before']
        target = self.env.p(path)
        if before['type'] == 'absent':
            with contextlib.suppress(FileNotFoundError):
                os.unlink(target)
            self.remove_dirs(rec)
        elif before['type'] == 'file':
            data = self.backup_path(path).read_bytes()
            if sha256(data) != before['sha256']:
                raise StepError('cópia de segurança corrompida')
            put_file(self.env, path, data, before['mode'], before['uid'], before['gid'])
        elif before['type'] == 'symlink':
            put_link(self.env, path, before['link'], before['uid'], before['gid'])
        else:
            raise StepError(f'tipo anterior {before["type"]} não é reposto automaticamente')

    def remove_dirs(self, rec):
        for d in rec.get('dirs_created') or []:
            with contextlib.suppress(OSError):
                self.env.p(d).rmdir()

    # ── ações ──
    def changed(self):
        return [f for f in self.j['files'] if f['status'] == 'done']

    def apply_actions(self):
        self.save('actions')
        for action in self.j['actions']:
            if action['status'] != 'pending':
                continue
            if not self.needed(action):
                action['status'] = 'skipped'
                self.save()
                continue
            action['status'] = 'running'
            self.save()
            self.do(action)
            if action['status'] == 'running':
                action['status'] = 'done'
                self.env.say(f'ação       {describe(action)}')
            self.save()

    def needed(self, action):
        if 'watch' not in action:
            return True
        return any(f['path'].startswith(tuple(action['watch'])) for f in self.changed())

    def systemctl_state(self, unit):
        return self.env.run(['systemctl', 'is-enabled', unit]).stdout.strip() or 'not-found'

    def do(self, a):
        env, kind = self.env, a['kind']
        if kind == 'daemon-reload':
            env.check(['systemctl', 'daemon-reload'])
        elif kind == 'restart':
            env.check(['systemctl', 'try-restart', a['unit']])
        elif kind == 'firewall-reload':
            if env.run(['systemctl', 'is-active', '-q', 'firewalld']).returncode == 0:
                env.check(['firewall-cmd', '--reload'])
            else:
                a['status'] = 'skipped'
        elif kind == 'enable':
            a['before'] = {'enabled': self.systemctl_state(a['unit'])}
            if a['before']['enabled'] in ('enabled', 'enabled-runtime', 'static', 'alias'):
                a['status'] = 'skipped'
                return
            self.save()
            env.check(['systemctl', 'enable', a['unit']])
        elif kind == 'disable':
            active = env.run(['systemctl', 'is-active', '-q', a['unit']]).returncode == 0
            a['before'] = {'enabled': self.systemctl_state(a['unit']), 'active': active}
            if a['before']['enabled'] not in ('enabled', 'enabled-runtime') and not (a.get('now') and active):
                a['status'] = 'skipped'
                return
            self.save()
            env.check(['systemctl', 'disable', *(['--now'] if a.get('now') else []), a['unit']])
        elif kind == 'selinux':
            self.selinux(a)
        else:
            raise StepError(f'ação desconhecida: {kind}')

    def selinux(self, a):
        env, name = self.env, a['name']
        mark = env.p(STATE) / 'selinux' / f'{name}.sha256'
        listed = env.check(['semodule', '-l']).stdout.split()
        installed = name in listed
        old = mark.read_text().strip() if mark.exists() else None
        a['before'] = {'installed': installed, 'sha256': old, 'extract': None}
        if installed and old == a['te_sha256']:
            a['status'] = 'skipped'
            return
        if installed:
            env.check(['semodule', '-X', '300', '-E', name], cwd=str(self.dir))
            found = sorted(x.name for x in self.dir.glob(f'{name}.*') if not x.name.endswith('.new.pp'))
            if not found:
                raise StepError(f'semodule -E {name} não deixou cópia; módulo atual não pode ser reposto')
            a['before']['extract'] = found[0]
        new = self.dir / f'{name}.new.pp'
        new.write_bytes(base64.b64decode(a['pp_b64']))
        self.save()
        env.check(['semodule', '-X', '300', '-i', str(new)])
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.write_text(a['te_sha256'] + '\n')

    def undo(self, a):
        """Sem 'before' no journal a ação não chegou a mexer no sistema (é gravado antes)."""
        env, kind, before = self.env, a['kind'], a.get('before')
        if before is None:
            return
        if kind == 'enable':
            env.check(['systemctl', 'mask' if before.get('enabled') == 'masked' else 'disable', a['unit']])
        elif kind == 'disable':
            if before.get('enabled') in ('enabled', 'enabled-runtime'):
                env.check(['systemctl', 'enable', a['unit']])
            if a.get('now') and before.get('active'):
                env.check(['systemctl', 'start', a['unit']])
        elif kind == 'selinux':
            mark = env.p(STATE) / 'selinux' / f'{a["name"]}.sha256'
            if before.get('extract'):
                env.check(['semodule', '-X', '300', '-i', str(self.dir / before['extract'])])
            elif not before.get('installed'):
                env.check(['semodule', '-X', '300', '-r', a['name']])
            if before.get('sha256'):
                mark.write_text(before['sha256'] + '\n')
            else:
                with contextlib.suppress(FileNotFoundError):
                    mark.unlink()

    def rollback(self, force=False):
        """Restore state, files and runtime, including settings consumed by a later boot."""
        self.save('rolling_back')
        problems = []
        for a in reversed(self.j['actions']):
            if a['kind'] in STATEFUL and a['status'] in ('done', 'running'):
                try:
                    self.undo(a)
                    a['status'] = 'undone'
                    self.env.say(f'desfeito   {describe(a)}')
                except Exception as exc:
                    problems.append(f'{describe(a)}: {exc}')
                    a['status'] = 'undo_failed'
                self.save()
        problems += self.restore_files(force)
        original_boot = normalized_boot_id(self.j.get('boot_id'))
        current_boot = self.env.boot_id()
        crossed_boot = bool(original_boot and current_boot and original_boot != current_boot)
        restored = [f['path'] for f in self.j['files'] if f['status'] == 'restored' and f.get('change')]
        for a in self.j['actions']:
            watched_restored = bool(restored) and ('watch' not in a or any(
                path.startswith(tuple(a['watch'])) for path in restored))
            pending_restore = a['kind'] in REAPPLY and a['status'] == 'pending' and watched_restored
            if pending_restore and not (original_boot and current_boot):
                warning = 'Journal sem identificação de arranque verificável: rever runtime dos reloads/restarts pendentes após repor ficheiros.'
                warnings = self.j.setdefault('recovery_warnings', [])
                if warning not in warnings:
                    warnings.append(warning)
                    self.env.say('ATENÇÃO: ' + warning)
                    self.save()
            after_boot = pending_restore and crossed_boot
            if a['kind'] in REAPPLY and (a['status'] in ('done', 'running', 'reapplied') or after_boot):
                try:
                    if after_boot:
                        a.update(status='running', reapplied_after_boot=True)
                        self.save()  # another interruption must remain recoverable
                        self.env.say('reaplicar após novo arranque: ' + describe(a))
                    self.do(dict(a))
                    a['status'] = 'reapplied'
                except Exception as exc:
                    problems.append(f'{describe(a)}: {exc}')
                self.save()
        if problems:
            self.j['rollback_problems'] = problems
        return problems


def describe(a):
    kind = a['kind']
    if kind in ('enable', 'disable', 'restart'):
        return f'{kind} {a["unit"]}'
    if kind == 'selinux':
        return f'selinux {a["name"]}'
    return kind


@contextlib.contextmanager
def locked(env):
    path = env.p(LOCK)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w') as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise StepError('outra instalação do system.py está a correr') from None
        yield


SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)


@contextlib.contextmanager
def handled(handler):
    old = {s: signal.signal(s, handler) for s in SIGNALS}
    try:
        yield
    finally:
        for s, h in old.items():
            signal.signal(s, h)


def interruptible():
    """Ctrl+C, SIGTERM e SIGHUP (terminal fechado) passam a exceção: a transação é desfeita."""
    def handler(signum, _frame):
        raise Interrupted(f'sinal {signal.Signals(signum).name}')
    return handled(handler)


def shielded():
    """Durante o rollback ignoram-se sinais: desfazer a meio seria pior do que acabar."""
    return handled(signal.SIG_IGN)


def last(env):
    path = env.p(STATE) / 'last.json'
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def preflight(env, tx):
    """Tudo o que pode falhar antes de mexer no sistema."""
    problems = []
    for cmd in ('systemctl', 'restorecon') + (('semodule',) if any(a['kind'] == 'selinux' for a in tx['actions']) else ()):
        if env.run(['sh', '-c', f'command -v {cmd}']).returncode != 0:
            problems.append(f'comando em falta: {cmd}')
    wanted = {}
    for f in tx['files']:
        path = f['path']
        if not path.startswith(('/etc/', '/usr/local/')) or '..' in Path(path).parts:
            problems.append(f'caminho recusado: {path}')
            continue
        data = base64.b64decode(f['content_b64'])
        if sha256(data) != f['sha256']:
            problems.append(f'conteúdo corrompido na transação: {path}')
        try:
            uid, gid = env.ids(f.get('owner', 'root:root'))
        except KeyError as exc:
            problems.append(f'{path}: dono inexistente {exc}')
            continue
        state = file_state(env, path)
        if state['type'] == 'other':
            problems.append(f'{path}: existe e não é um ficheiro')
        if path.startswith('/etc/sudoers'):
            with tempfile.NamedTemporaryFile(suffix='.sudoers') as tmp:
                tmp.write(data)
                tmp.flush()
                if env.run(['visudo', '-cqf', tmp.name]).returncode != 0:
                    problems.append(f'{path}: visudo rejeita o ficheiro')
        wanted[path] = {'data': data, 'mode': int(f['mode'], 8), 'uid': uid, 'gid': gid}
    created = {Path(f['path']).name for f in tx['files'] if f['path'].startswith('/etc/systemd/system/')}
    for a in tx['actions']:
        if a['kind'] == 'enable' and a['unit'] not in created:
            if not env.run(['systemctl', 'list-unit-files', a['unit'], '--no-legend']).stdout.strip():
                problems.append(f'unidade inexistente: {a["unit"]}')
        if a['kind'] == 'selinux' and not a.get('pp_b64'):
            problems.append(f'módulo SELinux {a["name"]} sem .pp compilado')
    return problems, wanted


def classify(state, want):
    if state['type'] == 'absent':
        return 'criado'
    if state['type'] != 'file' or state['sha256'] != sha256(want['data']):
        return 'atualizado'
    if (state['mode'], state['uid'], state['gid']) != (want['mode'], want['uid'], want['gid']):
        return 'permissões'
    return None


def begin(env, tx, wanted):
    stamp = dt.datetime.now().strftime('%Y%m%d-%H%M%S')
    base = env.p(BACKUPS)
    base.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix=stamp + '-', dir=base))
    # Public journal metadata; original file copies retain restricted modes.
    os.chmod(directory, 0o755)  # nosec B103
    files = []
    for f in tx['files']:
        want = wanted[f['path']]
        state = file_state(env, f['path'])
        change = classify(state, want)
        rec = {'path': f['path'], 'group': f['group'], 'before': state, 'change': change,
               'want_sha256': sha256(want['data']), 'want_mode': want['mode'],
               'want_uid': want['uid'], 'want_gid': want['gid'],
               'status': 'pending' if change else 'unchanged'}
        if change and state['type'] == 'file':
            copy = directory / 'files' / f['path'].lstrip('/')
            copy.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(copy, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(env.p(f['path']).read_bytes())
                stream.flush()
                os.fsync(stream.fileno())
        files.append(rec)
    journal = {'version': 2, 'status': 'preparing', 'started': dt.datetime.now().isoformat(timespec='seconds'),
               'boot_id': env.boot_id(),
               'user': tx.get('user'), 'groups': tx.get('groups', []), 'files': files,
               'actions': [dict(a, status='pending') for a in tx['actions']]}
    t = Transaction(env, directory, journal)
    t.save()
    return t


def apply(env, tx):
    with locked(env):
        previous = last(env)
        if previous and previous.get('status') not in FINAL:
            raise StepError(f'transação interrompida em {previous.get("dir")} (estado {previous.get("status")}); '
                            'correr primeiro: python3 scripts/system.py recover')
        problems, wanted = preflight(env, tx)
        if problems:
            for p in problems:
                env.say(f'preflight: {p}')
            raise StepError('preflight falhou; nada foi alterado')
        t = begin(env, tx, wanted)
        try:
            with interruptible():
                t.apply_files(wanted)
                t.apply_actions()
        except Exception as exc:
            t.j['error'] = str(exc)
            env.say(f'ERRO: {exc}')
            env.say('A desfazer a transação…')
            with shielded():
                issues = t.rollback()
            t.save('rollback_incomplete' if issues else 'rolled_back')
            for issue in issues:
                env.say(f'por recuperar: {issue}')
            env.say(f'Transação: {t.dir} ({t.j["status"]})')
            return 1
        t.save('done')
        n = len(t.changed())
        env.say(f'{n} ficheiro(s) alterado(s); transação: {t.dir}' if n or any(
            a['status'] == 'done' for a in t.j['actions']) else 'Sem alterações.')
        return 0


def recover(env, force=False):
    with locked(env):
        previous = last(env)
        if not previous or previous.get('status') in FINAL:
            env.say('Nenhuma transação interrompida.')
            return 0
        t = Transaction.load(env, env.p(previous['dir']))
        env.say(f'A desfazer {previous["dir"]} (estado {previous["status"]})')
        with shielded():
            issues = t.rollback(force)
        t.save('rollback_incomplete' if issues else 'recovered')
        for issue in issues:
            env.say(f'por recuperar: {issue}')
        return 1 if issues else 0


def rollback(env, directory=None, force=False):
    with locked(env):
        if directory is None:
            previous = last(env)
            if not previous:
                raise StepError('sem transações registadas')
            directory = previous['dir']
        try:
            t = Transaction.load(env, env.p(directory))
        except FileNotFoundError:
            raise StepError(f'{directory} não tem journal.json (cópia legada: repor à mão)') from None
        allowed = ('done', 'rollback_incomplete') + (('undone', 'rolled_back', 'recovered') if force else ())
        if t.j['status'] not in allowed:
            raise StepError(f'estado {t.j["status"]}: ' + ('já desfeita (--force repõe ficheiros mantidos)'
                            if t.j['status'] in ('undone', 'rolled_back', 'recovered') else 'usar recover'))
        with shielded():
            issues = t.rollback(force)
        t.save('rollback_incomplete' if issues else 'undone')
        for issue in issues:
            env.say(f'por recuperar: {issue}')
        return 1 if issues else 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('action', choices=['apply', 'recover', 'rollback'])
    p.add_argument('arg', nargs='?')
    p.add_argument('--force', action='store_true')
    a = p.parse_args(argv)
    if os.geteuid() != 0:
        sys.exit('system_root.py corre como root (através de system.py)')
    env = Env()
    try:
        if a.action == 'apply':
            return apply(env, json.loads(Path(a.arg).read_text()))
        if a.action == 'recover':
            return recover(env, a.force)
        return rollback(env, a.arg, a.force)
    except StepError as exc:
        print(f'ERRO: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
