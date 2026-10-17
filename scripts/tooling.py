#!/usr/bin/env python3
"""Capture CLI tools and editor extensions without copying account state."""
import argparse
import datetime as dt
from importlib import metadata
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import sysconfig
import tomllib

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'manifests/tooling.json'
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]*\Z')
VERSION = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.+!-]*\Z')


def distributions(path):
    result = {}
    for distribution in metadata.distributions(path=[str(path)]):
        name = distribution.metadata.get('Name')
        version = distribution.version
        if name and NAME.fullmatch(name) and VERSION.fullmatch(version):
            result[name.lower().replace('_', '-')] = {'name': name, 'version': version}
    return sorted(result.values(), key=lambda row: row['name'].lower())


def capture(home):
    extensions = []
    path = home / '.vscode/extensions/extensions.json'
    if path.is_file():
        for entry in json.loads(path.read_text()):
            identifier, version = entry['identifier']['id'], entry['version']
            if re.fullmatch(r'[a-zA-Z0-9-]+\.[a-zA-Z0-9_.-]+', identifier) and VERSION.fullmatch(version):
                extensions.append({'id': identifier, 'version': version})
    tools = []
    for receipt in sorted((home / '.local/share/uv/tools').glob('*/uv-receipt.toml')):
        tool = tomllib.loads(receipt.read_text()).get('tool', {})
        installed = {}
        for site in receipt.parent.glob('lib/python*/site-packages'):
            installed.update({d['name'].lower().replace('_', '-'): d['version'] for d in distributions(site)})
        for requirement in tool.get('requirements', []):
            name = requirement.get('name', '')
            normalized = name.lower().replace('_', '-')
            # Receipts with a direct URL/path/git requirement need their own provenance review.
            registry_only = set(requirement) <= {'name', 'specifier', 'extras', 'marker', 'index'} and not requirement.get('index')
            if NAME.fullmatch(name) and normalized in installed:
                tools.append({'name': name, 'version': installed[normalized],
                              'registry': 'pypi' if registry_only else 'manual'})
    npm = []
    try:
        output = subprocess.run(['npm', 'list', '--global', '--depth=0', '--json'],
            capture_output=True, text=True, timeout=60, check=True)
    except FileNotFoundError:
        output = None
    if output:
        for name, entry in json.loads(output.stdout).get('dependencies', {}).items():
            if re.fullmatch(r'(?:@[A-Za-z0-9_.-]+/)?[A-Za-z0-9][A-Za-z0-9_.-]*', name):
                version = entry.get('version', '')
                if VERSION.fullmatch(version):
                    npm.append({'name': name, 'version': version})
    user_site = Path(sysconfig.get_path('purelib', scheme='posix_user'))
    return {'schema': 1, 'captured': dt.date.today().isoformat(),
            'python': f'{sys.version_info.major}.{sys.version_info.minor}',
            'vscode_extensions': sorted(extensions, key=lambda entry: entry['id'].lower()),
            'uv_tools': tools, 'npm_packages': sorted(npm, key=lambda entry: entry['name']),
            'python_user': distributions(user_site),
            'note': 'Python user distributions are an observed environment, not global pip install instructions. '
                    'Accounts, direct URLs, tokens, caches and extension storage are excluded.'}


def plan(data, kinds, locked=False):
    commands = []
    for kind in kinds:
        if kind == 'vscode':
            for entry in data['vscode_extensions']:
                identifier = entry['id']
                if not re.fullmatch(r'[A-Za-z0-9-]+\.[A-Za-z0-9_.-]+', identifier):
                    raise ValueError('Invalid extension ID')
                if not VERSION.fullmatch(entry['version']):
                    raise ValueError('Invalid extension version')
                spec = identifier + ('@' + entry['version'] if locked else '')
                commands.append(['code', '--install-extension', spec])
        elif kind == 'uv':
            for entry in data['uv_tools']:
                if entry['registry'] != 'pypi':
                    continue
                if not NAME.fullmatch(entry['name']) or not VERSION.fullmatch(entry['version']):
                    raise ValueError('Invalid Python tool specification')
                spec = entry['name'] + ('==' + entry['version'] if locked else '')
                commands.append(['uv', 'tool', 'install', spec])
        else:
            for entry in data['npm_packages']:
                if not re.fullmatch(r'(?:@[A-Za-z0-9_.-]+/)?[A-Za-z0-9][A-Za-z0-9_.-]*', entry['name']):
                    raise ValueError('Invalid npm package')
                if not VERSION.fullmatch(entry['version']):
                    raise ValueError('Invalid npm version')
                spec = entry['name'] + ('@' + entry['version'] if locked else '')
                commands.append(['npm', 'install', '--global', spec])
    return commands


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['capture', 'plan', 'apply', 'requirements'])
    parser.add_argument('--kind', action='append', choices=['vscode', 'uv', 'npm'])
    parser.add_argument('--locked', action='store_true')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args(argv)
    if args.action == 'capture':
        data = capture(Path.home())
        for key in ['vscode_extensions', 'uv_tools', 'npm_packages', 'python_user']:
            print(key, len(data[key]))
        if args.write:
            MANIFEST.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
        else:
            print('Preview; --write saves the reviewed metadata manifest.')
        return 0
    data = json.loads(MANIFEST.read_text())
    if args.action == 'requirements':
        for entry in data['python_user']:
            if not NAME.fullmatch(entry['name']) or not VERSION.fullmatch(entry['version']):
                raise ValueError('Invalid Python distribution')
            print(entry['name'] + '==' + entry['version'])
        return 0
    if args.action == 'apply' and not args.kind:
        parser.error('apply requires an explicit --kind')
    commands = plan(data, args.kind or ['vscode', 'uv', 'npm'], args.locked)
    for command in commands:
        print(shlex.join(command), flush=True)
        if args.action == 'apply':
            subprocess.run(command, check=True)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
