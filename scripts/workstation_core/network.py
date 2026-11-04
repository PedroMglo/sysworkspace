"""On-demand network observations; no network policy writer or service activation."""
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import time

from . import network_checks

ACTIONS = ('status', 'diagnose', 'benchmark', 'routes', 'firewall', 'vpn',
           'optimize', 'diff', 'validate', 'rollback', 'compare')


def add_parser(subs):
    p = subs.add_parser('network', help='Diagnóstico pontual; não altera políticas de rede')
    p.add_argument('action', choices=ACTIONS, nargs='?', default='status')
    p.add_argument('--json', action='store_true')
    p.add_argument('--execute', action='store_true', help='Só benchmark: um Speedtest com tráfego elevado')
    p.add_argument('--server-id', type=int)
    p.add_argument('--before', type=Path)
    p.add_argument('--after', type=Path)
    p.add_argument('--output', type=Path, help='Snapshot privado; não sobrescreve ficheiros')


def run(argv, timeout=10):
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                           stdin=subprocess.DEVNULL, env=dict(os.environ, LC_ALL='C'))
        return dict(available=p.returncode == 0, rc=p.returncode, text=p.stdout)
    except (OSError, subprocess.TimeoutExpired):
        return dict(available=False, rc=None, text='')


def textfile(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def interfaces():
    result = []
    for p in sorted(Path('/sys/class/net').iterdir()):
        if p.name not in ('eth0', 'proton0', 'tailscale0', 'pvpnksintrf1'):
            continue
        row = dict(name=p.name)
        for key in ('operstate', 'mtu', 'speed', 'duplex', 'carrier'):
            row[key] = textfile(p / key)
        row['counters'] = {k: textfile(p / 'statistics' / k) for k in
                           ('rx_bytes', 'tx_bytes', 'rx_errors', 'tx_errors', 'rx_dropped', 'tx_dropped')}
        result.append(row)
    return result


def firewall():
    base = Path('/run/netmap')
    try:
        status = json.loads((base / 'status.json').read_text())
        age = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(status['timestamp'])).total_seconds()
        sources = status['sources']
        complete = all(sources.get(k, {}).get('rc') == 0 for k in
                       ('nft.txt', 'nft-tables.txt', 'wg.txt', 'ss.txt', 'firewalld.txt'))
        return dict(available=0 <= age <= 900 and complete, age_seconds=round(age), sources=sources,
                    scope='Export existente; não atualizado automaticamente. Regras completas permanecem privadas.')
    except (OSError, ValueError, KeyError, TypeError):
        return dict(available=False, scope='Export indisponível; não significa firewall vazio.')


def status(root):
    services = {u: run(['systemctl', 'is-active', u]) for u in
                ('NetworkManager', 'systemd-resolved', 'firewalld', 'tailscaled', 'docker',
                 'proton-tailscale-routing')}
    # resolvectl may activate its D-Bus service: passive views must not do that.
    links = (network_checks.rede(root).dns_links()
             if services['systemd-resolved']['text'].strip() == 'active' else None)
    dns = None if links is None else [dict(device=r['dev'], default=r['default'],
        root_domain=r['root_domain'], server_count=len(r['servers'].split())) for r in links]
    return dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(),
                interfaces=interfaces(), dns=dns, routes=network_checks.route_decisions(root),
                services=services, firewall=firewall(),
                limitations=['Presença de interface/serviço e rota não prova kill switch, tráfego ou acesso remoto.',
                             'Sem consulta de IP público, perfis autenticados ou ativação de serviços.'])


def performance():
    return dict(ethernet={k: run(['ethtool', *v, 'eth0']) for k, v in
                         {'link': [], 'driver': ['-i'], 'offload': ['-k'], 'rings': ['-g'],
                          'channels': ['-l'], 'eee': ['--show-eee'], 'stats': ['-S']}.items()},
                qdisc=run(['tc', '-s', 'qdisc', 'show', 'dev', 'eth0']),
                tunnel_qdisc=run(['tc', '-s', 'qdisc', 'show', 'dev', 'proton0']),
                tcp=run(['sysctl', 'net.ipv4.tcp_congestion_control', 'net.core.default_qdisc',
                         'net.ipv4.tcp_available_congestion_control', 'net.ipv4.tcp_ecn',
                         'net.ipv4.tcp_rmem', 'net.ipv4.tcp_wmem', 'net.ipv4.tcp_mtu_probing']))


def counters():
    """Global counters, not attribution to Speedtest. Keep raw addresses out."""
    cpu = {}
    for line in (textfile('/proc/stat') or '').splitlines():
        key, *values = line.split()
        if re.fullmatch(r'cpu\d*', key):
            cpu[key] = [int(v) for v in values[:8]]
    tcp = {}
    lines = (textfile('/proc/net/snmp') or '').splitlines()
    for i in range(len(lines) - 1):
        if lines[i].startswith('Tcp:') and lines[i + 1].startswith('Tcp:'):
            tcp = dict(zip(lines[i].split()[1:], map(int, lines[i + 1].split()[1:])))
            break
    return dict(cpu=cpu, tcp=tcp, interfaces=interfaces(),
                softnet=textfile('/proc/net/softnet_stat'))


def ping_summary(result):
    text = result['text']
    loss = re.search(r'([\d.]+)% packet loss', text)
    rtt = re.search(r'= ([\d.]+)/([\d.]+)/([\d.]+)/([\d.]+) ms', text)
    return dict(available=result['available'], loss_percent=float(loss[1]) if loss else None,
                rtt_ms=dict(zip(('min', 'mean', 'max', 'mdev'), map(float, rtt.groups()))) if rtt else None)


def speed_summary(raw):
    """Allowlist: never retain externalIp, internalIp, server IP/host or result URL."""
    result = {k: raw.get(k) for k in ('timestamp', 'packetLoss')}
    result['server'] = {k: raw.get('server', {}).get(k) for k in ('id', 'name', 'location', 'country')}
    result['ping'] = {k: raw.get('ping', {}).get(k) for k in ('jitter', 'latency', 'low', 'high')}
    for phase in ('download', 'upload'):
        src = raw.get(phase, {})
        result[phase] = {k: src.get(k) for k in ('bandwidth', 'bytes', 'elapsed')}
        result[phase]['Mbps'] = src['bandwidth'] * 8 / 1e6 if isinstance(src.get('bandwidth'), (int, float)) else None
        result[phase]['latency'] = {k: src.get('latency', {}).get(k) for k in ('iqm', 'low', 'high', 'jitter')}
    return result


def benchmark(root, server_id=None):
    before = status(root)
    probes = before['routes']['probes']
    v4 = next(r for r in probes if r['probe'] == 'v4')
    if not v4['available'] or v4['data']['device'] != 'proton0':
        raise ValueError('Benchmark recusado: rota IPv4 observada não confirmou proton0.')
    ping = ['ping', '-n', '-I', 'proton0', '-i', '0.2', '-W', '2', '-w', '8', '-c', '20', '1.1.1.1']
    idle = ping_summary(run(ping, timeout=12))
    start = counters()
    samples = []
    command = [str(Path.home() / '.local/bin/speedtest'), '--format=json', '--progress=no', '--interface=proton0']
    if server_id is not None:
        command.append('--server-id=' + str(server_id))
    # No automatic license acceptance. The installed client's native decision persists.
    import tempfile
    with tempfile.TemporaryFile(mode='w+t') as out, tempfile.TemporaryFile(mode='w+t') as err:
        p = subprocess.Popen(command, stdout=out, stderr=err, stdin=subprocess.DEVNULL)
        t0 = time.monotonic()
        try:
            while p.poll() is None:
                if time.monotonic() - t0 > 180:
                    raise ValueError('Speedtest excedeu 180 segundos')
                samples.append(dict(elapsed=round(time.monotonic() - t0, 2), counters=counters()))
                time.sleep(1)
            if p.returncode:
                raise ValueError('Speedtest falhou; código ' + str(p.returncode) + '; sem aceitar licenças automaticamente')
            out.seek(0)
            speed = speed_summary(json.load(out))
        finally:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
    return dict(schema=1, captured_at=before['captured_at'], before=before, idle=idle,
                speedtest=speed, samples=samples, counters_before=start, counters_after=counters(),
                after=status(root), scope='Um teste, túnel proton0; contadores globais incluem tráfego concorrente.',
                limitations=['Latência sob carga vem do servidor Ookla; ICMP idle usa destino distinto.',
                             'Sem comparação fora da VPN; não permite localizar sozinho a fila responsável.'])


def save(path, data):
    path = path.absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('Destino com symlink recusado')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')


def handle(args, root):
    if args.output:
        destination = args.output.absolute()
        if any(p.is_symlink() for p in (destination, *destination.parents)):
            raise ValueError('Destino com symlink recusado')
        if destination.exists() or not destination.parent.is_dir():
            raise ValueError('Destino já existe ou pasta ausente; nenhuma recolha iniciada')
    if args.execute and args.action != 'benchmark':
        raise ValueError('--execute só é válido para benchmark')
    if args.server_id is not None and (args.action != 'benchmark' or args.server_id <= 0):
        raise ValueError('--server-id exige benchmark e um inteiro positivo')
    if args.action != 'compare' and (args.before or args.after):
        raise ValueError('--before/--after exigem compare')
    if args.action in ('diff', 'validate'):
        from . import catalog, drift
        import workstation
        components = [r['id'] for r in catalog.build(root)['resources']
                      if r['kind'] == 'component' and r['domain'] == 'networking']
        reports = [drift.collect(workstation, Path.home(), 'original',
                   system_groups=['network'], component=c) for c in components]
        data = dict(schema=1, components=reports, summary={k: sum(r['summary'][k] for r in reports)
                    for k in ('ok', 'drift', 'unknown', 'excluded')},
                    scope='Todos os componentes networking; contagens por componente podem sobrepor recursos.')
        if args.output:
            save(args.output, data)
        print(json.dumps(data, ensure_ascii=False, indent=2) if args.json else
              'Rede — ' + args.action + '\n' + str(data['summary']))
        return (2 if data['summary']['unknown'] else 1 if data['summary']['drift'] else 0) if args.action == 'validate' else 0
    if args.action == 'compare':
        if not args.before or not args.after:
            raise ValueError('compare exige --before e --after')
        data = compare(json.loads(args.before.read_text()), json.loads(args.after.read_text()))
    elif args.action == 'rollback':
        data = dict(applied=False, procedure='docs/RECOVERY.md',
                    commands=['sysworkspace history --layer system --execute',
                              'sysworkspace rollback --help'],
                    warning='Selecionar journal e rever acesso local. Restaurar ficheiros não recompõe VPN/DHCP/runtime.')
    elif args.action == 'benchmark':
        data = benchmark(root, args.server_id) if args.execute else dict(execute=False,
            plan='Um Speedtest Ookla via proton0; até vários GB; ICMP idle, amostras CPU/TCP/interfaces a cada segundo.',
            command='sysworkspace network benchmark --execute --output local/network/benchmark.json',
            note='Sem bypass VPN, sem aceitação automática de licenças. Use --server-id para comparação controlada.')
    elif args.action == 'firewall':
        data = firewall()
    elif args.action == 'routes':
        data = network_checks.route_decisions(root)
    else:
        data = status(root)
        if args.action in ('diagnose', 'optimize'):
            data['performance'] = performance()
        if args.action == 'optimize':
            data['plan'] = [
                'Nenhuma alteração automática. Comparar >=2 medições controladas antes de tuning.',
                'fq_codel no endpoint não controla necessariamente a fila de download no gateway.',
                'Só testar SQM no gateway após identificar equipamento, capacidade e plano de recuperação.',
                'Não alterar BBR, offloads, EEE, ring, MTU ou rotas sem hipótese e ensaio de uma variável.']
    if args.output:
        save(args.output, data)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print(render(args.action, data))
    return 0


def render(action, data):
    lines = ['Rede — ' + action]
    for row in data.get('interfaces', []):
        line = f"{row['name']}: {row['operstate']}; MTU {row['mtu']}"
        if row['name'] == 'eth0':
            line += f"; {row['speed'] or '?'} Mb/s {row['duplex'] or ''}"
        lines.append(line)
    routes = data.get('routes', data)
    for row in routes.get('probes', []):
        value = row.get('data') or {}
        lines.append(f"{row['probe']}: {value.get('device', 'indisponível')} (tabela {value.get('table') or 'não reportada'})")
    if 'dns' in data:
        lines.append('DNS: ' + ('indisponível' if data['dns'] is None else
                     ', '.join(r['device'] + (' (~.)' if r['root_domain'] else ' (específico)') for r in data['dns'])))
    if 'firewall' in data:
        lines.append('Export firewall: ' + ('recente, fontes rc=0' if data['firewall']['available'] else 'incompleto/desatualizado'))
    for unit, row in data.get('services', {}).items():
        lines.append(unit + ': ' + (row['text'].strip() or 'indisponível'))
    for line in data.get('plan', []) if isinstance(data.get('plan'), list) else []:
        lines.append(line)
    if 'speedtest' in data:
        speed = data['speedtest']
        lines.append(f"Download {speed['download']['Mbps']} Mbps; upload {speed['upload']['Mbps']} Mbps")
        lines.append('Latência/servidor: ' + json.dumps(dict(ping=speed['ping'], server=speed['server'])))
        for phase in ('download', 'upload'):
            latency = speed[phase]['latency']
            lines.append(f"{phase}: latência IQM {latency['iqm']} ms; pico {latency['high']} ms; jitter {latency['jitter']} ms")
        lines.append(f"Perda Ookla: {speed['packetLoss']}%")
    if action in ('firewall', 'rollback') or data.get('execute') is False:
        lines.append(json.dumps(data, ensure_ascii=False, indent=2))
    if 'summary' in data:
        lines.append(json.dumps(data['summary'], ensure_ascii=False))
    if 'alerts' in data:
        lines.extend(data['alerts'] or ['Sem regressões nos limiares comparados; não prova estabilidade.'])
    if 'performance' in data:
        for key, value in data['performance']['ethernet'].items():
            lines.append(key + ': ' + (value['text'].strip() if value['available'] else 'indisponível'))
        for key in ('qdisc', 'tunnel_qdisc', 'tcp'):
            lines.append(key + ': ' + data['performance'][key]['text'].strip())
    lines.extend(data.get('limitations', []))
    return '\n'.join(lines)


def compare(before, after):
    rows, alerts = [], []
    a, b = before['speedtest'], after['speedtest']
    same_server = a['server']['id'] == b['server']['id']
    for phase in ('download', 'upload'):
        old, new = a[phase]['Mbps'], b[phase]['Mbps']
        rows.append(dict(metric=phase + '_Mbps', before=old, after=new))
        if old and new is not None and new < old * .8:
            alerts.append(phase + ': throughput caiu mais de 20%; investigar condições concorrentes.')
        old, new = a[phase]['latency']['iqm'], b[phase]['latency']['iqm']
        rows.append(dict(metric=phase + '_loaded_ms', before=old, after=new))
        if old is not None and new is not None and new > max(old * 1.2, old + 10):
            alerts.append(phase + ': latência aumentou >20% e >10 ms.')
    if not same_server:
        alerts.insert(0, 'Servidores diferentes: comparação não controlada.')
    return dict(schema=1, summary=rows, alerts=alerts, same_server=same_server,
                scope='Alertas heurísticos; verificar VPN, hora, servidor e tráfego concorrente antes de atribuir causa.')
