"""Offline resource view derived from authoritative manifests; never queries the host."""
import json
from pathlib import Path
import hashlib

from .sources import package_directories, regular_source, system_source
from . import binary_observations, executable_catalog, generated_units, service_contracts, unit_relations, verification

ROOT = Path(__file__).resolve().parents[2]
CLASSES = ('MANAGED', 'OBSERVED', 'EXTERNAL', 'DYNAMIC', 'UNMANAGED', 'MANUAL', 'SENSITIVE')
DOMAINS = ('system', 'packages', 'networking', 'security', 'services', 'containers', 'hardware',
           'desktop', 'storage', 'development', 'automation')
GUIDES = {'manage': 'docs/WORKSTATION.md', 'system': 'docs/SYSTEM.md',
          'packages': 'docs/RESTORE.md', 'tooling': 'docs/WORKSTATION.md',
          'external': 'docs/OPERATIONS.md', 'none': 'docs/OPERATIONS.md'}


def read(root, name):
    return json.loads((root / 'manifests' / (name + '.json')).read_text())


def evidence(root, item):
    """Evidence is repository text, not an executable or a path on the live host."""
    path = Path(item['path'])
    if path.is_absolute() or '..' in path.parts or not item['text']:
        raise ValueError('Invalid evidence path/text')
    source = root / path
    if not source.resolve().is_relative_to(root.resolve()) or not source.is_file():
        raise ValueError('Evidence outside repository or missing: ' + str(path))
    if item['text'] not in source.read_text():
        raise ValueError('Stale evidence: ' + str(path))


def build(root=ROOT):
    resources, relations = {}, []

    def add(identifier, kind, name, domain, manager, classification='MANAGED', **fields):
        if identifier in resources:
            raise ValueError('Duplicate resource: ' + identifier)
        resources[identifier] = dict(id=identifier, kind=kind, name=name, domain=domain,
            manager=manager, classification=classification, observed='unknown',
            documentation=GUIDES[manager], purpose='Unknown; see documented component relationships',
            domain_documentation='domains/' + domain + '/README.md',
            declarative=classification == 'MANAGED' and manager not in ('none', 'external'))
        resources[identifier].update(fields)

    def relate(source, target, relation, origin):
        relations.append(dict(source=source, target=target, relation=relation,
                              confidence='confirmed', evidence=origin))

    pk = read(root, 'packages')
    metadata = read(root, 'catalog')
    if metadata['schema'] != 1:
        raise ValueError('Unknown catalog schema')
    directories = package_directories(root, pk)
    for kind, folder in directories.items():
        for path in sorted(folder.iterdir()):
            if not path.is_file():
                continue
            source = str(path.relative_to(root))
            regular_source(root, source)
            is_key = kind == 'keys'
            identifier = ('rpm-key:' if is_key else 'repository:') + path.name
            groups = [g for g, spec in pk['grupos'].items() if path.name in spec.get('repos', [])]
            add(identifier, 'public-key' if is_key else 'repository', path.name, 'packages', 'packages',
                origin='manifests/packages.json', source=source,
                target=('/etc/pki/rpm-gpg/' if is_key else '/etc/yum.repos.d/') + path.name,
                desired={'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'mode': 0o644, 'uid': 0, 'gid': 0},
                groups=groups, selection='group' if kind == 'optional_repositories' else 'always')
    for group, spec in pk['grupos'].items():
        domain = metadata['package_domains'].get(group, 'packages')
        for name in spec['pacotes']:
            manual = name in pk.get('manual_packages', [])
            add('package:' + name, 'package', name, domain, 'external' if manual else 'packages',
                'MANUAL' if manual else 'MANAGED',
                origin='manifests/packages.json', group=group,
                purpose=spec['descricao'], desired='manual prerequisite when group selected' if manual else 'installed when group selected',
                repositories=spec.get('repos', []))
            for repository in spec.get('repos', []):
                relate('package:' + name, 'repository:' + repository, 'uses-repository', 'manifests/packages.json')
    for name in pk['sistema']:
        if 'package:' + name not in resources:
            add('package:' + name, 'package', name, 'packages', 'packages',
                origin='manifests/packages.json', purpose='Fedora base prerequisite',
                desired='base prerequisite; no automatic reinstall')
    for name, package in pk['comandos'].items():
        if 'package:' + package not in resources:
            add('package:' + package, 'package', package, 'packages', 'none', 'OBSERVED',
                origin='manifests/packages.json', purpose='Command provider; not an installation declaration')
        add('command:' + name, 'command', name, resources['package:' + package]['domain'], 'packages',
            'OBSERVED', origin='manifests/packages.json', purpose='Declared RPM command provider; live owner unverified')
        relate('command:' + name, 'package:' + package, 'provided-by', 'manifests/packages.json')
    for entry in read(root, 'flatpak').get('apps', []):
        identifier = 'flatpak:' + ':'.join(entry[k] for k in ('instalacao', 'id', 'branch'))
        add(identifier, 'flatpak', entry['id'], 'packages', 'packages',
            origin='manifests/flatpak.json', desired=entry)
    files = read(root, 'files')
    for entry in files['files'] + files['symlinks']:
        target = entry['target']
        add('home:' + target, 'home', target, entry.get('domain', 'desktop'), 'manage',
            origin='manifests/files.json', source=entry.get('source'), target=target,
            desired=entry, overrides=[str(p.relative_to(root)) for p in
                sorted((root / 'profiles').glob('*/home/' + target)) if p.is_file()] +
                sorted(entry.get('profiles', {}).values()))
    system = read(root, 'system')
    for name, spec in system['groups'].items():
        add('system-group:' + name, 'system-group', name,
            metadata['system_domains'].get(name, 'services'), 'system',
            purpose=spec['description'], origin='manifests/system.json',
            desired=spec, selection='default' if spec.get('default') else 'explicit')
        for source in spec.get('selinux', []):
            path = regular_source(root, source)
            identifier = 'selinux:' + path.stem
            if identifier not in resources:
                add(identifier, 'selinux', path.stem, 'hardware', 'system',
                    source=source, origin='manifests/system.json', group=name,
                    desired={'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
            relate('system-group:' + name, identifier, 'contains', 'manifests/system.json')
    for entry in system['files']:
        identifier = 'system:' + entry['path']
        system_source(root, entry)
        add(identifier, 'system', entry['path'], entry.get('domain', resources['system-group:' + entry['group']]['domain']),
            'system', origin='manifests/system.json', source=entry.get('source', 'system/root' + entry['path']),
            target=entry['path'], desired=entry)
        relate('system-group:' + entry['group'], identifier, 'contains', 'manifests/system.json')
    for definition in verification.definitions(root, system):
        fields = {k: v for k, v in definition.items() if k not in ('id', 'name', 'domain')}
        add(definition['id'], 'verification', definition['name'], definition['domain'], 'system',
            origin='manifests/system.json', purpose='Verify owned policy without reconciling dynamic or external state',
            **fields)
        if isinstance(definition['evidence'], list):
            for item in definition['evidence']:
                relate(item['resource'], definition['id'], 'validated-by', item)
        else:
            relate(definition['configuration'], definition['id'], 'validated-by', definition['evidence'])
    for group, spec in system['groups'].items():
        for action in ('enable', 'disable'):
            for unit in spec.get(action, []):
                identifier = 'service:system:' + unit
                if identifier not in resources:
                    add(identifier, 'service', unit, resources['system-group:' + group]['domain'], 'system',
                        origin='manifests/system.json', desired=action, group=group, scope='system')
                elif resources[identifier]['desired'] != action:
                    raise ValueError('Conflicting service ownership: ' + unit)
                relate('system-group:' + group, identifier, action, 'manifests/system.json')
    # Unit files, masks and dependency links have distinct declared scopes.
    for resource in list(resources.values()):
        target = resource.get('target', '')
        identity = unit_relations.unit_for_target(target)
        wanted = resource.get('desired')
        activation = unit_relations.activation_link(target, wanted.get('link') if isinstance(wanted, dict) else None)
        if identity is None and activation is None:
            continue
        scope, unit = identity or (activation['scope'], activation['unit'])
        identifier = 'service:' + scope + ':' + unit
        if identifier not in resources:
            add(identifier, 'service', unit, resource['domain'], 'none', 'OBSERVED',
                scope=scope, origin=resource['origin'],
                purpose='Managed unit configuration; effective state unknown')
        relate(identifier, resource['id'], 'activation-configured-by' if activation else 'configured-by', resource['origin'])
        if activation:
            parent = 'service:' + scope + ':' + activation['parent']
            if parent not in resources:
                add(parent, 'service', activation['parent'], 'services', 'none', 'OBSERVED',
                    scope=scope, origin=resource['origin'],
                    purpose='Target of a declared dependency link; activation state unknown')
            relations.append(dict(source=parent, target=identifier, relation=activation['relation'],
                confidence='confirmed', scope='declared-link', effective=False,
                evidence={'path': resource['origin'], 'text': target}))
    observed_units = root / 'manifests/observed/services.json'
    if observed_units.exists():
        for scope, units in read(root, 'observed/services').items():
            if scope not in ('user', 'system'):
                continue
            for unit in units:
                if unit['state'] == 'transient':
                    continue
                identifier = 'service:' + scope + ':' + unit['unit']
                if identifier not in resources:
                    add(identifier, 'service', unit['unit'], 'services', 'none', 'OBSERVED',
                        scope=scope, origin='manifests/observed/services.json',
                        purpose='Published unit observation; owner/purpose pending review')
                resources[identifier]['published_observation'] = dict(unit,
                    origin='manifests/observed/services.json', captured='unknown; inspect Git history')
    owner_path = root / 'manifests/observed/ownership.json'
    if owner_path.exists():
        observed_owners = read(root, 'observed/ownership')
        if observed_owners.get('schema') != 1:
            raise ValueError('Unknown ownership observation schema')
        for item in observed_owners['units']:
            identifier = 'service:' + item['scope'] + ':' + item['unit']
            package = 'package:' + item['package']
            if package not in resources:
                package = 'observed-package:' + item['package'] if 'observed-package:' + item['package'] in resources else package
                if package not in resources:
                    add(package, 'package', item['package'], 'packages', 'external', 'EXTERNAL',
                        origin='manifests/observed/ownership.json', purpose=item['summary'])
            if identifier not in resources:
                add(identifier, 'service', item['unit'], 'services', 'none', 'OBSERVED', scope=item['scope'],
                    origin='manifests/observed/ownership.json')
            resource = resources[identifier]
            resource.update(origin_owner=item['package'], runtime_manager='systemd',
                purpose=item['summary'], purpose_source='RPM Summary at observation time',
                activation_intent='declared' if resource.get('desired') else 'not-declared')
            if not resource['declarative'] and resources[package]['domain'] != 'packages':
                resource['domain'] = resources[package]['domain']
                resource['domain_documentation'] = 'domains/' + resource['domain'] + '/README.md'
            relations.append(dict(source=identifier, target=package, relation='provided-by', confidence='confirmed',
                scope='published-observation', captured_at=observed_owners['captured_at'],
                evidence='manifests/observed/ownership.json',
                method=item.get('provider_evidence', 'rpm-fragment')))
    for app in read(root, 'applications')['applications']:
        add('app:' + app['id'], 'application', app['name'], 'desktop', 'none',
            'OBSERVED', origin='manifests/applications.json', manual=app.get('manual', []))
        for name in app['packages']:
            relate('app:' + app['id'], 'package:' + name, 'uses-package', 'manifests/applications.json')
        for target in app['targets']:
            relate('app:' + app['id'], 'home:' + target, 'configures', 'manifests/applications.json')
        for source in app.get('provenance', []):
            path = regular_source(root, source)
            identifier = 'recipe:' + source
            if identifier not in resources:
                add(identifier, 'provenance', path.name, source.split('/')[1], 'external', 'MANUAL',
                    source=source, origin='manifests/applications.json',
                    purpose='Reviewed manual installation provenance; never applied by catalog or package adoption')
            relate('app:' + app['id'], identifier, 'manual-provenance', 'manifests/applications.json')
    tooling = read(root, 'tooling')
    for kind, key in [('vscode', 'vscode_extensions'), ('uv', 'uv_tools'), ('npm', 'npm_packages')]:
        for item in tooling[key]:
            name = item.get('id', item.get('name'))
            manual = kind == 'uv' and item.get('registry') != 'pypi'
            add('tool:' + kind + ':' + name, 'tool', name, 'packages', 'tooling',
                'MANUAL' if manual else 'MANAGED', origin='manifests/tooling.json',
                desired=item, tool_kind=kind)
    security = root / 'manifests/observed/security.json'
    if security.exists():
        baseline = read(root, 'observed/security')
        if baseline.get('schema') != 1:
            raise ValueError('Unknown security observation schema')
        for name, value in baseline['sections'].items():
            add('observation:security:' + name, 'policy-observation', name,
                'networking' if name == 'nft_tables' else 'security', 'external', value['classification'],
                origin='manifests/observed/security.json', captured_at=baseline['captured_at'],
                observed=value, purpose='Selected policy observation; not desired policy or complete authorization proof')
    # Published observations are dated evidence, never desired enable/install state.
    observed = root / 'manifests/observed/coverage.json'
    observed_coverage = {}
    if observed.exists():
        coverage = read(root, 'observed/coverage')
        observed_coverage = coverage
        for item in coverage['requested_packages']:
            if 'package:' + item['name'] not in resources:
                add('observed-package:' + item['name'], 'package', item['name'], 'packages', 'none',
                    'MANUAL' if item['kind'] in ('manual-source', 'hardware-manual') else 'OBSERVED',
                    origin='manifests/observed/coverage.json',
                    observation=item, captured=coverage['captured'])
        for item in coverage['configurations']:
            identifier = 'observed-config:' + item['name']
            prefix = '.config/' + item['name']
            subset = [r['id'] for r in resources.values() if r['kind'] == 'home' and
                      (r['target'] == prefix or r['target'].startswith(prefix + '/'))]
            add(identifier, 'configuration', item['name'], 'desktop', 'none',
                {'private-state': 'SENSITIVE', 'generated-state': 'DYNAMIC', 'workloads': 'EXTERNAL'}.get(item['kind'], 'OBSERVED'),
                origin='manifests/observed/coverage.json',
                observation=item, captured=coverage['captured'], purpose=item['reason'],
                configuration_coverage='partial' if subset else 'not-adopted',
                note='Reviewed children do not transfer ownership of the directory or remaining application state.')
            for child in subset:
                relate(identifier, child, 'contains-managed-subset', 'manifests/files.json')
    provenance = binary_observations.load(root)
    for definition in executable_catalog.definitions(list(resources.values()), observed_coverage,
                                                    provenance['entries'], binary_observations.RELATIVE):
        fields = {k: v for k, v in definition.items() if k not in ('id', 'name', 'domain', 'origin')}
        add(definition['id'], 'executable-name', definition['name'], definition['domain'], 'none', 'OBSERVED',
            origin=definition['origin'], purpose='Global executable name; declaration/observation is not current provider proof',
            **fields)
        for declaration in definition['declarations']:
            relate(definition['id'], declaration['resource'], declaration['relation'], resources[declaration['resource']]['origin'])
    for component in metadata['components']:
        identifier = 'component:' + component['id']
        add(identifier, 'component', component['name'], component['domain'], component['manager'],
            component['classification'], purpose=component['purpose'],
            origin='manifests/catalog.json', notes=component.get('notes', []))
        resources[identifier]['documentation'] = 'domains/' + component['domain'] + '/README.md'
        locations = component.get('configuration_locations', [])
        if locations:
            if (component['manager'] != 'external' or component['classification'] != 'EXTERNAL'
                    or any(not isinstance(p, str) or not p.startswith('/') or '..' in Path(p).parts for p in locations)
                    or len(set(locations)) != len(locations)):
                raise ValueError('External configuration locations require an external owner and absolute paths')
            resources[identifier]['configuration_locations'] = locations
            resources[identifier]['observation_command'] = component.get('observation_command')
            procedure = component['procedure']
            if not procedure.endswith('.md') or not (root / procedure).is_file() or Path(procedure).is_absolute() or '..' in Path(procedure).parts:
                raise ValueError('Missing external component procedure')
            resources[identifier]['procedure'] = procedure
        for member in component['resources']:
            relate(identifier, member, 'includes', 'manifests/catalog.json')
    unit_edges, unresolved = unit_relations.collect(root, list(resources.values()))
    for relation in unit_edges:
        if relation['target'] not in resources:
            _, scope, name = relation['target'].split(':', 2)
            add(relation['target'], 'service', name, 'services', 'none', 'OBSERVED', scope=scope,
                origin=relation['evidence']['path'], purpose='Referenced unit; configuration and activation unknown')
    relations.extend(unit_edges)
    for relation in metadata['relations']:
        if relation['confidence'] not in ('confirmed', 'inferred', 'unknown'):
            raise ValueError('Invalid confidence')
        evidence(root, relation['evidence'])
        relations.append(relation)
    binary_observations.project(resources, relations, add)
    generated_units.project(root, resources, relations, add)
    for relation in relations:
        for endpoint in ('source', 'target'):
            if relation[endpoint] not in resources:
                raise ValueError('Unknown relation endpoint: ' + relation[endpoint])
    service_contracts.annotate(root, resources, relations)
    for item in resources.values():
        if item['domain'] not in DOMAINS or item['classification'] not in CLASSES:
            raise ValueError('Invalid domain/classification: ' + item['id'])
        if not (root / item['documentation']).is_file():
            raise ValueError('Missing documentation: ' + item['documentation'])
        if not (root / item['domain_documentation']).is_file():
            raise ValueError('Missing domain documentation: ' + item['domain_documentation'])
    for field, groups in [('package_domains', pk['grupos']), ('system_domains', system['groups'])]:
        if not set(metadata[field]) <= set(groups):
            raise ValueError('Unknown group in ' + field)
    return dict(schema=1, resources=sorted(resources.values(), key=lambda r: r['id']),
                relations=relations, unresolved_relationships=unresolved)


def resolve(data, query):
    resources = data['resources']
    for identifier in (query, 'component:' + query, 'app:' + query, 'package:' + query, 'binary:' + query):
        found = next((r for r in resources if r['id'] == identifier), None)
        if found:
            return found
    raise ValueError('Unknown resource: ' + query)


def members(data, identifier):
    """Expand membership only; a dependency does not transfer ownership or scope."""
    result, pending = set(), [identifier]
    while pending:
        current = pending.pop()
        if current in result:
            continue
        result.add(current)
        pending.extend(r['target'] for r in data['relations'] if r['source'] == current and
                       r['relation'] in ('includes', 'contains', 'uses-package', 'configures',
                                         'configured-by', 'activation-configured-by', 'contains-managed-subset',
                                         'manual-provenance', 'uses-repository', 'validated-by', 'enable', 'disable'))
    return result


def inspect(data, query):
    resource = resolve(data, query)
    identifiers = members(data, resource['id'])
    return dict(resource=resource, resources=[r for r in data['resources'] if r['id'] in identifiers],
                relations=[r for r in data['relations'] if r['source'] in identifiers or r['target'] in identifiers],
                procedures={'change': resource.get('procedure', GUIDES[resource['manager']]),
                            'validate': resource.get('procedure', 'docs/OPERATIONS.md'),
                            'recover': resource.get('procedure', 'docs/RECOVERY.md')})


def dependencies(data, query, reverse=False):
    identifier = resolve(data, query)['id']
    # Transitive reachability; cycles terminate and relation types remain explicit.
    seen, pending, edges = set(), [identifier], []
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        for relation in data['relations']:
            if relation['target' if reverse else 'source'] == current:
                edges.append(relation)
                pending.append(relation['source' if reverse else 'target'])
    return dict(resource=identifier, reverse=reverse,
                resources=[r for r in data['resources'] if r['id'] in seen], relations=edges)


def mermaid(data):
    identifiers = {r['id']: 'n' + str(i) for i, r in enumerate(data['resources'])}
    lines = ['flowchart LR']
    for resource in data['resources']:
        # JSON-quoted labels and escaped HTML prevent labels becoming graph syntax.
        label = resource['id'].replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;').replace('>', '&gt;')
        lines.append(f'  {identifiers[resource["id"]]}["{label}"]')
    for edge in data['relations']:
        label = edge['relation'] + ' (' + edge['confidence'] + ')'
        lines.append(f'  {identifiers[edge["source"]]} -->|{json.dumps(label)}| {identifiers[edge["target"]]}')
    return '\n'.join(lines)
