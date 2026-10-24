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
    text = command(['sshd', '-T'])
    if not isinstance(text, str) or len(text.encode()) > 1024 * 1024:
        raise ValueError('SSH diagnostic response unavailable or oversized')
    result = {}
    for line in text.splitlines():
        fields = line.split(None, 1)
        if not fields or fields[0] not in allowed:
            continue
        key = fields[0]
        # The published schema has one scalar per selected keyword. Multiple
        # Port directives are legitimate SSH, but require a reviewed list schema
        # instead of silently discarding all but the last value here.
        if key in result or len(fields) != 2 or not re.fullmatch(r'[A-Za-z0-9-]+', fields[1]):
            raise ValueError('SSH diagnostic has ambiguous or unsupported selected fields')
        result[key] = fields[1]
    if not result:
        raise ValueError('SSH diagnostic contains no supported selected fields')
    return result


def firewalld_configuration(command):
    """Read eight API-model scalars; never activate, authorize or configure a daemon."""
    service = 'org.fedoraproject.FirewallD1'
    prefix = ['busctl', '--auto-start=no', '--allow-interactive-authorization=no',
              '--timeout=5', '--json=short', 'call']
    allowed = {'DefaultZone': None, 'FirewallBackend': {'nftables', 'iptables'},
               'FlushAllOnReload': {'yes', 'no'}, 'CleanupOnExit': {'yes', 'no'},
               'IPv6_rpfilter2': {'strict', 'loose', 'strict-forward', 'loose-forward', 'no'},
               'StrictForwardPorts': {'yes', 'no'}, 'NftablesTableOwner': {'yes', 'no'},
               'LogDenied': {'all', 'unicast', 'broadcast', 'multicast', 'off'}}

    def scalar(argv, signature):
        text = command([*prefix, *argv])
        if not isinstance(text, str) or len(text.encode()) > 8192:
            raise ValueError('Unsupported firewalld response')
        value = json.loads(text)
        if (not isinstance(value, dict) or set(value) != {'type', 'data'}
                or value['type'] != signature or not isinstance(value['data'], list) or len(value['data']) != 1):
            raise ValueError('Unsupported firewalld response')
        return value['data'][0]

    def owner():
        value = scalar(['org.freedesktop.DBus', '/org/freedesktop/DBus',
                        'org.freedesktop.DBus', 'GetNameOwner', 's', service], 's')
        if not isinstance(value, str) or re.fullmatch(r':[0-9]{1,10}\.[0-9]{1,10}', value) is None:
            raise ValueError('Firewalld owner unavailable or unsupported')
        return value

    initial = owner()  # Without an existing owner, no property query or auto-start.
    properties = {}
    for key, values in allowed.items():
        row = dict(status='unknown', value=None)
        try:
            variant = scalar([initial, '/org/fedoraproject/FirewallD1/config',
                'org.freedesktop.DBus.Properties', 'Get', 'ss', service + '.config', key], 'v')
            if (not isinstance(variant, dict) or set(variant) != {'type', 'data'}
                    or variant['type'] != 's' or not isinstance(variant['data'], str)):
                raise ValueError('Unsupported property type')
            value = variant['data']
            if (values is not None and value not in values
                    or values is None and re.fullmatch(r'[A-Za-z0-9_-]{1,17}', value) is None):
                raise ValueError('Unsupported property value')
            row = dict(status='observed', value=value)
        except (OSError, ValueError, KeyError, TypeError):
            row['reason'] = 'Property unavailable or unsupported; no absence or default inferred'
        properties[key] = row
    try:
        stable = owner() == initial
    except (OSError, ValueError, KeyError, TypeError):
        stable = False
    if not stable:
        properties = {key: dict(status='unknown', value=None,
            reason='Daemon owner changed or could not be revalidated; previous values are not current proof')
            for key in properties}
    return dict(properties=properties, daemon_owner_stable=stable,
        complete_in_supported_scope=stable and all(row['status'] == 'observed' for row in properties.values()),
        scope='Eight selected firewalld API configuration-model scalars, not file contents or desired policy',
        limitations=['No private files, GetAll/getSettings, rules, sudo, mutation, interactive authorization or auto-start.',
                     'Sequential API values do not prove the current kernel/backend, disk persistence, overrides, VPN, DNS or traffic.',
                     'Completeness covers only these eight supported property reads from a consistent daemon owner.'])


def probes(home, command, names, directories, metadata):
    paths = ['/etc/sysctl.d', '/etc/modprobe.d', '/etc/modules-load.d', '/etc/dracut.conf.d',
             '/etc/systemd/system', '/etc/systemd/user', '/etc/NetworkManager/conf.d',
             '/etc/sudoers.d', '/etc/ssh/sshd_config.d', '/etc/security/limits.d']
    return {
        'firewalld_configuration': ('DYNAMIC', lambda: firewalld_configuration(command)),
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
