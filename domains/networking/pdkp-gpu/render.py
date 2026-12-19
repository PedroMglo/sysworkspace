"""Render one GPU guard with separately approved private IPv4 addresses."""

import argparse
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path


TAILNET = IPv4Network("100.64.0.0/10")
PRIVATE = tuple(IPv4Network(block) for block in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


def tailnet(value):
    address = IPv4Address(value)
    if address not in TAILNET:
        raise argparse.ArgumentTypeError("Use an approved IPv4 from the tailnet.")
    return address


def egress(value):
    network = IPv4Network(value)
    if network.prefixlen != 28 or not any(network.subnet_of(parent) for parent in PRIVATE):
        raise argparse.ArgumentTypeError("Use the approved private VPS egress /28.")
    return network


def ingress(value):
    address = IPv4Address(value)
    if not any(address in network for network in PRIVATE):
        raise argparse.ArgumentTypeError("Use the approved Fedora bridge endpoint, outside the VPS egress subnet.")
    return address


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    roles = parser.add_subparsers(dest="role", required=True)
    vps = roles.add_parser("vps")
    vps.add_argument("fedora_tail_ipv4", type=tailnet)
    vps.add_argument("vps_egress_subnet", type=egress)
    fedora = roles.add_parser("fedora")
    fedora.add_argument("fedora_tail_ipv4", type=tailnet)
    fedora.add_argument("vps_tail_ipv4", type=tailnet)
    fedora.add_argument("ingress_ipv4", type=ingress)
    fedora.add_argument("vps_egress_subnet", type=egress)
    args = parser.parse_args()
    settings = {"@FEDORA_TAIL_IPV4@": args.fedora_tail_ipv4}
    template = "vps-egress.nft.in"
    if args.role == "vps":
        settings["@VPS_EGRESS_SUBNET@"] = args.vps_egress_subnet
    else:
        if args.fedora_tail_ipv4 == args.vps_tail_ipv4:
            parser.error("Use distinct Tailscale devices.")
        if args.ingress_ipv4 in args.vps_egress_subnet:
            parser.error("Use a Fedora bridge endpoint outside the VPS egress subnet.")
        template = "fedora-ingress.nft.in"
        settings["@VPS_TAIL_IPV4@"] = args.vps_tail_ipv4
        settings["@INGRESS_IPV4@"] = args.ingress_ipv4
    rules = Path(__file__).with_name(template).read_text(encoding="utf-8")
    for marker, address in settings.items():
        rules = rules.replace(marker, str(address))
    print(rules, end="")


if __name__ == "__main__":
    main()
