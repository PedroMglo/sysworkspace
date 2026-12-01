"""Explicit project roots, resource tiers and soft limits; no implicit deletion."""
import json
import os
from pathlib import Path

from .common import plain_path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / 'domains/storage/policies/governance.json'
TIERS = {'T0', 'T1', 'T2', 'T3', 'T4'}
PATH_ENV = ('PIP_CACHE_DIR', 'UV_CACHE_DIR', 'CARGO_HOME', 'RUSTUP_HOME',
            'CARGO_TARGET_DIR', 'CARGO_BUILD_TARGET_DIR', 'NPM_CONFIG_CACHE',
            'XDG_CACHE_HOME', 'XDG_DATA_HOME', 'XDG_CONFIG_HOME')


def expand(value, home=None):
    return Path(value.replace('@HOME@', str(home or Path.home()))).absolute()


def load(path=DEFAULT, home=None):
    spec = json.loads(plain_path(path).read_text())
    if spec.get('schema') != 1:
        raise ValueError('unsupported policy schema')
    seen = set()
    for row in spec['resources']:
        if row['id'] in seen or row['tier'] not in TIERS:
            raise ValueError('duplicate resource or invalid tier')
        seen.add(row['id'])
        if row['tier'] in ('T0', 'T1') and row.get('placement') != 'internal':
            raise ValueError('critical resources must remain internal')
        row['path'] = str(expand(row['path'], home))
        if not row['path'].startswith('/') or '..' in Path(row['path']).parts:
            raise ValueError('unsafe resource path')
    spec['project_roots'] = [str(expand(p, home)) for p in spec['project_roots']]
    spec['critical_paths'] = [str(expand(p, home)) for p in spec['critical_paths']]
    return spec


def overrides():
    # An allowlist of PATH values only. Never serialize complete environments.
    return {key: value for key in PATH_ENV if (value := os.environ.get(key))}
