"""Resolve reviewed repository sources independently of Linux deployment paths."""
import json
import re

from .paths import safe_path


def home_install_policy(entry):
    if 'json_initial_keys' in entry:
        initial, selected = entry['json_initial_keys'], entry.get('json_keys')
        if (not isinstance(initial, list) or not initial or not isinstance(selected, list)
                or any(not isinstance(k, str) for k in selected)
                or any(not isinstance(k, str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', k) for k in initial)
                or len(initial) != len(set(initial)) or set(initial) & set(selected)
                or any(k in entry for k in ('link', 'ini_keys', 'toml_initial_keys', 'dms_window_rules', 'dms_layout_state', 'repository_template'))):
            raise ValueError('JSON initial keys require distinct keys outside the managed JSON selection')
    policy = entry.get('install_policy', 'replace')
    if policy not in ('replace', 'create-only', 'toml-fragment'):
        raise ValueError('Unknown HOME install policy: ' + str(policy))
    if policy == 'toml-fragment':
        from . import toml_fragment
        if (not entry.get('source') or any(key in entry for key in ('link', 'json_keys', 'json_initial_keys',
                'ini_keys', 'dms_window_rules', 'dms_layout_state', 'repository_template', 'application_writer'))):
            raise ValueError('TOML fragment requires an exclusive partial-file format')
        toml_fragment.initial_paths(entry.get('toml_initial_keys', []))
    elif 'toml_initial_keys' in entry:
        raise ValueError('Initial TOML metadata requires toml-fragment installation policy')
    formats = ('dms_window_rules', 'dms_layout_state')
    for name in formats:
        if name in entry and (entry[name] is not True or policy != 'replace'
                or any(key in entry for key in ('link', 'json_keys', 'ini_keys', 'repository_template', 'application_writer'))
                or any(other in entry for other in formats if other != name)):
            raise ValueError('DMS fragments require an exclusive persistent-input format')
    if policy == 'create-only':
        if (entry.get('capture') is not False or not isinstance(entry.get('application_writer'), str)
                or not entry['application_writer'].strip() or not entry.get('source')
                or any(key in entry for key in ('link', 'json_keys', 'ini_keys', *formats, 'repository_template', 'preserve_external'))):
            raise ValueError('Create-only requires a non-capturable full-file seed and an application writer')
    elif 'application_writer' in entry:
        raise ValueError('Application writer requires create-only installation')
    return policy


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
    home_install_policy(entry)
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
