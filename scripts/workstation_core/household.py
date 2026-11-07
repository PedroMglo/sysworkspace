"""Domestic infrastructure: observations and reviewed intent, never a network writer."""
import datetime as dt
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import subprocess
import sys

from . import network

STATES = ('IMPLEMENTADO E VALIDADO', 'IMPLEMENTADO MAS NÃO VALIDADO', 'PREPARADO PARA ATIVAÇÃO',
          'BLOQUEADO POR HARDWARE', 'BLOQUEADO POR CONFIGURAÇÃO EXTERNA', 'ADIADO COM JUSTIFICAÇÃO')
FIELDS = {'id', 'name', 'room', 'type', 'protocol', 'manufacturer', 'model', 'ip', 'mac',
          'ha_integration', 'cloud_dependency', 'connectivity', 'network_policy', 'notes'}


def add_parser(subs):
    p = subs.add_parser('home', help='Casa inteligente: arquitetura, inventário e diagnóstico')
    p.add_argument('action', choices=('status', 'doctor', 'inventory', 'plan', 'validate', 'service', 'lab'), nargs='?', default='status')
    p.add_argument('lab_action', nargs='?', choices=('plan', 'start', 'status', 'stop', 'backup', 'restore', 'validate', 'doctor', 'configure', 'deploy'))
    p.add_argument('--json', action='store_true')
    p.add_argument('--active', action='store_true', help='doctor: consultas DNS e poucos pacotes; sem scans')
    p.add_argument('--workloads', action='store_true', help='inventory/validate: consultar runtimes explicitamente')
    p.add_argument('--private', action='store_true', help='Incluir IP/MAC e nomes do inventário privado')
    p.add_argument('--output', type=Path, help='Snapshot privado exclusivo, pasta existente')
    p.add_argument('--inventory', type=Path, help='Registo privado de dispositivos (JSON schema 1)')
    p.add_argument('--execute', action='store_true', help='Só service/lab: executar a operação apresentada')
    p.add_argument('--backup', type=Path, help='Só service/lab restore: arquivo exato a recuperar')
    p.add_argument('--release', help='Só service deploy: tag publicada vMAJOR.MINOR.PATCH')


def checked_json(path, limit=2_000_000):
    path = Path(path).absolute()
    if any(p.is_symlink() for p in (path, *path.parents)) or path.stat().st_size > limit:
        raise ValueError('JSON com symlink ou acima do limite recusado')
    return json.loads(path.read_text())


def load(root):
    data = checked_json(root / 'manifests/household.json')
    supported = {('home-assistant-os', 'shared-lan'), ('home-assistant-container-fedora', 'rootless-bridge')}
    if data.get('schema') != 1 or (data['production']['strategy'], data['production']['initial_topology']) not in supported:
        raise ValueError('Contrato doméstico não suportado')
    if data['production']['automatic_activation'] is not False:
        raise ValueError('Ativação automática/topologia de produção não suportada')
    if data['lab'] != dict(project='~/home-infrastructure', interface='127.0.0.1', port=18123):
        raise ValueError('Contrato de laboratório não suportado')
    names, prefixes = set(), []
    for row in data['networks']:
        prefix = ipaddress.ip_network(row['prefix'], strict=True)
        if row['id'] in names or row['state'] != 'candidate' or not prefix.is_private:
            raise ValueError('Rede candidata inválida/repetida')
        if any(prefix.version == p.version and prefix.overlaps(p) for p in prefixes):
            raise ValueError('Redes candidatas sobrepostas')
        names.add(row['id'])
        prefixes.append(prefix)
    if names != {'personal', 'iot', 'services', 'guests'}:
        raise ValueError('Papéis de rede incompletos')
    if any(r.get('state') != 'proposed' for r in data['policies']):
        raise ValueError('Política doméstica não pode ser declarada aplicada')
    return data


def devices(path):
    if not path.exists() and not path.is_symlink():
        return []
    value = checked_json(path)
    if value.get('schema') != 1 or not isinstance(value.get('devices'), list) or len(value['devices']) > 1000:
        raise ValueError('Inventário inválido ou acima do limite')
    identifiers = set()
    for row in value['devices']:
        if not isinstance(row, dict) or set(row) != FIELDS:
            raise ValueError('Campos do dispositivo inválidos; consultar o modelo documentado')
        if not isinstance(row['id'], str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}', row['id']) or row['id'] in identifiers:
            raise ValueError('Identificador de dispositivo inválido/repetido')
        identifiers.add(row['id'])
        if any(v is not None and (not isinstance(v, str) or len(v) > 2000) for v in row.values()):
            raise ValueError('Campos de inventário exigem texto limitado ou null')
        if row['ip'] is not None:
            ipaddress.ip_address(row['ip'])
        if row['mac'] is not None and not re.fullmatch(r'(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}', row['mac']):
            raise ValueError('MAC inválido')
        if row['cloud_dependency'] not in ('none', 'optional', 'required', 'unknown'):
            raise ValueError('Dependência cloud inválida')
    return value['devices']


def read(argv):
    result = network.run(argv, timeout=8)
    if result['available']:
        try:
            value = json.loads(result['text'])
            if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
                raise ValueError('Formato de observação inesperado')
            return dict(available=True, data=value)
        except (ValueError, TypeError):
            pass
    return dict(available=False, data=None)


def overlaps(candidates, routes):
    rows = []
    for candidate in candidates:
        wanted = ipaddress.ip_network(candidate['prefix'])
        for route in routes:
            destination = route.get('dst', route.get('subnet'))
            if destination in (None, 'default', '0.0.0.0/0', '::/0'):
                continue
            actual = ipaddress.ip_network(destination, strict=False)
            if wanted.version == actual.version and wanted.overlaps(actual):
                rows.append(dict(candidate=candidate['id'], prefix=candidate['prefix'], observed=str(actual),
                                 interface=route.get('dev'), source=route.get('source', 'route')))
    return rows


def runtime_networks():
    """Explicit CLI-only API reads; never called when opening the TUI."""
    rows, available = [], {}
    # Docker API access only if its daemon is already active, avoiding socket activation.
    active = network.run(['systemctl', 'is-active', 'docker'])
    if active['available'] and active['text'].strip() == 'active':
        ids = network.run(['docker', 'network', 'ls', '--quiet'])
        identifiers = ids['text'].split() if ids['available'] else []
        result = read(['docker', 'network', 'inspect', *identifiers]) if identifiers else dict(available=ids['available'], data=[])
        available['docker'] = result['available']
        for item in result['data'] or []:
            rows.extend(dict(subnet=r['Subnet'], source='docker') for r in item.get('IPAM', {}).get('Config') or [] if r.get('Subnet'))
    else:
        available['docker'] = False
    result = read(['podman', 'network', 'ls', '--format', 'json'])
    available['podman'] = result['available']
    for item in result['data'] or []:
        rows.extend(dict(subnet=r['subnet'], source='podman') for r in item.get('subnets') or [])
    return dict(available=available, prefixes=rows)


def observe(root, inventory=None, private=False, workloads=False):
    desired = load(root)
    project = Path(desired['lab']['project']).expanduser()
    registered = devices(inventory or project / '.private/devices.json')
    links = read(['ip', '-j', 'addr'])
    families = {family: read(['ip', '-j', family, 'route', 'show', 'table', 'all']) for family in ('-4', '-6')}
    neighbors = read(['ip', '-j', 'neigh', 'show', 'dev', 'eth0'])
    avahi = network.run(['systemctl', 'is-active', 'avahi-daemon'])
    cached = (network.run(['avahi-browse', '--all', '--cache', '--terminate', '--parsable'])
              if avahi['text'].strip() == 'active' else dict(available=False, text=''))
    adverts = [line.split(';') for line in cached['text'].splitlines() if line.startswith('+;')]
    physical = [r for r in links['data'] or [] if r.get('ifname') == 'eth0']
    addresses = [a for r in physical for a in r.get('addr_info', [])]
    ipv6 = any(a.get('family') == 'inet6' and a.get('scope') == 'link' for a in addresses)
    gateway = [r for r in families['-4']['data'] or [] if r.get('dst') == 'default' and r.get('dev') == 'eth0' and r.get('gateway')]
    runtimes = runtime_networks() if workloads else dict(available={'docker': False, 'podman': False}, prefixes=[])
    conflicts = overlaps(desired['networks'], [r for family in families.values() for r in family['data'] or []] + runtimes['prefixes'])
    observed = []
    for row in neighbors['data'] or []:
        if row.get('state') == ['FAILED']:
            continue
        identity = hashlib.sha256((row.get('dst', '') + row.get('lladdr', '')).encode()).hexdigest()[:12]
        item = dict(id='observed-' + identity, origin='neighbor-cache', adopted=False, state=row.get('state'))
        if private:
            item.update(ip=row.get('dst'), mac=row.get('lladdr'))
        observed.append(item)
    safe_devices = registered if private else [dict(id=r['id'], type=r['type'], protocol=r['protocol'],
                        cloud_dependency=r['cloud_dependency'], connectivity='not-probed') for r in registered]
    baseline = network.status(root)
    return dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(),
                network=baseline, lan=dict(available=links['available'], interface='eth0', ipv6_link_local=ipv6,
                    ipv6_global=any(a.get('family') == 'inet6' and a.get('scope') == 'global' for a in addresses),
                    gateway=gateway[0]['gateway'] if gateway and private else None,
                    gateway_observed=bool(gateway)),
                discovery=dict(available=cached['available'], cached_records=len(adverts),
                    types=sorted({r[4] for r in adverts if len(r) > 4}),
                    limitation='Cache Avahi; não prova descoberta fim a fim nem disponibilidade de Matter.'),
                inventory=dict(registered=safe_devices, observed=observed, available=neighbors['available']),
                lab=dict(project_present=project.is_dir(), runtime='not-queried',
                         command='sysworkspace home service status'),
                conflicts=conflicts, runtime_coverage=runtimes['available'],
                routes_available=all(r['available'] for r in families.values()),
                capabilities=desired['capabilities'],
                limitations=['Sem scans, adoção de dispositivos ou escrita de política.',
                             'Inventário e rotas não provam todas as redes remotas nem todos os dispositivos.'])


def active_checks():
    gateway = read(['ip', '-j', '-4', 'route', 'show', 'default', 'dev', 'eth0'])
    rows = gateway['data'] or []
    checks = {}
    if rows and rows[0].get('gateway'):
        address = str(ipaddress.IPv4Address(rows[0]['gateway']))
        checks['gateway'] = network.run(['ping', '-n', '-I', 'eth0', '-c', '2', '-W', '1', address])['available']
    else:
        checks['gateway'] = None
    checks['dns'] = network.run(['resolvectl', 'query', 'example.com'])['available']
    for family, destination in (('ipv4', '1.1.1.1'), ('ipv6', '2606:4700:4700::1111')):
        checks[family] = network.run(['ping', '-4' if family == 'ipv4' else '-6', '-n', '-c', '2', '-W', '1', destination])['available']
    avahi = network.run(['systemctl', 'is-active', 'avahi-daemon'])
    browse = (network.run(['avahi-browse', '--all', '--ignore-local', '--terminate', '--parsable'])
              if avahi['text'].strip() == 'active' else dict(available=False, text=''))
    responses = [line.split(';') for line in browse['text'].splitlines() if line.startswith('+;')]
    checks['mdns'] = dict(available=browse['available'],
                         lan_records=sum(len(r) > 1 and r[1] == 'eth0' for r in responses),
                         scope='Consulta pelos links configurados no Avahi; ausência de anúncios não prova falha.')
    checks['lab_http'] = network.run(['curl', '--noproxy', '*', '--max-time', '3', '-fsS',
                                     '-o', '/dev/null', 'http://127.0.0.1:18123/'])['available']
    checks['scope'] = 'Poucos pacotes pelo routing existente; ICMP bloqueado não demonstra indisponibilidade de aplicações.'
    return checks


def assessment(data):
    checks = [dict(id='network-prefixes', status='bad' if data['conflicts'] else 'ok' if data['routes_available'] else 'unknown',
                   detail='Conflitos apenas no âmbito consultado'),
              dict(id='runtime-coverage', status='ok' if all(data['runtime_coverage'].values()) else 'unknown',
                   detail='Runtimes exigem --workloads explícito'),
              dict(id='lan-ipv6', status='ok' if data['lan']['ipv6_link_local'] else 'unknown',
                   detail='Endereço local não prova multicast ou Matter'),
              dict(id='mdns-cache', status='ok' if data['discovery']['available'] else 'unknown', detail='Leitura da cache Avahi'),
              dict(id='firewall-export', status='ok' if data['network']['firewall']['available'] else 'unknown', detail='Frescura e códigos das fontes')]
    for unit, state in data['network']['services'].items():
        checks.append(dict(id=unit, status='ok' if state['text'].strip() == 'active' else 'unknown', detail='Estado observado, sem ativação'))
    checks.append(dict(id='matter-end-to-end', status='unknown', detail='Requer controlador e dispositivos reais'))
    return checks


def architecture(root):
    desired = load(root)
    return dict(schema=1, desired=desired, changes_applied=False,
                operations=['Inventário e diagnóstico pontuais', 'Serviço rootless no projeto próprio; ativação explícita'],
                readiness=[dict(feature='segmentação VLAN', state=STATES[3], reason='Gateway/switch/AP por confirmar'),
                           dict(feature='Home Assistant no Fedora', state=STATES[2], reason='Anfitrião escolhido; consultar home service doctor e systemctl --user status home-assistant'),
                           dict(feature='HAOS dedicado', state=STATES[5], reason='Evolução futura; primeira instalação no Fedora por decisão do utilizador'),
                           dict(feature='Matter/Thread/Zigbee', state=STATES[4], reason='Hardware, commissioning e configuração real não verificados')])


def render(data):
    if 'desired' in data:
        return 'Casa inteligente · plano\n' + '\n'.join(
            f"{r['feature']}: {r['state']} — {r['reason']}" for r in data['readiness']) + '\nNenhuma política aplicada.'
    lan = data['lan']
    ipv6 = (str(lan['ipv6_link_local']) + ' / ' + str(lan['ipv6_global'])) if lan['available'] else 'indisponível'
    mdns = str(data['discovery']['cached_records']) if data['discovery']['available'] else 'indisponível'
    neighbors = str(len(data['inventory']['observed'])) if data['inventory']['available'] else 'indisponível'
    conflicts = str(len(data['conflicts'])) if data['routes_available'] else 'indisponível'
    lines = ['Casa inteligente · observação',
             'Gateway observado: ' + (str(lan['gateway_observed']) if data['routes_available'] else 'indisponível'),
             'IPv6 link-local / global na LAN: ' + ipv6,
             f"mDNS: {mdns} anúncios em cache; não prova Matter.",
             f"Inventário: {len(data['inventory']['registered'])} registados; {neighbors} vizinhos observados.",
             f"Conflitos candidatos no âmbito consultado: {conflicts}"]
    for c in data.get('checks', []):
        lines.append(c['status'] + ' · ' + c['id'] + ' · ' + c['detail'])
    if data.get('active'):
        lines.append('Sondas ativas: ' + json.dumps(data['active'], ensure_ascii=False))
    lines.extend(data['limitations'])
    return '\n'.join(lines)


def handle(args, root):
    if args.action in ('service', 'lab'):
        if args.active or args.workloads or args.inventory or args.private or args.output:
            raise ValueError('Opções de diagnóstico não são opções do serviço')
        if args.backup and args.lab_action != 'restore':
            raise ValueError('--backup exige lab restore')
        if args.release and (args.action != 'service' or args.lab_action != 'deploy'):
            raise ValueError('--release exige service deploy')
        project = Path(load(root)['lab']['project']).expanduser()
        deploy = args.lab_action == 'deploy'
        if deploy and (args.action != 'service' or not args.release):
            raise ValueError('Usar service deploy --release vMAJOR.MINOR.PATCH')
        entry = project / ('deploy.py' if deploy else 'home.py' if args.action == 'service' else 'lab.py')
        if not entry.is_file() or entry.is_symlink() or project.is_symlink():
            raise ValueError('Projeto de laboratório ausente ou redirecionado; consultar o guia doméstico')
        argv = [sys.executable, str(entry), '--tag', args.release] if deploy else [sys.executable, str(entry), args.lab_action or 'plan']
        if args.execute:
            argv.append('--execute')
        if args.backup:
            argv.extend(['--backup', str(args.backup)])
        if args.json:
            argv.append('--json')
        return subprocess.call(argv)
    if args.lab_action or args.execute or args.backup or args.release or (args.active and args.action != 'doctor'):
        raise ValueError('Opções de execução incompatíveis com esta consulta')
    if args.workloads and args.action not in ('inventory', 'validate'):
        raise ValueError('--workloads exige inventory ou validate')
    if args.output:
        p = args.output.absolute()
        if p.exists() or any(v.is_symlink() for v in (p, *p.parents)) or not p.parent.is_dir():
            raise ValueError('Destino existente, redirecionado ou pasta ausente')
    data = architecture(root) if args.action == 'plan' else observe(root, args.inventory, args.private, args.workloads)
    if args.action in ('doctor', 'validate'):
        data['checks'] = assessment(data)
    if args.active:
        data['active'] = active_checks()
    if args.output:
        network.save(args.output, data)
    print(json.dumps(data, ensure_ascii=False, indent=2) if args.json else render(data))
    checks = data.get('checks', [])
    return 1 if any(r['status'] == 'bad' for r in checks) else 2 if any(r['status'] == 'unknown' for r in checks) else 0
