#!/usr/bin/env python3
"""Offline structural checks. Does not execute captured application scripts."""
import ast
import hashlib
import json
from pathlib import Path
import re
import tempfile
import tomllib

import manage
import packages
import system_root
from workstation_core.sources import regular_source, system_source
from workstation_core import coverage, household, manual_apps
from workstation_core.system_activation import validate_groups

ROOT = Path(__file__).resolve().parents[1]


def main():
    count = 0
    for folder in ['home', 'profiles', 'scripts', 'manifests', 'tests', 'system', 'domains', 'automation']:
        for path in (ROOT / folder).rglob('*'):
            if path.is_symlink():
                raise ValueError('Refusing repository source symlink: ' + str(path))
            if not path.is_file() or '__pycache__' in path.parts:
                continue
            text = path.read_text()
            assert not re.search(r'(?m)^-----BEGIN (?:OPENSSH|RSA|EC) PRIVATE KEY-----$', text), str(path)
            if path.suffix == '.json':
                json.loads(text)
            elif path.suffix == '.toml':
                tomllib.loads(text)
            elif path.suffix == '.py' or (text.startswith('#!') and 'python' in text.splitlines()[0]):
                ast.parse(text, filename=str(path))
            if folder in ('home', 'profiles', 'system') or (folder == 'domains' and path.suffix != '.md'):
                assert '/home/pmglo' not in text, str(path)
            count += 1
    for asset in json.loads((ROOT / 'manifests/assets.json').read_text()):
        if asset['kind'] != 'remote-rpm':
            assert hashlib.sha256((ROOT / asset['path']).read_bytes()).hexdigest() == asset['sha256'], asset['path']
    system = json.loads((ROOT / 'manifests/system.json').read_text())
    validate_groups(system['groups'])
    for entry in system['files']:
        assert entry['group'] in system['groups'], entry['path']
        assert type(entry.get('capture', True)) is bool, entry['path']
        if 'validation' in entry:
            assert system_root.validation_target(entry['validation'], entry['path']), entry['path']
        source = system_source(ROOT, entry)
        if entry['path'] in (system_root.AUTH_PROFILE + 'system-auth', system_root.AUTH_PROFILE + 'password-auth'):
            assert entry.get('validation') == 'pam-alternative' and entry.get('capture') is False, entry['path']
            system_root.authentication_template(source.read_bytes())
        if entry['path'] == system_root.U2F_CONFIG:
            assert entry.get('capture') is False, entry['path']
            system_root.u2f_origin(source.read_bytes())
        if entry['path'] == system_root.ZRAM_TARGET:
            assert (entry.get('validation') == 'zram-input' and entry.get('capture') is False
                    and entry.get('owner') == 'root:root' and entry.get('mode') == '0o644'
                    and entry['group'] == 'zram'
                    and system['groups']['zram'].get('activation') == 'deferred'), entry['path']
            assert sum(f['group'] == 'zram' for f in system['files']) == 1
            system_root.zram_input(source.read_bytes())
    for spec in system['groups'].values():
        for te in spec.get('selinux', []):
            assert (ROOT / te).is_file(), te
        for restart in spec.get('restart', []):
            assert restart['unit'] and restart['watch'], restart
    application_manifest = json.loads((ROOT / 'manifests/applications.json').read_text())
    assert application_manifest['schema'] == 1
    package_manifest = packages.load()
    packages.manual_packages(package_manifest, list(package_manifest['grupos']))
    known_packages = set(packages.owners(package_manifest)) | set(package_manifest['sistema'])
    files = json.loads((ROOT / 'manifests/files.json').read_text())
    known_targets = {entry['target'] for entry in files['files'] + files['symlinks']}
    seen_apps = set()
    for app in application_manifest['applications']:
        assert app['id'] not in seen_apps, app['id']
        seen_apps.add(app['id'])
        assert set(app['packages']) <= known_packages, app['id']
        assert set(app['targets']) <= known_targets, app['id']
        for source in app.get('provenance', []):
            recipe = regular_source(ROOT, source)
            spec = json.loads(recipe.read_text())
            manual_apps.contract(ROOT, spec)
            for patch in spec.get('patches', []):
                relative = str(recipe.parent.relative_to(ROOT) / patch['path'])
                path = regular_source(ROOT, relative)
                assert hashlib.sha256(path.read_bytes()).hexdigest() == patch['sha256'], relative
    with tempfile.TemporaryDirectory() as temp:
        for profile in ['original', 'portable']:
            paths = manage.items(Path(temp) / profile, profile)
            assert paths and all('@HOME@' not in str(item[4]) for item in paths)
    household.load(ROOT)
    report = coverage.report(ROOT)
    assert not report['unreferenced_sources'], report['unreferenced_sources']
    print(f'OK: {count} text files; JSON/TOML/Python, home templates, system manifest, manifests and asset hashes')


if __name__ == '__main__':
    main()
