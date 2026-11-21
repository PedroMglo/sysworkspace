"""Static inspection of the three selected scripts. Never import or execute them."""
import ast
import hashlib
import os
from pathlib import PurePosixPath
import re
import stat

from ..paths import safe_path
from .model import observation

NAMES = ('keepassxc-remember-yubikey', 'keepassxc-use-yubikey', 'keepassxc-yubikey-check')
LIMIT = 128 * 1024


def selected_bytes(home, relative, limit=LIMIT):
    path = safe_path(home, relative)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ValueError('Ficheiro selecionado fora dos limites')
        data = stream.read(info.st_size + 1)
        if len(data) != info.st_size or os.fstat(stream.fileno()).st_ctime_ns != info.st_ctime_ns:
            raise ValueError('O ficheiro mudou durante a leitura')
    return data, info


def call_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = call_name(node.value)
        return base + '.' + node.attr if base else node.attr
    return ''


def inspect(home):
    rows = []
    for name in NAMES:
        try:
            data, info = selected_bytes(home, '.local/bin/' + name)
            metadata = dict(name=name, mode=oct(info.st_mode & 0o777), uid=info.st_uid,
                            sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), executed=False,
                            historical_origin='unknown', publication='private-only')
            try:
                tree = ast.parse(data)
            except (SyntaxError, UnicodeError, ValueError):
                rows.append(observation('unsupported', name + ': formato fora do leitor Python estático', metadata))
                continue
            calls = {call_name(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}
            # Identifiers only. Never return literals, source lines, f-strings,
            # comments, URLs, vault selections, serials or command arguments.
            metadata['calls'] = sorted(v for v in calls if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.]*', v))
            metadata['imports'] = sorted({alias.name for node in ast.walk(tree)
                if isinstance(node, ast.Import) for alias in node.names})
            known_programs = {'ykman', 'keepassxc-cli', 'gdbus', 'qdbus', 'xdotool', 'hyprctl',
                              'systemctl', 'notify-send', 'ykchalresp', 'ykpersonalize', 'ssh-add', 'gpg'}
            metadata['public_command_references'] = sorted({PurePosixPath(node.value).name for node in ast.walk(tree)
                if isinstance(node, ast.Constant) and isinstance(node.value, str)
                and (not node.value.startswith('/') or node.value.startswith(('/usr/bin/', '/usr/local/bin/')))
                and PurePosixPath(node.value).name in known_programs})
            safe_operations = {'db-edit', 'db-info', '--set-password', '--unset-password',
                               '--no-password', '--yubikey', '--challenge-response'}
            metadata['operation_references'] = sorted({node.value for node in ast.walk(tree)
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in safe_operations})
            metadata['atomic_replacement_possible'] = 'os.replace' in calls
            metadata['dbus_calls_possible'] = any(v.endswith(('.call_sync', '.send_message')) for v in calls)
            metadata['external_execution_possible'] = any(
                v.startswith(('subprocess.', 'os.exec', 'os.system')) for v in calls)
            metadata['writes_possible'] = any(
                v == 'open' or v.endswith(('.open', '.write_text', '.write_bytes', '.mkdir', '.unlink', '.replace', '.set')) for v in calls)
            rows.append(observation('confirmed', name + ': metadados e estrutura estática lidos', metadata,
                limits=('Origem histórica e efeitos dinâmicos não provados; esta leitura não autoriza execução.',
                        'Literais e conteúdo dos scripts não são exportados.')))
        except (OSError, ValueError):
            rows.append(observation('unknown', name + ': leitura selecionada indisponível',
                                    dict(name=name, executed=False)))
    return rows
