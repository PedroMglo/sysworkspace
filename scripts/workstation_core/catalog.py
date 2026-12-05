"""Offline resource view derived from authoritative manifests; never queries the host."""
import json
from pathlib import Path
import hashlib
import re

from .sources import home_install_policy, package_directories, regular_source, system_source
from . import package_selection, repository_bootstrap, repository_sources
from . import scope_exclusions
from . import tool_state
from . import application_services, application_state, binary_observations, dms_layout, dms_rules, executable_catalog, generated_input_policy, generated_units, manual_apps, ownership_observations, package_metadata, package_policy, service_authorities, service_contracts, unit_relations, verification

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
    if 'external_references' in item:
        service_authorities.references(item['external_references'])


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
    requirements = package_selection.validate_requirements(pk)
    metadata = read(root, 'catalog')
    if metadata['schema'] != 1:
        raise ValueError('Unknown catalog schema')
    preserved_references = scope_exclusions.observation_references(root, metadata)
    directories = package_directories(root, pk)
    key_links = repository_bootstrap.key_links(root, pk)
    for kind, folder in directories.items():
        for path in sorted(folder.iterdir()):
            if not path.is_file():
                continue
            source = str(path.relative_to(root))
            regular_source(root, source)
            is_key = kind == 'keys'
            identifier = ('rpm-key:' if is_key else 'repository:') + path.name
            groups = [g for g, spec in pk['grupos'].items() if path.name in spec.get('repos', [])]
            content = path.read_bytes()
            add(identifier, 'public-key' if is_key else 'repository', path.name, 'packages', 'packages',
                origin='manifests/packages.json', source=source,
                target=('/etc/pki/rpm-gpg/' if is_key else '/etc/yum.repos.d/') + path.name,
                desired={'sha256': (hashlib.sha256(content).hexdigest() if is_key
                                    else repository_bootstrap.repository_content_hash(content)),
                         'mode': 0o644, 'uid': 0, 'gid': 0},
                install_policy=repository_bootstrap.POLICY, transaction_manager='system',
                management_scope='bootstrap-and-verification; existing differences require review, not replacement',
                groups=groups, selection='group' if kind == 'optional_repositories' else 'always')
            if is_key and path.name in key_links:
                resources[identifier]['existing_key_link'] = key_links[path.name]
    component_repositories = repository_sources.declarations(root, pk)
    for name, spec in component_repositories.items():
        domains = {metadata['package_domains'].get(group, 'packages') for group in spec['groups']}
        domain = next(iter(domains)) if len(domains) == 1 else 'packages'
        for is_key, filename, path in [(False, name, spec['source']),
                                      *[(True, filename, path) for filename, path in spec['keys'].items()]]:
            identifier = ('rpm-key:' if is_key else 'repository:') + filename
            if identifier in resources:
                resources[identifier]['groups'] = sorted(set(resources[identifier]['groups']) | set(spec['groups']))
                shared_domains = {metadata['package_domains'].get(group, 'packages')
                                  for group in resources[identifier]['groups']}
                resources[identifier]['domain'] = next(iter(shared_domains)) if len(shared_domains) == 1 else 'packages'
            else:
                add(identifier, 'public-key' if is_key else 'repository', filename, domain, 'packages',
                    origin='manifests/packages.json', source=str(path.relative_to(root)),
                    target=('/etc/pki/rpm-gpg/' if is_key else '/etc/yum.repos.d/') + filename,
                    desired={'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'mode': 0o644, 'uid': 0, 'gid': 0},
                    install_policy=repository_bootstrap.POLICY, transaction_manager='system',
                    management_scope='bootstrap-and-verification; vendor updates remain external and differences require review',
                    groups=spec['groups'].copy(), selection='group')
            if is_key:
                relate('repository:' + name, identifier, 'bootstrap-key', 'manifests/packages.json')
    for group, spec in pk['grupos'].items():
        domain = metadata['package_domains'].get(group, 'packages')
        for name in spec['pacotes']:
            manual = name in pk.get('manual_packages', [])
            add('package:' + name, 'package', name, domain, 'external' if manual else 'packages',
                'MANUAL' if manual else 'MANAGED',
                origin='manifests/packages.json', group=group,
                purpose=spec['descricao'], desired='manual prerequisite when group selected' if manual else 'installed when group selected',
                repositories=spec.get('repos', []))
            if name in requirements:
                resources['package:' + name]['version_requirement'] = requirements[name].copy()
                resources['package:' + name]['purpose'] = requirements[name]['purpose']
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
        bootstrap = home_install_policy(entry) == 'create-only'
        add('home:' + target, 'home', target, entry.get('domain', 'desktop'), 'manage',
            'DYNAMIC' if bootstrap else 'MANAGED',
            origin='manifests/files.json', source=entry.get('source'), target=target,
            desired=entry, overrides=[str(p.relative_to(root)) for p in
                sorted((root / 'profiles').glob('*/home/' + target)) if p.is_file()] +
                sorted(entry.get('profiles', {}).values()))
        if bootstrap:
            resources['home:' + target].update(
                installation_policy='create-only', application_writer=entry['application_writer'],
                managed_scope='Initial creation only; existing regular content and mode belong to the declared external writer')
        elif home_install_policy(entry) == 'toml-fragment':
            resources['home:' + target].update(
                managed_scope='Reviewed TOML fragment leaves and file mode; other values remain application-owned',
                comparison_scope='toml-keys',
                initial_metadata_paths=entry.get('toml_initial_keys', []))
        elif entry.get('dms_window_rules'):
            resources['home:' + target].update(
                managed_scope='User DMS-RULE blocks and file mode; reserved automatic blocks remain application-owned',
                comparison_scope='dms-user-window-rules',
                application_owned_rule_ids=sorted(dms_rules.APPLICATION_RULE_IDS))
        elif entry.get('dms_layout_state'):
            resources['home:' + target].update(
                managed_scope='Two xray inputs and file mode; source geometry is initial fallback only',
                comparison_scope='dms-layout-state', managed_input_fields=list(dms_layout.INPUT_FIELDS),
                application_owned_output='Geometry and dynamic bar/island/frame targets',
                activation='DMS must regenerate after input changes; the HOME manager does not restart it')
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
    ownership_observations.project(root, resources, relations, add)
    applications = read(root, 'applications')['applications']
    application_fields = {'id', 'name', 'domain', 'packages', 'targets', 'manual', 'provenance',
                          'local_config_namespaces', 'service_policies'}
    if (not isinstance(applications, list)
            or any(not isinstance(app, dict) or set(app) - application_fields for app in applications)):
        raise ValueError('Unsupported application metadata fields or structure; no unknown fields are ignored')
    home_resources = [r for r in resources.values() if r['kind'] == 'home']
    local_policies = application_state.policies(applications,
        {r['target'] for r in home_resources},
        partial_targets={r['target'] for r in home_resources
                         if r['desired'].get('ini_keys') is True or 'json_keys' in r['desired']
                         or r['desired'].get('install_policy') == 'toml-fragment'})
    for app in applications:
        add('app:' + app['id'], 'application', app['name'], app.get('domain', 'desktop'), 'none',
            'OBSERVED', origin='manifests/applications.json', manual=app.get('manual', []),
            local_config_namespaces=app.get('local_config_namespaces', []))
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
                installation = manual_apps.contract(root, json.loads(path.read_text()))
                if installation:
                    resources[identifier]['manual_installation'] = installation
            installation = resources[identifier].get('manual_installation')
            if installation and installation['application'] != app['id']:
                raise ValueError('Manual recipe application does not match its registered owner')
            relate('app:' + app['id'], identifier, 'manual-provenance', 'manifests/applications.json')
    tooling = read(root, 'tooling')
    tool_state.python_requests(tooling)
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
    capture_policy = package_policy.validate(read(root, 'capture-policy'))
    package_decisions = capture_policy['packages']
    input_preservations = generated_input_policy.policies(capture_policy)
    executable_preservations = executable_catalog.preservation_policies(root, capture_policy)
    if observed.exists():
        coverage = read(root, 'observed/coverage')
        observed_coverage = coverage
        for item in coverage['requested_packages']:
            declared = resources.get('package:' + item['name'])
            if declared:
                # A later declaration must not erase the dated classification or
                # break existing qualified observation queries.
                declared.setdefault('query_aliases', []).append('observed-package:' + item['name'])
                declared['published_package_decision'] = dict(source='manifests/observed/coverage.json',
                    captured=coverage['captured'], decision=dict(item), current_presence_verified=False,
                    scope='Historical classification only; not desired installation, payload integrity or current presence')
            if 'package:' + item['name'] not in resources:
                identifier = 'observed-package:' + item['name']
                classification = 'MANUAL' if item['kind'] in ('manual-source', 'hardware-manual') else 'OBSERVED'
                if identifier not in resources:
                    add(identifier, 'package', item['name'], 'packages', 'none', classification,
                        origin='manifests/observed/coverage.json', purpose=item['reason'],
                        documentation='domains/packages/OBSERVED.md')
                resources[identifier].update(classification=classification, observation=item, captured=coverage['captured'])
        for item in coverage['configurations']:
            identifier = 'observed-config:' + item['name']
            prefix = '.config/' + item['name']
            subset = [r['id'] for r in resources.values() if r['kind'] == 'home' and
                      (r['target'] == prefix or r['target'].startswith(prefix + '/'))]
            canonical = resources.get('home:' + prefix)
            if (item['kind'] == 'managed-subset' and canonical and canonical.get('source') and canonical['declarative']
                    and len(subset) == 1
                    and 'link' not in canonical['desired'] and not canonical['desired'].get('ini_keys')
                    and 'json_keys' not in canonical['desired'] and not canonical['desired'].get('dms_window_rules')
                    and canonical['desired'].get('install_policy') != 'toml-fragment'
                    and not canonical['desired'].get('dms_layout_state')):
                canonical.setdefault('query_aliases', []).append(identifier)
                canonical['published_configuration_observation'] = dict(item, captured=coverage['captured'],
                    origin='manifests/observed/coverage.json', scope='Directory-entry name only; not live type or content')
                continue
            owned = []
            for child in subset:
                declaration = resources[child]
                desired = declaration['desired']
                scope = ('bootstrap-file' if declaration.get('installation_policy') == 'create-only'
                         else 'toml-keys' if desired.get('install_policy') == 'toml-fragment'
                         else 'json-keys' if 'json_keys' in desired else 'ini-keys' if desired.get('ini_keys')
                         else 'dms-user-window-rules' if desired.get('dms_window_rules')
                         else 'dms-layout-state' if desired.get('dms_layout_state')
                         else 'link-only' if 'link' in desired else 'file')
                owned.append(dict(resource=child, manager=declaration['manager'],
                                  domain=declaration['domain'], scope=scope))
            domains = sorted({row['domain'] for row in owned})
            add(identifier, 'configuration', item['name'], domains[0] if len(domains) == 1 else 'desktop', 'none',
                {'private-state': 'SENSITIVE', 'generated-state': 'DYNAMIC', 'workloads': 'EXTERNAL'}.get(item['kind'], 'OBSERVED'),
                origin='manifests/observed/coverage.json',
                observation=item, captured=coverage['captured'], purpose=item['reason'],
                configuration_coverage='partial' if subset else 'not-adopted',
                domain_basis='declared-configuration-subset' if len(domains) == 1 else 'unreviewed-fallback',
                declared_configuration_domains=domains,
                configuration_responsibilities=dict(resources=owned, remaining_configuration='unknown'),
                note='Reviewed children do not transfer ownership of the directory or remaining application state.')
            for child in subset:
                relate(identifier, child, 'contains-managed-subset', 'manifests/files.json')
            if item['name'] in local_policies:
                application_state.project(resources[identifier], local_policies[item['name']], relations)
    package_metadata.project(resources, package_metadata.load_rpm_snapshot(root))
    for resource in resources.values():
        if resource['kind'] == 'package' and resource.get('observation'):
            responsibilities = package_policy.responsibilities(resource['observation'], package_decisions,
                                                               resource.get('published_rpm'))
            if responsibilities:
                resource['package_responsibilities'] = responsibilities
                resource['procedure'] = responsibilities.get('review', {}).get('procedure', 'domains/packages/OBSERVED.md')
    manual_apps.project_rpm_candidates(resources, relations)
    provenance = binary_observations.load(root)
    query_names = {reference.removeprefix('binary:') for component in metadata['components']
                   if isinstance(component.get('resources'), list) for reference in component['resources']
                   if isinstance(reference, str) and reference.startswith('binary:')}
    query_names.update(reference.removeprefix('binary:') for reference in preserved_references
                       if reference.startswith('binary:'))
    for definition in executable_catalog.definitions(list(resources.values()), observed_coverage,
            provenance['entries'], binary_observations.RELATIVE, query_names=query_names):
        fields = {k: v for k, v in definition.items() if k not in ('id', 'name', 'domain', 'origin')}
        add(definition['id'], 'executable-name', definition['name'], definition['domain'], 'none', 'OBSERVED',
            origin=definition['origin'], purpose='Global executable name; declaration/observation is not current provider proof',
            **fields)
        for declaration in definition['declarations']:
            relate(definition['id'], declaration['resource'], declaration['relation'], resources[declaration['resource']]['origin'])
    def service_reference(reference, domain='services'):
        # A reviewed lookup may outlive the package/service observation. It is
        # neither an installation declaration nor evidence of current presence.
        if not isinstance(reference, str):
            raise ValueError('Invalid catalog reference')
        if not reference.startswith('service:'):
            return
        fields = reference.split(':', 2)
        if (len(fields) != 3 or fields[1] not in ('system', 'user')
                or len(fields[2]) > 255 or not unit_relations.UNIT.fullmatch(fields[2])):
            raise ValueError('Invalid catalog service reference')
        if reference not in resources:
            add(reference, 'service', fields[2], domain, 'none', 'OBSERVED',
                scope=fields[1], origin='manifests/catalog.json', query_reference=True,
                purpose='Conventional unit query; installation, activation and configuration not established')

    for reference in preserved_references:
        service_reference(reference)
    for component in metadata['components']:
        identifier = 'component:' + component['id']
        add(identifier, 'component', component['name'], component['domain'], component['manager'],
            component['classification'], purpose=component['purpose'],
            origin='manifests/catalog.json', notes=component.get('notes', []))
        aliases = component.get('query_aliases', [])
        if (not isinstance(aliases, list)
                or any(not isinstance(alias, str) or not re.fullmatch(r'component:[a-z0-9][a-z0-9._-]{0,127}', alias)
                       for alias in aliases)):
            raise ValueError('Invalid component query aliases')
        if aliases:
            resources[identifier]['query_aliases'] = aliases
        resources[identifier]['documentation'] = 'domains/' + component['domain'] + '/README.md'
        if 'external_repository' in component:
            if component['manager'] != 'external' or component['classification'] != 'EXTERNAL':
                raise ValueError('Repository authority identity requires an external component')
            resources[identifier]['external_repository'] = service_authorities.repository(component['external_repository'])
        locations = component.get('configuration_locations', [])
        if locations:
            if (component['manager'] != 'external' or component['classification'] != 'EXTERNAL'
                    or any(not isinstance(p, str) or not p.startswith('/') or '..' in Path(p).parts for p in locations)
                    or len(set(locations)) != len(locations)):
                raise ValueError('External configuration locations require an external owner and absolute paths')
            resources[identifier]['configuration_locations'] = locations
            resources[identifier]['observation_command'] = component.get('observation_command')
        procedure = component.get('procedure')
        reconstruction = component.get('reconstruction_sources', [])
        if (not isinstance(reconstruction, list) or len(reconstruction) > 16
                or reconstruction and (component['manager'] != 'external' or component['classification'] != 'EXTERNAL')):
            raise ValueError('Reconstruction templates need a bounded external owner')
        seen_targets = set()
        for reference in reconstruction:
            if not isinstance(reference, dict) or set(reference) != {'source', 'target'}:
                raise ValueError('Invalid reconstruction source fields')
            target, source = reference['target'], reference['source']
            if (not isinstance(target, str) or not target.startswith('/') or str(Path(target)) != target
                    or '..' in Path(target).parts or target in seen_targets
                    or not isinstance(source, str) or not source.startswith('domains/' + component['domain'] + '/')):
                raise ValueError('Invalid or duplicate reconstruction source mapping')
            regular_source(root, source)
            seen_targets.add(target)
        if reconstruction:
            resources[identifier]['reconstruction_sources'] = reconstruction
        if (locations or reconstruction) and not procedure:
            raise ValueError('Missing external component procedure')
        if procedure is not None:
            if not isinstance(procedure, str) or not procedure.endswith('.md'):
                raise ValueError('Invalid component procedure')
            regular_source(root, procedure)
            resources[identifier]['procedure'] = procedure
        members = component['resources']
        if (not isinstance(members, list) or any(not isinstance(member, str) for member in members)
                or len(set(members)) != len(members)):
            raise ValueError('Invalid or duplicate component members')
        for member in members:
            service_reference(member, component['domain'])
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
        for endpoint in ('source', 'target'):
            service_reference(relation[endpoint])
        relations.append(relation)
    binary_observations.project(resources, relations, add, executable_preservations)
    generated_units.project(root, resources, relations, add)
    for relation in relations:
        for endpoint in ('source', 'target'):
            if relation[endpoint] not in resources:
                raise ValueError('Unknown relation endpoint: ' + relation[endpoint])
    service_contracts.annotate(root, resources, relations,
        input_preservation=input_preservations.get('system-autostart'),
        manual_input_preservation=input_preservations.get('fstab'),
        zram_input_preservation=input_preservations.get('zram'))
    relations = generated_input_policy.declaration_edges(resources, relations)
    service_authorities.project(resources, relations)
    application_services.project(resources, relations, application_services.policies(root, applications, files['files']))
    service_authorities.project_manual(resources, relations)
    service_contracts.project_request_authorities(resources, relations)
    scope_exclusions.annotate(root, resources, metadata)
    scope_exclusions.preserve_observations(root, resources, metadata)
    scope_exclusions.guided_write_holds(root, resources, relations, metadata)
    for item in resources.values():
        if item['kind'] == 'service':
            retained = generated_input_policy.ssh_preservation(item, input_preservations.get('ssh-local'), resources)
            if retained:
                item['generated_input_preservation_review'] = retained
            item['responsibilities']['declaration_review'] = service_contracts.declaration_review(item)
    query_aliases = set()
    for item in resources.values():
        for alias in item.get('query_aliases', []):
            if alias in resources or alias in query_aliases:
                raise ValueError('Duplicate resource/query alias: ' + alias)
            query_aliases.add(alias)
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
                relations=relations, unresolved_relationships=unresolved,
                application_local_policies=sorted(local_policies.values(), key=lambda p: p['name']))


def resolve(data, query):
    resources = data['resources']
    for identifier in (query, 'component:' + query, 'app:' + query, 'package:' + query, 'binary:' + query):
        found = next((r for r in resources if r['id'] == identifier or identifier in r.get('query_aliases', [])), None)
        if found:
            return found
    raise ValueError('Unknown resource: ' + query)


def members(data, identifier):
    """Expand membership only; a dependency does not transfer ownership or scope."""
    outgoing = {}
    for relation in data['relations']:
        if relation['relation'] in ('includes', 'contains', 'uses-package', 'configures',
                'configured-by', 'activation-configured-by', 'contains-managed-subset',
                'manual-provenance', 'uses-repository', 'validated-by', 'enable', 'disable'):
            outgoing.setdefault(relation['source'], []).append(relation['target'])
    result, pending = set(), [identifier]
    while pending:
        current = pending.pop()
        if current in result:
            continue
        result.add(current)
        pending.extend(outgoing.get(current, ()))
    return result


def inspect(data, query):
    resource = resolve(data, query)
    identifiers = members(data, resource['id'])
    parents = {edge['source'] for edge in data['relations']
               if edge['target'] == resource['id'] and edge['relation'] == 'includes'
               and edge['confidence'] == 'confirmed'}
    related = [dict(component=item['id'], path=item['procedure']) for item in data['resources']
               if item['id'] in parents and item['kind'] == 'component' and item.get('procedure')]
    return dict(resource=resource, resources=[r for r in data['resources'] if r['id'] in identifiers],
                relations=[r for r in data['relations'] if r['source'] in identifiers or r['target'] in identifiers],
                related_procedures=sorted(related, key=lambda row: (row['component'], row['path'])),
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
