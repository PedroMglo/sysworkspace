#!/usr/bin/env python3
"""Validate Docker candidates and NVIDIA composition in the existing private sandbox."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
manage = importlib.import_module('manage')
safe_path = importlib.import_module('workstation_core.paths').safe_path
sandbox = importlib.import_module('workstation_core.sandbox').command
TOOLS = ('/usr/bin/bwrap', '/usr/bin/dockerd', '/usr/bin/nvidia-ctk')
MAX_BYTES = 128 * 1024


class CheckError(ValueError):
    """Controlled diagnostics contain no candidate values or native output."""


def document(data):
    def pairs(values):
        result = {}
        for key, value in values:
            if key in result:
                raise CheckError('Duplicate JSON field')
            result[key] = value
        return result

    def constant(_):
        raise CheckError('Non-finite JSON value')

    try:
        result = json.loads(data.decode('utf-8'), object_pairs_hook=pairs, parse_constant=constant)
        if not isinstance(result, dict):
            raise CheckError('Candidate must be a JSON object')
        return result
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise CheckError('Invalid candidate JSON') from None


def read(path, limit=MAX_BYTES):
    path = safe_path(Path('/'), str(path.absolute()).lstrip('/'))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise CheckError('Candidate must be a bounded regular file')
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise CheckError('Candidate exceeds the size limit')
    return data


def tool_state():
    result = {}
    for name in TOOLS:
        path = safe_path(Path('/'), name.lstrip('/'))
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022 or not info.st_mode & 0o111:
            raise CheckError('Native validator tools need regular root-owned executables')
        result[name] = dict(size=info.st_size, sha256=hashlib.sha256(read(path, 256 * 1024 * 1024)).hexdigest())
    return result


def run(directory, argv):
    result = subprocess.run(sandbox(directory) + ['--', *argv], stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=30, close_fds=True)
    # Native errors can echo candidate values. Export exit status only.
    return result.returncode


def validate(directory, flags=()):
    return run(directory, ['/usr/bin/dockerd', '--validate', '--config-file=/work/candidate.json', *flags])


def exercise(directory, candidate=None):
    before_tools = tool_state()
    original = read(candidate) if candidate is not None else None
    if original is not None:
        document(original)
    path = directory / 'candidate.json'
    fixture = {'log-driver': 'local', 'log-opts': {'max-size': '50m', 'max-file': '3'},
               'features': {'buildkit': True},
               'runtimes': {'fixture-foreign': {'path': '/usr/bin/false', 'runtimeArgs': []}}}
    checks = []

    def check(name, data, expected, flags=()):
        path.write_bytes(data)
        path.chmod(0o600)
        code = validate(directory, flags)
        checks.append(dict(name=name, accepted=code == 0, expected=expected))
        if (code == 0) != expected:
            raise CheckError('Native validation outcome differed from the fixture contract: ' + name)

    def encoded(data):
        return (json.dumps(data, indent=2) + '\n').encode()
    check('valid-fixture', encoded(fixture), True)
    check('invalid-option', encoded({'sysworkspace-invalid-option': True}), False)
    check('invalid-type', encoded({'live-restore': 'invalid'}), False)
    check('flag-json-conflict', encoded(fixture), False, ('--log-driver=local',))
    path.write_bytes(original if original is not None else encoded(fixture))
    path.chmod(0o600)
    initial = document(read(path))
    if validate(directory):
        raise CheckError('Native validator rejected the candidate')
    configure = ['/usr/bin/nvidia-ctk', 'runtime', 'configure', '--runtime=docker',
                 '--config=/work/candidate.json']
    for _ in range(2):
        if run(directory, configure):
            raise CheckError('Isolated NVIDIA composition failed')
        current = read(path)
        composed = document(current)
        if {k: v for k, v in composed.items() if k != 'runtimes'} != {
                k: v for k, v in initial.items() if k != 'runtimes'}:
            raise CheckError('NVIDIA composition changed unrelated settings')
        old = initial.get('runtimes', {})
        new = composed.get('runtimes', {})
        if (not isinstance(new, dict) or not isinstance(old, dict) or 'nvidia' not in new
                or {k: v for k, v in new.items() if k != 'nvidia'} != {
                    k: v for k, v in old.items() if k != 'nvidia'}):
            raise CheckError('NVIDIA composition changed unrelated runtimes')
        if validate(directory):
            raise CheckError('Native validator rejected the composed candidate')
        if _ == 0:
            first = current
        elif current != first:
            raise CheckError('NVIDIA composition is not byte-idempotent')
    if candidate is not None and read(candidate) != original:
        raise CheckError('Source candidate changed during validation')
    if tool_state() != before_tools:
        raise CheckError('Native tools changed during validation')
    return dict(schema=1, passed=True, tools=before_tools, checks=checks,
                candidate_supplied=candidate is not None,
                candidate_sha256=hashlib.sha256(original).hexdigest() if original is not None else None,
                composed_sha256=hashlib.sha256(current).hexdigest(), nvidia_idempotent=True,
                unrelated_settings_preserved=True, unrelated_runtimes_preserved=True,
                original_candidate_unchanged=True, daemon_started=False,
                scope='Native parser/composer in Bubblewrap; no API, workload, GPU or loaded-host-policy proof'), current


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--candidate', type=Path)
    args = parser.parse_args(argv)
    if not args.run:
        print(json.dumps(dict(execute=False, candidate_supplied=args.candidate is not None,
            tools=list(TOOLS), scope='Preview only; no candidate read or native tool execution')))
        return 0
    os.umask(0o077)
    outputs = [safe_path(ROOT, 'local/docker-config-report.json'),
               safe_path(ROOT, 'local/docker-config-composed.json')]
    if any(path.is_symlink() for path in outputs):
        raise CheckError('Generated outputs cannot be symlinks')
    candidate = safe_path(Path('/'), str(args.candidate.absolute()).lstrip('/')) if args.candidate else None
    if candidate in outputs:
        raise CheckError('Source candidate cannot be a generated output')
    outputs[0].parent.mkdir(parents=True, exist_ok=True)

    def publish(report):
        manage.atomic_file(outputs[0], (json.dumps(report, indent=2) + '\n').encode(), 0o600)

    report = dict(schema=1, passed=False, status='running', candidate_supplied=candidate is not None,
                  composed_candidate_available=False)
    publish(report)  # An interrupted/failed attempt must not leave an old success report.
    try:
        with tempfile.TemporaryDirectory(prefix='sysworkspace-docker-config-') as temporary:
            report, composed = exercise(Path(temporary), candidate)
        manage.atomic_file(outputs[1], composed, 0o600)
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        publish(dict(schema=1, passed=False, status='failed', error_type=type(error).__name__,
                     reason=str(error) if isinstance(error, CheckError) else type(error).__name__,
                     composed_candidate_available=False))
        raise
    report.update(status='complete', composed_candidate_available=True)
    publish(report)
    print(json.dumps(report, indent=2))
    return 0



if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        # Do not export file contents, parser diagnostics, argv or native stderr.
        print('Docker configuration exercise failed: ' + (str(error) if isinstance(error, CheckError)
              else type(error).__name__), file=sys.stderr)
        raise SystemExit(1)
