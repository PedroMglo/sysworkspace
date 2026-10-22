"""Synthetic veth traffic inside the identity-checked VM, never the host network."""
import ipaddress
import json
from pathlib import Path
import select
import subprocess

import vm_guest as guest

SERVER = '''import json,selectors,socket,sys
selector=selectors.DefaultSelector()
for address in json.loads(sys.argv[1]):
    family=socket.AF_INET6 if ":" in address else socket.AF_INET
    for protocol,port in ((socket.SOCK_STREAM,8767),(socket.SOCK_DGRAM,8767),(socket.SOCK_STREAM,22000)):
        listener=socket.socket(family,protocol)
        listener.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        if family==socket.AF_INET6:
            listener.setsockopt(socket.IPPROTO_IPV6,socket.IPV6_V6ONLY,1)
        listener.bind((address,port))
        if protocol==socket.SOCK_STREAM:
            listener.listen(16)
        listener.setblocking(False)
        selector.register(listener,selectors.EVENT_READ,protocol)
print("READY",flush=True)
while True:
    for event,_ in selector.select(1):
        if event.data==socket.SOCK_STREAM:
            connection,_=event.fileobj.accept()
            connection.close()
        else:
            message,peer=event.fileobj.recvfrom(128)
            event.fileobj.sendto(message,peer)
'''
CLIENT = '''import json,socket,sys
protocol,address,port=sys.argv[1:]
kind=socket.SOCK_DGRAM if protocol=="udp" else socket.SOCK_STREAM
family=socket.AF_INET6 if ":" in address else socket.AF_INET
with socket.socket(family,kind) as client:
    client.settimeout(1)
    accepted=False
    try:
        client.connect((address,int(port)))
        if kind==socket.SOCK_DGRAM:
            client.send(b"sysworkspace-fixture")
            accepted=client.recv(128)==b"sysworkspace-fixture"
        else:
            accepted=True
    except OSError:
        pass
print(json.dumps(accepted))
'''


def fixture_network(desired):
    """The reviewed LAN comes from the XML-derived verifier, not another policy."""
    sources = {token.split('=', 1)[1] for rule in desired['rich rules']
               if 'source' in rule and 'name=ssh' in rule and 'family=ipv4' in rule and 'accept' in rule
               for token in rule if token.startswith('address=')}
    if len(sources) != 1:
        raise ValueError('Traffic fixture requires one explicit IPv4 SSH LAN')
    network = ipaddress.ip_network(sources.pop())
    if network.version != 4 or not 16 <= network.prefixlen <= 28 or not network.is_private:
        raise ValueError('Traffic fixture requires a bounded private IPv4 LAN')
    external = ipaddress.ip_network('198.18.0.0/24')
    if network.overlaps(external) or network.overlaps(ipaddress.ip_network('100.64.0.0/24')):
        raise ValueError('Traffic fixture networks overlap')
    return network


def exercise(run_id, desired):
    guest.guard(run_id, root_phase=True)
    network = fixture_network(desired)
    rows = [dict(name='lan', interface='swlan0', network=network),
            dict(name='external', interface='swext0', network=ipaddress.ip_network('198.18.0.0/24')),
            dict(name='tailscale', interface='tailscale0', network=ipaddress.ip_network('100.64.0.0/24'))]
    links = {r['ifname'] for r in json.loads(guest.execute(['ip', '-j', 'link', 'show']))}
    if any(row['interface'] in links for row in rows):
        raise ValueError('Traffic fixtures require absent interfaces, including synthetic tailscale0')
    namespaces, interfaces, server = [], [], None
    def firewall(*args):
        return guest.execute(['firewall-cmd', *args])
    def probe(row, family, protocol, port):
        address = row['v6'] if family == 6 else row['v4']
        value = json.loads(guest.execute(['ip', 'netns', 'exec', row['namespace'],
                           '/usr/bin/python3', '-I', '-c', CLIENT, protocol, address, str(port)]))
        if type(value) is not bool:
            raise ValueError('Unexpected synthetic client result')
        return value
    def controls():
        for row in rows:
            firewall('--zone=public', '--change-interface=' + row['interface'])
        for row in rows:
            for family in (4, 6):
                for protocol, port in (('tcp', 8767), ('udp', 8767), ('tcp', 22000), ('tcp', 22)):
                    assert probe(row, family, protocol, port), 'Positive traffic control failed'
    try:
        for index, row in enumerate(rows, 1):
            namespace = 'sw-fw-' + run_id[:10] + '-' + row['name']
            if (Path('/run/netns') / namespace).exists():
                raise ValueError('Fresh firewall fixture namespaces required')
            guest.execute(['ip', 'netns', 'add', namespace])
            namespaces.append(namespace)
            guest.execute(['ip', 'link', 'add', row['interface'], 'type', 'veth', 'peer', 'name', 'peer0', 'netns', namespace])
            interfaces.append(row['interface'])
            row.update(namespace=namespace, v4=str(row['network'].network_address + 1),
                       v6='2001:db8:' + str(index) + '::1')
            guest.execute(['ip', 'addr', 'add', row['v4'] + '/' + str(row['network'].prefixlen), 'dev', row['interface']])
            guest.execute(['ip', '-6', 'addr', 'add', row['v6'] + '/64', 'dev', row['interface'], 'nodad'])
            guest.execute(['ip', 'link', 'set', row['interface'], 'up'])
            prefix = ['ip', '-n', namespace]
            guest.execute([*prefix, 'link', 'set', 'lo', 'up'])
            guest.execute([*prefix, 'addr', 'add', str(row['network'].network_address + 2) + '/' + str(row['network'].prefixlen), 'dev', 'peer0'])
            guest.execute([*prefix, '-6', 'addr', 'add', '2001:db8:' + str(index) + '::2/64', 'dev', 'peer0', 'nodad'])
            guest.execute([*prefix, 'link', 'set', 'peer0', 'up'])
        addresses = [row[key] for row in rows for key in ('v4', 'v6')]
        server = subprocess.Popen(['/usr/bin/python3', '-I', '-c', SERVER, json.dumps(addresses)],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        ready, _, _ = select.select([server.stdout], [], [], 10)
        if not ready or server.stdout.readline().strip() != 'READY':
            raise ValueError('Synthetic test listeners unavailable')
        for port in ('8767/tcp', '8767/udp', '22000/tcp'):
            firewall('--zone=public', '--add-port=' + port)
        controls()
        for row in rows:
            firewall('--zone=' + ('tailscale' if row['name'] == 'tailscale' else 'FedoraWorkstation'),
                     '--change-interface=' + row['interface'])
        for row in rows:
            for family in (4, 6):
                for protocol in ('tcp', 'udp'):
                    assert not probe(row, family, protocol, 8767), 'Declared rejection did not block traffic'
                assert probe(row, family, 'tcp', 22000) == (row['name'] == 'lan' and family == 4), 'LAN service scope mismatch'
                ssh_expected = row['name'] == 'tailscale' or (row['name'] == 'lan' and family == 4)
                assert probe(row, family, 'tcp', 22) == ssh_expected, 'SSH source or zone scope mismatch'
        controls()  # The same listeners and paths still work outside the selected zones.
    finally:
        if server is not None:
            if server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait(timeout=5)
            server.stdout.close()
            server.stderr.close()
        for namespace in reversed(namespaces):
            guest.execute(['ip', 'netns', 'del', namespace])
        for interface in reversed(interfaces):
            # Deleting a namespace normally removes its paired root veth too.
            current = {r['ifname'] for r in json.loads(guest.execute(['ip', '-j', 'link', 'show']))}
            if interface in current:
                guest.execute(['ip', 'link', 'del', interface])
        firewall('--reload')  # Discard only this guest's runtime assignments/ports.
    assert not any((Path('/run/netns') / name).exists() for name in namespaces)
    return dict(ipv4_and_ipv6_tcp_udp_8767_blocked=True, lan_ipv4_ssh_and_syncthing_tcp_allowed=True,
                other_syncthing_tcp_sources_blocked=True, untrusted_and_lan_ipv6_ssh_blocked=True,
                synthetic_tailscale_ssh_allowed=True,
                positive_controls_before_and_after=True, synthetic_veth_namespaces_removed=True,
                runtime_fixture_ports_and_assignments_discarded=True,
                real_tailscale_proton_kill_switch_dns_or_workloads_tested=False)
