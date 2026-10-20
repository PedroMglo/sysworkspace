"""Additional host domains; retain selected policy values and metadata, never secrets."""
import json
from pathlib import Path
import re


def kernel_policy():
    allowed = {'quiet', 'rhgb', 'selinux', 'enforcing', 'audit', 'mitigations', 'lockdown',
               'nvidia_drm.modeset', 'nvidia_drm.fbdev', 'iommu', 'amd_iommu', 'intel_iommu'}
    result = {}
    for token in Path('/proc/cmdline').read_text().split():
        key, _, value = token.partition('=')
        if key in allowed and re.fullmatch(r'[A-Za-z0-9,_.-]*', value):
            result[key] = value or True
    return dict(efi=Path('/sys/firmware/efi').is_dir(), selected_arguments=result,
                note='Root devices, UUIDs, paths, unrecognized arguments and credentials excluded')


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
