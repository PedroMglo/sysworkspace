#!/usr/bin/env python3
"""Render the single Model Pool ingress rule in the managed Contabo nftables file."""

import argparse
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
import re


TAILNET = IPv4Network('100.64.0.0/10')
MANAGED_INPUT = re.compile(
    r'^        iifname "tailscale0" ip saddr [0-9.]+ tcp dport 22 '
    r'ct state new counter accept\n$',
)
RULE_COMMENT = 'Knowledge Base DEV Model Pool'


def render(contents: str, source: IPv4Address, destination: IPv4Address) -> str:
    if source not in TAILNET or destination not in TAILNET or source == destination:
        raise ValueError('Expected distinct IPv4 addresses in the Tailscale range')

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

    rule = (
        f'        iifname "tailscale0" ip saddr {source} ip daddr {destination} '
        f'tcp dport 2222 ct state new counter accept comment "{RULE_COMMENT}"\n'
    )
    existing = [line for line in lines if RULE_COMMENT in line or 'dport 2222' in line]
    if existing:
        if existing == [rule] and lines[matches[0] + 1] == rule:
            return contents
        raise ValueError('A different rule already refers to the Model Pool endpoint')

    lines.insert(matches[0] + 1, rule)
    return ''.join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path)
    parser.add_argument('dev_source', type=IPv4Address)
    parser.add_argument('vps_destination', type=IPv4Address)
    args = parser.parse_args()
    try:
        print(render(args.config.read_text(), args.dev_source, args.vps_destination), end='')
    except (OSError, ValueError) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()
