"""Disposable test workspace with public /usr, no host HOME, sockets or network."""
from .paths import safe_path


def command(directory):
    if not directory.is_absolute():
        raise ValueError('Sandbox requires an absolute temporary directory')
    safe_path(directory, 'account')
    return ['/usr/bin/bwrap', '--unshare-all', '--new-session', '--die-with-parent', '--clearenv',
        '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin', '--symlink', 'usr/lib', '/lib',
        '--symlink', 'usr/lib64', '/lib64', '--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp',
        '--dir', '/etc', '--bind', str(directory), '/work', '--chdir', '/work',
        '--setenv', 'HOME', '/work/account', '--setenv', 'PATH', '/usr/bin',
        '--setenv', 'XDG_CONFIG_HOME', '/work/account/.config',
        '--setenv', 'XDG_CACHE_HOME', '/work/account/.cache',
        '--setenv', 'XDG_STATE_HOME', '/work/account/.local/state',
        '--setenv', 'XDG_RUNTIME_DIR', '/tmp/runtime']
