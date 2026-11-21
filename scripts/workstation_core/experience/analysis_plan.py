"""Select explicit read tasks from existing declarations and observation allowlists."""
from dataclasses import dataclass

from .. import catalog
from .model import DOMAINS


@dataclass(frozen=True)
class Task:
    identifier: str
    kind: str
    domain: str
    resource: str | None = None
    argument: str | None = None


class Plan:
    def __init__(self, service, domain='quick', component=None):
        if domain not in ('quick', *DOMAINS):
            raise ValueError('Escolher verificação rápida ou um domínio conhecido')
        service.initialize()
        self.service, self.domain = service, domain
        self.data, self.resources = service.data, service.resources
        self.metadata = catalog.read(service.context.root, 'catalog')
        self.packages = catalog.read(service.context.root, 'packages')
        self.system = catalog.read(service.context.root, 'system')
        self.component = catalog.resolve(self.data, component)['id'] if component else None
        selected = catalog.members(self.data, self.component) if self.component else None
        self.selected = {identifier for identifier, row in self.resources.items()
            if (selected is not None and identifier in selected) or (selected is None and (
                domain == 'quick' or row['domain'] == domain or
                domain == 'packages' and row['kind'] in ('package', 'tool', 'flatpak', 'repository', 'public-key')))}
        self.parents = {}
        for item in self.data['resources']:
            if item['kind'] == 'component':
                for member in catalog.members(self.data, item['id']):
                    self.parents.setdefault(member, []).append(item['id'])
        self.tasks = self.build()

    def build(self):
        if self.component and self.resources[self.component].get('scope_exclusion'):
            row = self.resources[self.component]
            return [Task(row['id'], 'excluded', row['domain'], row['id'])]
        tasks, kinds, units = [], set(), []
        for identifier in sorted(self.selected):
            row = self.resources[identifier]
            kind, domain = row['kind'], row['domain']
            if row.get('scope_exclusion'):
                if kind == 'component':
                    tasks.append(Task(identifier, 'excluded', domain, identifier))
                continue
            if kind == 'home':
                tasks.append(Task(identifier, 'home', domain, identifier))
            elif kind == 'system':
                group = self.system['groups'][row['desired']['group']]
                if self.domain != 'quick' or self.component or group.get('default'):
                    tasks.append(Task(identifier, 'system', domain, identifier))
            elif kind == 'verification' and (self.domain != 'quick' or self.component):
                tasks.append(Task(identifier, 'verification', domain, identifier))
            elif kind == 'service':
                declared = row.get('responsibilities', {}).get('configuration', {}).get('resources', [])
                group = self.system['groups'].get(row.get('group'), {})
                if self.domain != 'quick' or self.component:
                    if declared or row.get('desired') in ('enable', 'disable'):
                        units.append(row)
                elif row.get('desired') in ('enable', 'disable') and group.get('default'):
                    units.append(row)
            elif kind in ('package', 'flatpak', 'tool', 'repository', 'public-key'):
                kinds.add(kind)
                if kind in ('repository', 'public-key') and self.domain != 'quick':
                    tasks.append(Task(identifier, 'repository', domain, identifier))
        if 'package' in kinds:
            tasks.append(Task('inventory:rpm', 'rpm', 'packages'))
        if 'flatpak' in kinds and self.domain != 'quick':
            tasks.append(Task('inventory:flatpak', 'flatpak', 'packages'))
        if 'tool' in kinds and self.domain != 'quick':
            for kind in sorted({self.resources[i]['tool_kind'] for i in self.selected
                    if self.resources[i]['kind'] == 'tool' and self.resources[i].get('declarative')}):
                tasks.append(Task('inventory:tool:' + kind, 'tools', 'packages', argument=kind))
        if units or any(t.kind in ('system', 'verification') for t in tasks):
            tasks.extend(Task('inventory:units:' + scope, 'units', 'services', argument=scope) for scope in ('system', 'user'))
        for row in units[:64]:
            tasks.append(Task(row['id'], 'unit', row['domain'], row['id']))
        if len(units) > 64:
            tasks.append(Task('coverage:units-limit', 'unit-limit', 'services'))
        if not self.component:
            probes = ('kernel', 'selinux') if self.domain == 'quick' else self.metadata['domain_observations'][self.domain]
            tasks.extend(Task('probe:' + name, 'probe', self.domain if self.domain != 'quick' else 'system', argument=name)
                         for name in probes)
        if self.domain in ('quick', 'services', 'automation', 'packages'):
            tasks.append(Task('operations:pending', 'journals', 'automation'))
        if not self.component:
            for domain in ('desktop', 'networking'):
                if self.domain in ('quick', domain):
                    tasks.append(Task('events:' + domain, 'events', domain, argument=domain))
        # Cheap, independent work first; four in-flight probes at most.
        order = {'excluded': 0, 'events': 0, 'home': 1, 'system': 2, 'repository': 2, 'rpm': 3, 'units': 0,
                 'journals': 3, 'unit-limit': 4, 'verification': 5, 'flatpak': 6, 'tools': 6, 'unit': 7, 'probe': 8}
        return sorted(tasks, key=lambda task: (order[task.kind], task.identifier))

    def prerequisite(self, task):
        if task.kind not in ('system', 'verification'):
            return None
        resource = self.resources[task.resource]
        desired = resource.get('desired')
        group = resource.get('group') or (desired.get('group') if isinstance(desired, dict) else None)
        return self.system['groups'].get(group, {}).get('requires_unit')
