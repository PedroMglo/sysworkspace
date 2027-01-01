"""Selected global tool metadata, independently available by kind; no private settings."""
import json
import os
import re
import stat
import tempfile
import tomllib

import tooling
from .paths import safe_path

PYTHON_REQUEST = re.compile(r'3\.[0-9]{1,2}(?:\.[0-9]{1,3})?\Z')
PYTHON_VERSION = re.compile(r'3\.[0-9]{1,2}\.[0-9]{1,3}\Z')


def python_requests(data):
    """Portable, explicitly declared uv selectors; never paths or environment capture."""
    result = {}
    tools = data.get('uv_tools', [])
    if not isinstance(tools, list) or any(not isinstance(tool, dict) for tool in tools):
        raise ValueError('Invalid uv tool declarations')
    for tool in tools:
        if 'python' not in tool:
            continue
        name, version = tool.get('name'), tool['python']
        if (not isinstance(name, str) or not tooling.NAME.fullmatch(name)
                or not isinstance(version, str) or not PYTHON_REQUEST.fullmatch(version)):
            raise ValueError('uv Python requests must be explicit numeric Python 3 minor/patch versions')
        name = name.lower().replace('_', '-')
        if name in result and result[name] != version:
            raise ValueError('Conflicting uv Python requests')
        result[name] = version
    return result


def uv_python(home, directory):
    """Selected public pyvenv metadata only; no interpreter, .pth or application executed."""
    try:
        path = safe_path(home, str((directory / 'pyvenv.cfg').relative_to(home)))
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > 65536:
            return None
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > 65536:
                return None
            raw = stream.read(65537)
        if len(raw) > 65536:
            return None
        versions = []
        for line in raw.decode('utf-8').splitlines():
            name, separator, value = line.partition('=')
            if separator and name.strip() in ('version', 'version_info'):
                value = value.strip()
                if not PYTHON_VERSION.fullmatch(value):
                    return None
                versions.append(value)
        return versions[0] if versions and len(set(versions)) == 1 else None
    except (OSError, ValueError, UnicodeError):
        return None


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
        python = uv_python(home, receipt.parent)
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
                if python is not None:
                    result[normal]['python_version'] = python
    return result


def npm(home, query):
    # npm can initialize its cache even for "list".
    with tempfile.TemporaryDirectory(prefix='sysworkspace-npm-') as cache:
        rows = json.loads(query(['npm', 'list', '--global', '--depth=0', '--json',
                                 '--offline', '--no-update-notifier', '--logs-max=0', '--cache', cache]))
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
