"""Selected global tool metadata, independently available by kind; no private settings."""
import json
import re
import tomllib

import tooling
from .paths import safe_path


def uv_registry(requirement):
    return 'pypi' if set(requirement) <= {'name', 'specifier', 'extras', 'marker', 'index'} and not requirement.get('index') else 'manual'


def vscode(home):
    path = safe_path(home, '.vscode/extensions/extensions.json')
    if path.is_symlink():
        raise ValueError('External extension metadata')
    if not path.exists():
        return {}
    rows = json.loads(path.read_text())
    result = {}
    for row in rows:
        name, version = row['identifier']['id'], row['version']
        if re.fullmatch(r'[A-Za-z0-9-]+\.[A-Za-z0-9_.-]+', name) and tooling.VERSION.fullmatch(version):
            result[name.lower()] = {'version': version}
    return result


def uv(home):
    base = safe_path(home, '.local/share/uv/tools')
    if base.is_symlink():
        raise ValueError('External uv tool directory')
    result = {}
    for receipt in sorted(base.glob('*/uv-receipt.toml')):
        safe_path(home, str(receipt.relative_to(home)))
        if receipt.is_symlink():
            raise ValueError('External uv receipt')
        info = tomllib.loads(receipt.read_text()).get('tool', {})
        installed = {}
        for site in receipt.parent.glob('lib/python*/site-packages'):
            safe_path(home, str((site / 'METADATA').relative_to(home)))
            installed.update({row['name'].lower().replace('_', '-'): row['version']
                              for row in tooling.distributions(site)})
        for requirement in info.get('requirements', []):
            name = requirement.get('name', '')
            normal = name.lower().replace('_', '-')
            if tooling.NAME.fullmatch(name) and normal in installed:
                result[normal] = dict(version=installed[normal], registry=uv_registry(requirement))
    return result


def npm(home, query):
    # npm list does not run package hooks; only dependency names and versions are retained.
    rows = json.loads(query(['npm', 'list', '--global', '--depth=0', '--json']))
    result = {}
    for name, row in rows.get('dependencies', {}).items():
        version = row.get('version', '')
        if re.fullmatch(r'(?:@[A-Za-z0-9_.-]+/)?[A-Za-z0-9][A-Za-z0-9_.-]*', name) and tooling.VERSION.fullmatch(version):
            result[name] = {'version': version}
    return result


def observe(kind, home, query):
    if kind == 'vscode':
        return vscode(home)
    if kind == 'uv':
        return uv(home)
    if kind == 'npm':
        return npm(home, query)
    raise ValueError('Unknown tool kind')
