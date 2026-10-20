"""Resolve reviewed repository sources independently of Linux deployment paths."""
import manage


def system_source(root, entry):
    relative = entry.get('source', 'system/root' + entry['path'])
    path = manage.safe_path(root, relative)
    if not path.is_file() or path.is_symlink():
        raise ValueError('System source must be a regular file: ' + relative)
    return path
