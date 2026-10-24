"""Bounded executable-entry provenance; no program probes, only fixed RPM/metadata reads."""
import datetime as dt
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import stat
import tomllib

import tooling
from . import binary_observations, executable_catalog, ownership, python_user_provenance, tool_state, uv_python_provenance
from .paths import safe_path
from .scope_exclusions import require_in_scope

METADATA_LIMIT = 1024 * 1024
MAX_NAMES = 512
NPM_NAME = re.compile(r'(?:@[A-Za-z0-9_.-]+/)?[A-Za-z0-9][A-Za-z0-9_.-]*\Z')


def locations(home, system_root):
    return {label: (home / relative if not relative.startswith('/') else system_root / relative.lstrip('/'))
            for relative, label in executable_catalog.LOCATIONS.items()}


def normalized(path):
    # Lexical only: never resolve a private/project link to discover its contents.
    return Path(os.path.normpath(str(path)))


def metadata_text(path):
    safe_path(Path('/'), str(path.absolute()).lstrip('/'))
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > METADATA_LIMIT:
            raise ValueError('Unsupported metadata file')
        data = stream.read(METADATA_LIMIT + 1)
        if len(data) > METADATA_LIMIT:
            raise ValueError('Metadata limit exceeded')
    return data.decode('utf-8')


def uv_provider(home, path, target, name):
    base = home / '.local/share/uv/tools'
    if not target.is_relative_to(base):
        return None
    parts = target.relative_to(base).parts
    if len(parts) != 3 or parts[1:] != ('bin', name) or not tooling.NAME.fullmatch(parts[0]):
        raise ValueError('Unsupported uv entrypoint target')
    info = tomllib.loads(metadata_text(base / parts[0] / 'uv-receipt.toml'))['tool']
    for entry in info['entrypoints']:
        if (entry.get('name') != name or normalized(entry.get('install-path', '')) != path
                or not tooling.NAME.fullmatch(entry.get('from', ''))):
            continue
        requirement = next((r for r in info['requirements'] if r.get('name') == entry['from']), None)
        return dict(kind='uv', package=entry['from'], environment=parts[0],
                    registry=tool_state.uv_registry(requirement) if requirement else 'unknown',
                    evidence='Selected uv receipt matches entrypoint name, installation path and global tool target')
    raise ValueError('No matching uv receipt entrypoint')


def npm_roots(home, system_root):
    return (home / '.local/lib/node_modules', system_root / 'usr/local/lib/node_modules',
            system_root / 'usr/lib/node_modules')


def pipx_provider(home, path, target, name):
    """One default account main-package receipt; never imports pipx or its venv."""
    base = home / '.local/share/pipx/venvs'
    if not target.is_relative_to(base):
        return None
    parts = target.relative_to(base).parts
    if (len(parts) != 3 or parts[1:] != ('bin', name) or not tooling.NAME.fullmatch(parts[0])
            or path != home / '.local/bin' / name):
        raise ValueError('Unsupported pipx entrypoint layout')
    info = json.loads(metadata_text(base / parts[0] / 'pipx_metadata.json'))
    if (info['pipx_metadata_version'] not in ('0.5', '0.6') or info['injected_packages'] != {}):
        raise ValueError('Unsupported pipx metadata schema or injected-package scope')
    main = info['main_package']
    package, version = main['package'], main['package_version']
    if (not isinstance(package, str) or not tooling.NAME.fullmatch(package)
            or not isinstance(version, str) or not tooling.VERSION.fullmatch(version)
            or re.sub(r'[-_.]+', '-', package).lower() != re.sub(r'[-_.]+', '-', parts[0]).lower() or main['suffix'] != ''
            or main['include_apps'] is not True or main['include_dependencies'] is not False):
        raise ValueError('Unsupported pipx main package')
    apps, paths = main['apps'], main['app_paths']
    if (not isinstance(apps, list) or not 1 <= len(apps) <= 128
            or any(not isinstance(app, str) or not executable_catalog.NAME.fullmatch(app) for app in apps)
            or len(set(apps)) != len(apps) or name not in apps
            or not isinstance(paths, list) or not 1 <= len(paths) <= 128):
        raise ValueError('Invalid pipx application metadata')
    decoded = []
    for item in paths:
        if (not isinstance(item, dict) or set(item) != {'__type__', '__Path__'}
                or item['__type__'] != 'Path' or not isinstance(item['__Path__'], str)
                or not Path(item['__Path__']).is_absolute() or '..' in Path(item['__Path__']).parts):
            raise ValueError('Invalid pipx application path')
        decoded.append(item['__Path__'])
    if len(set(decoded)) != len(decoded) or decoded.count(str(target)) != 1:
        raise ValueError('No unique pipx main-package application path')
    return dict(kind='pipx', package=package, version=version, environment=parts[0], registry='unknown',
                evidence='Selected default pipx main-package receipt matches direct account link and unique application path; no bytes or install source verified')


def npm_provider(home, system_root, target, name):
    for base in npm_roots(home, system_root):
        if not target.is_relative_to(base):
            continue
        parts = target.relative_to(base).parts
        count = 2 if parts and parts[0].startswith('@') else 1
        if len(parts) <= count:
            raise ValueError('Unsupported npm entrypoint target')
        package = '/'.join(parts[:count])
        if not NPM_NAME.fullmatch(package):
            raise ValueError('Invalid npm package name')
        directory = base.joinpath(*parts[:count])
        info = json.loads(metadata_text(directory / 'package.json'))
        if info['name'] != package or not tooling.VERSION.fullmatch(info.get('version', '')):
            raise ValueError('Invalid npm package metadata')
        bins = info.get('bin', {})
        if isinstance(bins, str):
            bins = {package.rsplit('/', 1)[-1]: bins}
        relative = bins.get(name) if isinstance(bins, dict) else None
        if (not isinstance(relative, str) or Path(relative).is_absolute() or '..' in Path(relative).parts
                or normalized(directory / relative) != target):
            raise ValueError('No matching npm bin declaration')
        return dict(kind='npm', package=package, version=info['version'],
                    evidence='Selected global package.json name and bin match the observed link target')
    return None


def link_metadata(home, system_root, path, name, uv_python_index=None):
    target = normalized(path.parent / path.readlink())
    if uv_python_index is not None and str(target) in uv_python_index:
        try:
            provider = uv_python_provenance.matched(home, path, target, name, uv_python_index)
            if provider:
                return dict(target_scope='uv-python-report', execute_bits=True, provider=provider)
        except (OSError, ValueError):
            return dict(target_scope='supported-namespace-unverified', execute_bits=None, provider=None)
    global_target = any(target.is_relative_to(root) for root in locations(home, system_root).values())
    uv_target = target.is_relative_to(home / '.local/share/uv/tools')
    pipx_target = target.is_relative_to(home / '.local/share/pipx/venvs')
    npm_target = any(target.is_relative_to(root) for root in npm_roots(home, system_root))
    if not (global_target or uv_target or pipx_target or npm_target):
        return dict(target_scope='external-uninspected', execute_bits=None, provider=None)
    try:
        safe_path(Path('/'), str(target).lstrip('/'))
        info = target.lstat()
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('Target is not a regular file; no further links followed')
        provider = (uv_provider(home, path, target, name) if uv_target else
                    pipx_provider(home, path, target, name) if pipx_target else
                    npm_provider(home, system_root, target, name) if npm_target else None)
        return dict(target_scope='uv-global-tool' if uv_target else 'pipx-global-tool' if pipx_target else 'npm-global-package' if npm_target else 'global-directory',
                    execute_bits=bool(info.st_mode & 0o111), provider=provider)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return dict(target_scope='supported-namespace-unverified', execute_bits=None, provider=None)


def candidate(home, system_root, location, directory, name, rpm, uv_python_index=None):
    row = dict(location=location, available=False, entry_type='unknown', execute_bits=None,
               provider=None, provider_status='unconfirmed', declaration_resources=[])
    try:
        # Fedora merges some bin/sbin directories. Follow a directory alias only
        # when its exact target is another declared global search root.
        safe_path(directory.parent, directory.name)
        if directory.is_symlink():
            target = normalized(directory.parent / directory.readlink())
            aliases = {path: label for label, path in locations(home, system_root).items() if path != directory}
            if target not in aliases:
                raise ValueError('External directory alias')
            directory = target
            row['directory_alias_of'] = aliases[target]
        path = safe_path(directory, name)
        info = path.lstat()
        row.update(available=True, entry_type='symlink' if stat.S_ISLNK(info.st_mode) else
                   'regular' if stat.S_ISREG(info.st_mode) else 'non-program-entry')
        if row['entry_type'] == 'non-program-entry':
            return row
        if row['entry_type'] == 'symlink':
            row.update(link_metadata(home, system_root, path, name, uv_python_index))
        else:
            row['execute_bits'] = bool(info.st_mode & 0o111)
        # RPM file-database membership is separate from byte integrity or link destination.
        try:
            owner = rpm(str(path))
            if owner:
                row['provider'] = dict(kind='rpm', **owner, evidence='RPM file database for this directory entry; contents not verified')
        except (OSError, ValueError):
            pass
        if row['provider']:
            row['provider_status'] = 'metadata-confirmed'
    except FileNotFoundError:
        row.update(available=True, entry_type='absent-in-this-location')
    except (OSError, ValueError):
        row.update(available=False, reason='Location unavailable or has a symlink ancestor; no external traversal')
    return row


def collect(data, name, home, system_root=Path('/'), rpm=None, python_index=None, uv_python_index=None):
    if not isinstance(name, str) or not executable_catalog.NAME.fullmatch(name):
        raise ValueError('Use one supported executable name, without paths, whitespace or options')
    home, system_root = home.absolute(), system_root.absolute()
    resources = {r['id']: r for r in data['resources']}
    declared = resources.get('binary:' + name)
    if declared:
        require_in_scope(declared)
    declarations = declared['declarations'] if declared else []
    declared_ids = {d['resource'] for d in declarations}
    declared_packages = {e['target'] for e in data['relations']
                         if e['source'] in declared_ids and e['relation'] == 'provided-by'}
    rows = []
    rpm_cache = {}
    def rpm_lookup(path):
        if path not in rpm_cache:
            rpm_cache[path] = (rpm or ownership.rpm_provider)(path)
        return rpm_cache[path]
    for location, directory in locations(home, system_root).items():
        row = candidate(home, system_root, location, directory, name, rpm_lookup, uv_python_index)
        row['declaration_resources'] = [d['resource'] for d in declarations if d['location'] == location]
        if (not row['provider'] and row['entry_type'] == 'regular' and not row.get('directory_alias_of')
                and location in ('account-local-bin', 'account-bin')):
            if python_index is None:
                python_index = python_user_provenance.scan(home, {name}, metadata_text)
            providers = python_index['matches'].get(name, {}).get(location, [])
            if len(providers) == 1:
                row.update(provider=providers[0], provider_status='metadata-confirmed')
            elif providers:
                row.update(provider_candidates=providers, provider_status='metadata-ambiguous')
        provider = row['provider']
        if provider:
            identifier = binary_observations.target(provider, resources)
            row['provider_resource'] = identifier if identifier in resources else None
        rows.append(row)
    return dict(schema=1, name=name, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(),
        scope='One name in six fixed global directories; no PATH, shell aliases or project environments',
        declarations=[resources[d['resource']] for d in declarations],
        declared_packages=[resources[i] for i in sorted(declared_packages)],
        published_name_observation=declared.get('published_name_observation') if declared else None,
        candidates=rows, search_complete=all(r['available'] for r in rows),
        python_user_metadata=python_index['summary'] if python_index is not None else None,
        limitations=[
            'Names and desired providers do not prove the current installation origin; multiple locations may coexist.',
            'Only directory-entry, RPM and selected bounded global uv/pipx/npm/Python user metadata are read.',
            'pipx supports only the default Linux account layout, unsuffixed main-package apps and receipt schema0.5/0.6; custom roots, injected/dependency apps and newer schemas stay unconfirmed. Receipt authenticity and installed bytes are unverified.',
            'Optional uv Python JSON is supplied explicitly; its authenticity and freshness are unverified. uv and interpreters are never launched by this collector.',
            'The only launched backend is /usr/bin/rpm for file-database queries; no target/version commands or package hooks.',
            'No executable contents, credentials or external link target contents are read.',
            'RPM membership does not verify file contents; execute bits do not prove launchability, ACLs, SELinux or an interpreter.',
            'No result means no entry observed in this search scope, not absence from the machine; no automatic adoption or host changes.'])


def collect_catalog(data, home, uv_python_index=None):
    excluded = sorted(r['name'] for r in data['resources'] if r['kind'] == 'executable-name' and r.get('scope_exclusion'))
    names = sorted(r['name'] for r in data['resources'] if r['kind'] == 'executable-name' and not r.get('scope_exclusion'))
    if len(names) > MAX_NAMES:
        raise ValueError('Catalog provenance exceeds the bounded batch; query individual names')
    index = python_user_provenance.scan(home.absolute(), set(names), metadata_text) if names else None
    extra = dict(uv_python_index=uv_python_index) if uv_python_index is not None else {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda name: collect(data, name, home, python_index=index, **extra), names))
    return dict(schema=1, scope='In-scope catalogued names only, each in six fixed global directories; excluded names are not searched; not filesystem discovery',
        captured_at=dt.datetime.now(dt.timezone.utc).isoformat(), names=len(names), maximum_names=MAX_NAMES,
        search_complete=all(r['search_complete'] for r in results), results=results,
        excluded_names=excluded,
        names_with_some_provider=sum(any(c['provider'] for c in r['candidates']) for r in results),
        note='A provider for one location does not establish the other locations or shell selection; no desired state is written')
