"""Integration fixture for the two GPU guards. Run inside a fresh user/net namespace."""

import argparse
from contextlib import ExitStack
from pathlib import Path
import os
import subprocess
import sys
import time


RULES = Path(__file__).resolve().parents[2] / "domains" / "networking" / "pdkp-gpu"
SERVER = """
import selectors, socket, sys
selector = selectors.DefaultSelector()
for port in sys.argv[1:]:
    listener = socket.create_server(("::", int(port)), family=socket.AF_INET6, dualstack_ipv6=True)
    selector.register(listener, selectors.EVENT_READ)
while True:
    for event, _ in selector.select():
        sock, _ = event.fileobj.accept()
        with sock:
            sock.settimeout(0.5)
            if sock.recv(4) == b"ping":
                sock.sendall(b"pong")
"""
CLIENT = """
import socket, sys
address, port, source = sys.argv[1:]
origin = None if source == "-" else (source, 0)
try:
    with socket.create_connection((address, int(port)), timeout=0.65, source_address=origin) as sock:
        sock.sendall(b"ping")
        sys.exit(0 if sock.recv(4) == b"pong" else 2)
except OSError:
    sys.exit(1)
"""


def command(*args, data=None):
    return subprocess.check_output(args, input=data, text=True, stderr=subprocess.PIPE, timeout=8)


def stop(process):
    process.terminate()
    process.wait(timeout=3)


def namespace(stack, ifname, router_ip, client_ip, gateway):
    owner = subprocess.Popen(("unshare", "--net", "--", "sleep", "180"))
    stack.callback(stop, owner)
    current = os.readlink("/proc/self/ns/net")
    for _ in range(50):
        if os.readlink(f"/proc/{owner.pid}/ns/net") != current:
            break
        time.sleep(0.025)
    else:
        raise RuntimeError("child network namespace did not start")
    enter = ("nsenter", "--net", "--target", str(owner.pid), "--")
    command("ip", "link", "add", ifname, "type", "veth", "peer", "name", "fixture-peer")
    command("ip", "link", "set", "fixture-peer", "netns", str(owner.pid))
    command("ip", "address", "add", router_ip, "dev", ifname)
    command("ip", "link", "set", ifname, "up")
    command(*enter, "ip", "address", "add", client_ip, "dev", "fixture-peer")
    command(*enter, "ip", "link", "set", "fixture-peer", "up")
    command(*enter, "ip", "link", "set", "lo", "up")
    command(*enter, "ip", "route", "add", "default", "via", gateway)
    return enter


def ipv6(prefix, ifname, router, client):
    command("ip", "-6", "address", "add", router + "/64", "dev", ifname, "nodad")
    command(*prefix, "ip", "-6", "address", "add", client + "/64", "dev", "fixture-peer", "nodad")
    command(*prefix, "ip", "-6", "route", "add", "default", "via", router)


def listener(stack, prefix, *ports):
    process = subprocess.Popen((*prefix, sys.executable, "-I", "-c", SERVER, *map(str, ports)))
    stack.callback(stop, process)
    for _ in range(40):
        if all(command(*prefix, "ss", "-H", "-ltn", f"sport = :{port}").strip() for port in ports):
            return
        time.sleep(0.025)
    raise RuntimeError("fixture listener did not start")


def expect(prefix, address, port, allowed, source="-"):
    result = subprocess.run(
        (*prefix, sys.executable, "-I", "-c", CLIENT, address, str(port), source), timeout=1.5, check=False,
    )
    if result.returncode != (0 if allowed else 1):
        raise AssertionError(f"fixture flow {source} -> {address}:{port}, allowed={allowed}, rc={result.returncode}")


def check_load(role, args):
    rules = command(sys.executable, "-I", str(RULES / "render.py"), role, *args)
    command("nft", "--check", "-f", "-", data=rules)
    for _ in range(2):
        command("nft", "-f", "-", data=rules)
    assert command("nft", "list", "table", "inet", "fixture_paperless").strip() == (
        'table inet fixture_paperless {\n\tcomment "fixture sentinel"\n}'
    )


def vps(stack):
    tail = namespace(stack, "tailscale0", "100.64.33.1/24", "100.64.33.2/24", "100.64.33.1")
    adapter = namespace(stack, "br-pdkp-gpu-out", "10.77.0.17/28", "10.77.0.18/28", "10.77.0.17")
    command(*tail, "ip", "address", "add", "100.64.33.3/24", "dev", "fixture-peer")
    ipv6(adapter, "br-pdkp-gpu-out", "fd42:2200::1", "fd42:2200::2")
    listener(stack, tail, 8447, 8448)
    listener(stack, adapter, 8447)
    listener(stack, (), 8447)
    expect((), "10.77.0.18", 8447, True)
    expect(adapter, "fd42:2200::1", 8447, True)
    check_load("vps", ("100.64.33.2", "10.77.0.16/28"))
    expect(adapter, "fd42:2200::1", 8447, False)
    expect(adapter, "100.64.33.2", 8447, True)
    expect(adapter, "100.64.33.2", 8448, False)
    expect(adapter, "100.64.33.3", 8447, False)
    expect(adapter, "10.77.0.17", 8447, False)
    expect(tail, "10.77.0.18", 8447, False)
    expect((), "10.77.0.18", 8447, False)
    command("nft", "delete", "table", "inet", "pedrolabs_pdkp_gpu_out")
    expect((), "10.77.0.18", 8447, True)


def fedora(stack):
    tail = namespace(stack, "tailscale0", "100.64.33.2/24", "100.64.33.1/24", "100.64.33.2")
    ingress = namespace(stack, "br-pdkp-gpu-in", "172.30.77.1/29", "172.30.77.2/29", "172.30.77.1")
    lan = namespace(stack, "fixture-lan", "192.0.2.1/24", "192.0.2.2/24", "192.0.2.1")
    command(*tail, "ip", "address", "add", "100.64.33.3/24", "dev", "fixture-peer")
    command("ip", "address", "add", "100.64.33.4/24", "dev", "tailscale0")
    ipv6(tail, "tailscale0", "fd42:3300::1", "fd42:3300::2")
    listener(stack, ingress, 8443)
    listener(stack, (), 8447)
    command("nft", "-f", "-", data="""
table ip fixture_nat {
  chain pre {
    type nat hook prerouting priority -100; policy accept;
    ip daddr { 100.64.33.2, 100.64.33.4 } tcp dport { 8446, 8447 } dnat to 172.30.77.2:8443
  }
}
""")
    expect((), "172.30.77.2", 8443, True)
    expect(tail, "fd42:3300::1", 8447, True)
    check_load("fedora", ("100.64.33.2", "100.64.33.1", "172.30.77.2", "10.77.0.16/28"))
    expect(tail, "fd42:3300::1", 8447, False)
    expect(tail, "100.64.33.2", 8447, True, "100.64.33.1")
    expect(tail, "100.64.33.2", 8447, False, "100.64.33.3")
    expect(lan, "100.64.33.2", 8447, False)
    expect(tail, "100.64.33.4", 8447, False)
    expect(tail, "100.64.33.2", 8446, False)
    expect(tail, "172.30.77.2", 8443, False)
    expect((), "172.30.77.2", 8443, False)
    command("nft", "delete", "table", "ip", "fixture_nat")
    expect(tail, "100.64.33.2", 8447, False)  # Simulated userspace-proxy INPUT.
    command("nft", "delete", "table", "inet", "pdkp_gpu_ingress")
    expect(tail, "100.64.33.2", 8447, True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("vps", "fedora"))
    parser.add_argument("parent_netns")
    args = parser.parse_args()
    if os.readlink("/proc/self/ns/net") == args.parent_netns or os.geteuid() != 0:
        parser.error("Use an isolated user and network namespace.")
    if command("ip", "-brief", "link", "show").split()[0] != "lo" or len(
        command("ip", "-brief", "link", "show").splitlines()
    ) != 1:
        parser.error("The fixture requires an empty network namespace.")
    command("sysctl", "-q", "-w", "net.ipv4.ip_forward=1", "net.ipv6.conf.all.forwarding=1", "net.ipv6.conf.default.forwarding=1")
    command("nft", "-f", "-", data='table inet fixture_paperless { comment "fixture sentinel"; }')
    with ExitStack() as stack:
        {"vps": vps, "fedora": fedora}[args.role](stack)
        command("nft", "list", "table", "inet", "fixture_paperless")
    print(f"{args.role}: allowed flow, scoped denials, reapply, sentinel and rollback passed")


if __name__ == "__main__":
    main()
