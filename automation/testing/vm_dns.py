"""Native resolved routing with two signed dnsmasq fixture peers in the guest only."""
import argparse
import ipaddress
import json
from pathlib import Path
import re
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_dns_packages as packages
import vm_guest as guest
import vm_routing_traffic as processes

NAMES = ('generic.sysworkspace.test', 'record.split.sysworkspace.test')
LINKS = ('swda0', 'swdb0')
ANSWERS = (('192.0.2.101', '2001:db8:100::1'), ('198.51.100.102', '2001:db8:200::2'))


def answer(text, name, kind):
    """Closed resource-record JSON, not a substring or a cached success message."""
    if name not in NAMES or kind not in ('A', 'AAAA'):
        raise ValueError('Only synthetic DNS names and address record types are permitted')
    value = json.loads(text)
    expected_key = dict(name=name, type=1 if kind == 'A' else 28, **{'class': 1})
    if (not isinstance(value, dict) or set(value) != {'key', 'address'}
            or value['key'] != expected_key
            or any(type(value['key'].get(k)) is not int for k in ('class', 'type'))):
        raise ValueError('Unexpected synthetic DNS record identity')
    raw = value['address']
    if isinstance(raw, list):
        if len(raw) != (4 if kind == 'A' else 16) or any(type(v) is not int or not 0 <= v <= 255 for v in raw):
            raise ValueError('Unexpected synthetic DNS address bytes')
        address = ipaddress.ip_address(bytes(raw))
    elif isinstance(raw, str):
        address = ipaddress.ip_address(raw)
    else:
        raise ValueError('Unexpected synthetic DNS address type')
    if address.version != (4 if kind == 'A' else 6) or str(address) not in {a[0 if kind == 'A' else 1] for a in ANSWERS}:
        raise ValueError('Unexpected synthetic DNS answer')
    return str(address)


def query(name, kind='A'):
    if name not in NAMES or kind not in ('A', 'AAAA'):
        raise ValueError('Only synthetic DNS queries are permitted')
    return answer(guest.execute(['/usr/bin/resolvectl', '--no-ask-password', '--no-pager',
        '--json=short', '--legend=no', '--protocol=dns', '--cache=no', '--stale-data=no',
        '--synthesize=no', '--validate=no', '--search=no', '--type=' + kind, 'query', name]), name, kind)


def server_command(namespace, index):
    if (type(index) is not int or index not in (0, 1)
            or not re.fullmatch('sw-dns-[a-f0-9]{12}-' + str(index), namespace)):
        raise ValueError('Unexpected DNS fixture server selection')
    suffix = str(index + 101)
    return ['ip', 'netns', 'exec', namespace, '/usr/sbin/dnsmasq', '--no-daemon',
        '--conf-file=/dev/null', '--no-hosts', '--no-resolv', '--bind-interfaces',
        '--pid-file', '--log-facility=-', '--listen-address=198.18.' + suffix + '.2,2001:db8:' + suffix + '::2',
        '--address=/sysworkspace.test/' + ANSWERS[index][0],
        '--address=/sysworkspace.test/' + ANSWERS[index][1]]


def cleanup(servers, configured, links, namespaces):
    failures = 0
    commands = ([['resolvectl', '--no-ask-password', 'revert', name] for name in reversed(configured)]
                + [['ip', 'link', 'del', name] for name in reversed(links)]
                + [['ip', 'netns', 'del', name] for name in reversed(namespaces)])
    for server in reversed(servers):
        try:
            processes.stop(server)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            failures += 1
    for command in commands:
        try:
            guest.execute(command)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            failures += 1
    if failures:
        raise ValueError('DNS fixture cleanup incomplete; discard the disposable guest')


def exercise(run_id):
    guest.guard(run_id, root_phase=True)
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    from workstation_core import network_checks
    module = network_checks.rede(guest.ROOT)
    guest.execute(['systemctl', 'is-active', 'systemd-resolved.service'])
    original_dns = module.dns_links()
    if original_dns is None or any(row['root_domain'] for row in original_dns):
        raise ValueError('DNS test requires available resolved metadata without pre-existing root domains')
    original_links = json.loads(guest.execute(['ip', '-j', 'link', 'show']))
    namespaces = ['sw-dns-' + run_id[:12] + '-' + str(i) for i in (0, 1)]
    if (any(row['ifname'] in LINKS for row in original_links)
            or any((Path('/run/netns') / name).exists() for name in namespaces)):
        raise ValueError('Fresh DNS fixture links and namespaces required')
    created, links, configured, servers = [], [], [], []
    def resolved(command, link, *values):
        return guest.execute(['resolvectl', '--no-ask-password', command, link, *values])
    def selected():
        rows = module.dns_links()
        if rows is None:
            raise ValueError('Native DNS selection metadata unavailable')
        return {row['dev'] for row in module.generic_dns_links(rows)}
    try:
        for index, (namespace, link) in enumerate(zip(namespaces, LINKS)):
            suffix = str(index + 101)
            guest.execute(['ip', 'netns', 'add', namespace])
            created.append(namespace)
            guest.execute(['ip', '-n', namespace, 'link', 'set', 'lo', 'up'])
            guest.execute(['ip', 'link', 'add', link, 'type', 'veth', 'peer', 'name', 'peer0', 'netns', namespace])
            links.append(link)
            for prefix, device, host in ((['ip'], link, '1'), (['ip', '-n', namespace], 'peer0', '2')):
                guest.execute([*prefix, 'addr', 'add', '198.18.' + suffix + '.' + host + '/30', 'dev', device])
                guest.execute([*prefix, '-6', 'addr', 'add', '2001:db8:' + suffix + '::' + host + '/64',
                               'dev', device, 'nodad'])
                guest.execute([*prefix, 'link', 'set', device, 'up'])
            server = subprocess.Popen(server_command(namespace, index), stdin=subprocess.DEVNULL,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            servers.append(server)
            deadline = time.monotonic() + 5
            while True:
                if server.poll() is not None:
                    raise ValueError('Synthetic DNS server stopped before readiness')
                listeners = guest.execute(['ip', 'netns', 'exec', namespace, 'ss', '-H', '-lnt', 'sport = :53'])
                if listeners.strip():
                    break
                if time.monotonic() >= deadline:
                    raise ValueError('Synthetic DNS server readiness timed out')
                time.sleep(0.1)
            configured.append(link)
            resolved('dns', link, '198.18.' + suffix + '.2')
            for command in ('llmnr', 'mdns', 'dnssec', 'dnsovertls'):
                resolved(command, link, 'no')
            resolved('default-route', link, 'no' if index == 0 else 'yes')
        resolved('domain', LINKS[0], '~.')
        assert selected() == {LINKS[0]}, 'Root domain must win over DefaultRoute scopes'
        assert query(NAMES[0]) == query(NAMES[1]) == ANSWERS[0][0]
        resolved('domain', LINKS[1], '~split.sysworkspace.test')
        assert selected() == {LINKS[0]}, 'Generic selection excludes the more-specific scope'
        assert query(NAMES[0]) == ANSWERS[0][0] and query(NAMES[1]) == ANSWERS[1][0]
        assert query(NAMES[1], 'AAAA') == ANSWERS[1][1]
        resolved('dns', LINKS[1], '2001:db8:102::2')
        # Remove the peer's IPv4 address as an independent transport control;
        # success cannot rely only on the resolver's reported server selection.
        guest.execute(['ip', '-n', namespaces[1], 'addr', 'del', '198.18.102.2/30', 'dev', 'peer0'])
        peer_addresses = json.loads(guest.execute(['ip', '-n', namespaces[1], '-j', 'addr', 'show', 'dev', 'peer0']))
        assert len(peer_addresses) == 1 and not any(
            row['family'] == 'inet' for row in peer_addresses[0]['addr_info']), 'IPv4 peer address must be absent'
        assert query(NAMES[1]) == ANSWERS[1][0], 'Split DNS must also work over IPv6-only server transport'
        resolved('domain', LINKS[1], '~.')
        assert selected() == set(LINKS), 'Equal root matches must remain parallel candidates'
        assert query(NAMES[0]) in {a[0] for a in ANSWERS}
        resolved('domain', LINKS[0], '')
        assert selected() == {LINKS[1]} and query(NAMES[0]) == ANSWERS[1][0]
        resolved('domain', LINKS[0], '~.')
        resolved('domain', LINKS[1], '~split.sysworkspace.test')
        assert selected() == {LINKS[0]} and query(NAMES[0]) == ANSWERS[0][0]
    finally:
        cleanup(servers, configured, links, created)
    assert not any((Path('/run/netns') / name).exists() for name in namespaces)
    assert json.loads(guest.execute(['ip', '-j', 'link', 'show'])) == original_links
    assert module.dns_links() == original_dns
    return dict(root_domain_wins_over_default_route=True, split_domain_uses_more_specific_server=True,
        a_and_aaaa_answers_verified=True, ipv6_only_dns_transport_verified=True,
        ipv4_peer_address_removed_for_ipv6_transport_control=True,
        equal_roots_remain_parallel_configuration_candidates=True, first_response_race_not_assigned_to_one_owner=True,
        removing_root_changes_native_answer=True, diagnostic_generic_selection_matches_native_scopes=True,
        fixture_servers_links_namespaces_removed=True, original_dns_and_links_restored=True,
        workstation_dns_or_vpn_leak_freedom_proven=False)


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase == 'verify-root')
    if phase == 'poweroff':
        guest.execute(['sudo', '-n', 'systemctl', 'poweroff', '--no-block'])
        return dict(phase=phase, requested=True)
    if phase == 'verify-root':
        recovery = None
        try:
            installed = packages.install(run_id)
            assert packages.install(run_id)['changed'] is False
            result = exercise(run_id)
        finally:
            if packages.JOURNAL.exists():
                recovery = packages.rollback(run_id)
        assert recovery and recovery['original_package_inventory_restored']
        return dict(phase=phase, prerequisite_packages=installed, package_recovery=recovery,
                    dns=result, selinux=guest.execute(['getenforce']).strip(), host_configuration_changed=False,
                    package_scriptlet_effects_fully_restored=False)
    result = json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, 'verify-root']))
    return dict(result, phase=phase)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=('verify', 'verify-root', 'poweroff'))
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
