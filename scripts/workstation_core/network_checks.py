"""Read-only verification of owned network policy, derived from reviewed sources.

Never runs the routing installer, rede.collect, netmap refresh, sudo or a reload.
Runtime interfaces and routes are not adopted as desired configuration.
"""
import configparser
import hashlib
import ipaddress
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import json
import re
import shlex
import xml.etree.ElementTree as ET
from xml.parsers import expat

from . import audit
from .sources import source_for, system_source

ROUTING = '/usr/local/sbin/proton-tailscale-routing'
COCKPIT = '/etc/systemd/system/cockpit.socket.d/10-localhost.conf'
RESOLVED = '/etc/systemd/resolved.conf.d/10-no-llmnr.conf'
RESOLVED_LLMNR_READ = (
    'busctl', '--auto-start=no', '--allow-interactive-authorization=no', '--timeout=5', '--json=short',
    'call', 'org.freedesktop.resolve1', '/org/freedesktop/resolve1',
    'org.freedesktop.DBus.Properties', 'Get', 'ss', 'org.freedesktop.resolve1.Manager', 'LLMNR')


def route_decisions(root, command=None):
    """Observe the existing four Git-defined probes; no profile reads or packets."""
    command = command or audit.command
    module = rede(root)
    probes = module.PROBES
    if (not isinstance(probes, (list, tuple)) or len(probes) != 4
            or any(not isinstance(p, (list, tuple)) or len(p) != 5
                   or not isinstance(p[0], str) or not isinstance(p[1], str) for p in probes)
            or {(p[0], p[1]) for p in probes} != {('v4', '-4'), ('v6', '-6'), ('ts4', '-4'), ('ts6', '-6')}):
        raise ValueError('Unsupported routing probe contract')
    # Validate the complete source contract before issuing even the first query.
    for _, family, destination, mark, _ in probes:
        if not isinstance(destination, str) or ipaddress.ip_address(destination).version != (4 if family == '-4' else 6):
            raise ValueError('Routing probe address/family mismatch')
        if mark is not None and (not isinstance(mark, str) or not re.fullmatch(r'0x[0-9a-fA-F]{1,8}', mark)):
            raise ValueError('Unsupported routing probe mark')
    rows, devices = [], {}
    for identifier, family, destination, mark, _ in probes:
        row = dict(probe=identifier, family='ipv4' if family == '-4' else 'ipv6',
                   destination=destination, mark=mark, available=False, data=None)
        try:
            argv = ['ip', family, '-j', 'route', 'get', destination, *(['mark', mark] if mark else [])]
            result = json.loads(command(argv))
            if not isinstance(result, list) or len(result) != 1 or not isinstance(result[0], dict):
                raise ValueError('Unsupported route response')
            route = result[0]
            device = route.get('dev')
            if not isinstance(device, str) or not re.fullmatch(r'[A-Za-z0-9_.:@-]{1,15}', device):
                raise ValueError('Unsupported route device')
            route_type = route.get('type')
            if 'type' in route and route_type not in ('unicast', 'local', 'broadcast', 'multicast',
                                                     'blackhole', 'unreachable', 'prohibit', 'throw'):
                raise ValueError('Unsupported route type')
            table = route.get('table')
            if 'table' in route:
                if isinstance(table, str) and table.isascii() and table.isdecimal():
                    table = int(table)
                if not ((type(table) is int and 0 <= table <= 2**32 - 1)
                        or isinstance(table, str) and table in ('local', 'main', 'default')):
                    raise ValueError('Unsupported route table')
            if device not in devices:
                try:
                    links = json.loads(command(['ip', '-d', '-j', 'link', 'show', 'dev', device]))
                    if (not isinstance(links, list) or len(links) != 1 or not isinstance(links[0], dict)
                            or links[0].get('ifname') != device or not isinstance(links[0].get('linkinfo', {}), dict)):
                        raise ValueError('Unsupported device response')
                    kind = links[0].get('linkinfo', {}).get('info_kind')
                    if kind is not None and (not isinstance(kind, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,32}', kind)):
                        raise ValueError('Unsupported device kind')
                    devices[device] = dict(available=True, kind=kind)
                except (OSError, ValueError, KeyError, TypeError):
                    devices[device] = dict(available=False, kind=None)
            row.update(available=True, data=dict(device=device, device_metadata=devices[device],
                table=table, table_reported='table' in route, route_type=route_type, type_reported='type' in route))
        except (OSError, ValueError, KeyError, TypeError):
            row['error'] = 'Route query unavailable or unsupported response; no absence or blocking inferred'
        rows.append(row)
    return dict(probes=rows, complete_in_supported_scope=all(
        r['available'] and r['data']['device_metadata']['available'] for r in rows),
        evidence=str(source_for(root, '.local/bin/rede').relative_to(root)),
        scope='Four single-destination kernel route decisions; returned addresses, UID, gateways and peers omitted',
        limitations=['No packets or name lookups requested; firewall, tunnel health and reachability are not tested.',
                     'Device kind is kernel metadata, not proof of application ownership or leak prevention.',
                     'Omitted table is not inferred; failed or negative lookups remain unavailable here.',
                     'Sequential observations may race network changes; runtime state is never desired policy.'])


def resolved_contract(text):
    """Only the declared scalar, never a duplicate desired resolver policy."""
    if len(text.encode()) > 64 * 1024:
        raise ValueError('Resolved source exceeds size limit')
    parser = configparser.ConfigParser(interpolation=None, empty_lines_in_values=False)
    parser.optionxform = str
    try:
        parser.read_string(text)
    except configparser.Error as error:
        raise ValueError('Invalid resolved source') from error
    if parser.defaults() or parser.sections() != ['Resolve'] or set(parser['Resolve']) != {'LLMNR'}:
        raise ValueError('Unsupported resolved source; extend the verifier explicitly')
    values = {'yes': 'yes', 'true': 'yes', 'on': 'yes', '1': 'yes',
              'no': 'no', 'false': 'no', 'off': 'no', '0': 'no', 'resolve': 'resolve'}
    value = parser['Resolve']['LLMNR'].lower()
    if value not in values:
        raise ValueError('Unsupported declared LLMNR value')
    return {'LLMNR': values[value]}


def rede(root):
    loader = SourceFileLoader('sysworkspace_rede_checks', str(source_for(root, '.local/bin/rede')))
    module = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def integration_contract(root, entry, module):
    """Keep the mature validator, while rejecting a stale contract/source pair."""
    text = system_source(root, entry).read_text()
    for name, expected in [('TAILSCALE_MARK', module.TS_MARK), ('PROTON_TABLE', module.PROTON_TABLE)]:
        values = re.findall(r'^' + name + r'=(\S+)$', text, re.M)
        if values != [expected]:
            raise ValueError('Routing validator/source mismatch: ' + name)
    for rule in module.INTEGRATION_RULES:
        table = 'main' if rule['table'] == 'main' else '"$PROTON_TABLE"'
        pattern = (rf'rule add priority {rule["priority"]} fwmark "\$TAILSCALE_MARK" \\\s*lookup '
                   + re.escape(table))
        if 'suppress_prefixlen' in rule:
            pattern += rf' suppress_prefixlength {rule["suppress_prefixlen"]}'
        if len(re.findall(pattern, text)) != 1:
            raise ValueError('Routing validator/source mismatch at owned priority')
    return [dict(rule) for rule in module.INTEGRATION_RULES]


def rich_rule(element):
    if set(element.attrib) - {'family'} or element.attrib.get('family') not in ('ipv4', 'ipv6'):
        raise ValueError('Unsupported rich-rule attributes; extend the verifier explicitly')
    tokens = ['rule', 'family=' + element.attrib['family']]
    allowed = {'source': {'address'}, 'service': {'name'}, 'port': {'port', 'protocol'},
               'accept': set(), 'reject': set(), 'drop': set()}
    for child in element:
        if child.tag not in allowed or set(child.attrib) != allowed[child.tag] or len(child):
            raise ValueError('Unsupported rich-rule element; extend the verifier explicitly')
        tokens += [child.tag, *(key + '=' + value for key, value in sorted(child.attrib.items()))]
    return tokens


def zone_contract(text):
    # Bounded, regular Git sources only. Refuse DTDs/entities explicitly instead
    # of using an XML entry point with implicit entity expansion.
    if len(text.encode()) > 1024 * 1024:
        raise ValueError('Zone source exceeds size limit')
    def reject(*args):
        raise ValueError('DTD/entity declarations are not allowed in zone sources')
    parser, builder = expat.ParserCreate(), ET.TreeBuilder()
    parser.StartElementHandler = builder.start
    parser.EndElementHandler = builder.end
    parser.CharacterDataHandler = builder.data
    parser.StartDoctypeDeclHandler = reject
    parser.EntityDeclHandler = reject
    parser.ExternalEntityRefHandler = reject
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    try:
        parser.Parse(text, True)
        element = builder.close()
    except expat.ExpatError as error:
        raise ValueError('Invalid zone XML') from error
    if element.tag != 'zone' or set(element.attrib) - {'target'}:
        raise ValueError('Unsupported zone root')
    policy = {'target': element.attrib.get('target', 'default'), 'services': [], 'ports': [],
              'protocols': [], 'interfaces': [], 'sources': [], 'rich rules': [],
              'forward': 'no', 'masquerade': 'no', 'icmp-block-inversion': 'no',
              'ingress-priority': '0', 'egress-priority': '0',
              'forward-ports': [], 'source-ports': [], 'icmp-blocks': []}
    for child in element:
        if child.tag in ('short', 'description'):
            continue
        if child.tag == 'rule':
            policy['rich rules'].append(rich_rule(child))
        elif child.tag in ('forward', 'masquerade', 'icmp-block-inversion') and not child.attrib and not len(child):
            policy[child.tag] = 'yes'
        elif child.tag in ('service', 'interface', 'protocol') and set(child.attrib) == {'name'} and not len(child):
            key = {'service': 'services', 'interface': 'interfaces', 'protocol': 'protocols'}[child.tag]
            policy[key].append(child.attrib['name'])
        elif child.tag in ('port', 'source-port') and set(child.attrib) == {'port', 'protocol'} and not len(child):
            policy['ports' if child.tag == 'port' else 'source-ports'].append(child.attrib['port'] + '/' + child.attrib['protocol'])
        else:
            raise ValueError('Unsupported zone element; extend the verifier explicitly: ' + child.tag)
    return policy


def socket_contract(text):
    section, streams = '', []
    for physical in text.splitlines():
        line = physical.strip()
        if not line or line.startswith(('#', ';')):
            continue
        if line.startswith('[') and line.endswith(']'):
            section = line[1:-1]
        elif section == 'Socket':
            key, separator, value = line.partition('=')
            if key != 'ListenStream' or not separator or '%' in value:
                raise ValueError('Unsupported socket source; extend the verifier explicitly')
            if value:
                streams.append(value + ' (Stream)')
            else:
                streams.clear()
    if not streams:
        raise ValueError('No declared socket listeners')
    return sorted(streams)


def definitions(root, manifest):
    result = []
    for entry in manifest['files']:
        target = entry['path']
        common = dict(group=entry['group'], configuration='system:' + target,
                      evidence=str(system_source(root, entry).relative_to(root)))
        if target == ROUTING:
            result.append(dict(id='check:routing', name='Owned IPv4 policy rules',
                verifier='routing', comparison_scope='owned-kernel-rules',
                desired=integration_contract(root, entry, rede(root)), **common))
        elif target.startswith('/etc/firewalld/zones/') and target.endswith('.xml'):
            zone = target.rsplit('/', 1)[-1][:-4]
            if not re.fullmatch(r'[A-Za-z0-9_-]+', zone):
                raise ValueError('Invalid declared zone name')
            expected = zone_contract(system_source(root, entry).read_text())
            for scope in ('permanent', 'runtime'):
                result.append(dict(id='check:firewalld:' + zone + ':' + scope,
                    name=zone + ' ' + scope + ' policy', verifier='zone', zone=zone,
                    comparison_scope='runtime-zone' if scope == 'runtime' else 'persistent-policy',
                    policy_scope=scope, desired=expected, **common))
        elif target == COCKPIT:
            result.append(dict(id='check:cockpit-listeners', name='Configured Cockpit socket listeners',
                verifier='socket', unit='cockpit.socket', comparison_scope='effective-unit',
                desired=socket_contract(system_source(root, entry).read_text()), **common))
        elif target == RESOLVED:
            result.append(dict(id='check:resolved:llmnr', name='Loaded global LLMNR setting',
                verifier='resolved-llmnr', comparison_scope='effective-resolver-global',
                desired=resolved_contract(system_source(root, entry).read_text()), **common))
    return result


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def normalized_policy(policy, runtime=False):
    if any(key not in policy for key in ('target', 'services', 'ports', 'interfaces', 'sources',
            'protocols', 'forward', 'masquerade', 'icmp-block-inversion', 'rich rules',
            'forward-ports', 'source-ports', 'icmp-blocks')):
        raise ValueError('Incomplete zone response')
    known = {'target', 'services', 'ports', 'interfaces', 'sources', 'protocols', 'forward', 'masquerade',
             'icmp-block-inversion', 'rich rules', 'forward-ports', 'source-ports', 'icmp-blocks',
             'ingress-priority', 'egress-priority'}
    if set(policy) - known:
        raise ValueError('Unsupported zone fields')
    result = {}
    for key, value in policy.items():
        if key == 'interfaces' or key in ('ingress-priority', 'egress-priority'):
            continue
        if key == 'rich rules':
            value = sorted(value)
        elif isinstance(value, list):
            value = sorted(value)
        elif not isinstance(value, str):
            raise ValueError('Invalid zone field')
        result[key] = value
    # Old firewalld versions omit priorities; the documented default is zero.
    for key in ('ingress-priority', 'egress-priority'):
        result[key] = str(int(policy.get(key, '0')))
    if not runtime:
        result['interfaces'] = sorted(policy['interfaces'])
    return result


def observe(resource, root, command=audit.command):
    """No raw errors, unmanaged rule text, peer addresses or profiles in the result."""
    try:
        if resource['verifier'] == 'resolved-llmnr':
            data = json.loads(command(list(RESOLVED_LLMNR_READ)))
            if (not isinstance(data, dict) or set(data) != {'type', 'data'} or data['type'] != 'v'
                    or not isinstance(data['data'], list) or len(data['data']) != 1):
                raise ValueError('Invalid resolver property variant')
            value = data['data'][0]
            if (not isinstance(value, dict) or set(value) != {'type', 'data'} or value['type'] != 's'
                    or not isinstance(value['data'], str) or value['data'] not in ('yes', 'no', 'resolve')):
                raise ValueError('Invalid resolver property string')
            current = {'LLMNR': value['data']}
            return dict(status='ok' if current == resource['desired'] else 'drift', current=current,
                reason='Loaded global LLMNR only; no DNS queries, server selection, other resolvers or leak proof')
        module = rede(root)
        if resource['verifier'] == 'routing':
            rows = json.loads(command(['ip', '-4', '-j', 'rule', 'show']))
            if not isinstance(rows, list) or any(not isinstance(r, dict) or 'priority' not in r for r in rows):
                raise ValueError('Invalid rule schema')
            for row in rows:
                row['priority'] = int(row['priority'])
                for key in ('fwmark', 'fwmask'):
                    if key in row:
                        row[key] = hex(row[key] if isinstance(row[key], int) else int(row[key], 0))
                if 'table' in row:
                    row['table'] = {'254': 'main', '253': 'default', '255': 'local'}.get(str(row['table']), str(row['table']))
            problems = module.validate_integration(rows)
            current = dict(valid=not problems, issues=len(problems),
                owned_rules=sum(r['priority'] in {v['priority'] for v in resource['desired']} for r in rows))
            return dict(status='drift' if problems else 'ok', current=current,
                reason='Missing, duplicate, mismatched or potentially shadowed owned rules' if problems else
                       'Owned rules only; VPN routes and end-to-end reachability are dynamic and not proven')
        if resource['verifier'] == 'socket':
            text = command(['systemctl', 'show', resource['unit'], '--property=Listen', '--value'])
            current = sorted(text.strip().splitlines()) if text.strip() else []
            return dict(status='ok' if current == resource['desired'] else 'drift',
                current=dict(listeners=len(current), sha256=digest(current)),
                reason='Effective systemd socket configuration only; not a reachability test')
        if resource['verifier'] != 'zone':
            raise ValueError('Unknown network verifier')
        argv = ['firewall-cmd', *(['--permanent'] if resource['policy_scope'] == 'permanent' else []),
                '--zone=' + resource['zone'], '--list-all']
        text = command(argv)
        policy = module.parse_list_all(text)
        if len(re.findall(r'^\s+rule(?:\s|$)', text, re.M)) != len(policy['rich rules']):
            raise ValueError('Unsupported rich-rule response formatting')
        for key in ('source-ports', 'icmp-blocks'):
            if isinstance(policy.get(key), str):
                policy[key] = policy[key].split()
        policy['rich rules'] = [shlex.split(line) for line in policy['rich rules']]
        runtime = resource['policy_scope'] == 'runtime'
        expected = normalized_policy(resource['desired'], runtime)
        actual = normalized_policy(policy, runtime)
        different = sorted(k for k in expected.keys() | actual.keys() if expected.get(k) != actual.get(k))
        # NM owns runtime assignments. Check only interfaces explicitly declared in
        # the source and currently present, without freezing physical/VPN devices.
        if runtime and resource['desired']['interfaces']:
            links = json.loads(command(['ip', '-j', 'link', 'show']))
            if not isinstance(links, list) or any(not isinstance(r, dict) or 'ifname' not in r for r in links):
                raise ValueError('Invalid link schema')
            present = {row['ifname'] for row in links}
            missing = set(resource['desired']['interfaces']) & present - set(policy['interfaces'])
            if missing:
                different.append('declared-interface-assignment')
        return dict(status='drift' if different else 'ok',
            current=dict(sha256=digest(actual), different_fields=different),
            reason='Declared zone policy only; NM runtime interfaces, VPN/nftables policies and service definitions have separate owners')
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return dict(status='unknown', current=None, reason='Read-only network verification unavailable or unsupported response')
