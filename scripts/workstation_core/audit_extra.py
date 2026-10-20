"""Additional host domains; retain selected policy values and metadata, never secrets."""
import json
from pathlib import Path
import re

from . import boot_policy


def kernel_policy():
    data = boot_policy.collect()
    current = data['sources']['runtime']
    if not current['available'] or not current['exists']:
        raise ValueError('Runtime boot metadata unavailable')
    occurrences = current['data']['selected_arguments']
    return dict(efi=data['efi']['present'], selected_arguments={k: v[-1] for k, v in occurrences.items()},
                argument_occurrences=occurrences, sources=data['sources'],
                complete_in_supported_scope=data['complete_in_supported_scope'],
                note='selected_arguments preserves the legacy last-token projection; occurrences do not resolve kernel semantics. Root devices, UUIDs, paths and credentials excluded')


def mounts(command, persistent=False):
    rows = json.loads(command(['findmnt', *(['--fstab'] if persistent else []), '--json',
                               '--output', 'TARGET,FSTYPE,OPTIONS']))
    allowed = {'rw', 'ro', 'nodev', 'nosuid', 'noexec', 'relatime', 'noatime', 'lazytime',
               'discard', 'autodefrag', 'nofail', 'noauto', 'user', 'users', '_netdev'}
    result = []
    def visit(entries):
        for entry in entries:
            options = entry.get('options') or ''
            result.append(dict(target=entry.get('target'), fstype=entry.get('fstype'),
                               selected_options=sorted(set(options.split(',')) & allowed)))
            visit(entry.get('children', []))
    visit(rows.get('filesystems', []))
    return result


def ssh_policy(command):
    allowed = {'permitrootlogin', 'passwordauthentication', 'pubkeyauthentication',
               'kbdinteractiveauthentication', 'maxauthtries', 'x11forwarding',
               'allowtcpforwarding', 'usepam', 'strictmodes', 'port', 'addressfamily'}
    result = {}
    for line in command(['sshd', '-T']).splitlines():
        key, _, value = line.partition(' ')
        if key in allowed and re.fullmatch(r'[A-Za-z0-9-]+', value):
            result[key] = value
    return result


def probes(home, command, names, directories, metadata):
    paths = ['/etc/sysctl.d', '/etc/modprobe.d', '/etc/modules-load.d', '/etc/dracut.conf.d',
             '/etc/systemd/system', '/etc/systemd/user', '/etc/NetworkManager/conf.d',
             '/etc/sudoers.d', '/etc/ssh/sshd_config.d', '/etc/security/limits.d']
    return {
        'boot_policy': ('OBSERVED', kernel_policy),
        'boot_files': ('OBSERVED', lambda: directories([Path('/boot/loader/entries'), Path('/etc/kernel')])),
        'mounts_runtime': ('DYNAMIC', lambda: mounts(command)),
        'mounts_persistent': ('OBSERVED', lambda: mounts(command, True)),
        'ssh_policy': ('SENSITIVE', lambda: ssh_policy(command)),
        'dns_servers': ('DYNAMIC', lambda: command(['resolvectl', 'dns']).splitlines()),
        'firewall_persistent_zones': ('OBSERVED', lambda: command(['firewall-cmd', '--permanent', '--get-zones']).split()),
        'host_configuration_names': ('OBSERVED', lambda: directories([Path(p) for p in paths])),
        'runtime_configuration_names': ('EXTERNAL', lambda: directories([Path('/etc/containers'),
            Path('/etc/docker'), Path('/etc/libvirt'), home / '.config/containers'])),
        'update_policy_metadata': ('OBSERVED', lambda: metadata([Path('/etc/dnf/automatic.conf'),
            Path('/etc/dnf/dnf.conf'), Path('/etc/PackageKit/PackageKit.conf')])),
    }
