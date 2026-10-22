#!/usr/bin/env python3
"""Verify an explicitly supplied pinned RPM; never download, install or run hooks."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

FORMAT = '%{NAME}\n%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\n'


def review(root, recipe, artifact):
    from workstation_core import manual_apps
    from workstation_core.artifact_review import snapshot as pinned_snapshot
    spec = manual_apps.contract(root, recipe)
    if spec is None or spec['mode'] != 'rpm-artifact-review':
        raise ValueError('A reviewed RPM artifact contract is required')
    # Only temporary snapshots are written; RPM sees the same bytes that were hashed.
    with tempfile.TemporaryDirectory(prefix='sysworkspace-rpm-review-') as temporary:
        directory = Path(temporary)
        snapshot = directory / 'artifact.rpm'
        pinned_snapshot(artifact, snapshot, size=spec['artifact_size'], sha256=spec['artifact_sha256'])
        command = ['/usr/bin/rpm', '--noplugins', '--rcfile', '/usr/lib/rpm/rpmrc',
                   '--macros', '/usr/lib/rpm/macros', '-qp', '--qf', FORMAT, '--', str(snapshot)]
        result = subprocess.run(command, cwd=directory, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=30, check=False,
                                env={'PATH': '/usr/bin', 'HOME': str(directory), 'LC_ALL': 'C'})
        if result.returncode or result.stdout != spec['package'] + '\n' + spec['evra'] + '\n':
            raise ValueError('RPM package identity does not match the reviewed candidate')
    return dict(schema=1, verified=True, package=spec['package'], evra=spec['evra'],
                sha256=spec['artifact_sha256'], size=spec['artifact_size'], artifact_url=spec['artifact_url'],
                procedure=spec['procedure'], installed=False, signature_verified=False,
                installed_bytes_verified=False, historical_origin_proven=False,
                scope='Pinned artifact bytes and RPM header only; private temporary removed; no extraction, hooks, application or package transaction')


def main(argv=None):
    from workstation_core.paths import safe_path
    from workstation_core.sources import regular_source
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--recipe', required=True)
    parser.add_argument('--rpm', required=True, type=Path)
    args = parser.parse_args(argv)
    manifest = safe_path(ROOT, 'manifests/applications.json')
    if manifest.is_symlink():
        raise ValueError('Application registration must be a regular manifest')
    applications = json.loads(manifest.read_text())['applications']
    owners = [app['id'] for app in applications if args.recipe in app.get('provenance', [])]
    if len(owners) != 1:
        raise ValueError('RPM review requires one registered application recipe')
    recipe = json.loads(regular_source(ROOT, args.recipe).read_text())
    if recipe.get('application') != owners[0]:
        raise ValueError('RPM recipe application does not match its registered owner')
    print(json.dumps(review(ROOT, recipe, args.rpm)))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, subprocess.TimeoutExpired):
        print('RPM artifact review failed; no installation performed', file=sys.stderr)
        raise SystemExit(1)
