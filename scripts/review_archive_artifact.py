#!/usr/bin/env python3
"""Verify one pinned archive/member using isolated native tar; never install."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))


def capture(directory, snapshot, arguments, path, limit):
    from workstation_core.sandbox import command
    for name in ('tar', 'zstd', 'timeout', 'prlimit', 'bwrap'):
        info = Path('/usr/bin', name).stat()
        if info.st_uid != 0 or info.st_mode & 0o022 or not stat.S_ISREG(info.st_mode):
            raise ValueError('Trusted archive review tool unavailable')
    argv = ['/usr/bin/timeout', '--kill-after=2s', '60s', *command(directory),
        '--cap-drop', 'ALL', '--tmpfs', '/usr/share',
        '--ro-bind', str(snapshot), '/work/artifact.tar.zst', '--setenv', 'LC_ALL', 'C',
        '/usr/bin/prlimit', '--as=536870912', '--cpu=40', '--',
        '/usr/bin/tar', '--zstd', *arguments, '--file', '/work/artifact.tar.zst', '--', path]
    process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, env={'PATH': '/usr/bin', 'LC_ALL': 'C', 'HOME': str(directory)})
    try:
        data = process.stdout.read(limit + 1)
        if len(data) > limit or process.wait(timeout=70):
            raise ValueError('Isolated archive review unavailable, failed or exceeded its bound')
        return data
    finally:
        process.stdout.close()
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


def member(directory, snapshot, path, size):
    header = capture(directory, snapshot, ['--list', '--verbose', '--numeric-owner', '--full-time',
        '--quoting-style=escape'], path, 4096).decode('ascii').splitlines()
    fields = header[0].split(maxsplit=5) if len(header) == 1 else []
    if (len(fields) != 6 or not re.fullmatch(r'-[rwxstST-]{9}', fields[0])
            or not re.fullmatch(r'[0-9]+/[0-9]+', fields[1]) or fields[2] != str(size) or fields[5] != path):
        raise ValueError('Archive member is absent, ambiguous, non-regular or has an unexpected size')
    return capture(directory, snapshot, ['--extract', '--to-stdout'], path, size)


def review(root, recipe, artifact):
    from workstation_core import manual_apps
    from workstation_core.artifact_review import snapshot as pinned_snapshot
    spec = manual_apps.contract(root, recipe)
    if spec is None or spec['mode'] != 'archive-artifact-review':
        raise ValueError('A reviewed archive contract is required')
    with tempfile.TemporaryDirectory(prefix='sysworkspace-archive-review-') as temporary:
        directory = Path(temporary)
        snapshot = directory / 'artifact.tar.zst'
        pinned_snapshot(artifact, snapshot, size=spec['artifact_size'], sha256=spec['artifact_sha256'])
        data = member(directory, snapshot, spec['member_path'], spec['member_size'])
        if len(data) != spec['member_size'] or hashlib.sha256(data).hexdigest() != spec['member_sha256']:
            raise ValueError('Pinned archive member hash or size mismatch')
    return dict(schema=1, verified=True, application=spec['application'], version=spec['version'],
        sha256=spec['artifact_sha256'], size=spec['artifact_size'], artifact_url=spec['artifact_url'],
        member=dict(path=spec['member_path'], size=spec['member_size'], sha256=spec['member_sha256']),
        procedure=spec['procedure'], installed=False, signature_verified=False,
        native_bundle_verified=False, historical_origin_proven=False,
        scope='Pinned archive and one unique regular member only; native tar in networkless sandbox; no filesystem extraction, target execution or whole-bundle deployment validation')


def main(argv=None):
    from workstation_core.paths import safe_path
    from workstation_core.sources import regular_source
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--recipe', required=True)
    parser.add_argument('--artifact', required=True, type=Path)
    args = parser.parse_args(argv)
    manifest = safe_path(ROOT, 'manifests/applications.json')
    if manifest.is_symlink():
        raise ValueError('Application registration must be regular')
    applications = json.loads(manifest.read_text())['applications']
    owners = [app['id'] for app in applications if args.recipe in app.get('provenance', [])]
    if len(owners) != 1:
        raise ValueError('Archive review requires one registered application recipe')
    recipe = json.loads(regular_source(ROOT, args.recipe).read_text())
    if recipe.get('application') != owners[0]:
        raise ValueError('Archive recipe does not match its registered owner')
    print(json.dumps(review(ROOT, recipe, args.artifact)))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, subprocess.TimeoutExpired):
        print('Archive artifact review failed; no installation performed', file=sys.stderr)
        raise SystemExit(1)
