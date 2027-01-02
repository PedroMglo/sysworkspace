#!/usr/bin/env python3
"""Render the dedicated Model Pool ingress rules in the Contabo base firewall."""

import argparse
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
import re


TAILNET = IPv4Network('100.64.0.0/10')
PRIVATE_RANGES = tuple(map(IPv4Network, ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')))
PRD_BRIDGE = 'br-pdkp-mcp-p'
MANAGED_INPUT = re.compile(
    r'^        iifname "tailscale0" ip saddr [0-9.]+ tcp dport 22 '
    r'ct state new counter accept\n$',
)
RULE_COMMENT = 'Knowledge Base DEV Model Pool'
PRD_COMMENT = 'Knowledge Base PRD Model Pool'
PORT_RULE = re.compile(
    rf'^        iifname "(?P<interface>tailscale0|{re.escape(PRD_BRIDGE)})" '
    r'ip saddr (?P<source>[0-9.]+) ip daddr (?P<target>[0-9.]+) '
    r'tcp dport 2222 ct state new counter accept comment '
    r'"Knowledge Base (?P<environment>DEV|PRD) Model Pool"\n$'
)


def input_chain(contents: str) -> tuple[list[str], int, int]:
    lines = contents.splitlines(keepends=True)
    if (lines[:3] != [
        '# Managed by pedrolabs-base\n',
        'destroy table inet pedrolabs_base\n',
        'table inet pedrolabs_base {\n',
    ] or contents.count('\n    chain input {\n') != 1):
        raise ValueError('Expected the managed Contabo firewall with one input chain')

    input_start = lines.index('    chain input {\n') + 1
    input_end = lines.index('    }\n', input_start)
    matches = [index for index in range(input_start, input_end) if MANAGED_INPUT.fullmatch(lines[index])]
    if len(matches) != 1:
        raise ValueError('Expected one managed IPv4 tailnet SSH rule in the input chain')
    return lines, matches[0], input_end


def rule_text(interface: str, source: IPv4Address, destination: IPv4Address, comment: str) -> str:
    return (
        f'        iifname "{interface}" ip saddr {source} ip daddr {destination} '
        f'tcp dport 2222 ct state new counter accept comment "{comment}"\n'
    )


def existing_rules(lines: list[str], admin_rule: int, input_end: int) -> dict[str, str]:
    existing = {}
    for index, line in enumerate(lines):
        if RULE_COMMENT not in line and PRD_COMMENT not in line and 'dport 2222' not in line:
            continue
        match = PORT_RULE.fullmatch(line)
        if not match or not admin_rule < index < input_end:
            raise ValueError('An unexpected rule already refers to the Model Pool endpoint')
        interface, source, target, environment = match.groups()
        endpoints = IPv4Address(source), IPv4Address(target)
        if environment == 'DEV':
            correct = interface == 'tailscale0' and all(ip in TAILNET for ip in endpoints)
        else:
            correct = interface == PRD_BRIDGE and any(all(ip in network for ip in endpoints) for network in PRIVATE_RANGES)
        if not correct or endpoints[0] == endpoints[1] or environment in existing:
            raise ValueError('An unexpected rule already refers to the Model Pool endpoint')
        existing[environment] = line
    return existing


def render(contents: str, source: IPv4Address, destination: IPv4Address) -> str:
    if source not in TAILNET or destination not in TAILNET or source == destination:
        raise ValueError('Expected distinct IPv4 addresses in the Tailscale range')
    lines, admin_rule, input_end = input_chain(contents)
    rule = rule_text('tailscale0', source, destination, RULE_COMMENT)
    existing = existing_rules(lines, admin_rule, input_end)
    if 'DEV' in existing:
        if existing['DEV'] == rule and lines[admin_rule + 1] == rule:
            return contents
        raise ValueError('A different DEV rule already refers to the Model Pool endpoint')
    lines.insert(admin_rule + 1, rule)
    return ''.join(lines)


def render_prd(contents: str, source: IPv4Address, destination: IPv4Address, network: IPv4Network) -> str:
    if (source == destination or not any(network.subnet_of(private) for private in PRIVATE_RANGES)
            or any(ip not in network or ip in (network.network_address, network.broadcast_address)
                   for ip in (source, destination))):
        raise ValueError('Expected two distinct usable hosts in the reserved private gateway subnet')
    lines, admin_rule, input_end = input_chain(contents)
    if lines[input_end - 1] != '        counter drop\n':
        raise ValueError('Expected the managed final drop at the end of the input chain')
    rule = rule_text(PRD_BRIDGE, source, destination, PRD_COMMENT)
    existing = existing_rules(lines, admin_rule, input_end)
    if 'PRD' in existing:
        if existing['PRD'] == rule and lines[input_end - 2] == rule:
            return contents
        raise ValueError('A different PRD rule already refers to the Model Pool endpoint')
    lines.insert(input_end - 1, rule)
    return ''.join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path)
    parser.add_argument('source', type=IPv4Address)
    parser.add_argument('vps_destination', type=IPv4Address)
    parser.add_argument('--prd-network', type=IPv4Network,
                        help='reserved private PRD gateway subnet, with its network prefix')
    args = parser.parse_args()
    try:
        contents = args.config.read_text()
        if args.prd_network is None:
            candidate = render(contents, args.source, args.vps_destination)
        else:
            candidate = render_prd(contents, args.source, args.vps_destination, args.prd_network)
        print(candidate, end='')
    except (OSError, ValueError) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()
