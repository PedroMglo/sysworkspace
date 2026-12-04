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


def capture(home, uv_python=None):
    from workstation_core import tool_state

    if uv_python is not None and not isinstance(uv_python, dict):
        raise ValueError('Declared uv Python requests must be a mapping')
    requests = tool_state.python_requests(dict(uv_tools=[dict(name=name, python=version)
        for name, version in (uv_python or {}).items()]))
    extensions = [dict(id=name, **fields) for name, fields in tool_state.vscode(home).items()]
    # Resolved interpreter versions/paths are observations, not portable requests.
    tools = [dict(name=name, version=fields['version'], registry=fields['registry'])
             for name, fields in tool_state.uv(home).items()]
    for tool in tools:
        if tool['name'] in requests:
            tool['python'] = requests[tool['name']]

    def query(argv):
        try:
            result = subprocess.run(argv, capture_output=True, text=True, timeout=60, check=True)
        except FileNotFoundError:
            return '{"dependencies": {}}'
        return result.stdout

    npm = [dict(name=name, **fields) for name, fields in tool_state.npm(home, query).items()]
    user_site = Path(sysconfig.get_path('purelib', scheme='posix_user'))
    return {'schema': 1, 'captured': dt.date.today().isoformat(),
            'python': f'{sys.version_info.major}.{sys.version_info.minor}',
            'vscode_extensions': sorted(extensions, key=lambda entry: entry['id'].lower()),
            'uv_tools': tools, 'npm_packages': sorted(npm, key=lambda entry: entry['name']),
            'python_user': distributions(user_site),
            'note': 'Python user distributions are an observed environment, not global pip install instructions. '
                    'Accounts, direct URLs, tokens, caches and extension storage are excluded.'}


def selected_tools(data, kinds, only):
    if not only:
        return data
    if len(kinds) != 1:
        raise ValueError('--tool requires exactly one explicit kind')
    kind = kinds[0]
    field = {'vscode':'vscode_extensions', 'uv':'uv_tools', 'npm':'npm_packages'}[kind]
    identity = 'id' if kind == 'vscode' else 'name'
    wanted = set(only)
    rows = [r for r in data[field] if r[identity] in wanted]
    if {r[identity] for r in rows} != wanted:
        raise ValueError('Unknown selected tool')
    if kind == 'uv' and any(r['registry'] != 'pypi' for r in rows):
        raise ValueError('Selected tool has manual origin; review its installation procedure')
    return dict(data, **{field:rows})


def plan(data, kinds, locked=False, only=()):
    from workstation_core import tool_state

    data = selected_tools(data, kinds, only)
    requests = tool_state.python_requests(data) if 'uv' in kinds else {}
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
            # Pinned interpreters first: uv is configured for manual Python downloads.
            pythons = sorted({requests.get(e['name'].lower().replace('_', '-')) for e in data['uv_tools']
                              if e['registry'] == 'pypi'} - {None})
            for python in pythons:
                if not re.fullmatch(r'3\.[0-9]{1,2}', python):
                    raise ValueError('Invalid uv tool Python version')
                commands.append(['uv', 'python', 'install', python])
            for entry in data['uv_tools']:
                if entry['registry'] != 'pypi':
                    continue
                if not NAME.fullmatch(entry['name']) or not VERSION.fullmatch(entry['version']):
                    raise ValueError('Invalid Python tool specification')
                spec = entry['name'] + ('==' + entry['version'] if locked else '')
                python = requests.get(entry['name'].lower().replace('_', '-'))
                commands.append(['uv', 'tool', 'install', *(['--python', python] if python else []), spec])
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
    parser.add_argument('--tool', action='append', default=[], help='Exact declared name/extension ID; one explicit --kind required')
    parser.add_argument('--locked', action='store_true')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args(argv)
    if args.tool and (args.action not in ('plan', 'apply') or not args.kind or len(args.kind) != 1):
        parser.error('--tool requires plan/apply and exactly one --kind')
    if args.action == 'capture':
        from workstation_core import tool_state

        if MANIFEST.is_symlink():
            raise ValueError('Refusing external tooling manifest')
        previous = json.loads(MANIFEST.read_text()) if MANIFEST.is_file() else {}
        data = capture(Path.home(), uv_python=tool_state.python_requests(previous))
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
    commands = plan(data, args.kind or ['vscode', 'uv', 'npm'], args.locked, only=args.tool)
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
