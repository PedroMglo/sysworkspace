#!/usr/bin/env python3
"""Exercise the pinned public bundle only inside the disposable Fedora container."""
import argparse
import hashlib
import http.client
import importlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import socket
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
snapshot = importlib.import_module('workstation_core.artifact_review').snapshot
contract = importlib.import_module('workstation_core.manual_apps').contract
safe_path = importlib.import_module('workstation_core.paths').safe_path

RECIPE = 'domains/services/recipes/ollama-release.json'
ENV = {'PATH': '/usr/bin', 'LC_ALL': 'C', 'HOME': '/tmp/account'}


def run(argv, timeout=180):
    result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, timeout=timeout, env=ENV, check=False)
    if result.returncode:
        raise ValueError('Native bundle fixture command failed: ' + Path(argv[0]).name)
    return result.stdout


def members(raw):
    """Review tar's public metadata; never parse or execute archive payloads here."""
    if len(raw) > 256 * 1024:
        raise ValueError('Archive metadata exceeds its bound')
    rows = {}
    for line in raw.decode('ascii').splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) != 6:
            raise ValueError('Unsupported archive header')
        mode, owner, size, _, _, name = fields
        kind = mode[:1]
        link = None
        if kind == 'l':
            name, separator, link = name.partition(' -> ')
            if not separator or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+-]*', link):
                raise ValueError('Only sibling library symlinks are supported')
        path = PurePosixPath(name)
        canonical = name.removesuffix('/') if kind == 'd' else name
        if (str(path) != canonical or path.is_absolute() or '..' in path.parts
                or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+-]*', part) for part in path.parts)
                or owner != '0/0' or not size.isdecimal() or canonical in rows
                or (canonical not in ('bin', 'lib', 'lib/ollama', 'bin/ollama')
                    and path.parts[:2] != ('lib', 'ollama'))):
            raise ValueError('Unreviewed, noncanonical or duplicate archive member')
        if mode not in ('-rwxr-xr-x', '-rw-r--r--', 'drwxr-xr-x', 'lrwxrwxrwx'):
            raise ValueError('Unsupported archive type or privilege bits')
        if ((canonical in ('bin', 'lib', 'lib/ollama') and kind != 'd')
                or (canonical == 'bin/ollama' and kind != '-')
                or (kind != '-' and int(size) != 0)):
            raise ValueError('Invalid bundle layout or metadata size')
        rows[canonical] = dict(kind=kind, size=int(size), link=link)
    if (not rows or len(rows) > 512 or 'bin/ollama' not in rows
            or sum(r['size'] for r in rows.values()) > 5 * 1024**3):
        raise ValueError('Incomplete or oversized bundle')
    for name, row in rows.items():
        if any(rows.get(str(parent), {}).get('kind', 'd') != 'd' for parent in PurePosixPath(name).parents if str(parent) != '.'):
            raise ValueError('Archive member has a nondirectory ancestor')
        if row['link'] is not None:
            target = str(PurePosixPath(name).parent / row['link'])
            visited = {name}
            while rows.get(target, {}).get('kind') == 'l':
                if target in visited:
                    raise ValueError('Library symlink cycle')
                visited.add(target)
                target = str(PurePosixPath(target).parent / rows[target]['link'])
            if rows.get(target, {}).get('kind') != '-':
                raise ValueError('Library symlink chain must end at a regular sibling')
    return rows


def digest(path, size):
    value = hashlib.sha256()
    copied = 0
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size != size:
            raise ValueError('Fixture file changed type or size before hashing')
        while block := stream.read(min(1024 * 1024, size - copied + 1)):
            copied += len(block)
            if copied > size:
                raise ValueError('Fixture file grew during hashing')
            value.update(block)
        after = os.fstat(stream.fileno())
        if copied != size or (before.st_mtime_ns, before.st_ctime_ns) != (after.st_mtime_ns, after.st_ctime_ns):
            raise ValueError('Fixture file changed during hashing')
    return value.hexdigest()


def inventory(prefix, entries):
    safe_path(prefix, 'fixture-boundary')
    allowed = set(entries)
    for name in entries:
        allowed.update(str(p) for p in PurePosixPath(name).parents if str(p) != '.')
    seen = set()
    for directory, folders, files in os.walk(prefix, followlinks=False):
        for name in [*folders, *files]:
            relative = str((Path(directory) / name).relative_to(prefix))
            if relative not in allowed or len(seen) >= 1024:
                raise ValueError('Undeclared or excessive fixture paths')
            seen.add(relative)
    result = {}
    for name, row in entries.items():
        path = safe_path(prefix, name)
        info = path.lstat()
        if row['kind'] == 'l':
            if not stat.S_ISLNK(info.st_mode) or os.readlink(path) != row['link']:
                raise ValueError('Library link differs from reviewed metadata')
            result[name] = dict(link=row['link'])
        elif row['kind'] == 'd':
            if not stat.S_ISDIR(info.st_mode):
                raise ValueError('Bundle directory changed type')
        else:
            if not stat.S_ISREG(info.st_mode) or info.st_size != row['size']:
                raise ValueError('Bundle file type or size differs')
            result[name] = dict(sha256=digest(path, row['size']), size=info.st_size, mode=stat.S_IMODE(info.st_mode))
    return result


def move(source, target):
    if target.exists() or target.is_symlink():
        raise ValueError('Fixture publication destination must be absent')
    run(['/usr/bin/mv', '--no-target-directory', '--', str(source), str(target)])


def client_version(result, expected):
    # The pinned upstream versionHandler prints this warning without a daemon.
    found = re.findall(rb'(?:^|\n)Warning: client version is ([0-9]+(?:\.[0-9]+){2})(?=\r?\n|$)',
                       result.stdout + result.stderr)
    if result.returncode or found != [expected.encode()]:
        raise ValueError(f'Isolated Fedora client unavailable or mismatched: exit={result.returncode}; client_claim_count={len(found)}')
    return expected


def daemon_response(port, endpoint):
    """Only fixed read-only APIs on the disposable namespace's IPv4 loopback.

    HTTPConnection has no proxy environment or automatic redirect handling.
    Response bodies and child output never become diagnostic messages.
    """
    if type(port) is not int or not 1024 <= port <= 65535 or endpoint not in ('/api/version', '/api/tags', '/api/ps'):
        raise ValueError('Unsupported disposable daemon request')
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=0.5)
    try:
        connection.request('GET', endpoint)
        response = connection.getresponse()
        raw = response.read(65537)
        if (response.status != 200 or len(raw) > 65536
                or response.getheader('Content-Type', '').split(';', 1)[0] != 'application/json'):
            raise ValueError('Unexpected disposable daemon response metadata')
        try:
            return json.loads(raw)
        except (ValueError, UnicodeError):
            raise ValueError('Invalid disposable daemon JSON') from None
    finally:
        connection.close()


def daemon_contract(reply, endpoint, version):
    expected = {'version': version} if endpoint == '/api/version' else {'models': []}
    if endpoint not in ('/api/version', '/api/tags', '/api/ps') or reply != expected:
        raise ValueError('Disposable daemon version or empty-model control differs')


def stop_daemon(child):
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=5)
    else:
        child.wait(timeout=5)


def daemon_exercise(directory, prefix, version):
    require_guest()  # Before paths, sockets, processes or API requests.
    if {name for _, name in socket.if_nameindex()} != {'lo'}:
        raise ValueError('Disposable daemon requires a loopback-only network namespace')
    account = safe_path(directory, 'daemon-account')
    models = safe_path(directory, 'daemon-models')
    account.mkdir(mode=0o700)
    models.mkdir(mode=0o700)
    executable = safe_path(prefix, 'bin/ollama')
    # This loopback belongs to --network=none, without host mounts/devices.
    with socket.socket() as reservation:
        reservation.bind(('127.0.0.1', 0))
        port = reservation.getsockname()[1]
    env = dict(ENV, HOME=str(account), OLLAMA_HOST='127.0.0.1:' + str(port),
               OLLAMA_MODELS=str(models), OLLAMA_NO_CLOUD='1', OLLAMA_NOPRUNE='1')
    for _ in range(2):
        child = subprocess.Popen([str(executable), 'serve'], stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, cwd=prefix)
        try:
            deadline = time.monotonic() + 30
            while True:
                if child.poll() is not None:
                    raise ValueError('Disposable daemon stopped before readiness')
                try:
                    reply = daemon_response(port, '/api/version')
                except OSError:
                    if time.monotonic() >= deadline:
                        raise ValueError('Disposable daemon readiness timed out') from None
                    time.sleep(0.1)
                    continue
                daemon_contract(reply, '/api/version', version)
                break
            for endpoint in ('/api/tags', '/api/ps'):
                daemon_contract(daemon_response(port, endpoint), endpoint, version)
            if child.poll() is not None:
                raise ValueError('Disposable daemon stopped during API controls')
        finally:
            stop_daemon(child)
        try:
            daemon_response(port, '/api/version')
        except ConnectionRefusedError:
            pass
        else:
            raise ValueError('Disposable listener did not close after child cleanup')
    return dict(daemon_api_version=version, empty_model_inventory=True, no_loaded_models=True,
                daemon_restart=True, owned_child_reaped=True, listener_closed_after_stop=True,
                fixture_home_and_models=True, cloud_disabled_in_fixture=True)


def exercise(directory, artifact, spec):
    pinned = directory / 'bundle.tar.zst'
    snapshot(artifact, pinned, size=spec['artifact_size'], sha256=spec['artifact_sha256'])
    header = run(['/usr/bin/tar', '--zstd', '--list', '--verbose', '--numeric-owner', '--full-time',
                  '--quoting-style=escape', '--file', str(pinned)])
    entries = members(header)
    available = os.statvfs(directory)
    if available.f_bavail * available.f_frsize < 3 * sum(row['size'] for row in entries.values()):
        raise ValueError('Insufficient disposable disk space for the bundle fixture')
    prefix, stage, backup = (directory / name for name in ('prefix', 'stage', 'backup'))
    if prefix.exists() or stage.exists() or backup.exists():
        raise ValueError('Bundle fixture requires empty destinations')
    preview_unchanged = not prefix.exists() and not stage.exists()
    stage.mkdir(mode=0o700)
    run(['/usr/bin/tar', '--zstd', '--extract', '--no-same-owner', '--no-same-permissions',
         '--keep-old-files', '--delay-directory-restore', '--file', str(pinned), '--directory', str(stage)])
    expected = inventory(stage, entries)
    if expected['bin/ollama']['sha256'] != spec['member_sha256']:
        raise ValueError('Extracted executable differs from pinned member')
    move(stage, prefix)
    version = subprocess.run([str(prefix / 'bin/ollama'), '--version'], stdin=subprocess.DEVNULL,
        capture_output=True, timeout=30, check=False, env={**ENV, 'OLLAMA_HOST': '127.0.0.1:1'})
    client_version(version, spec['version'])
    original_inode = prefix.stat().st_ino
    if inventory(prefix, entries) != expected:
        raise ValueError('Published bundle differs from staged bytes')
    run(['/usr/bin/cp', '--archive', '--reflink=auto', '--', str(prefix), str(stage)])
    if inventory(stage, entries) != expected:
        raise ValueError('Prepared identical candidate differs')
    # Manual recovery boundary 1: old generation moved aside, publication absent.
    move(prefix, backup)
    if prefix.exists() or inventory(backup, entries) != expected:
        raise ValueError('Prepublication recovery fixture is inconsistent')
    move(backup, prefix)
    if prefix.stat().st_ino != original_inode or inventory(prefix, entries) != expected:
        raise ValueError('Prepublication recovery did not restore original generation')
    # Manual recovery boundary 2: candidate published, previous generation retained.
    move(prefix, backup)
    move(stage, prefix)
    if prefix.stat().st_ino == original_inode or inventory(prefix, entries) != expected:
        raise ValueError('Postpublication recovery fixture is inconsistent')
    move(prefix, directory / 'uncommitted')
    move(backup, prefix)
    if prefix.stat().st_ino != original_inode or inventory(prefix, entries) != expected:
        raise ValueError('Postpublication recovery did not restore original generation')
    daemon = daemon_exercise(directory, prefix, spec['version'])
    if inventory(prefix, entries) != expected:
        raise ValueError('Daemon fixture modified the reconstructed bundle')
    return dict(schema=1, passed=True, preview_destination_unchanged=preview_unchanged,
        client_version=spec['version'], regular_files=sum(r['kind'] == '-' for r in entries.values()),
        library_symlinks=sum(r['kind'] == 'l' for r in entries.values()),
        expanded_regular_bytes=sum(r['size'] for r in entries.values()),
        identical_candidate_verified=True, prepublication_recovery=True, postpublication_recovery=True,
        original_generation_restored=True, installed_on_host=False, daemon_started=True,
        artifact_sha256=spec['artifact_sha256'], inventory=expected, daemon=daemon,
        scope='Disposable Fedora UID1000 disk prefix; regular bytes/sibling links, manual mv/cp recovery and native daemon loopback read-only APIs with empty private model state and restart; not transaction/power-loss, different-release upgrade, root ownership/SELinux, systemd/account, inference/GPU, real models or native installation proof')


def require_guest():
    if ROOT != Path('/workspace') or os.getuid() != 1000 or Path.home() != Path('/tmp/account'):
        raise ValueError('Ollama bundle test requires the disposable container contract')
    release = dict(line.split('=', 1) for line in Path('/etc/os-release').read_text().splitlines() if '=' in line)
    if release.get('ID', '').strip('"') != 'fedora' or release.get('VERSION_ID', '').strip('"') != '44':
        raise ValueError('Ollama bundle test requires Fedora 44')


def main():
    require_guest()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, required=True)
    args = parser.parse_args()
    spec = contract(ROOT, json.loads((ROOT / RECIPE).read_text()))
    Path.home().mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='sysworkspace-ollama-bundle-') as temporary:
        report = exercise(Path(temporary), args.artifact, spec)
    print(json.dumps(report))


if __name__ == '__main__':
    main()
