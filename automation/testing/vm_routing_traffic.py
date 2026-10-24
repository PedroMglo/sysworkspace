"""Marked TCP traffic among guest-only namespaces; no actual VPN or host network."""
import json
from pathlib import Path
import select
import subprocess

import vm_guest as guest

PORT = 48726
SERVER = '''import selectors,socket,sys
selector=selectors.DefaultSelector()
for family,address in ((socket.AF_INET,"0.0.0.0"),(socket.AF_INET6,"::")):
    listener=socket.socket(family,socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    if family==socket.AF_INET6:
        listener.setsockopt(socket.IPPROTO_IPV6,socket.IPV6_V6ONLY,1)
    listener.bind((address,int(sys.argv[2])))
    listener.listen(8)
    listener.setblocking(False)
    selector.register(listener,selectors.EVENT_READ)
print("READY",flush=True)
while True:
    for event,_ in selector.select(1):
        connection,_=event.fileobj.accept()
        with connection:
            connection.sendall(sys.argv[1].encode("ascii"))
'''
CLIENT = '''import json,socket,sys
address,port,mark=sys.argv[1:]
family=socket.AF_INET6 if ":" in address else socket.AF_INET
with socket.socket(family,socket.SOCK_STREAM) as client:
    client.settimeout(1)
    client.setsockopt(socket.SOL_SOCKET,socket.SO_MARK,int(mark,0))
    try:
        client.connect((address,int(port)))
        peer=client.recv(32).decode("ascii")
        result={"status":"connected","peer":peer}
    except TimeoutError:
        result={"status":"timeout"}
    except OSError:
        result={"status":"network-error"}
print(json.dumps(result))
'''


def response(text):
    """Only an explicit timeout is a sink proof; generic errors cannot pass."""
    value = json.loads(text)
    if value in ({'status': 'timeout'}, {'status': 'network-error'}):
        return value['status']
    if (isinstance(value, dict) and set(value) == {'status', 'peer'}
            and value['status'] == 'connected' and value['peer'] in ('lan', 'wan', 'vpn')):
        return value['peer']
    raise ValueError('Unexpected synthetic TCP response')


def stop(server):
    try:
        if server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)
    finally:
        server.stdout.close()
        server.stderr.close()


def cleanup(servers, namespaces):
    failures = 0
    for server in reversed(servers):
        try:
            stop(server)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            failures += 1
    for namespace in reversed(namespaces):
        try:
            guest.execute(['ip', 'netns', 'del', namespace])
        except (OSError, ValueError, subprocess.TimeoutExpired):
            failures += 1
    if failures:
        raise ValueError('Synthetic routing cleanup incomplete; disposable VM must be discarded')


def exercise(run_id):
    guest.guard(run_id, root_phase=True)
    # The same declaration/source parser as the routing-decision fixture owns
    # this mapping. Importing this module does not run its CLI or helper.
    import vm_network_routing as routing
    checks, resource, source = routing.policy(guest.ROOT)
    module = checks.rede(guest.ROOT)
    origin = 'sw-route-' + run_id[:12]
    names = [origin, *(origin + '-' + name for name in ('lan', 'wan', 'vpn'))]
    if any((Path('/run/netns') / name).exists() for name in names):
        raise ValueError('Fresh routing traffic namespaces required')
    before_links = routing.canonical(guest.execute(['ip', '-j', 'link', 'show']))
    before_rules = [routing.canonical(guest.execute(['ip', family, '-j', 'rule', 'show']))
                    for family in ('-4', '-6')]
    created, servers = [], []
    prefix = ['ip', 'netns', 'exec', origin]
    def inside(argv):
        return guest.execute([*prefix, *argv])
    def ip(*args):
        return inside(['/usr/sbin/ip', *args])
    def probe(address, marked=True):
        return response(inside(['/usr/bin/python3', '-I', '-c', CLIENT,
                                address, str(PORT), module.TS_FWMARK if marked else '0']))
    def helper(action):
        return inside(['/usr/bin/bash', str(source), action])
    try:
        for name in names:
            guest.execute(['ip', 'netns', 'add', name])
            created.append(name)
            guest.execute(['ip', '-n', name, 'link', 'set', 'lo', 'up'])
        for index, (name, local, peer) in enumerate((('lan', '198.18.0.1', '198.18.0.2'),
                ('wan', '192.0.2.2', '192.0.2.1'), ('vpn', '198.19.1.1', '198.19.1.2')), 1):
            namespace = origin + '-' + name
            ip('link', 'add', name + '0', 'type', 'veth', 'peer', 'name', 'peer0', 'netns', namespace)
            ip('addr', 'add', local + '/24', 'dev', name + '0')
            ip('-6', 'addr', 'add', '2001:db8:' + str(index) + '::1/64', 'dev', name + '0', 'nodad')
            ip('link', 'set', name + '0', 'up')
            for args in (('addr', 'add', peer + '/24', 'dev', 'peer0'),
                         ('-6', 'addr', 'add', '2001:db8:' + str(index) + '::2/64', 'dev', 'peer0', 'nodad'),
                         ('link', 'set', 'peer0', 'up')):
                guest.execute(['ip', '-n', namespace, *args])
            for address in (('198.18.0.42/32',) if name == 'lan' else
                            ('203.0.113.42/32', '2001:db8:ffff::42/128')):
                guest.execute(['ip', '-n', namespace, *(['-6'] if ':' in address else []),
                               'addr', 'add', address, 'dev', 'lo'])
            server = subprocess.Popen(['ip', 'netns', 'exec', namespace, '/usr/bin/python3', '-I',
                '-c', SERVER, name, str(PORT)], stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            servers.append(server)
            ready, _, _ = select.select([server.stdout], [], [], 10)
            if not ready or server.stdout.readline().strip() != 'READY':
                raise ValueError('Synthetic routing listener unavailable')
            assert probe(peer) == name, 'Each direct peer must work before testing policy'
        ip('link', 'add', 'ks0', 'type', 'dummy')
        ip('link', 'set', 'ks0', 'up')
        ip('addr', 'add', '198.19.0.1/32', 'dev', 'ks0')
        ip('-4', 'route', 'add', 'default', 'via', '192.0.2.1', 'dev', 'wan0', 'metric', '100')
        ip('-4', 'route', 'add', 'default', 'dev', 'ks0', 'metric', '50')
        ip('-4', 'route', 'add', 'table', module.PROTON_TABLE, 'default', 'via', '198.19.1.2', 'dev', 'vpn0')
        ip('-4', 'rule', 'add', 'priority', '5210', 'fwmark', module.TS_MARK, 'lookup', 'main')
        ip('-6', 'route', 'add', 'default', 'via', '2001:db8:2::2', 'dev', 'wan0')
        assert probe('203.0.113.42') == probe('203.0.113.42', False) == 'timeout'
        assert probe('2001:db8:ffff::42') == 'wan'
        helper('apply')
        assert checks.observe(resource, guest.ROOT, inside)['status'] == 'ok'
        assert probe('198.18.0.42') == 'lan'
        assert probe('203.0.113.42') == 'vpn'
        assert probe('203.0.113.42', False) == 'timeout'
        assert probe('2001:db8:ffff::42') == 'wan', 'IPv4 helper must not change IPv6 traffic'
        ip('-6', 'route', 'add', 'table', module.PROTON_TABLE, 'default', 'via', '2001:db8:3::2', 'dev', 'vpn0')
        ip('-6', 'rule', 'add', 'priority', '5000', 'fwmark', module.TS_MARK, 'lookup', module.PROTON_TABLE)
        assert probe('2001:db8:ffff::42') == 'vpn'
        assert probe('2001:db8:ffff::42', False) == 'wan'
        ip('-6', 'rule', 'del', 'priority', '5000', 'fwmark', module.TS_MARK, 'lookup', module.PROTON_TABLE)
        ip('-6', 'route', 'del', 'table', module.PROTON_TABLE, 'default', 'via', '2001:db8:3::2', 'dev', 'vpn0')
        assert probe('2001:db8:ffff::42') == 'wan'
        ip('-4', 'route', 'del', 'table', module.PROTON_TABLE, 'default', 'via', '198.19.1.2', 'dev', 'vpn0')
        assert probe('203.0.113.42') == 'timeout'
        assert probe('192.0.2.1') == 'wan', 'WAN positive control remains available during sink test'
        ip('-4', 'route', 'del', 'default', 'dev', 'ks0', 'metric', '50')
        assert checks.observe(resource, guest.ROOT, inside)['status'] == 'ok'
        assert probe('203.0.113.42') == 'wan', 'Owned rules alone cannot prove an external kill switch'
        ip('-4', 'route', 'add', 'default', 'dev', 'ks0', 'metric', '50')
        ip('-4', 'route', 'add', 'table', module.PROTON_TABLE, 'default', 'via', '198.19.1.2', 'dev', 'vpn0')
        assert probe('203.0.113.42') == 'vpn'
        helper('remove')
        helper('remove')
        assert probe('203.0.113.42') == 'timeout'
        assert probe('198.18.0.42') == 'lan' and probe('2001:db8:ffff::42') == 'wan'
    finally:
        cleanup(servers, created)
    assert not any((Path('/run/netns') / name).exists() for name in names)
    assert routing.canonical(guest.execute(['ip', '-j', 'link', 'show'])) == before_links
    assert [routing.canonical(guest.execute(['ip', family, '-j', 'rule', 'show']))
            for family in ('-4', '-6')] == before_rules
    return dict(marked_tcp_uses_lan_specific_route_and_vpn_table=True,
        unmarked_tcp_sink_preserved=True, route_loss_times_out_with_external_dummy=True,
        removing_external_dummy_allows_wan_negative_control=True,
        ipv4_helper_preserves_ipv6_tcp=True, independent_marked_ipv6_policy_observed=True,
        positive_controls_before_during_after=True, synthetic_servers_and_namespaces_removed=True,
        guest_root_links_and_rules_unchanged=True, actual_vpn_firewall_dns_or_host_network_proven=False)
