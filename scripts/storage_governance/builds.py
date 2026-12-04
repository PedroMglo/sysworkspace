"""Project-owned Cargo reuse with identities, leases and completion receipts."""
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import time
from contextlib import ExitStack

from .common import command, lock, plain_path, private_directory, write_json

IDENTITY_ENV = ('RUSTFLAGS', 'CARGO_ENCODED_RUSTFLAGS', 'RUSTDOCFLAGS', 'RUSTC',
                'RUSTC_WRAPPER', 'RUSTC_WORKSPACE_WRAPPER', 'CARGO_BUILD_TARGET',
                'CARGO_INCREMENTAL', 'CC', 'CXX', 'AR', 'PKG_CONFIG_PATH',
                'PKG_CONFIG', 'LIBCLANG_PATH', 'BINDGEN_EXTRA_CLANG_ARGS', 'SHERPA_ONNX_LIB_DIR',
                'LD_LIBRARY_PATH', 'LIBRARY_PATH', 'CPATH', 'CARGO_HOME', 'RUSTUP_HOME')


def identity(project, argv, sdk):
    """Use actual compiler/flags/lockfile, not a mutable toolchain name alone."""
    compiler = os.environ.get('RUSTC', str(Path.home() / '.cargo/bin/rustc'))
    probe = command([compiler, '-Vv'], cwd=project)
    if not probe['ok']:
        raise ValueError('compiler identity unavailable')
    cargo = argv[0]
    version = command([cargo, '-V'], cwd=project)
    if not version['ok']:
        raise ValueError('Cargo identity unavailable')
    git = command(['git', '--no-optional-locks', '-c', 'core.fsmonitor=false', '-C', str(project),
                   'rev-parse', '--path-format=absolute', '--git-common-dir'])
    lockfile = project / 'Cargo.lock'
    if not lockfile.is_file() or lockfile.is_symlink():
        raise ValueError('run from the Cargo workspace containing a regular Cargo.lock')
    # Cargo understands profiles, targets and features. Hash build-affecting
    # command options; do not fragment caches for individual test filters.
    flags = []
    index = 1
    with_value = {'--profile', '--target', '--features', '-F', '--config', '--manifest-path'}
    while index < len(argv):
        arg = argv[index]
        if arg == '--':
            break
        if arg in with_value:
            if index + 1 == len(argv):
                raise ValueError('missing build option value')
            flags.extend(argv[index:index + 2])
            index += 2
            continue
        if arg in ('--release', '--no-default-features', '--all-features') or any(arg.startswith(k + '=') for k in with_value):
            flags.append(arg)
        if arg == '--target-dir' or arg.startswith('--target-dir='):
            raise ValueError('target-dir is owned by the lifecycle wrapper')
        index += 1
    material = {'compiler': probe['stdout'], 'cargo': version['stdout'],
                'trust_domain': git['stdout'].strip() if git['ok'] else str(project),
                'lock_sha256': hashlib.sha256(lockfile.read_bytes()).hexdigest(),
                'build_options': flags, 'sdk_identity': sdk,
                'environment_hashes': {key: hashlib.sha256(os.environ[key].encode()).hexdigest()
                                       for key in IDENTITY_ENV if key in os.environ}}
    # .cargo/config may affect linker/target/profile; include workspace and HOME
    # configuration hashes without retaining contents or credentials.
    configs = {}
    for parent in (project, *project.parents, Path.home()):
        for name in ('config', 'config.toml'):
            candidate = parent / '.cargo' / name
            if candidate.is_file():
                configs[str(candidate)] = hashlib.sha256(candidate.read_bytes()).hexdigest()
    material['configuration_hashes'] = configs
    return hashlib.sha256(json.dumps(material, sort_keys=True).encode()).hexdigest()[:24], material


def run(project, argv, sdk, isolation='shared', existing_target=None, compatibility_lock=None):
    project = plain_path(project).resolve()
    if not re.fullmatch(r'[A-Za-z0-9._-]{1,80}', isolation):
        raise ValueError('invalid isolation identity')
    if not argv or Path(argv[0]).name != 'cargo' or len(argv) < 2 or argv[1] not in ('check', 'build', 'test', 'clippy', 'rustc'):
        raise ValueError('only explicit Cargo build/check/test/clippy/rustc commands are supported')
    if '--offline' not in argv or '--locked' not in argv:
        raise ValueError('managed builds require --offline and --locked')
    key, material = identity(project, argv, sdk)
    if existing_target:
        existing_target = plain_path(existing_target).resolve()
        if not existing_target.is_dir():
            raise ValueError('existing target must already be a real directory')
        from . import mounts
        rows = mounts.inventory().get('mounts', [])
        fs = mounts.for_path(existing_target, rows)
        internal = mounts.for_path(Path.home(), rows)
        if (not fs or not internal or fs['fstype'] != 'btrfs'
                or fs.get('maj:min') != internal.get('maj:min')):
            raise ValueError('reused development target must stay on the internal BTRFS')
        key += '-' + hashlib.sha256(str(existing_target).encode()).hexdigest()[:8]
    # Lives in this project's repository/workspace, never a global tool cache or
    # the external drive. No existing SDK or target is moved/adopted implicitly.
    base = private_directory(project / '.build/storage-governance')
    bucket = private_directory(base / (key + '-' + isolation))
    with ExitStack() as stack:
        if compatibility_lock:
            stack.enter_context(lock(compatibility_lock, blocking=True, private_parent=False))
        if existing_target:
            # Serialize all identities/isolation labels pointing at this target,
            # not just writers with an identical compiler/flags bucket.
            target_key = hashlib.sha256(str(existing_target).encode()).hexdigest()
            stack.enter_context(lock(base / ('existing-' + target_key + '.lock'), blocking=True))
        stack.enter_context(lock(bucket / 'lease.lock', blocking=True))
        target = existing_target or plain_path(bucket / 'target')
        if not existing_target:
            target.mkdir(mode=0o700, exist_ok=True)
        started = time.time()
        receipt = {'schema': 1, 'identity': material, 'key': key, 'project': str(project),
                   'target_dir': str(target), 'started': started, 'completed': None,
                   'owns_target': not bool(existing_target),
                   'compatibility_lock': str(compatibility_lock) if compatibility_lock else None,
                   'status': 'running', 'retention_days': 14, 'auto_delete': False,
                   'pid': os.getpid(), 'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip()}
        write_json(bucket / 'receipt.json', receipt)
        env = dict(os.environ, CARGO_TARGET_DIR=str(target))
        process = subprocess.Popen(argv, cwd=project, env=env, start_new_session=True)
        previous = {}
        def forward(signum, frame):
            if process.poll() is None:
                os.killpg(process.pid, signum)
        try:
            for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                previous[sig] = signal.signal(sig, forward)
            status = process.wait()
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
        receipt.update(completed=time.time(), status='succeeded' if status == 0 else 'failed',
                       returncode=status, elapsed_seconds=time.time() - started)
        write_json(bucket / 'receipt.json', receipt)
        return status


def plan(project):
    """Candidates only; stale receipt or old mtime never authorizes removal."""
    base = plain_path(Path(project) / '.build/storage-governance')
    output = []
    if not base.exists():
        return output
    for bucket in sorted(base.iterdir()):
        if bucket.is_symlink() or not bucket.is_dir():
            continue
        receipt_path = plain_path(bucket / 'receipt.json')
        if not receipt_path.is_file():
            continue
        receipt = json.loads(receipt_path.read_text())
        active = True
        try:
            with lock(bucket / 'lease.lock'):
                active = False
        except BlockingIOError:
            pass
        completed = receipt.get('completed')
        eligible = (not active and receipt.get('owns_target', True) and completed is not None
                    and time.time() - completed > receipt['retention_days'] * 86400)
        output.append({'path': str(bucket), 'lease_active': active,
                       'retention_expired': eligible, 'destructive_approval_required': True,
                       'recoverable_bytes': None, 'rollback': 'rebuild offline from pinned source/toolchain; preserve released binaries separately'})
    return output
