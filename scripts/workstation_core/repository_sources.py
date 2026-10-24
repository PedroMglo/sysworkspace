"""Component-local repository seeds; selected groups alone add their public keys."""
from pathlib import Path

from . import repository_bootstrap
from .sources import package_directories, regular_source


def source(root, relative, filename):
    if (not isinstance(relative, str) or not relative or len(relative) > 1024
            or Path(relative).is_absolute() or str(Path(relative)) != relative
            or '..' in Path(relative).parts or Path(relative).parts[0] not in ('domains', 'packages')
            or Path(relative).name != filename):
        raise ValueError('Invalid component repository source path')
    path = regular_source(root, relative)
    if path.stat().st_size > repository_bootstrap.LIMIT:
        raise ValueError('Component repository source exceeds the bootstrap bound')
    return path


def declarations(root, manifest):
    """Validate all bindings offline; no target reads, key import or native calls."""
    values = manifest.get('repository_sources', {})
    if not isinstance(values, dict) or len(values) > 64:
        raise ValueError('Invalid component repository declarations')
    if not values:
        return {}
    if not isinstance(manifest.get('grupos'), dict):
        raise ValueError('Component repositories require package groups')
    directories = package_directories(root, manifest)
    result, shared_keys = {}, {}
    for name, spec in values.items():
        if (not isinstance(name, str) or not repository_bootstrap.TARGET.fullmatch('/etc/yum.repos.d/' + name)
                or not isinstance(spec, dict) or set(spec) != {'source', 'keys'}
                or not isinstance(spec['keys'], dict) or len(spec['keys']) > 8):
            raise ValueError('Invalid component repository declaration')
        if any((directories[kind] / name).exists() or (directories[kind] / name).is_symlink()
               for kind in ('repositories', 'optional_repositories')):
            raise ValueError('Component repository conflicts with a directory-based source')
        path = source(root, spec['source'], name)
        groups = []
        for group, group_spec in manifest['grupos'].items():
            if not isinstance(group, str) or not isinstance(group_spec, dict):
                raise ValueError('Invalid component repository package group')
            references = group_spec.get('repos', [])
            if not isinstance(references, list) or any(not isinstance(r, str) for r in references):
                raise ValueError('Repository group references must be filenames')
            if name in references:
                groups.append(group)
        if not groups:
            raise ValueError('Component repository must belong to an explicit package group')
        keys = {}
        for filename, relative in spec['keys'].items():
            if not isinstance(filename, str) or not repository_bootstrap.KEY_NAME.fullmatch(filename):
                raise ValueError('Invalid component public key filename')
            if (directories['keys'] / filename).exists() or (directories['keys'] / filename).is_symlink():
                raise ValueError('Component public key conflicts with an always-selected source')
            key = source(root, relative, filename)
            if filename in shared_keys and shared_keys[filename] != key:
                raise ValueError('Multiple component sources target the same public key')
            shared_keys[filename] = key
            keys[filename] = key
        result[name] = dict(source=path, keys=keys, groups=groups)
    return result
