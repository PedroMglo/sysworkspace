"""Exercise the real routing helper only in a dummy-only namespace of the test VM."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_guest as guest
import vm_routing_traffic as traffic


def policy(root):
    sys.path.insert(0, str(root / 'scripts'))
    from workstation_core import network_checks as checks
    from workstation_core.sources import system_source
    manifest = json.loads((root / 'manifests/system.json').read_text())
    entries = [row for row in manifest['files'] if row['path'] == checks.ROUTING]
    if (len(entries) != 1 or entries[0]['group'] != 'network'
            or entries[0].get('owner', 'root:root') != 'root:root' or int(entries[0]['mode'], 8) != 0o755):
        raise ValueError('Routing VM accepts only the reviewed helper and its deployment metadata')
    resource, = checks.definitions(root, dict(files=entries))
    return checks, resource, system_source(root, entries[0])


def canonical(text):
    return sorted(json.dumps(row, sort_keys=True) for row in json.loads(text))


def exercise(run_id):
    checks, resource, source = policy(guest.ROOT)
    module = checks.rede(guest.ROOT)
    namespace = 'sysworkspace-routing-' + run_id[:12]
    if (Path('/run/netns') / namespace).exists():
        raise ValueError('A fresh routing namespace is required')
    baseline = canonical(guest.execute(['ip', '-4', '-j', 'rule', 'show']))
    baseline6 = canonical(guest.execute(['ip', '-6', '-j', 'rule', 'show']))
    prefix = ['ip', 'netns', 'exec', namespace]
    def inside(argv):
        return guest.execute([*prefix, *argv])
    def ip(*args):
        return inside(['/usr/sbin/ip', *args])
    def observe():
        return checks.observe(resource, guest.ROOT, inside)
    def decisions():
        result = checks.route_decisions(guest.ROOT, inside)
        return result, {row['probe']: row for row in result['probes']}
    def helper(action):
        return inside(['/usr/bin/bash', str(source), action])
    def egress(destination='203.0.113.42', marked=True):
        rows = json.loads(ip('-4', '-j', 'route', 'get', destination,
                             *(['mark', module.TS_FWMARK] if marked else [])))
        assert len(rows) == 1
        return rows[0]['dev']
    guest.execute(['ip', 'netns', 'add', namespace])
    try:
        ip('link', 'set', 'lo', 'up')
        for device, address in (('lan0', '198.18.0.1/24'), ('wan0', '192.0.2.2/24'),
                                ('ks0', '198.19.0.1/32'), ('vpn0', '198.19.1.1/32')):
            ip('link', 'add', device, 'type', 'dummy')
            ip('link', 'set', device, 'up')
            ip('addr', 'add', address, 'dev', device)
        ip('-4', 'route', 'add', 'default', 'via', '192.0.2.1', 'dev', 'wan0', 'metric', '100')
        ip('-4', 'route', 'add', 'default', 'dev', 'ks0', 'metric', '50')
        ip('-4', 'route', 'add', 'table', module.PROTON_TABLE, 'default', 'dev', 'vpn0')
        # IPv6 is an external-policy fixture. The deployed helper remains IPv4-only.
        for device, address in (('wan0', '2001:db8:1::1/64'), ('vpn0', '2001:db8:2::1/64'),
                                ('ks0', '2001:db8:3::1/64')):
            ip('-6', 'addr', 'add', address, 'dev', device, 'nodad')
        ip('-6', 'route', 'add', 'default', 'dev', 'wan0', 'metric', '100')
        ip('-6', 'route', 'add', 'default', 'dev', 'ks0', 'metric', '50')
        original_rules6 = canonical(ip('-6', '-j', 'rule', 'show'))
        original_routes6 = canonical(ip('-6', '-j', 'route', 'show', 'table', 'all'))
        # External policy fixtures, not deployed/adopted Proton/Tailscale settings.
        ip('-4', 'rule', 'add', 'priority', '5210', 'fwmark', module.TS_MARK, 'lookup', 'main')
        ip('-4', 'rule', 'add', 'priority', '32764', 'lookup', 'main', 'suppress_prefixlength', '0')
        ip('-4', 'rule', 'add', 'priority', '32765', 'not', 'fwmark', hex(int(module.PROTON_TABLE)),
           'lookup', module.PROTON_TABLE)
        original_rules = canonical(ip('-4', '-j', 'rule', 'show'))
        original_routes = canonical(ip('-4', '-j', 'route', 'show', 'table', 'all'))
        assert observe()['status'] == 'drift' and egress() == 'ks0'
        # Both real callers acquire the helper's existing flock. Reap our children
        # before deleting this namespace, including on failures/timeouts.
        children = []
        try:
            for _ in range(2):
                children.append(subprocess.Popen([*prefix, '/usr/bin/bash', str(source), 'apply'],
                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
            for child in children:
                _, error = child.communicate(timeout=20)
                if child.returncode:
                    raise ValueError('Concurrent helper failed in disposable namespace: ' + error[-1000:])
        finally:
            for child in children:
                if child.poll() is None:
                    child.kill()
                child.wait(timeout=10)
        assert observe()['status'] == 'ok' and observe()['current']['owned_rules'] == 2
        helper('apply')
        assert observe()['current']['owned_rules'] == 2
        view, probes = decisions()
        assert view['complete_in_supported_scope']
        assert all(row['data']['device_metadata']['kind'] == 'dummy' for row in probes.values())
        assert probes['v4']['data']['device'] == probes['ts4']['data']['device'] == 'vpn0'
        assert probes['v6']['data']['device'] == probes['ts6']['data']['device'] == 'ks0'
        assert canonical(ip('-6', '-j', 'rule', 'show')) == original_rules6
        assert canonical(ip('-6', '-j', 'route', 'show', 'table', 'all')) == original_routes6
        # A separate synthetic IPv6 policy must be observed, never inferred from IPv4.
        ip('-6', 'route', 'add', 'table', module.PROTON_TABLE, 'default', 'dev', 'vpn0')
        ip('-6', 'rule', 'add', 'priority', '5000', 'fwmark', module.TS_MARK, 'lookup', module.PROTON_TABLE)
        view, probes = decisions()
        assert view['complete_in_supported_scope']
        assert probes['v6']['data']['device'] == 'ks0' and probes['ts6']['data']['device'] == 'vpn0'
        ip('-6', 'rule', 'del', 'priority', '5000', 'fwmark', module.TS_MARK, 'lookup', module.PROTON_TABLE)
        ip('-6', 'route', 'del', 'table', module.PROTON_TABLE, 'default', 'dev', 'vpn0')
        ip('-6', 'route', 'del', 'default', 'dev', 'ks0', 'metric', '50')
        _, probes = decisions()
        assert probes['v6']['data']['device'] == probes['ts6']['data']['device'] == 'wan0'
        ip('-6', 'route', 'del', 'default', 'dev', 'wan0', 'metric', '100')
        view, probes = decisions()
        assert not view['complete_in_supported_scope']
        assert not probes['v6']['available'] and not probes['ts6']['available']
        assert probes['v4']['available'] and probes['ts4']['available']
        ip('-6', 'route', 'add', 'default', 'dev', 'ks0', 'metric', '50')
        ip('-6', 'route', 'add', 'default', 'dev', 'wan0', 'metric', '100')
        assert canonical(ip('-6', '-j', 'rule', 'show')) == original_rules6
        assert canonical(ip('-6', '-j', 'route', 'show', 'table', 'all')) == original_routes6
        assert egress('198.18.0.42') == 'lan0' and egress() == 'vpn0'
        assert egress(marked=False) == 'vpn0'
        assert canonical(ip('-4', '-j', 'route', 'show', 'table', 'all')) == original_routes
        assert canonical(ip('-6', '-j', 'rule', 'show')) == original_rules6
        assert canonical(ip('-6', '-j', 'route', 'show', 'table', 'all')) == original_routes6

        intermediate = str(min(row['priority'] for row in resource['desired']) + 1)
        ip('-4', 'rule', 'add', 'priority', intermediate, 'fwmark', module.TS_MARK, 'lookup', 'main')
        assert observe()['status'] == 'drift' and egress() == 'ks0'
        helper('apply')  # installer preserves foreign rules; the verifier still reports conflict
        assert observe()['status'] == 'drift'
        ip('-4', 'rule', 'del', 'priority', intermediate, 'fwmark', module.TS_MARK, 'lookup', 'main')
        assert observe()['status'] == 'ok' and egress() == 'vpn0'

        ip('-4', 'rule', 'add', 'priority', '0', 'lookup', 'main')
        assert observe()['status'] == 'drift' and egress() == 'ks0'
        ip('-4', 'rule', 'del', 'priority', '0', 'lookup', 'main')
        second = str(max(row['priority'] for row in resource['desired']))
        ip('-4', 'rule', 'del', 'priority', second, 'fwmark', module.TS_MARK, 'lookup', module.PROTON_TABLE)
        ip('-4', 'rule', 'add', 'priority', second, 'fwmark', module.TS_MARK,
           'lookup', module.PROTON_TABLE, 'ipproto', 'tcp')
        assert observe()['status'] == 'drift'
        ip('-4', 'rule', 'del', 'priority', second, 'fwmark', module.TS_MARK,
           'lookup', module.PROTON_TABLE, 'ipproto', 'tcp')
        helper('apply')
        assert observe()['status'] == 'ok'

        ip('-4', 'route', 'del', 'table', module.PROTON_TABLE, 'default', 'dev', 'vpn0')
        assert egress() == 'ks0'  # only the synthetic permanent-kill-switch default remains
        ip('-4', 'route', 'del', 'default', 'dev', 'ks0', 'metric', '50')
        assert egress() == 'wan0' and observe()['status'] == 'ok'
        # Negative control: owned rules alone cannot prove the external kill switch.
        ip('-4', 'route', 'add', 'default', 'dev', 'ks0', 'metric', '50')
        ip('-4', 'route', 'add', 'table', module.PROTON_TABLE, 'default', 'dev', 'vpn0')
        assert egress() == 'vpn0'
        helper('remove')
        helper('remove')
        assert canonical(ip('-4', '-j', 'rule', 'show')) == original_rules
        assert canonical(ip('-4', '-j', 'route', 'show', 'table', 'all')) == original_routes
        assert canonical(ip('-6', '-j', 'rule', 'show')) == original_rules6
        assert canonical(ip('-6', '-j', 'route', 'show', 'table', 'all')) == original_routes6
    finally:
        guest.execute(['ip', 'netns', 'del', namespace])
    assert not (Path('/run/netns') / namespace).exists()
    assert canonical(guest.execute(['ip', '-4', '-j', 'rule', 'show'])) == baseline
    assert canonical(guest.execute(['ip', '-6', '-j', 'rule', 'show'])) == baseline6
    return dict(real_helper=True, concurrent_apply_idempotent=True, remove_idempotent=True,
        marked_lan_uses_main_specific_route=True, marked_internet_uses_proton_table=True,
        unmarked_internet_fixture_preserved=True, intermediate_conflict_detected=True,
        nonstandard_priority_zero_detected=True, unexpected_owned_selector_detected=True,
        installer_preserves_foreign_rules=True, simulated_vpn_loss_uses_dummy_kill_switch=True,
        negative_control_exposes_dependence_on_external_kill_switch=True,
        namespace_removed=True, original_namespace_rules_unchanged=True,
        ipv6_routing_observed_independently=True, ipv4_helper_preserves_ipv6_rules_and_routes=True,
        synthetic_marked_ipv6_policy_observed=True, synthetic_ipv6_fallback_observed=True,
        unavailable_ipv6_retains_ipv4_observations=True, device_kind_observed_without_owner_inference=True,
        host_configuration_changed=False, actual_vpn_firewall_dns_or_ipv6_proven=False)


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase in ('verify-root', 'traffic-root'))
    if phase == 'poweroff':
        guest.execute(['sudo', '-n', 'systemctl', 'poweroff', '--no-block'])
        return dict(phase=phase, requested=True)
    if phase == 'verify-root':
        return exercise(run_id)
    if phase == 'traffic-root':
        return traffic.exercise(run_id)
    result = json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, 'verify-root']))
    packets = json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, 'traffic-root']))
    return dict(phase=phase, synthetic_tcp_traffic=packets, **result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=('verify', 'verify-root', 'traffic-root', 'poweroff'))
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
