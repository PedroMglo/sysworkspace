"""Native DNF exclusion plus the RPM read lock for a selected record review.

Only explicit privileged operations call these functions. Use libdnf5's lock
API and native configuration; no hand-made DNF mutex or transient lock unlink.
"""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import stat
import subprocess

from .package_records import trusted
from .package_transactions import RPM_OPTIONS, identity
from .paths import safe_path


def absolute(value):
    if (not isinstance(value, str) or not value.startswith('/') or value == '/'
            or str(Path(value)) != value or '..' in Path(value).parts or len(value) > 4096
            or any(ord(c) < 32 for c in value)):
        raise ValueError('Caminho nativo de lock inválido')
    return value


RUNTIMES = ('dnf5', 'libdnf5', 'python3-libdnf5', 'rpm-libs')


def runtime_identity(*, run=subprocess.run):
    result = run(['/usr/bin/rpm', *RPM_OPTIONS, '-q', '--qf', '%{NAME}\t%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\n',
                  *RUNTIMES], capture_output=True, stdin=subprocess.DEVNULL, timeout=15)
    if result.returncode or len(result.stdout) > 16384:
        raise ValueError('Identidade do motor DNF/RPM indisponível; preservar os registos')
    values = []
    for line in result.stdout.decode('utf-8').splitlines():
        fields = line.split('\t')
        if len(fields) != 2 or fields[0] not in RUNTIMES:
            raise ValueError('Identidade do motor DNF/RPM inválida')
        values.append(identity(fields[0] + '-' + fields[1])['nevra'])
    if not values or len(values) > 16 or len(set(values)) != len(values) or {identity(v)['name'] for v in values} != set(RUNTIMES):
        raise ValueError('Identidade do motor DNF/RPM incompleta ou ambígua')
    return sorted(values)


def validate(value):
    if (not isinstance(value, dict) or set(value) != {'schema', 'dnf_persistdir', 'rpm_lock', 'runtime_rpms'}
            or type(value['schema']) is not int or value['schema'] != 1):
        raise ValueError('Esta operação não tem localizadores nativos de lock suportados; revisão manual necessária')
    absolute(value['dnf_persistdir'])
    absolute(value['rpm_lock'])
    runtimes = value['runtime_rpms']
    if (not isinstance(runtimes, list) or not 1 <= len(runtimes) <= 16
            or any(not isinstance(item, str) for item in runtimes) or sorted(set(runtimes)) != runtimes
            or {identity(item)['name'] for item in runtimes} != set(RUNTIMES)):
        raise ValueError('Identidade registada do motor DNF/RPM inválida')
    return value


def base_for(root, *, persistdir=None):
    try:
        import libdnf5.base
        base = libdnf5.base.Base()
        config = base.get_config()
        config.get_installroot_option().set(str(root))
        if persistdir is None:
            base.load_config()
        else:
            config.get_persistdir_option().set(persistdir)
        config.get_plugins_option().set(False)
        if config.get_installroot_option().get_value() != str(root):
            raise ValueError('A raiz do lock DNF difere da operação')
        return base
    except Exception:
        raise ValueError('API nativa de lock DNF indisponível; requer python3-libdnf5 compatível') from None


def ensure_directory(root, relative):
    path = safe_path(root, relative)
    missing = []
    current = path
    while not current.exists():
        missing.append(current)
        current = current.parent
    trusted(root, current, directory=True)
    for current in reversed(missing):
        current.mkdir(mode=0o755)
        trusted(root, current, directory=True)
    return path


def acquire(base):
    try:
        # The native overload defaults to WRITE/NON_BLOCKING. Some Fedora
        # SWIG builds cannot pass the utils-module enum objects across modules.
        obtained = base.lock_system_repo()
    except Exception:
        raise ValueError('Não foi possível verificar a exclusão nativa DNF; preservar os registos') from None
    if not obtained:
        raise ValueError('O lock nativo DNF está ocupado; a execução pode continuar noutro processo')


def locations(root, home, *, run=subprocess.run):
    """Prime the persistent native lock before starting DNF, never for a query."""
    base = base_for(root)
    persistdir = absolute(base.get_config().get_persistdir_option().get_value())
    directory = ensure_directory(root, persistdir.lstrip('/'))
    lock = directory / 'system-repo.lock'
    try:
        lock.lstat()
    except FileNotFoundError:
        pass
    else:
        trusted(root, lock)
    acquire(base)
    try:
        trusted(root, lock)
        result = run(['/usr/bin/rpm', '--noplugins', '--eval', '%{_rpmlock_path}'], capture_output=True,
            stdin=subprocess.DEVNULL, timeout=15,
            env=dict(PATH='/usr/bin:/bin', HOME=str(home), LANG='C', LC_ALL='C'))
        if result.returncode or len(result.stdout) > 4096:
            raise ValueError('Localizador do lock RPM indisponível')
        rpm_lock = absolute(result.stdout.decode('utf-8').strip())
        return dict(schema=1, dnf_persistdir=persistdir, rpm_lock=rpm_lock, runtime_rpms=runtime_identity(run=run))
    finally:
        base.unlock_system_repo()


@contextmanager
def locked(root, value):
    """Exclude DNF writers/readers and RPM writers; allow RPM read queries."""
    validate(value)
    if runtime_identity() != value['runtime_rpms']:
        raise ValueError('O motor DNF/RPM foi atualizado desde esta operação; confirmar a execução anterior por procedimento manual')
    directory = safe_path(root, value['dnf_persistdir'].lstrip('/'))
    native = directory / 'system-repo.lock'
    trusted(root, native)
    before = native.lstat()
    if before.st_nlink != 1:
        raise ValueError('O lock DNF tem ligações adicionais')
    base = base_for(root, persistdir=value['dnf_persistdir'])
    acquire(base)
    descriptor = None
    try:
        trusted(root, native)
        after = native.lstat()
        if (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino):
            raise ValueError('O lock DNF mudou; preservar o bloqueio e rever novamente')
        rpm = safe_path(root, value['rpm_lock'].lstrip('/'))
        trusted(root, rpm)
        info = rpm.lstat()
        descriptor = os.open(rpm, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        opened = os.fstat(descriptor)
        if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1 or (opened.st_dev, opened.st_ino) != (info.st_dev, info.st_ino):
            raise ValueError('O lock RPM mudou ou tem ligações adicionais')
        try:
            fcntl.lockf(descriptor, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Uma transação RPM está em curso; não encerrar a revisão') from None
        if runtime_identity() != value['runtime_rpms']:
            raise ValueError('O motor DNF/RPM mudou durante a exclusão; preservar os registos')
        yield
    finally:
        if descriptor is not None:
            os.close(descriptor)
        base.unlock_system_repo()
