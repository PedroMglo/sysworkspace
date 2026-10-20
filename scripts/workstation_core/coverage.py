"""Report measurable coverage instead of claiming that an inventory is full adoption."""
from collections import Counter
from pathlib import Path

from . import audit, binary_observations, catalog, privileged_audit
from .sources import home_source, regular_source


def unreferenced(root, sources):
    known = set(sources)
    result = []
    for domain in (root / 'domains').iterdir():
        for folder in ('home', 'files', 'profiles', 'selinux', 'repos', 'optional-repos', 'keys'):
            for path in (domain / folder).rglob('*'):
                if not path.is_file() or '__pycache__' in path.parts or path.suffix in ('.pyc', '.md'):
                    continue
                relative = str(path.relative_to(root))
                if relative not in known:
                    result.append(relative)
    return sorted(result)


def paths(root, data, profile='original', resource=None, domain=None):
    chosen = catalog.members(data, catalog.resolve(data, resource)['id']) if resource else None
    entries = {e['target']: e for e in catalog.read(root, 'files')['files']}
    rows = []
    for item in data['resources']:
        if not item.get('source') or (chosen is not None and item['id'] not in chosen) or (domain and item['domain'] != domain):
            continue
        source = home_source(root, entries[item['target']], profile) if item['kind'] == 'home' else regular_source(root, item['source'])
        rows.append(dict(resource=item['id'], domain=item['domain'], source=str(source.relative_to(root)),
                         absolute_source=str(source), target=item.get('target'), manager=item['manager']))
    external = [dict(resource=item['id'], domain=item['domain'], manager=item['manager'], target=target,
                     source=None, procedure=item['procedure'])
                for item in data['resources'] if item.get('configuration_locations')
                and (chosen is None or item['id'] in chosen) and (not domain or item['domain'] == domain)
                for target in item['configuration_locations']]
    return dict(repository=str(root), profile=profile, domain=domain, resources=rows, external_locations=external)


def review_resource(resource):
    row = dict(resource=resource['id'], domain=resource['domain'], kind=resource['kind'],
        classification=resource['classification'], evidence=resource['origin'],
        disposition=resource.get('observation', {}).get('kind'),
        reason='No confirmed installation origin or complete responsibility review; do not adopt automatically')
    if resource['kind'] == 'service':
        contract = resource['responsibilities']
        files = contract['configuration']['resources']
        activation = contract['activation']['declared']
        dimensions = ['installation-origin', 'remaining-configuration' if files else 'configuration-ownership']
        if not activation:
            dimensions.append('activation-intent')
        row.update(review_dimensions=dimensions,
            configuration_managers=sorted({r['manager'] for r in files}),
            activation_managers=sorted({r['manager'] for r in activation}),
            runtime_manager=contract['runtime']['manager'],
            reason='Review ' + ', '.join(dimensions) + '; declared file/link ownership does not prove the remaining scopes')
        if resource.get('origin_candidates'):
            row.update(origin_candidates=resource['origin_candidates'],
                origin_observation=resource['origin_observation'],
                reason='Multiple RPM names associate with the unit path; no unique installation origin or ownership inferred')
        generation = contract.get('generation')
        if generation and generation['confirmed_generated']:
            dimensions = ['generator-input-ownership', 'remaining-input-configuration', 'generator-input-intent']
            if len(generation['documented_generators']) != 1:
                dimensions.append('generator-attribution')
            row.update(review_dimensions=dimensions, input_reference=generation['input'],
                documented_generators=generation['documented_generators'], published_captured_at=generation['captured_at'],
                reason='Generated output has no persistent unit installation to adopt; review its input policy/ownership and documented generator separately')
    elif resource['kind'] == 'executable-name':
        row.update(review_dimensions=['current-entry-type', 'installation-origin'],
            declaration_resources=[d['resource'] for d in resource['declarations']],
            suggested_query=['sysworkspace', 'binary', resource['name'], '--json'],
            reason='Name/declaration only; query bounded global entry metadata before assigning a provider')
        if resource.get('published_provenance'):
            value = resource['published_provenance']
            row.update(review_dimensions=['unresolved-entry-origin'],
                       unresolved_locations=binary_observations.unresolved(value),
                       published_captured_at=value['captured_at'],
                       reason='Published entry metadata still has unconfirmed/ambiguous scopes; no automatic adoption')
    return row


def report(root, live=False, home=None, privileged=False):
    data = catalog.build(root)
    mapping = paths(root, data)
    definitions = catalog.read(root, 'catalog')['domain_observations']
    known_probes = set(audit.probes(home or Path.home()))
    if set(definitions) != set(catalog.DOMAINS):
        raise ValueError('Every domain needs an explicit observation contract')
    for domain, names in definitions.items():
        if not names or not set(names) <= known_probes:
            raise ValueError('Unknown/missing probes for domain: ' + domain)
    observation = audit.collect(home or Path.home()) if live else None
    privileged_observation = privileged_audit.collect() if privileged else None
    if privileged_observation and observation:
        for name, value in privileged_observation['sections'].items():
            if name not in observation['sections'] or value['available']:
                observation['sections'][name] = value
    reviews = [review_resource(r)
               for r in data['resources'] if r['manager'] == 'none' and not r.get('origin_owner') and
               not r.get('provenance_review_complete') and
               r['kind'] not in ('application', 'component')]
    units = [r for r in data['resources'] if r['kind'] == 'service']
    generated = [r for r in units if r.get('published_generation')]
    generation_summary = dict(published=len(generated),
        metadata_unverified=sum(not r.get('published_generation', {}).get('metadata_complete') for r in units
            if r.get('published_observation', {}).get('state') == 'generated' or r.get('published_generation')),
        metadata_stale=sum(r['published_generation']['fresh'] is not True for r in generated),
        declared_input_references=sum(bool(r['published_generation']['input']['resource']) for r in generated),
        source_input_not_reported=sum(r['published_generation']['input']['kind'] == 'not-reported' for r in generated),
        note='Loaded generated outputs and their reported inputs; ownership/intent review remains separate')
    responsibilities = dict(scope='Catalog units; offline declarations and published RPM origin only',
        units=len(units), configuration_declared=sum(bool(r['responsibilities']['configuration']['resources']) for r in units),
        activation_declared=sum(bool(r['responsibilities']['activation']['declared']) for r in units),
        rpm_origin_observed=sum(bool(r.get('origin_owner')) for r in units),
        rpm_origin_ambiguous=sum(bool(r.get('origin_candidates')) for r in units),
        effective_configuration='not-verified', runtime_state='not-verified')
    rows = []
    for domain in catalog.DOMAINS:
        resources = [r for r in data['resources'] if r['domain'] == domain]
        probes = {name: observation['sections'][name]['available'] if observation else None
                  for name in definitions[domain]}
        rows.append(dict(domain=domain, sources=sum(r['domain'] == domain for r in mapping['resources']),
            classification=dict(Counter(r['classification'] for r in resources)),
            owner_review=sum(r['domain'] == domain for r in reviews), probes=probes,
            documentation='domains/' + domain + '/README.md'))
    legacy = [r['source'] for r in mapping['resources'] if not r['source'].startswith('domains/' + r['domain'] + '/')]
    variants = [p for e in catalog.read(root, 'files')['files'] for p in e.get('profiles', {}).values()]
    orphans = unreferenced(root, [r['source'] for r in mapping['resources']] + variants)
    live_complete = all(s['available'] and s.get('complete_in_supported_scope', True)
                        for s in observation['sections'].values()) if observation else None
    pending = dict(owner_review=sum(r['owner_review'] for r in rows),
                   ambiguous_rpm_origins=responsibilities['rpm_origin_ambiguous'],
                   unresolved_relationships=len(data['unresolved_relationships']),
                   legacy_sources=len(legacy), unreferenced_sources=len(orphans),
                   executable_metadata_incomplete=sum(r.get('published_provenance', {}).get('python_metadata_complete') is False
                                                      for r in data['resources']),
                   generated_metadata_unverified=generation_summary['metadata_unverified'],
                   generated_metadata_stale=generation_summary['metadata_stale'],
                   live_observations_unverified=live_complete is not True)
    return dict(schema=1, complete=not any(pending.values()), scope='Declared and explicitly audited resources',
        pending=pending, supported_sources_in_domains=not legacy, legacy_sources=legacy,
        unreferenced_sources=orphans,
        sources=len(mapping['resources']), unique_sources=len({r['source'] for r in mapping['resources']}), domains=rows,
        profile_variants=sum(len(e.get('profiles', {})) for e in catalog.read(root, 'files')['files']),
        live_audit_complete=live_complete,
        privileged_observation=privileged_observation,
        review_resources=reviews,
        service_responsibilities=responsibilities,
        generated_units=generation_summary,
        executable_names=dict(count=sum(r['kind'] == 'executable-name' for r in data['resources']),
            with_published_provenance=sum(bool(r.get('published_provenance')) for r in data['resources']),
            reviewed_in_published_scope=sum(bool(r.get('provenance_review_complete')) for r in data['resources']),
            scope='Published metadata is dated and scoped; never desired installation or byte integrity'),
        unresolved_relationships=len(data['unresolved_relationships']),
        limitations=['Domain source migration does not mean every Fedora resource has been adopted.',
            'Owner review, private/manual/external resources and unsupported checks remain explicit.',
            'Unknown/unavailable observations never imply absence; no host changes are applied.'])
