"""Read adapters for guided analysis; no deployment, authorization or workload start."""
import ipaddress
import json
from pathlib import Path
import stat

from .. import audit, drift, effective_units, tool_state, verification
from ..package_transactions import identity, rpm_records
from ..paths import safe_path
from .model import MAX_SELECTED_BYTES
from . import recent_events


class Unavailable(ValueError):
    """A fixed, public reason for declining an unsafe or unavailable observation."""


DEFERRED_PROBES = {
    'firewall_zones': 'A API firewalld pode solicitar autorização; usar a revisão explícita de firewall.',
    'firewall_persistent_zones': 'A API firewalld pode solicitar autorização; os ficheiros declarados são comparados separadamente.',
    'firewalld_configuration': 'O servidor firewalld pode solicitar autorização mesmo numa consulta; esta análise não abre esse diálogo.',
    'ssh_policy': 'O teste efetivo SSH pode aceder a material de autenticação; requer o procedimento de revisão próprio.'}


def passive_property(service, path, interface, property_name):
    """Read a fixed property without activating its service or allowing interaction."""
    result = json.loads(audit.command(['busctl', '--auto-start=no', '--allow-interactive-authorization=no',
        '--timeout=5', '--json=short', 'call', service, path,
        'org.freedesktop.DBus.Properties', 'Get', 'ss', interface, property_name]))
    if (not isinstance(result, dict) or set(result) != {'type', 'data'} or result['type'] != 'v'
            or not isinstance(result['data'], list) or len(result['data']) != 1):
        raise Unavailable('Propriedade passiva indisponível; nenhum daemon foi iniciado')
    return result['data'][0]


def power_profile():
    value = passive_property('org.freedesktop.UPower.PowerProfiles', '/org/freedesktop/UPower/PowerProfiles',
                             'org.freedesktop.UPower.PowerProfiles', 'ActiveProfile')
    if (not isinstance(value, dict) or set(value) != {'type', 'data'} or value['type'] != 's'
            or value['data'] not in ('balanced', 'performance', 'power-saver')):
        raise Unavailable('Formato do perfil de energia não suportado')
    return value['data']


def dns_servers():
    value = passive_property('org.freedesktop.resolve1', '/org/freedesktop/resolve1',
                             'org.freedesktop.resolve1.Manager', 'DNS')
    if (not isinstance(value, dict) or set(value) != {'type', 'data'} or value['type'] != 'a(iiay)'
            or not isinstance(value['data'], list) or len(value['data']) > 256):
        raise Unavailable('Formato da propriedade DNS não suportado; não presumir ausência de servidores')
    rows = []
    for row in value['data']:
        if (not isinstance(row, list) or len(row) != 3 or type(row[0]) is not int or not 0 <= row[0] < 2**31
                or type(row[1]) is not int or row[1] not in (2, 10) or not isinstance(row[2], list)
                or len(row[2]) != (4 if row[1] == 2 else 16)
                or any(type(byte) is not int or not 0 <= byte <= 255 for byte in row[2])):
            raise Unavailable('Endereço DNS não suportado; dados não interpretados como configuração desejada')
        rows.append(dict(interface_index=row[0], family='ipv4' if row[1] == 2 else 'ipv6',
                         address=str(ipaddress.ip_address(bytes(row[2])))))
    return dict(servers=rows, scope='Só propriedade DNS carregada: sem resolução de nomes, fallback, TLS, domínios ou prova de fugas')


class Observations:
    def __init__(self, service):
        self.service = service
        self.context = service.context

    def native(self):
        if self.context.home != Path.home().absolute():
            raise Unavailable('HOME alternativo: não misturar sondas da sessão ativa com este ambiente selecionado')

    def home(self, resource):
        value = self.service.changes(resource['id'])
        return {key: value[key] for key in ('captured_at', 'findings', 'scope')}

    def rpm(self, names):
        self.native()
        rows = []
        for record in rpm_records():
            if record.startswith('gpg-pubkey\t'):
                continue  # Public-key pseudo records are not software packages.
            if '\t' in record:
                name, evra = record.split('\t')
                row = dict(name=name, evra=evra, selectable_identity=False)
            else:
                row = identity(record)
            rows.append(row)
        return [row for row in rows if row['name'] in names]

    def flatpak(self):
        self.native()
        import workstation
        rows = []
        for scope in workstation.flatpak_scopes():
            text = audit.command(['flatpak', 'list', '--app', '--' + scope,
                                  '--columns=application,origin,branch,arch'])
            for line in text.splitlines():
                fields = line.split('\t')
                if len(fields) != 4:
                    raise Unavailable('Metadados Flatpak incompletos; não inferir ausência')
                rows.append(dict(zip(('id', 'remote', 'branch', 'arch', 'scope'), [*fields, scope])))
        return rows

    def units(self, user):
        self.native()
        import workstation
        return workstation.collect_units(user, reader=audit.command)

    def unit(self, resource, data):
        self.native()
        index = effective_units.unit_configuration.declarations(data, self.context.home)
        return effective_units.observe(resource['scope'], resource['name'], False, audit.command, index)

    def system(self, resource):
        self.native()
        import system
        if self.context.root != system.ROOT:
            raise Unavailable('O gestor de sistema carregado pertence a outro checkout')
        state, _, _ = system.compare_file(resource['desired'], read_limit=MAX_SELECTED_BYTES)
        return state

    def verify(self, resource):
        self.native()
        if resource['verifier'] == 'zone':
            raise Unavailable(DEFERRED_PROBES['firewall_zones'])
        return verification.observe(resource, self.context.root)

    def probe(self, name):
        self.native()
        if name in DEFERRED_PROBES:
            raise Unavailable(DEFERRED_PROBES[name])
        if name == 'power':
            return dict(classification='DYNAMIC', data=power_profile())
        if name == 'dns_servers':
            return dict(classification='DYNAMIC', data=dns_servers())
        classification, operation = audit.probes(self.context.home)[name]
        value = operation()
        if name in ('system_services', 'system_timers', 'user_services', 'user_timers'):
            scope = 'user' if name.startswith('user_') else 'system'
            excluded = {r['name'] for r in self.service.resources.values()
                        if r['kind'] == 'service' and r.get('scope') == scope and r.get('scope_exclusion')}
            value = [row for row in value if row.get('unit') not in excluded]
        return dict(classification=classification, data=value)

    def tools(self, kind):
        self.native()
        if kind == 'vscode':
            path = safe_path(self.context.home, '.vscode/extensions/extensions.json')
            try:
                info = path.lstat()
            except FileNotFoundError:
                pass
            else:
                if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_SELECTED_BYTES:
                    raise Unavailable('Metadados de extensões externos ou demasiado grandes')
        return tool_state.observe(kind, self.context.home, audit.command)

    def journals(self):
        return self.service.operations(), self.service.package_operations()

    def events(self, domain):
        self.native()
        return recent_events.read(domain)

    def repository(self, resource):
        self.native()
        path = safe_path(Path('/'), resource['target'].lstrip('/'))
        try:
            info = path.lstat()
        except FileNotFoundError:
            pass
        else:
            if stat.S_ISREG(info.st_mode) and info.st_size > MAX_SELECTED_BYTES:
                raise Unavailable('Ficheiro de repositório demasiado grande para esta leitura')
        return drift.repository_state(resource['target'], resource.get('existing_key_link'))
