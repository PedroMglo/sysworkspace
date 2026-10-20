"""Bounded, read-only Fedora probes. No sudo, credential reads or workload execution."""
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import json
import os
from pathlib import Path
import platform
import stat
import subprocess

from . import audit_extra


def command(argv):
    try:
        result = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, timeout=12, env=dict(os.environ, LC_ALL='C', LANG='C'))
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(type(exc).__name__) from exc
    if result.returncode:
        # Diagnostics may contain authenticated URLs; never publish raw errors.
        raise ValueError('exit ' + str(result.returncode))
    return result.stdout


def names(path):
    # Keep the lexical path: resolving it would hide a redirected HOME or
    # .config. Walk from the root so we stop before inspecting descendants
    # of an external ancestor, even when the final directory does not exist.
    path = path.absolute()
    for component in (*reversed(path.parents), path):
        if component.is_symlink():
            return {'classification': 'EXTERNAL', 'entries': None}
    try:
        return {'entries': sorted(p.name for p in path.iterdir())}
    except FileNotFoundError:
        return {'entries': [], 'exists': False}


def metadata(paths):
    result = []
    for path in paths:
        try:
            info = path.lstat()
            result.append(dict(path=str(path), mode=oct(stat.S_IMODE(info.st_mode)),
                               uid=info.st_uid, gid=info.st_gid, symlink=path.is_symlink()))
        except FileNotFoundError:
            result.append(dict(path=str(path), exists=False))
        except PermissionError:
            result.append(dict(path=str(path), available=False))
    return result


def directories(paths):
    result = {}
    for path in paths:
        try:
            result[str(path)] = dict(available=True, **names(path))
        except OSError:
            result[str(path)] = dict(available=False, entries=None)
    return result


def units(user=False, timers=False):
    argv = ['systemctl', *(['--user'] if user else []), 'list-units', '--all',
            '--type=' + ('timer' if timers else 'service'), '--output=json', '--no-pager']
    return [{key: row.get(key) for key in ('unit', 'load', 'active', 'sub')}
            for row in json.loads(command(argv))]


def links():
    # No MAC, Wi-Fi SSID, machine name or peer identity is retained.
    return [{key: row.get(key) for key in ('ifname', 'operstate', 'link_type')}
            for row in json.loads(command(['ip', '-j', 'link', 'show']))]


def rules():
    return {family: [{key: row.get(key) for key in
                     ('priority', 'fwmark', 'fwmask', 'table', 'suppress_prefixlen')}
                    for row in json.loads(command(['ip', family, '-j', 'rule', 'show']))]
            for family in ('-4', '-6')}


def routes():
    result = {}
    for family in ('-4', '-6'):
        tables = {}
        for row in json.loads(command(['ip', family, '-j', 'route', 'show', 'table', 'all'])):
            key = str(row.get('table', 'main'))
            tables[key] = tables.get(key, 0) + 1
        result[family] = tables
    return result


def ports():
    # Summarize exposure without process arguments, peer addresses or workload data.
    rows = []
    for line in command(['ss', '-H', '-lntu']).splitlines():
        fields = line.split()
        if len(fields) < 5:
            raise ValueError('Unrecognized ss output')
        address, _, port = fields[4].rpartition(':')
        loopback = address.strip('[]') in ('127.0.0.1', '::1')
        rows.append(dict(protocol=fields[0], port=port, exposure='loopback' if loopback else 'non-loopback'))
    return sorted(rows, key=lambda r: (r['protocol'], r['port'], r['exposure']))


def accounts():
    # Local database only, without GECOS, home paths or password fields; no NSS queries.
    users = [dict(name=f[0], uid=int(f[2]), gid=int(f[3])) for line in
             Path('/etc/passwd').read_text().splitlines() if len(f := line.split(':')) == 7]
    groups = [dict(name=f[0], gid=int(f[2])) for line in
              Path('/etc/group').read_text().splitlines() if len(f := line.split(':')) == 4]
    return dict(users=users, groups=groups)


def storage():
    return json.loads(command(['lsblk', '--json', '--output', 'TYPE,FSTYPE,SIZE,RO,MOUNTPOINTS']))


def gpu():
    result = []
    for device in sorted(Path('/sys/bus/pci/devices').iterdir()):
        kind = (device / 'class').read_text().strip()
        if kind.startswith('0x03'):
            result.append(dict(vendor=(device / 'vendor').read_text().strip(), device_class=kind,
                               driver=(device / 'driver').resolve().name if (device / 'driver').is_symlink() else None))
    return result


def probes(home):
    """Fixed allowlist. Applications, containers, GPUs and privileged tools are never started."""
    return {
        **audit_extra.probes(home, command, names, directories, metadata),
        'kernel': ('OBSERVED', lambda: platform.release()),
        'secure_boot': ('OBSERVED', lambda: command(['mokutil', '--sb-state']).strip()),
        'selinux': ('OBSERVED', lambda: command(['getenforce']).strip()),
        'sysctl': ('DYNAMIC', lambda: command(['sysctl', 'vm.swappiness', 'vm.vfs_cache_pressure',
                                             'net.ipv4.ip_forward', 'kernel.unprivileged_bpf_disabled']).splitlines()),
        'system_services': ('DYNAMIC', units),
        'user_services': ('DYNAMIC', lambda: units(True)),
        'system_timers': ('DYNAMIC', lambda: units(timers=True)),
        'user_timers': ('DYNAMIC', lambda: units(True, True)),
        'accounts': ('OBSERVED', accounts),
        'auth_profile': ('SENSITIVE', lambda: command(['authselect', 'current']).strip()),
        'security_permissions': ('SENSITIVE', lambda: metadata([Path(p) for p in
            ('/etc/sudoers', '/etc/sudoers.d', '/etc/pam.d', '/etc/ssh/sshd_config', '/etc/u2f_mappings')]
            + [home / '.config/Yubico/u2f_keys'])),
        'pam_files': ('SENSITIVE', lambda: names(Path('/etc/pam.d'))),
        'polkit_files': ('OBSERVED', lambda: names(Path('/etc/polkit-1/rules.d'))),
        'environment_files': ('SENSITIVE', lambda: dict(system=names(Path('/etc/environment.d')),
            user=names(home / '.config/environment.d'), environment=metadata([Path('/etc/environment')]))),
        'rpm_repositories': ('OBSERVED', lambda: names(Path('/etc/yum.repos.d'))),
        'manual_binaries': ('UNMANAGED', lambda: {p: names(Path(p)) for p in ('/usr/local/bin', '/usr/local/sbin')}),
        'interfaces': ('DYNAMIC', links),
        'routing_rules': ('DYNAMIC', rules),
        'routing_tables': ('DYNAMIC', routes),
        'network_devices': ('DYNAMIC', lambda: command(['nmcli', '-t', '-f', 'DEVICE,TYPE,STATE', 'device']).splitlines()),
        'network_profiles': ('SENSITIVE', lambda: command(['nmcli', '-g', 'TYPE', 'connection', 'show']).splitlines()),
        'firewall_zones': ('DYNAMIC', lambda: command(['firewall-cmd', '--get-active-zones']).splitlines()),
        'nft_tables': ('DYNAMIC', lambda: command(['nft', '-j', 'list', 'tables'])),
        'dns_resolver': ('OBSERVED', lambda: str(Path('/etc/resolv.conf').resolve())),
        'listening_ports': ('DYNAMIC', ports),
        'container_integration': ('EXTERNAL', lambda: directories(
            [Path('/etc/containers/systemd'), home / '.config/containers/systemd', Path('/etc/docker'),
             Path('/etc/libvirt/qemu')])),
        'gpu_drivers': ('OBSERVED', gpu),
        'power': ('DYNAMIC', lambda: command(['powerprofilesctl', 'get']).strip()),
        'storage': ('OBSERVED', storage),
        'udev_rules': ('OBSERVED', lambda: names(Path('/etc/udev/rules.d'))),
        'autostart': ('OBSERVED', lambda: names(home / '.config/autostart')),
    }


def collect(home):
    def run(item):
        name, (classification, function) = item
        try:
            value = dict(available=True, data=function())
            if isinstance(value['data'], dict) and type(value['data'].get('complete_in_supported_scope')) is bool:
                value['complete_in_supported_scope'] = value['data']['complete_in_supported_scope']
        except (OSError, ValueError, KeyError, TypeError) as error:
            value = dict(available=False, data=None, error=type(error).__name__ + ': probe unavailable')
        return name, dict(classification=classification, **value)
    with ThreadPoolExecutor(max_workers=4) as pool:
        sections = dict(pool.map(run, probes(home).items()))
    return dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(),
                sections=sections, limitations=[
                    'No sudo; unavailable is not absent. No authenticated profiles, keys or environments read.',
                    'Container/VM internals, volumes, workload networks and project environments are excluded.',
                    'DNS addresses, peer identities, firewall rules and boot parameters require targeted review.',
                    'Runtime observations are not desired configuration or permanent drift.'])
