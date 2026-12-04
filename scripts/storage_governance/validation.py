"""Disposable, offline host checks; never disconnect or unmount the real SSD."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

from .common import command, plain_path, private_directory, write_json
from . import mounts


def wheel(path):
    files = {'storage_offline_probe/__init__.py': 'VALUE = 42\n',
             'storage_offline_probe-1.0.dist-info/METADATA': 'Metadata-Version: 2.1\nName: storage-offline-probe\nVersion: 1.0\n',
             'storage_offline_probe-1.0.dist-info/WHEEL': 'Wheel-Version: 1.0\nGenerator: sysworkspace\nRoot-Is-Purelib: true\nTag: py3-none-any\n'}
    record = []
    for name, value in files.items():
        raw = value.encode()
        digest = base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).decode().rstrip('=')
        record.append(f'{name},sha256={digest},{len(raw)}')
    name = 'storage_offline_probe-1.0.dist-info/RECORD'
    files[name] = '\n'.join([*record, name + ',,']) + '\n'
    with zipfile.ZipFile(path, 'x') as archive:
        for name, data in files.items():
            archive.writestr(name, data)


def child(work, cli, external, absent=False):
    work = plain_path(work)
    results = []
    def check(name, argv, expected=0, timeout=60):
        started = time.monotonic()
        probe = command(argv, timeout=timeout, limit=100000)
        row = {'check': name, 'ok': probe.get('returncode') == expected,
               'returncode': probe.get('returncode'), 'error': probe.get('error'),
               'elapsed_seconds': time.monotonic() - started}
        results.append(row)
        if not row['ok']:
            raise ValueError(f'offline check failed: {name}; rc={row["returncode"]}; {row["error"]}')
        return probe
    original_ns = os.environ.get('STORAGE_VALIDATION_PARENT_NS')
    if not original_ns or os.readlink('/proc/self/ns/mnt') == original_ns:
        raise ValueError('host validation must run inside its disposable mount namespace')
    if absent:
        empty = work / 'hidden-external'
        empty.mkdir(mode=0o700)
        # Overmount only in this private namespace. Parent mounts and physical
        # device remain untouched; no umount, suspend or simulated USB error.
        check('mask-ssd-in-private-namespace', ['mount', '--bind', str(empty), external['mountpoint']])
        marker = work / 'external-command-must-not-run'
        check('external-execution-refused', [sys.executable, str(cli), 'external-run', '--',
                                             sys.executable, '-c', f'open({str(marker)!r}, "w").close()'], expected=1)
        if marker.exists():
            raise ValueError('external guard executed a workload with SSD hidden')
    else:
        mounts.validate(external)
    config = Path.home() / '.config/Code'
    fs = mounts.for_path(config, mounts.inventory().get('mounts', []))
    if config.is_symlink() or not fs or fs['fstype'] != 'btrfs':
        raise ValueError('Code profile still depends on external storage')
    artifact = work / 'storage_offline_probe-1.0-py3-none-any.whl'
    wheel(artifact)
    venv = work / 'venv'
    check('stdlib-venv', [sys.executable, '-m', 'venv', str(venv)])
    check('pip-local-wheel-no-index', [str(venv / 'bin/python'), '-m', 'pip', '--disable-pip-version-check',
                                      'install', '--no-index', '--no-deps', str(artifact)])
    check('python-import-installed-wheel', [str(venv / 'bin/python'), '-c', 'import storage_offline_probe as p; assert p.VALUE == 42'])
    uv = shutil.which('uv')
    if not uv:
        raise ValueError('uv unavailable')
    uv_venv = work / 'uv-venv'
    check('uv-venv-offline', [uv, 'venv', '--offline', '--python', sys.executable, str(uv_venv)])
    check('uv-pip-local-wheel-offline', [uv, 'pip', 'install', '--offline', '--no-index',
                                        '--python', str(uv_venv / 'bin/python'), str(artifact)])
    check('uv-python-import', [str(uv_venv / 'bin/python'), '-c', 'import storage_offline_probe as p; assert p.VALUE == 42'])
    for tool in ('codex', 'claude', 'node', 'code'):
        path = shutil.which(tool)
        if path:
            check(tool + '-cli-offline', [path, '--version'], timeout=15)
        else:
            results.append({'check': tool + '-cli-offline', 'ok': None, 'reason': 'not-on-PATH'})
    tesy = Path.home() / 'Projects/Tesy'
    if not tesy.is_symlink() and (tesy / 'requirements/storage-dev-20261201.txt').is_file():
        # Exercise the published venv; unchanged project tests already passed.
        check('tesy-internal-development-imports', [str(tesy / '.venv/bin/python'), '-c',
              'import tesy, numpy, requests, pytest, yaml; print("internal development imports available")'])
        check('tesy-local-cli-help', [str(tesy / '.venv/bin/tesy'), '--help'])
        for path in (tesy, tesy / '.git', tesy / '.deps', tesy / '.venv'):
            placement = mounts.for_path(path, mounts.inventory().get('mounts', []))
            if not placement or placement['fstype'] != 'btrfs':
                raise ValueError('TESY development dependency is not internal')
    cargo = Path.home() / '.cargo/bin/cargo'
    check('cargo-toolchain-offline', [str(cargo), '-V'])
    project = work / 'rust-probe'
    (project / 'src').mkdir(parents=True)
    (project / 'Cargo.toml').write_text('[package]\nname="storage-lease-probe"\nversion="0.1.0"\nedition="2021"\n')
    (project / 'src/lib.rs').write_text('#[test] fn probe() { assert_eq!(2 + 2, 4); }\n')
    check('cargo-generate-local-lock-offline', [str(cargo), 'generate-lockfile', '--offline', '--manifest-path', str(project / 'Cargo.toml')])
    argv = [sys.executable, str(cli), 'build-run', '--project', str(project), '--sdk-id', 'stdlib-only-host-toolchain',
            '--', str(cargo), 'test', '--offline', '--locked', '--lib']
    check('cargo-first-build', argv)
    check('cargo-warm-reuse', argv)
    started = time.monotonic()
    with tempfile.TemporaryFile() as logs:
        one = subprocess.Popen(argv, stdout=logs, stderr=logs)
        two = subprocess.Popen(argv, stdout=logs, stderr=logs)
        try:
            statuses = [one.wait(timeout=60), two.wait(timeout=60)]
        finally:
            for process in (one, two):
                if process.poll() is None:
                    process.kill()
                    process.wait()
    results.append({'check': 'concurrent-builds', 'ok': statuses == [0, 0],
                    'returncodes': statuses, 'elapsed_seconds': time.monotonic() - started})
    buckets = list((project / '.build/storage-governance').iterdir())
    results.append({'check': 'single-reused-target', 'ok': len(buckets) == 1, 'target_buckets': len(buckets)})
    return {'schema': 1, 'ssd_hidden_in_namespace': absent, 'network_namespace': os.readlink('/proc/self/ns/net'),
            'mount_namespace': os.readlink('/proc/self/ns/mnt'), 'checks': results,
            'ok': all(row['ok'] is not False for row in results),
            'limits': ['CLI runtime checks do not prove a remote model call',
                       'synthetic Rust project is not a Coucou build',
                       'namespace masking is not a physical disconnect/suspend/reboot test']}


def run(state, cli, external):
    private_directory(state)
    original = mounts.validate(external)
    reports = []
    env = dict(os.environ, STORAGE_VALIDATION_PARENT_NS=os.readlink('/proc/self/ns/mnt'))
    env['PATH'] = str(Path.home() / '.cargo/bin') + os.pathsep + env['PATH']
    for absent in (False, True):
        with tempfile.TemporaryDirectory(prefix='offline-validation-', dir=state) as directory:
            work = Path(directory)
            output = work / 'result.json'
            argv = ['unshare', '--user', '--map-current-user', '--keep-caps', '--mount', '--net',
                    '--propagation', 'private', '--', sys.executable, str(cli), '_validate-child',
                    '--work', str(work), '--output', str(output)]
            if absent:
                argv.append('--absent')
            result = subprocess.run(argv, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=240)
            if result.returncode or not output.is_file():
                reports.append({'ssd_hidden_in_namespace': absent, 'ok': False,
                                'returncode': result.returncode,
                                'error': result.stderr.decode(errors='replace')[-1000:]})
            else:
                reports.append(json.loads(output.read_text()))
    current = mounts.validate(external)
    report = {'schema': 1, 'timestamp': time.time(), 'scenarios': reports,
              'parent_mount_unchanged': original == current,
              'ok': all(r['ok'] for r in reports) and original == current}
    write_json(state / 'offline-validation.json', report)
    return report
