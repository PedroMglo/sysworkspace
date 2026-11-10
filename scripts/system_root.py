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
import configparser
import contextlib
import datetime as dt
import fcntl
import grp
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import signal
import stat
import subprocess
import sys
import tempfile
from xml.parsers import expat
import uuid

BACKUPS = '/var/backups/fedora-hyprland'
STATE = '/var/lib/fedora-hyprland'
LOCK = '/run/lock/fedora-hyprland-system.lock'
PACKAGE_ACTIVE = STATE + '/package-active.json'
FINAL = ('done', 'rolled_back', 'recovered', 'preflight_failed', 'undone')
STATEFUL = ('enable', 'disable', 'selinux')
REAPPLY = ('daemon-reload', 'firewall-reload', 'restart')
SYSCTL_KEY = re.compile(r'[a-z][a-z0-9_]*(?:\.[A-Za-z0-9_]+)+\Z')
SYSCTL_INTEGER = re.compile(r'-?[0-9]{1,64}\Z')
BOOTSTRAP_LIMIT = 1024 * 1024
BOOTSTRAP_PATH = re.compile(r'/etc/(?:yum\.repos\.d/[A-Za-z0-9_][A-Za-z0-9_.:+-]*\.repo|pki/rpm-gpg/[A-Za-z0-9_][A-Za-z0-9_.:+-]*)\Z')
BOOTSTRAP_KEY_NAME = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.:+-]*\Z')


class StepError(Exception):
    pass


class Interrupted(Exception):
    pass


def run_command(cmd, cwd=None, timeout=None):
    return subprocess.run(cmd, capture_output=True, text=True, cwd=cwd, timeout=timeout)


def resolve_ids(owner):
    user, _, group = owner.partition(':')
    return pwd.getpwnam(user).pw_uid, grp.getgrnam(group or user).gr_gid


def normalized_boot_id(value):
    try:
        return str(uuid.UUID(value)) if isinstance(value, str) else None
    except ValueError:
        return None


def sysctl_assignments(data, values):
    """Accept only bounded, unambiguous scalar policy at the root boundary."""
    if len(data) > 1024 * 1024:
        raise StepError('ficheiro sysctl excede o limite')
    try:
        lines = data.decode('utf-8').splitlines()
    except UnicodeError:
        raise StepError('sysctl: só são suportadas atribuições escalares numéricas') from None
    for line in lines:
        line = line.strip()
        if not line or line.startswith(('#', ';')):
            continue
        key, separator, value = line.partition('=')
        key, value = key.strip(), value.strip()
        if not separator or not SYSCTL_KEY.fullmatch(key) or not SYSCTL_INTEGER.fullmatch(value):
            raise StepError('sysctl: só são suportadas atribuições escalares numéricas')
        number = int(value)
        if key in values and values[key] != number:
            raise StepError('atribuições sysctl contraditórias: ' + key)
        values[key] = number
        if len(values) > 64:
            raise StepError('sysctl excede o limite de 64 parâmetros')


def sysctl_inputs(action, wanted):
    """Validate owned scalar inputs independently at the privilege boundary."""
    if action['kind'] != 'restart' or action.get('unit') != 'systemd-sysctl.service':
        return None
    files, desired = [], {}
    for path, content in wanted.items():
        target = Path(path)
        if (target.parent != Path('/etc/sysctl.d') or target.suffix != '.conf'
                or ('watch' in action and not path.startswith(tuple(action['watch'])))):
            continue
        files.append(path)
        sysctl_assignments(content['data'], desired)
    return dict(files=sorted(files), desired=desired) if files else None


def sysctl_previous_input(env, target):
    path = env.p(target).absolute()
    if any(part.is_symlink() for part in (*reversed(path.parents), path)):
        raise StepError('input sysctl externo; não seguido')
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise StepError('input sysctl não regular')
            raw = stream.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise StepError('ficheiro sysctl excede o limite')
        return raw
    except FileNotFoundError:
        return b''
    except OSError:
        raise StepError('input sysctl indisponível') from None


def sysctl_snapshot(env, runtime):
    previous = {}
    for path in runtime['files']:
        sysctl_assignments(sysctl_previous_input(env, path), previous)
    keys = sorted(previous.keys() | runtime['desired'].keys())
    if len(keys) > 64:
        raise StepError('sysctl excede o limite de 64 parâmetros')
    runtime['before'] = {key: sysctl_value(env, key) for key in keys}
    return runtime


def sysctl_value(env, key):
    if not isinstance(key, str) or not SYSCTL_KEY.fullmatch(key):
        raise StepError('parâmetro sysctl inválido')
    path = env.p('/proc/sys/' + key.replace('.', '/')).absolute()
    if any(part.is_symlink() for part in (*reversed(path.parents), path)):
        raise StepError('caminho sysctl externo')
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise StepError('valor sysctl não regular')
            raw = stream.read(4097)
        value = raw.decode('ascii').strip()
        if len(raw) > 4096 or not SYSCTL_INTEGER.fullmatch(value):
            raise StepError('valor sysctl não escalar')
        return int(value)
    except (OSError, UnicodeError):
        raise StepError('valor sysctl indisponível: ' + key) from None


class Env:
    """Raiz e comandos substituíveis: os testes usam um diretório e comandos simulados."""

    def __init__(self, root='/', run=None, ids=None, out=None):
        self.root = Path(root)
        self.run = run or run_command
        self.ids = ids or resolve_ids
        self.out = out or sys.stdout

    def p(self, path):
        return self.root / str(path).lstrip('/')

    def target(self, path, expected=None):
        target = managed_target(path, self.root)
        if expected is not None and '/' + str(target.relative_to(self.root)) != expected:
            raise StepError('resolução do alvo alterada desde o snapshot: ' + path)
        return target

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


def no_symlink_parents(path, include_self=False):
    path = Path(path)
    for parent in reversed((path, *path.parents) if include_self else path.parents):
        if parent.is_symlink():
            raise StepError('pai symlink recusado: ' + str(parent))
    return path


def managed_target(path, root=Path('/')):
    """Resolve only Fedora's exact, trusted local sbin alias; all other links fail."""
    logical, root = Path(path), Path(root)
    if not logical.is_absolute() or '..' in logical.parts or not root.is_absolute() or '..' in root.parts:
        raise StepError('alvo de sistema inválido')
    target = root / str(logical).lstrip('/')
    prefix = Path('/usr/local/sbin')
    if prefix in logical.parents:
        alias = root / 'usr/local/sbin'
        no_symlink_parents(alias)
        try:
            info = alias.lstat()
        except FileNotFoundError:
            info = None
        if info and stat.S_ISLNK(info.st_mode):
            if info.st_uid != 0 or os.readlink(alias) not in ('bin', '/usr/local/bin'):
                raise StepError('alias Fedora /usr/local/sbin não confiável')
            for directory in (root, root / 'usr', root / 'usr/local', root / 'usr/local/bin'):
                metadata = directory.lstat()
                if not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != 0 or metadata.st_mode & 0o022:
                    raise StepError('diretório do alias Fedora não confiável')
            target = root / 'usr/local/bin' / logical.relative_to(prefix)
            directory = root / 'usr/local/bin'
            for part in logical.relative_to(prefix).parts[:-1]:
                directory /= part
                try:
                    metadata = directory.lstat()
                except FileNotFoundError:
                    break  # Missing parents are created and revalidated at write time.
                if not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != 0 or metadata.st_mode & 0o022:
                    raise StepError('diretório do alias Fedora não confiável')
    return no_symlink_parents(target)


def target_identity(env, path):
    return '/' + str(env.target(path).relative_to(env.root))


def file_state(env, path):
    target = env.target(path)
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


def bootstrap_state(env, path, existing_key_link=None):
    """Read regular files, or an explicitly reviewed public-key sibling alias."""
    target = env.target(path)
    try:
        metadata = target.lstat()
    except FileNotFoundError:
        return {'type': 'absent'}
    if stat.S_ISLNK(metadata.st_mode) and existing_key_link is not None:
        if (Path(path).parent != Path('/etc/pki/rpm-gpg') or not isinstance(existing_key_link, str)
                or not BOOTSTRAP_KEY_NAME.fullmatch(existing_key_link) or existing_key_link == Path(path).name
                or os.readlink(target) != existing_key_link):
            raise StepError('alias público de chave recusado: ' + path)
        uid, gid = env.ids('root:root')
        current = env.root
        for part in (None, *Path(path).parent.parts[1:]):
            if part is not None:
                current /= part
            info = current.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != uid or info.st_mode & 0o022:
                raise StepError('diretório de chave não confiável: ' + path)
        if (metadata.st_uid, metadata.st_gid) != (uid, gid):
            raise StepError('alias de chave com dono inesperado: ' + path)
        canonical = str(Path(path).parent / existing_key_link)
        info = env.target(canonical).lstat()
        if (not stat.S_ISREG(info.st_mode) or (info.st_uid, info.st_gid) != (uid, gid)
                or stat.S_IMODE(info.st_mode) != 0o644 or info.st_size > BOOTSTRAP_LIMIT):
            raise StepError('destino de chave deve ser regular root:root 0644 e limitado: ' + path)
        key = bootstrap_state(env, canonical)  # strict nofollow read; no alias chains
        if key['type'] != 'file':
            raise StepError('destino público de chave indisponível: ' + path)
        return dict(type='symlink', link=existing_key_link, mode=stat.S_IMODE(metadata.st_mode),
                    uid=metadata.st_uid, gid=metadata.st_gid, key_target=key)
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > BOOTSTRAP_LIMIT:
        raise StepError('bootstrap exige ficheiro regular limitado: ' + path)
    fd = os.open(target, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > BOOTSTRAP_LIMIT:
            raise StepError('bootstrap exige ficheiro regular limitado: ' + path)
        data = stream.read(BOOTSTRAP_LIMIT + 1)
    if len(data) > BOOTSTRAP_LIMIT:
        raise StepError('bootstrap excede o limite: ' + path)
    return dict(type='file', sha256=sha256(data), mode=stat.S_IMODE(metadata.st_mode),
                uid=metadata.st_uid, gid=metadata.st_gid)


def verify_bootstrap(state, want, path):
    if state['type'] != 'absent' and classify(state, want) is not None:
        raise StepError('bootstrap: destino existente difere; preservar e rever: ' + path)


def publication_identity(path):
    info = path.lstat()
    return dict(device=info.st_dev, inode=info.st_ino)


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
    no_symlink_parents(directory, include_self=True)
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


def put_file(env, path, data, mode, uid, gid, expected=None, *, exclusive=False, before_publish=None):
    """Escrita atómica: ficheiro temporário na mesma pasta, modo e dono antes do rename."""
    target = env.target(path, expected)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix='.fh-')
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fchown(stream.fileno(), uid, gid)
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())
        if before_publish:
            before_publish(Path(tmp))
        if exclusive:
            # Claim an absent name atomically, without replacing a concurrent writer.
            env.target(path, expected)
            os.link(tmp, target, follow_symlinks=False)
            os.unlink(tmp)
        else:
            os.replace(tmp, target)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp)
        raise
    if exclusive:
        env.check(['restorecon', '-F', str(target)])
    else:
        env.run(['restorecon', '-F', str(target)])


def put_link(env, path, link, uid, gid, expected=None):
    target = env.target(path, expected)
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

    def record_target(self, record):
        target = self.env.target(record['path'])
        physical = '/' + str(target.relative_to(self.env.root))
        if 'resolved_path' in record and record['resolved_path'] != physical:
            raise StepError('resolução do alvo alterada desde o snapshot: ' + record['path'])
        if 'resolved_path' not in record and physical != record['path']:
            warning = 'Journal legado sem resolução física anterior: alias Fedora validado para ' + record['path']
            warnings = self.j.setdefault('recovery_warnings', [])
            if warning not in warnings:
                warnings.append(warning)
                self.env.say('ATENÇÃO: ' + warning)
        return target

    def cleanup_publication(self, record, target):
        staged = record.get('staged_path')
        if staged is None:
            return
        if not isinstance(staged, str) or not Path(staged).is_absolute() or '..' in Path(staged).parts:
            raise StepError('caminho de staging inválido no journal bootstrap')
        path = self.env.target(staged)
        if path.parent != target.parent or not path.name.startswith('.fh-'):
            raise StepError('staging fora do diretório bootstrap')
        if not os.path.lexists(path):
            return
        if publication_identity(path) != record.get('publication'):
            raise StepError('staging pertence a outro escritor; preservar: ' + staged)
        path.unlink()

    # ── ficheiros ──
    def apply_files(self, wanted):
        self.save('files')
        for rec in self.j['files']:
            if rec['status'] != 'pending':
                continue
            target = self.record_target(rec)
            want = wanted[rec['path']]
            rec['status'] = 'writing'
            rec['dirs_created'] = []
            self.save()
            rec['dirs_created'] = make_parents(self.env, target.parent)
            self.save()
            if rec.get('install_policy') == 'create-or-verify':
                def claim(staged):
                    rec['publication'] = publication_identity(staged)
                    rec['staged_path'] = '/' + str(staged.relative_to(self.env.root))
                    self.save()
                put_file(self.env, rec['path'], want['data'], want['mode'], want['uid'], want['gid'],
                         expected=rec.get('resolved_path'), exclusive=True, before_publish=claim)
            else:
                put_file(self.env, rec['path'], want['data'], want['mode'], want['uid'], want['gid'],
                         expected=rec.get('resolved_path'))
            rec['after'] = (bootstrap_state(self.env, rec['path']) if 'install_policy' in rec
                            else file_state(self.env, rec['path']))
            rec['status'] = 'done'
            self.save()
            self.env.say(f'{rec["change"]:10} {rec["path"]}')

    def restore_files(self, force=False):
        problems = []
        for rec in reversed(self.j['files']):
            if rec['status'] not in ('done', 'writing', 'restore_failed') + (('kept',) if force else ()):
                continue
            path, before = rec['path'], rec['before']
            try:
                target = self.record_target(rec)
                if rec.get('install_policy') == 'create-or-verify':
                    self.cleanup_publication(rec, target)
                    # A foreign file with identical bytes is still not our publication.
                    if os.path.lexists(target) and publication_identity(target) != rec.get('publication'):
                        rec['status'] = 'kept'
                        self.env.say('mantido    ' + path + ' (publicação de outro escritor)')
                        self.save()
                        continue
                    current = bootstrap_state(self.env, path)
                else:
                    current = file_state(self.env, path)
            except (StepError, OSError) as exc:
                problems.append(f'{path}: {exc}')
                rec['status'] = 'restore_failed'
                self.save()
                continue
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
        target = self.record_target(rec)
        if before['type'] == 'absent':
            with contextlib.suppress(FileNotFoundError):
                os.unlink(target)
            self.remove_dirs(rec)
        elif before['type'] == 'file':
            data = self.backup_path(path).read_bytes()
            if sha256(data) != before['sha256']:
                raise StepError('cópia de segurança corrompida')
            put_file(self.env, path, data, before['mode'], before['uid'], before['gid'],
                     expected='/' + str(target.relative_to(self.env.root)))
        elif before['type'] == 'symlink':
            put_link(self.env, path, before['link'], before['uid'], before['gid'],
                     expected='/' + str(target.relative_to(self.env.root)))
        else:
            raise StepError(f'tipo anterior {before["type"]} não é reposto automaticamente')

    def remove_dirs(self, rec):
        for d in rec.get('dirs_created') or []:
            with contextlib.suppress(OSError, StepError):
                self.env.target(d).rmdir()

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

    def do(self, a, restoring=False):
        env, kind = self.env, a['kind']
        if kind == 'daemon-reload':
            env.check(['systemctl', 'daemon-reload'])
        elif kind == 'restart':
            env.check(['systemctl', 'try-restart', a['unit']])
            if a.get('sysctl_runtime') is not None and not restoring:
                runtime = a['sysctl_runtime']
                runtime['after'] = {key: sysctl_value(env, key) for key in runtime['before']}
                self.save()
                if any(runtime['after'][key] != value for key, value in runtime['desired'].items()):
                    raise StepError('sysctl aplicado não coincide com os escalares declarados; rever precedência/serviço')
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
            scope = ['--runtime'] if a['before']['enabled'] == 'enabled-runtime' else []
            env.check(['systemctl', 'disable', *scope, *(['--now'] if a.get('now') else []), a['unit']])
            if self.systemctl_state(a['unit']) in ('enabled', 'enabled-runtime'):
                raise StepError(f'{a["unit"]}: continua habilitada; rever ativações persistentes/runtime antes de repetir')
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
                scope = ['--runtime'] if before['enabled'] == 'enabled-runtime' else []
                env.check(['systemctl', 'enable', *scope, a['unit']])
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

    def sysctl_restore_ready(self, action, force):
        runtime = action.get('sysctl_runtime')
        if runtime is None:
            return
        records = {f['path']: f for f in self.j['files']}
        if any(path not in records or not same(file_state(self.env, path), records[path]['before'])
               for path in runtime['files']):
            raise StepError('sysctl: ficheiros não repostos; valores do kernel preservados')
        after = runtime.get('after') or {**runtime['before'], **runtime['desired']}
        if not force and any(sysctl_value(self.env, key) not in (before, after[key])
                             for key, before in runtime['before'].items()):
            raise StepError('sysctl alterado depois da transação; preservado (--force para repor)')

    def restore_sysctl(self, action, force):
        runtime = action.get('sysctl_runtime')
        if runtime is None:
            return
        # Files and runtime can differ legitimately. Restore the snapshot
        # directly; a global reload could also overwrite unrelated policy.
        self.sysctl_restore_ready(action, force)
        for key, before in runtime['before'].items():
            if sysctl_value(self.env, key) != before:
                runtime['restoring'] = key
                self.save()  # recovery can resume a write interrupted here
                self.env.check(['sysctl', '-w', '--', key + '=' + str(before)])
                if sysctl_value(self.env, key) != before:
                    raise StepError('sysctl: reposição não confirmada: ' + key)
            runtime.setdefault('restored', {})[key] = True
            runtime.pop('restoring', None)
            self.save()

    def rollback(self, force=False):
        """Restore state, files and runtime, including settings consumed by a later boot."""
        self.save('rolling_back')
        problems = []
        for record in self.j['files']:
            if record['status'] not in ('done', 'writing', 'restore_failed') + (('kept',) if force else ()):
                continue
            try:
                self.record_target(record)
            except (StepError, OSError) as exc:
                problems.append(f'{record["path"]}: {exc}')
        if problems:
            # Do not undo service state before an unsafe destination is reviewed.
            return problems
        for a in reversed(self.j['actions']):
            if a['kind'] in STATEFUL and a['status'] in ('done', 'running', 'undo_failed'):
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
                    self.sysctl_restore_ready(a, force)
                    if after_boot:
                        a.update(status='running', reapplied_after_boot=True)
                        self.save()  # another interruption must remain recoverable
                        self.env.say('reaplicar após novo arranque: ' + describe(a))
                    if a.get('sysctl_runtime') is None:
                        self.do(dict(a), restoring=True)
                    self.restore_sysctl(a, force)
                    if a.get('unit') == 'systemd-sysctl.service' and 'sysctl_runtime' not in a:
                        warning = 'Journal legado sem valores sysctl anteriores: ficheiros repostos; rever parâmetros ainda ativos no kernel.'
                        warnings = self.j.setdefault('recovery_warnings', [])
                        if warning not in warnings:
                            warnings.append(warning)
                            self.env.say('ATENÇÃO: ' + warning)
                    a['status'] = 'reapplied'
                except Exception as exc:
                    problems.append(f'{describe(a)}: {exc}')
                self.save()
        if problems:
            self.j['rollback_problems'] = problems
        else:
            self.j.pop('rollback_problems', None)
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


def is_udev_rule(path):
    target = Path(path)
    return target.parent == Path('/etc/udev/rules.d') and target.suffix == '.rules'


def verify_udev_rule(env, path, data):
    """Parse only the staged input; never load rules, trigger devices or run RUN."""
    try:
        with tempfile.TemporaryDirectory(prefix='fh-udev-') as directory:
            source = Path(directory) / Path(path).name
            source.write_bytes(data)
            source.chmod(0o600)
            return env.run(['udevadm', 'verify', '--resolve-names=early',
                            '--no-summary', '--', str(source)], timeout=20).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def verify_fstab(env, data):
    """Check a private candidate with libmount; do not mount or reload anything."""
    if len(data) > 1024 * 1024:
        return False
    try:
        with tempfile.TemporaryDirectory(prefix='fh-fstab-') as directory:
            source = Path(directory) / 'fstab'
            source.write_bytes(data)
            source.chmod(0o600)
            return env.run(['findmnt', '--verify', '--tab-file', str(source)], timeout=20).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def firewalld_zone_target(path):
    target = Path(path)
    return target.parent == Path('/etc/firewalld/zones') and target.suffix == '.xml'


def verify_firewalld_zones(env, candidates):
    """Check the selected zones against public vendor definitions, without a daemon.

    The synthetic DefaultZone is a parser fixture, not desired host configuration.
    The root helper remains standalone; never import repository code with sudo.
    """
    if (not candidates or len(candidates) > 32
            or any(not firewalld_zone_target(path) or not isinstance(data, bytes)
                   or re.fullmatch(r'[A-Za-z0-9_-]{1,17}\.xml', Path(path).name) is None
                   or len(data) > 1024 * 1024 or b'\0' in data for path, data in candidates.items())
            or sum(map(len, candidates.values())) > 4 * 1024 * 1024):
        return False
    try:
        def reject(*args):
            raise ValueError('DTD/entities are not allowed in candidate zones')
        for data in candidates.values():
            parser = expat.ParserCreate()
            parser.StartDoctypeDeclHandler = reject
            parser.EntityDeclHandler = reject
            parser.ExternalEntityRefHandler = reject
            parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
            parser.Parse(data, True)
        with tempfile.TemporaryDirectory(prefix='fh-firewalld-') as directory:
            work = Path(directory)
            (work / 'zones').mkdir(mode=0o700)
            (work / 'firewalld.conf').write_bytes(b'DefaultZone=public\n')
            (work / 'firewalld.conf').chmod(0o600)
            for path, data in candidates.items():
                source = work / 'zones' / Path(path).name
                source.write_bytes(data)
                source.chmod(0o600)
            argv = ['/usr/bin/bwrap', '--unshare-all', '--new-session', '--die-with-parent', '--clearenv',
                '--uid', '0', '--gid', '0', '--cap-drop', 'ALL', '--ro-bind', '/usr', '/usr',
                '--symlink', 'usr/bin', '/bin', '--symlink', 'usr/lib', '/lib',
                '--symlink', 'usr/lib64', '/lib64', '--proc', '/proc', '--dev', '/dev',
                '--tmpfs', '/tmp', '--tmpfs', '/run', '--dir', '/etc',
                '--ro-bind', '/etc/protocols', '/etc/protocols',
                '--ro-bind', directory, '/work', '--chdir', '/work',
                '--setenv', 'HOME', '/tmp', '--setenv', 'PATH', '/usr/bin', '--setenv', 'LC_ALL', 'C', '--',
                '/usr/bin/firewall-offline-cmd', '--system-config=/work',
                '--default-config=/usr/lib/firewalld', '--check-config']
            return env.run(argv, timeout=30).returncode == 0
    except (OSError, ValueError, expat.ExpatError, subprocess.TimeoutExpired):
        # Native errors may include rule content. Only the boolean leaves here.
        return False


def verify_docker_config(env, data):
    """Parse a bounded private candidate in a fixed namespace; no daemon or API.

    Kept here so the privileged helper stays standalone/stdlib-only. This read-only
    sandbox deliberately has no import from the repository's test tooling.
    """
    if len(data) > 128 * 1024:
        return False

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate JSON field')
            result[key] = value
        return result

    def invalid_constant(_value):
        raise ValueError('Non-finite JSON value')

    try:
        if not isinstance(json.loads(data, object_pairs_hook=pairs, parse_constant=invalid_constant), dict):
            return False
        with tempfile.TemporaryDirectory(prefix='fh-docker-') as directory:
            source = Path(directory) / 'daemon.json'
            source.write_bytes(data)
            source.chmod(0o600)
            argv = ['/usr/bin/bwrap', '--unshare-all', '--new-session', '--die-with-parent', '--clearenv',
                '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin', '--symlink', 'usr/lib', '/lib',
                '--symlink', 'usr/lib64', '/lib64', '--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp',
                '--dir', '/etc', '--ro-bind', directory, '/work', '--chdir', '/work',
                '--setenv', 'HOME', '/tmp', '--setenv', 'PATH', '/usr/bin', '--',
                '/usr/bin/dockerd', '--validate', '--config-file=/work/daemon.json']
            return env.run(argv, timeout=30).returncode == 0
    except (OSError, ValueError, RecursionError, subprocess.TimeoutExpired):
        # Parser output may contain proxy credentials. Never echo it or JSON values.
        return False


def systemd_unit_target(path):
    target = Path(path)
    return (target.parent == Path('/etc/systemd/system')
            and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9@_.:-]*\.service', target.name) is not None)


ZRAM_TARGET = '/etc/systemd/zram-generator.conf'
AUTH_PROFILE = '/etc/authselect/custom/vfoc-yubikey/'
U2F_CONFIG = '/etc/security/pam_u2f.conf'


def u2f_origin(data):
    """Only a stable public relying-party identity, never bypass/default options."""
    try:
        if len(data) > 4096 or b'\0' in data:
            raise ValueError
        values = {}
        for line in data.decode('utf-8').splitlines():
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            key, separator, value = line.partition('=')
            key, value = key.strip(), value.strip()
            if not separator or key not in ('origin', 'appid') or key in values:
                raise ValueError
            values[key] = value
        if (set(values) != {'origin', 'appid'} or values['origin'] != values['appid']
                or not re.fullmatch(r'pam://[A-Za-z0-9][A-Za-z0-9.-]{0,252}', values['origin'])):
            raise ValueError
        return values['origin']
    except (UnicodeError, ValueError):
        raise StepError('U2F origin refused: require identical, explicit origin/appid and no other options') from None


def authentication_template(data):
    """Closed authselect input contract for independent password/U2F branches.

    Kept in the standalone root helper: callers cannot bypass it by dropping the
    optional validation field. No credentials, generated PAM files or vendor
    templates are read. Authselect still owns rendering and activation.
    """
    expected = [
        'auth required pam_env.so',
        'auth required pam_faildelay.so delay=2000000',
        'auth required pam_faillock.so preauth silent {include if "with-faillock"}',
        'auth sufficient pam_u2f.so cue {include if "with-pam-u2f"}',
        'auth sufficient pam_unix.so {if not "without-nullok":nullok}',
        'auth sufficient pam_systemd_home.so {include if "with-systemd-homed"}',
        'auth required pam_faillock.so authfail {include if "with-faillock"}',
        'auth optional pam_gnome_keyring.so only_if=login auto_start {include if "with-pam-gnome-keyring"}',
        'auth required pam_deny.so',
    ]
    try:
        if len(data) > 16 * 1024 or b'\0' in data:
            raise ValueError
        rows = [' '.join(line.split()) for line in data.decode('utf-8').splitlines()
                if line.strip() and not line.lstrip().startswith('#')]
        auth = [line for line in rows if line.split()[0].lstrip('-') == 'auth']
        fingerprint = 'auth sufficient pam_fprintd.so {include if "with-fingerprint"}'
        if fingerprint in auth:
            if auth.index(fingerprint) != 3 or auth.count(fingerprint) != 1:
                raise ValueError
            auth.remove(fingerprint)
        if (auth != expected or any('with-pam-u2f-2fa' in line or 'nouserok' in line for line in rows)
                or any(line.startswith('{') for line in rows)):
            raise ValueError
        # Account lock/expiry remains enforced even after a sufficient auth.
        account = [line for line in rows if line.startswith('account ')]
        if account != [
                'account required pam_access.so {include if "with-pamaccess"}',
                'account required pam_faillock.so {include if "with-faillock"}',
                'account sufficient pam_systemd_home.so {include if "with-systemd-homed"}',
                'account required pam_unix.so']:
            raise ValueError
    except (UnicodeError, ValueError):
        raise StepError('PAM alternative policy refused: require independent sufficient U2F/password, ordered denial and account checks') from None


def validation_target(kind, path):
    return ((kind == 'systemd-unit' and systemd_unit_target(path))
            or (kind == 'zram-input' and path == ZRAM_TARGET)
            or (kind == 'pam-alternative' and path in (AUTH_PROFILE + 'system-auth', AUTH_PROFILE + 'password-auth')))


def zram_input(data):
    """Closed public subset; never evaluate expressions, commands or device paths."""
    try:
        if len(data) > 16 * 1024 or b'\0' in data:
            raise ValueError
        text = data.decode('utf-8')
        # Reject DEFAULT even when empty, and multiline values/continuations.
        lines = [line for line in text.splitlines() if line.strip() and not line.lstrip().startswith(('#', ';'))]
        if any(line != line.lstrip() or (line.startswith('[') and line != '[zram0]') for line in lines):
            raise ValueError
        parser = configparser.RawConfigParser(strict=True, delimiters=('=',), empty_lines_in_values=False)
        parser.optionxform = str
        parser.read_string(text)
        if parser.sections() != ['zram0'] or parser.defaults() or set(parser['zram0']) != {'zram-size', 'compression-algorithm'}:
            raise ValueError
        size, algorithm = parser['zram0']['zram-size'], parser['zram0']['compression-algorithm']
        if (not re.fullmatch(r'(?:ram(?: / [1-9][0-9]{0,2})?|0|[1-9][0-9]{0,6})', size)
                or algorithm not in {'zstd', 'lz4', 'lzo', 'lzo-rle', 'lz4hc', '842', 'deflate'}):
            raise ValueError
        return {'zram-size': size, 'compression-algorithm': algorithm}
    except (UnicodeError, configparser.Error, ValueError):
        raise StepError('Input zram recusado: apenas tamanho limitado e algoritmo público de zram0') from None


def verify_systemd_unit(env, path, data):
    """Opt-in complete service validation; no host manager, HOME or network."""
    if not systemd_unit_target(path) or len(data) > 128 * 1024 or b'\0' in data:
        return False
    try:
        with tempfile.TemporaryDirectory(prefix='fh-systemd-unit-') as directory:
            source = Path(directory) / Path(path).name
            source.write_bytes(data)
            source.chmod(0o600)
            argv = ['/usr/bin/bwrap', '--unshare-all', '--new-session', '--die-with-parent', '--clearenv',
                '--cap-drop', 'ALL', '--ro-bind', '/usr', '/usr', '--tmpfs', '/usr/share',
                '--symlink', 'usr/bin', '/bin', '--symlink', 'usr/lib', '/lib',
                '--symlink', 'usr/lib64', '/lib64', '--proc', '/proc', '--dev', '/dev',
                '--tmpfs', '/tmp', '--tmpfs', '/run', '--dir', '/etc',
                '--ro-bind', directory, '/work', '--setenv', 'HOME', '/tmp',
                '--setenv', 'PATH', '/usr/bin', '--setenv', 'LC_ALL', 'C', '--',
                '/usr/bin/systemd-analyze', '--man=no', '--recursive-errors=no', 'verify', '/work/' + source.name]
            return env.run(argv, timeout=30).returncode == 0
    except (OSError, ValueError, subprocess.TimeoutExpired):
        # Unit values and diagnostics may be private; export only the result.
        return False


def preflight(env, tx):
    """Tudo o que pode falhar antes de mexer no sistema."""
    problems = []
    zram = [f for f in tx['files'] if Path(f['path']) == Path(ZRAM_TARGET) or f.get('validation') == 'zram-input']
    if zram and (len(tx['files']) != 1 or tx['groups'] != ['zram'] or tx['actions']
            or zram[0]['path'] != ZRAM_TARGET or zram[0].get('validation') != 'zram-input'
            or zram[0].get('mode') != '0o644' or zram[0].get('owner') != 'root:root'
            or zram[0].get('group') != 'zram'):
        return ['contrato zram recusado: input único root:root 0644, grupo isolado, sem ações'], {}
    if any('install_policy' in f for f in tx['files']) and any('install_policy' not in f for f in tx['files']):
        problems.append('bootstrap não pode misturar ficheiros de substituição')
    udev = any(is_udev_rule(f['path']) for f in tx['files'])
    fstab = any(f['path'] == '/etc/fstab' for f in tx['files'])
    udev_available = False
    fstab_available = False
    for cmd in (('systemctl', 'restorecon')
                + (('semodule',) if any(a['kind'] == 'selinux' for a in tx['actions']) else ())
                + (('udevadm',) if udev else ())):
        if env.run(['sh', '-c', f'command -v {cmd}']).returncode != 0:
            problems.append(f'comando em falta: {cmd}')
        elif cmd == 'udevadm':
            udev_available = True
    if fstab:
        fstab_available = env.run(['sh', '-c', 'command -v findmnt']).returncode == 0
        if not fstab_available:
            problems.append('comando em falta: findmnt')
    wanted, physical_targets = {}, set()
    for f in tx['files']:
        path = f['path']
        bootstrap = 'install_policy' in f
        if 'existing_key_link' in f and (not bootstrap or Path(path).parent != Path('/etc/pki/rpm-gpg')
                or not isinstance(f['existing_key_link'], str) or not BOOTSTRAP_KEY_NAME.fullmatch(f['existing_key_link'])
                or f['existing_key_link'] == Path(path).name):
            problems.append('contrato de alias de chave recusado: ' + path)
            continue
        if bootstrap and (f['install_policy'] != 'create-or-verify' or tx.get('version') != 3
                or not BOOTSTRAP_PATH.fullmatch(path) or f.get('owner') != 'root:root'
                or f.get('mode') != '0o644' or 'validation' in f or tx['actions']):
            problems.append('contrato de bootstrap recusado: ' + path)
            continue
        if 'validation' in f and not validation_target(f['validation'], path):
            problems.append(f'contrato de validação recusado: {path}')
            continue
        if not path.startswith(('/etc/', '/usr/local/')) or '..' in Path(path).parts:
            problems.append(f'caminho recusado: {path}')
            continue
        data = base64.b64decode(f['content_b64'])
        if bootstrap and len(data) > BOOTSTRAP_LIMIT:
            problems.append('conteúdo bootstrap excede o limite: ' + path)
            continue
        if sha256(data) != f['sha256']:
            problems.append(f'conteúdo corrompido na transação: {path}')
        if path in (AUTH_PROFILE + 'system-auth', AUTH_PROFILE + 'password-auth'):
            try:
                authentication_template(data)
            except StepError as exc:
                problems.append(str(exc))
                continue
        if path == U2F_CONFIG:
            try:
                u2f_origin(data)
            except StepError as exc:
                problems.append(str(exc))
                continue
        if f.get('validation') == 'zram-input':
            try:
                zram_input(data)
            except StepError as exc:
                problems.append(str(exc))
                continue
        try:
            uid, gid = env.ids(f.get('owner', 'root:root'))
        except KeyError as exc:
            problems.append(f'{path}: dono inexistente {exc}')
            continue
        if Path(path).parent == Path('/etc/sysctl.d') and Path(path).suffix == '.conf':
            try:
                sysctl_previous_input(env, path)
            except StepError as exc:
                problems.append(str(exc))
                continue
        try:
            physical = target_identity(env, path)
            if physical in physical_targets:
                raise StepError('destino físico duplicado na transação: ' + path)
            physical_targets.add(physical)
            state = bootstrap_state(env, path, f.get('existing_key_link')) if bootstrap else file_state(env, path)
            if bootstrap:
                verify_bootstrap(state, dict(data=data, mode=int(f['mode'], 8), uid=uid, gid=gid,
                    install_policy=f['install_policy'], existing_key_link=f.get('existing_key_link')), path)
        except (StepError, OSError) as exc:
            problems.append(f'{path}: {exc}')
            continue
        if state['type'] == 'other':
            problems.append(f'{path}: existe e não é um ficheiro')
        if path.startswith('/etc/sudoers'):
            with tempfile.NamedTemporaryFile(suffix='.sudoers') as tmp:
                tmp.write(data)
                tmp.flush()
                if env.run(['visudo', '-cqf', tmp.name]).returncode != 0:
                    problems.append(f'{path}: visudo rejeita o ficheiro')
        if is_udev_rule(path) and udev_available and not verify_udev_rule(env, path, data):
            problems.append(f'{path}: udevadm verify rejeita o ficheiro ou está indisponível (systemd 254+)')
        if path == '/etc/fstab' and fstab_available and not verify_fstab(env, data):
            problems.append('/etc/fstab: findmnt --verify rejeita o candidato ou está indisponível; sem montagem')
        if path == '/etc/docker/daemon.json' and not verify_docker_config(env, data):
            problems.append('/etc/docker/daemon.json: dockerd --validate/Bubblewrap rejeita o candidato ou está indisponível; sem daemon/API')
        if f.get('validation') == 'systemd-unit' and not verify_systemd_unit(env, path, data):
            problems.append(f'{path}: systemd-analyze verify/Bubblewrap rejeita o candidato ou está indisponível; sem ativação')
        wanted[path] = {'data': data, 'mode': int(f['mode'], 8), 'uid': uid, 'gid': gid,
                        'resolved_path': physical}
        if bootstrap:
            wanted[path]['install_policy'] = f['install_policy']
            if 'existing_key_link' in f:
                wanted[path]['existing_key_link'] = f['existing_key_link']
    zones = {path: value['data'] for path, value in wanted.items() if firewalld_zone_target(path)}
    if zones and not verify_firewalld_zones(env, zones):
        problems.append('zonas firewalld: firewall-offline-cmd --check-config/Bubblewrap rejeita os candidatos '
                        'ou está indisponível; sem configuração privada, daemon ou reload')
    created = {Path(f['path']).name for f in tx['files'] if f['path'].startswith('/etc/systemd/system/')}
    for a in tx['actions']:
        if 'sysctl_runtime' in a:
            problems.append('snapshot sysctl só pode ser criado pelo gestor privilegiado')
        try:
            runtime = sysctl_inputs(a, wanted)
            if runtime is not None:
                if env.run(['sh', '-c', 'command -v sysctl']).returncode:
                    problems.append('comando em falta: sysctl')
                sysctl_snapshot(env, runtime)
        except StepError as exc:
            problems.append(str(exc))
        if a['kind'] == 'enable' and a['unit'] not in created:
            if not env.run(['systemctl', 'list-unit-files', a['unit'], '--no-legend']).stdout.strip():
                problems.append(f'unidade inexistente: {a["unit"]}')
        if a['kind'] == 'selinux' and not a.get('pp_b64'):
            problems.append(f'módulo SELinux {a["name"]} sem .pp compilado')
    return problems, wanted


def classify(state, want):
    if state['type'] == 'absent':
        return 'criado'
    if (state['type'] == 'symlink' and want.get('install_policy') == 'create-or-verify'
            and state['link'] == want.get('existing_key_link')
            and (state['uid'], state['gid']) == (want['uid'], want['gid'])
            and state.get('key_target') == dict(type='file', sha256=sha256(want['data']),
                 mode=want['mode'], uid=want['uid'], gid=want['gid'])):
        return None
    if state['type'] != 'file' or state['sha256'] != sha256(want['data']):
        return 'atualizado'
    if (state['mode'], state['uid'], state['gid']) != (want['mode'], want['uid'], want['gid']):
        return 'permissões'
    return None


def begin(env, tx, wanted):
    resolutions = {f['path']: target_identity(env, f['path']) for f in tx['files']}
    if len(set(resolutions.values())) != len(tx['files']):
        raise StepError('destino físico duplicado na transação')
    if any(wanted[path].get('resolved_path', resolved) != resolved for path, resolved in resolutions.items()):
        raise StepError('resolução do alvo alterada após preflight')
    for f in tx['files']:
        if 'install_policy' in f:
            verify_bootstrap(bootstrap_state(env, f['path'], f.get('existing_key_link')), wanted[f['path']], f['path'])
    actions = []
    for action in tx['actions']:
        action = dict(action, status='pending')
        runtime = sysctl_inputs(action, wanted)
        if runtime is not None:
            action['sysctl_runtime'] = sysctl_snapshot(env, runtime)
        actions.append(action)
    stamp = dt.datetime.now().strftime('%Y%m%d-%H%M%S')
    base = env.p(BACKUPS)
    base.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix=stamp + '-', dir=base))
    # Public journal metadata; original file copies retain restricted modes.
    os.chmod(directory, 0o755)  # nosec B103
    files = []
    for f in tx['files']:
        want = wanted[f['path']]
        state = bootstrap_state(env, f['path'], f.get('existing_key_link')) if 'install_policy' in f else file_state(env, f['path'])
        if 'install_policy' in f:
            verify_bootstrap(state, want, f['path'])
        change = classify(state, want)
        rec = {'path': f['path'], 'resolved_path': resolutions[f['path']],
               'group': f['group'], 'before': state, 'change': change,
               'want_sha256': sha256(want['data']), 'want_mode': want['mode'],
               'want_uid': want['uid'], 'want_gid': want['gid'],
               'status': 'pending' if change else 'unchanged'}
        if 'install_policy' in f:
            rec['install_policy'] = f['install_policy']
        if change and state['type'] == 'file':
            copy = directory / 'files' / f['path'].lstrip('/')
            copy.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(copy, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(env.target(f['path']).read_bytes())
                stream.flush()
                os.fsync(stream.fileno())
        files.append(rec)
    journal = {'version': 3 if any('install_policy' in f for f in tx['files']) else 2,
               'status': 'preparing', 'started': dt.datetime.now().isoformat(timespec='seconds'),
               'boot_id': env.boot_id(),
               'user': tx.get('user'), 'groups': tx.get('groups', []), 'files': files,
               'actions': actions}
    t = Transaction(env, directory, journal)
    t.save()
    return t


def package_guard(env):
    """Keep the standalone legacy helper independent of optional UI modules."""
    path = env.p(PACKAGE_ACTIVE)
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    except OSError:
        raise StepError('Estado de operação RPM indisponível; não presumir ausência') from None
    no_symlink_parents(path, include_self=True)
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
            or info.st_mode & 0o022 or info.st_size > 65536):
        raise StepError('Registo de operação RPM inseguro; preservar e rever')
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        raise StepError('Registo de operação RPM ilegível; preservar e rever antes de aplicar') from None
    if not isinstance(data, dict) or data.get('status') not in ('applied', 'reviewed'):
        raise StepError('Operação RPM pendente de revisão nativa; consultar package-operations, sem repetir ou usar rollback HOME')


def apply(env, tx):
    with locked(env):
        package_guard(env)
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
    p.add_argument('action', choices=['apply', 'recover', 'rollback', 'package-apply', 'package-review'])
    p.add_argument('arg', nargs='?')
    p.add_argument('--force', action='store_true')
    p.add_argument('--expected', help='Token exato da revisão de package-apply')
    p.add_argument('--ack-critical', action='store_true')
    p.add_argument('--ack-review', action='store_true')
    a = p.parse_args(argv)
    if os.geteuid() != 0:
        sys.exit('system_root.py corre como root (através de system.py)')
    env = Env()
    if a.action in ('package-apply', 'package-review'):
        # -I excludes the script directory. Add only the reviewed repository
        # code for this new operation; legacy standalone actions stay stdlib.
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from workstation_core.package_execution import execute, root_owner
        try:
            if not a.arg or not a.expected or a.force:
                raise ValueError('Operação RPM exige caminho/token; não suporta --force')
            if a.action == 'package-apply':
                if a.ack_review:
                    raise ValueError('--ack-review só se aplica a package-review')
                outcome = execute(sys.modules[__name__], env, root_owner(), Path(a.arg), a.expected, a.ack_critical)
            else:
                from workstation_core.package_closure import close
                outcome = close(sys.modules[__name__], env, root_owner(), Path(a.arg), a.expected, a.ack_review, a.ack_critical)
        except ValueError as error:
            outcome = dict(schema=1, status='refused', machine_changed=False, verified=False, message=str(error))
        except Exception:
            outcome = dict(schema=1, status='outcome-unknown', machine_changed=None, verified=False,
                           message='Resultado indisponível; verificar o registo RPM antes de repetir. Não presumir rollback.')
        print(json.dumps(outcome, ensure_ascii=True))
        return 0 if outcome['status'] in ('applied', 'already-applied', 'reviewed', 'already-reviewed') else 2
    if a.expected or a.ack_critical or a.ack_review:
        p.error('--expected/--ack-critical/--ack-review só se aplicam às operações RPM')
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
