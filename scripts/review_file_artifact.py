#!/usr/bin/env python3
"""Verify explicitly supplied pinned bytes; never parse, launch or install them."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))


def review(root, recipe, artifact):
    from workstation_core import manual_apps
    from workstation_core.artifact_review import snapshot
    spec = manual_apps.contract(root, recipe)
    if spec is None or spec['mode'] != 'file-artifact-review':
        raise ValueError('A reviewed full-file artifact contract is required')
    with tempfile.TemporaryDirectory(prefix='sysworkspace-file-review-') as temporary:
        snapshot(artifact, Path(temporary) / 'artifact', size=spec['artifact_size'], sha256=spec['artifact_sha256'])
    return dict(schema=1, verified=True, application=spec['application'], version=spec['version'],
                sha256=spec['artifact_sha256'], size=spec['artifact_size'], artifact_url=spec['artifact_url'],
                procedure=spec['procedure'], installed=False, signature_verified=False,
                executable_validated=False, historical_origin_proven=False,
                scope='Pinned full-file size/SHA256 only; private snapshot removed; no format parsing, target execution, downloads or installation')


def main(argv=None):
    from workstation_core.manual_apps import registered_recipe
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--recipe', required=True)
    parser.add_argument('--artifact', required=True, type=Path)
    args = parser.parse_args(argv)
    recipe = registered_recipe(ROOT, args.recipe)
    print(json.dumps(review(ROOT, recipe, args.artifact)))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError):
        print('File artifact review failed; no installation performed', file=sys.stderr)
        raise SystemExit(1)
