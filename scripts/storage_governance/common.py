"""Bounded native probes and private state, independent of external storage."""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile


def command(argv, timeout=20, limit=2_000_000, cwd=None):
    """Never execute a shell, prompt for privilege, or treat errors as empty data."""
    try:
        with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
            process = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.DEVNULL,
                                       stdout=output, stderr=errors,
                                       env=dict(os.environ, LC_ALL='C', LANG='C'),
                                       start_new_session=True)
            try:
                process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                import signal
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                return {'ok': False, 'error': 'timeout', 'argv0': str(argv[0])}
            output.seek(0)
            data = output.read(limit + 1)
            if len(data) > limit:
                return {'ok': False, 'error': 'output-limit', 'argv0': str(argv[0])}
            # stderr may contain credentials, paths or arbitrary project output.
            return {'ok': process.returncode == 0, 'returncode': process.returncode,
                    'stdout': data.decode('utf-8', errors='replace')}
    except OSError as error:
        return {'ok': False, 'error': type(error).__name__, 'argv0': str(argv[0])}


def plain_path(path):
    path = Path(path).absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError(f'redirected path: {path}')
    return path


def private_directory(path):
    path = plain_path(path)
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    info = path.stat()
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
        raise ValueError(f'private directory must be owned by this user, mode 0700: {path}')
    return path


def write_json(path, value):
    path = plain_path(path)
    private_directory(path.parent)
    if path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise ValueError('state target is not a private regular file')
    raw = (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode()
    if len(raw) > 16_000_000:
        raise ValueError('private report size limit exceeded')
    fd, temporary = tempfile.mkstemp(prefix='.pending-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


@contextmanager
def lock(path, blocking=False, private_parent=True):
    path = plain_path(path)
    if private_parent:
        private_directory(path.parent)
    else:
        parent = path.parent.stat()
        if parent.st_uid != os.getuid() or parent.st_mode & 0o022:
            raise ValueError('project lock parent must be owned and not writable by others')
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid():
            raise ValueError('unsafe lock file')
        fcntl.flock(fd, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        yield fd
    finally:
        os.close(fd)


def contains(parent, child):
    try:
        Path(child).relative_to(parent)
        return True
    except ValueError:
        return False
