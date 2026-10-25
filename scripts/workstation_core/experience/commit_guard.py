"""Check a focused commit in the actual index supplied to the native Git hook.

Stdlib-only, also usable by isolated hook fixtures. Never stage files, override
hooks, disable signatures, read source bodies into logs or change the worktree.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess

PLAN_ENV = 'SYSWORKSPACE_FOCUSED_COMMIT_PLAN'
MAX_SOURCE = 2 * 1024 * 1024


def native_git(root, *args):
    # Deliberately retain GIT_INDEX_FILE/GIT_DIR from Git/pre-commit. Clearing
    # them would inspect the normal index instead of git commit --only's index.
    env = dict(os.environ, GIT_OPTIONAL_LOCKS='0', GIT_TERMINAL_PROMPT='0', LC_ALL='C')
    result = subprocess.run(['git', '--no-pager', '--literal-pathspecs', '-C', str(root), *args],
                            stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=10)
    if result.returncode:
        raise ValueError('Não foi possível verificar o índice do hook; commit recusado')
    return result.stdout


def read_plan(path):
    if not path.is_absolute() or '..' in path.parts or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('Plano de commit exige um ficheiro privado sem ligações')
    parent = path.parent.stat()
    if parent.st_uid != os.getuid() or parent.st_mode & 0o077:
        raise ValueError('O diretório do plano de commit tem de ser privado')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1
                or info.st_mode & 0o077 or info.st_size > 65536):
            raise ValueError('Plano de commit privado inválido')
        data = json.loads(stream.read(65537))
    if (not isinstance(data, dict) or set(data) != {'schema', 'root', 'head', 'nonce', 'files'} or data['schema'] != 1
            or not isinstance(data['root'], str) or not Path(data['root']).is_absolute()
            or not isinstance(data['head'], str) or not isinstance(data['nonce'], str)
            or not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', data['head'])
            or not re.fullmatch(r'[0-9a-f]{64}', data['nonce']) or not isinstance(data['files'], list)
            or not 1 <= len(data['files']) <= 16):
        raise ValueError('Contrato do plano de commit inválido')
    names = set()
    for item in data['files']:
        if (not isinstance(item, dict) or set(item) != {'path', 'sha256', 'mode'} or not isinstance(item['path'], str)
                or not item['path'] or Path(item['path']).is_absolute() or '..' in Path(item['path']).parts
                or str(Path(item['path'])) != item['path'] or any(c in item['path'] for c in '\0\n\r')
                or item['path'] in names or item['mode'] not in ('100644', '100755')
                or not isinstance(item['sha256'], str)
                or not re.fullmatch(r'[0-9a-f]{64}', item['sha256'])):
            raise ValueError('Seleção do plano de commit inválida')
        names.add(item['path'])
    return data


def verify_environment(root=None):
    value = os.environ.get(PLAN_ENV)
    if value is None:
        return None  # Ordinary native commits retain their existing gate semantics.
    path = Path(value)
    data = read_plan(path)
    chosen = Path(data['root'])
    if root is not None and chosen != root:
        raise ValueError('Plano de commit pertence a outro checkout')
    actual_root = native_git(chosen, 'rev-parse', '--show-toplevel').decode().strip()
    if actual_root != str(chosen) or native_git(chosen, 'rev-parse', 'HEAD').decode().strip() != data['head']:
        raise ValueError('Referência Git mudou; commit recusado antes da assinatura')
    names = [n.decode() for n in native_git(chosen, 'diff', '--cached', '--no-ext-diff', '--name-only', '-z', 'HEAD').split(b'\0') if n]
    if set(names) != {item['path'] for item in data['files']}:
        raise ValueError('O índice do commit ampliou ou alterou a seleção revista')
    for item in data['files']:
        records = native_git(chosen, 'ls-files', '--stage', '-z', '--', item['path']).split(b'\0')
        if len(records) != 2 or not records[0] or b'\t' not in records[0]:
            raise ValueError('O índice tem uma seleção ambígua ou em conflito')
        metadata, name = records[0].split(b'\t', 1)
        mode, oid, stage = metadata.decode().split()
        if name.decode() != item['path'] or mode != item['mode'] or stage != '0':
            raise ValueError('Modo/tipo da fonte mudou no índice do commit')
        size = int(native_git(chosen, 'cat-file', '-s', oid))
        if not 0 <= size <= MAX_SOURCE:
            raise ValueError('Fonte do índice excede o limite de revisão')
        blob = native_git(chosen, 'cat-file', 'blob', oid)
        if hashlib.sha256(blob).hexdigest() != item['sha256']:
            raise ValueError('Conteúdo mudou entre revisão e hook; commit recusado')
    receipt = dict(schema=1, nonce=data['nonce'], head=data['head'], files=data['files'])
    fd = os.open(path.parent / 'receipt.json', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(receipt, stream, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    return receipt


if __name__ == '__main__':
    try:
        verify_environment()
    except (OSError, ValueError, TypeError, KeyError, subprocess.TimeoutExpired):
        raise SystemExit('Verificação do commit focado recusada; valores omitidos') from None
