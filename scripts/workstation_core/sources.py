"""Resolve reviewed repository sources independently of Linux deployment paths."""
import json

from .paths import safe_path


def regular_source(root, relative):
    path = safe_path(root, relative)
    if path.relative_to(root).parts[0] not in ('domains', 'home', 'system', 'profiles', 'packages'):
        raise ValueError('Source outside declared source directories: ' + str(relative))
    if not path.is_file() or path.is_symlink():
        raise ValueError('Source must be a regular file: ' + str(relative))
    return path


def system_source(root, entry):
    relative = entry.get('source', 'system/root' + entry['path'])
    return regular_source(root, relative)


def home_source(root, entry, profile='original'):
    if profile in entry.get('profiles', {}):
        return regular_source(root, entry['profiles'][profile])
    if entry['source'].startswith('home/'):
        override = safe_path(root, 'profiles/' + profile + '/home/' + entry['target'])
        if override.is_file():
            return regular_source(root, str(override.relative_to(root)))
    return regular_source(root, entry['source'])


def home_sources(root, prefix=''):
    manifest = json.loads((root / 'manifests/files.json').read_text())
    return {e['target']: home_source(root, e) for e in manifest['files'] if e['target'].startswith(prefix)}


def source_for(root, target, profile='original'):
    manifest = json.loads((root / 'manifests/files.json').read_text())
    entry = next((e for e in manifest['files'] if e['target'] == target), None)
    if entry is None:
        raise ValueError('Undeclared HOME target: ' + target)
    return home_source(root, entry, profile)


def package_directories(root, manifest):
    names = manifest.get('sources', {'repositories': 'packages/repos',
        'optional_repositories': 'packages/optional-repos', 'keys': 'packages/keys'})
    if set(names) != {'repositories', 'optional_repositories', 'keys'}:
        raise ValueError('Invalid package source directories')
    result = {}
    for name, relative in names.items():
        path = safe_path(root, relative)
        if path.relative_to(root).parts[0] not in ('packages', 'domains'):
            raise ValueError('Unsafe package source directory: ' + relative)
        if path.is_symlink() or not path.is_dir():
            raise ValueError('Missing/external package source directory: ' + relative)
        result[name] = path
    return result
