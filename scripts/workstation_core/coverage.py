"""Report measurable coverage instead of claiming that an inventory is full adoption."""
from collections import Counter
import datetime as dt
from pathlib import Path

from . import audit, binary_observations, catalog, executable_catalog, generated_input_policy, package_policy, privileged_audit, service_contracts
from .sources import home_source, regular_source


def unreferenced(root, sources):
    known = set(sources)
    result = []
    for domain in (root / 'domains').iterdir():
        for folder in ('home', 'seeds', 'fragments', 'files', 'profiles', 'selinux', 'repos', 'optional-repos', 'keys'):
            for path in (domain / folder).rglob('*'):
                if not path.is_file() or '__pycache__' in path.parts or path.suffix in ('.pyc', '.md'):
                    continue
                relative = str(path.relative_to(root))
                if relative not in known:
                    result.append(relative)
    return sorted(result)


def paths(root, data, profile='original', resource=None, domain=None):
    resources = {item['id']: item for item in data['resources']}
    chosen = catalog.members(data, catalog.resolve(data, resource)['id']) if resource else None
    selected_members = frozenset(chosen or ())
    verifiers = {r['id'] for r in data['resources'] if chosen is not None
                 and r['id'] in chosen and r['kind'] == 'verification'}
    source_ids = {r['id'] for r in data['resources'] if not domain or r['domain'] == domain}
    references = [edge for edge in data['relations'] if edge['relation'] == 'validated-by'
                  and edge['confidence'] == 'confirmed' and edge['target'] in verifiers
                  and edge['source'] in source_ids]
    reported_inputs = {r['id']: r['published_generation']['input']['resource'] for r in data['resources']
                       if r['kind'] == 'service' and r.get('published_generation', {}).get('confirmed_generated')}
    input_references = [edge for edge in data['relations'] if chosen is not None
                        and edge['source'] in chosen and edge['relation'] == 'generated-from'
                        and edge['confidence'] == 'confirmed' and edge['target'] in source_ids
                        and reported_inputs.get(edge['source']) == edge['target']
                        and any(r['id'] == edge['target'] and r['kind'] == 'home' for r in data['resources'])]
    application_inputs = {r['id']: r['service_ownership_policy']['preference']['resource']
                          for r in data['resources'] if r.get('service_ownership_policy')}
    input_references += [edge for edge in data['relations'] if chosen is not None
                         and edge['source'] in chosen and edge['relation'] == 'activation-input'
                         and edge['confidence'] == 'confirmed' and edge['target'] in source_ids
                         and application_inputs.get(edge['source']) == edge['target']]
    if chosen is not None:
        chosen.update(edge['source'] for edge in references)
        chosen.update(edge['target'] for edge in input_references)
    declared_inputs = []
    for item in data['resources']:
        review = item.get('declared_generator_input_review')
        if chosen is None or item['id'] not in selected_members or not review:
            continue
        target = review['managed_input']['resource']
        if target not in source_ids or not any(edge['source'] == item['id'] and edge['target'] == target
                and edge.get('scope') == generated_input_policy.DECLARED_INPUT_SCOPE
                and edge['relation'] == 'uses-declared-generator-input' for edge in data['relations']):
            continue
        chosen.add(target)
        declared_inputs.append(dict(selected_service=item['id'], resource=target,
            scope=generated_input_policy.DECLARED_INPUT_SCOPE, native_sourcepath='not-reported',
            effective=False, deployment=False))
    entries = {e['target']: e for e in catalog.read(root, 'files')['files']}
    def declared_path(item):
        source = (home_source(root, entries[item['target']], profile) if item['kind'] == 'home'
                  else regular_source(root, item['source'])) if item.get('source') else None
        row = dict(resource=item['id'], domain=item['domain'], manager=item['manager'], target=item.get('target'),
            source=str(source.relative_to(root)) if source else None, absolute_source=str(source) if source else None)
        if item['kind'] in ('home', 'system') and 'link' in item.get('desired', {}):
            row.update(link_target=item['desired']['link'], source_role='declared-link')
        return row
    rows = []
    for item in data['resources']:
        if not item.get('source') or (chosen is not None and item['id'] not in chosen) or (domain and item['domain'] != domain):
            continue
        rows.append(declared_path(item))
        if item.get('installation_policy') == 'create-only':
            rows[-1].update(installation_policy='create-only', source_role='initial-seed',
                            application_writer=item['application_writer'])
        elif item.get('comparison_scope') == 'dms-user-window-rules':
            rows[-1].update(source_role='persistent-rule-fragment',
                            comparison_scope=item['comparison_scope'],
                            application_owned_rule_ids=item['application_owned_rule_ids'])
        elif item.get('comparison_scope') == 'dms-layout-state':
            rows[-1].update(source_role='persistent-state-and-initial-fallback',
                            comparison_scope=item['comparison_scope'],
                            managed_input_fields=item['managed_input_fields'],
                            application_owned_output=item['application_owned_output'], activation=item['activation'])
    links = [dict(declared_path(item), manifest=item['origin'], scope='Declared link only; target is not resolved or inspected')
             for item in data['resources'] if item['kind'] in ('home', 'system') and item.get('declarative')
             and 'link' in item.get('desired', {}) and (chosen is None or item['id'] in chosen)
             and (not domain or item['domain'] == domain)]
    executables = [dict(resource=item['id'], domain=item['domain'], manager=item['manager'],
        source=None, deployment=False, native_path_verified=False,
        observation_source=binary_observations.RELATIVE if item.get('published_provenance') is not None
                           else 'manifests/observed/coverage.json', **reference)
        for item in data['resources'] if item['kind'] == 'executable-name'
        and (chosen is None or item['id'] in chosen) and (not domain or item['domain'] == domain)
        for reference in executable_catalog.observed_paths(item)]
    request_sources = []
    for identifier in sorted(chosen or ()):
        item = resources.get(identifier)
        if not item or item['kind'] != 'service':
            continue
        for reference in service_contracts.request_configurations(resources, item):
            source = resources[reference['resource']]
            if not domain or source['domain'] == domain:
                request_sources.append(dict(declared_path(source), manifest=source['origin'],
                    selected_member=source['id'] in selected_members,
                    **{k: v for k, v in reference.items() if k != 'resource'}))
    external = [dict(resource=item['id'], domain=item['domain'], manager=item['manager'], target=target,
                     source=None, procedure=item['procedure'])
                for item in data['resources'] if item.get('configuration_locations')
                and (chosen is None or item['id'] in chosen) and (not domain or item['domain'] == domain)
                for target in item['configuration_locations']]
    reconstruction = [dict(resource=item['id'], domain=item['domain'], manager='external',
        source=reference['source'], absolute_source=str(regular_source(root, reference['source'])),
        target=reference['target'], classification='MANUAL', deployment=False,
        native_path_verified=False, source_role='reconstruction-template', procedure=item['procedure'])
        for item in data['resources'] if item.get('reconstruction_sources')
        and (chosen is None or item['id'] in chosen) and (not domain or item['domain'] == domain)
        for reference in item['reconstruction_sources']]
    for identifier in sorted(chosen or ()):
        item = resources[identifier]
        preservation = item.get('manual_service_preservation_review')
        if not preservation or preservation['resource'] in chosen:
            continue
        owner = resources[preservation['resource']]
        if domain and owner['domain'] != domain:
            continue
        reconstruction.extend(dict(resource=identifier, authority=owner['id'], domain=owner['domain'],
            manager='manual-native', source=reference['source'],
            absolute_source=str(regular_source(root, reference['source'])), target=reference['target'],
            classification='MANUAL', deployment=False, native_path_verified=False,
            source_role='reconstruction-template', procedure=preservation['procedure'])
            for reference in preservation['reconstruction_sources'])
    local = []
    for policy in data.get('application_local_policies', []):
        identifier = 'observed-config:' + policy['name']
        observed = resources.get(identifier)
        policy_domain = observed['domain'] if observed else policy['domain']
        if ((chosen is not None and identifier not in chosen and policy['application'] not in chosen)
                or (domain and policy_domain != domain)):
            continue
        local.append(dict(application=policy['application'], namespace=policy['name'],
            account_relative_target='.config/' + policy['name'], anchor='HOME', domain=policy_domain,
            manager='external', source=None, policy_origin=policy['origin'], scope_kind=policy['scope_kind'],
            observed_resource=identifier if observed else None,
            observed_classification=observed['classification'] if observed else None,
            native_path_verified=False, deployment=False,
            scope='Declared preservation namespace only; HOME convention, effective application path not resolved; declared managed subsets retain their own writers'))
    return dict(repository=str(root), profile=profile, domain=domain, resources=rows,
                declared_generator_inputs=declared_inputs,
                declared_links=links, request_sources=request_sources,
                request_sources_scope='One-hop managed requester files/links only; not activation intent, effective policy or additional plan/apply selection',
                observed_executables=executables,
                observed_executables_scope='Dated entries in six fixed global roots only; not current presence, PATH selection, link target resolution, installation intent or additional plan/apply selection',
                external_locations=external, application_local_locations=local,
                reconstruction_sources=reconstruction,
                source_references=references + input_references)


def review_resource(resource):
    row = dict(resource=resource['id'], domain=resource['domain'], kind=resource['kind'],
        classification=resource['classification'], evidence=resource['origin'],
        disposition=resource.get('observation', {}).get('kind'),
        reason='No confirmed installation origin or complete responsibility review; do not adopt automatically')
    if resource['kind'] == 'package' and resource.get('package_responsibilities'):
        row.update(review_dimensions=['installation-origin', 'configuration-ownership', 'rebuild-recovery'],
            package_responsibilities=resource['package_responsibilities'],
            reason='Native package lifecycle and preservation are reviewed; historical origin, configuration and recovery remain separate')
    elif resource['kind'] == 'configuration':
        contract = resource['configuration_responsibilities']
        row.update(review_dimensions=['remaining-configuration-ownership' if contract['resources']
                                      else 'configuration-ownership'],
            declared_configuration_resources=contract['resources'],
            declared_configuration_domains=resource['declared_configuration_domains'],
            configuration_managers=sorted({r['manager'] for r in contract['resources']}),
            remaining_configuration=contract['remaining_configuration'],
            domain_basis=resource['domain_basis'],
            reason='Declared subsets have explicit managers; remaining configuration ownership is unknown'
                   if contract['resources'] else 'No declared configuration subset; no application owner inferred from a name')
    elif resource['kind'] == 'service':
        contract = resource['responsibilities']
        files = contract['configuration']['resources']
        activation = contract['activation']['declared']
        declaration = contract.get('declaration_review', {})
        dimensions = ['remaining-configuration' if files or declaration.get('source') else 'configuration-ownership']
        if declaration.get('source') is None:
            dimensions.insert(0, 'installation-origin')
        if not activation and not contract['activation'].get('policy_authority'):
            dimensions.append('activation-intent')
        row.update(review_dimensions=dimensions,
            declaration_review=declaration,
            declared_deployment=contract.get('deployment_origin'),
            reviewed_fragment_authority=contract['configuration'].get('base_fragment'),
            reviewed_activation_authority=contract['activation'].get('policy_authority'),
            known_activation_requests=contract['activation'].get('request_routes', []),
            configuration_managers=sorted({r['manager'] for r in files}),
            activation_managers=sorted({r['manager'] for r in activation}),
            runtime_manager=contract['runtime']['manager'],
            reason='Review ' + ', '.join(dimensions) + '; declared file/link ownership does not prove the remaining scopes')
        if resource.get('manual_service_preservation_review'):
            row['manual_service_preservation_review'] = resource['manual_service_preservation_review']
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
            if generation.get('input_policy', {}).get('available'):
                row.update(review_dimensions=['generated-metadata-review'],
                           declared_input_policy=generation['input_policy'],
                           reason='Input ownership and selected literal intent are declared; metadata does not confirm the complete, fresh supported XDG generator contract')
    elif resource['kind'] == 'executable-name':
        files = resource['configuration_responsibilities']['resources']
        row.update(review_dimensions=['current-entry-type', 'installation-origin'],
            declaration_resources=[d['resource'] for d in resource['declarations']],
            declared_configuration_resources=files,
            configuration_managers=sorted({r['manager'] for r in files}),
            suggested_query=['sysworkspace', 'binary', resource['name'], '--json'],
            reason='Name/declaration only; query bounded global entry metadata before assigning a provider')
        if resource.get('published_provenance'):
            value = resource['published_provenance']
            ownership = resource.get('declared_entry_ownership_review')
            row.update(review_dimensions=['unresolved-entry-origin'],
                       unresolved_locations=ownership['unreviewed_locations'] if ownership else binary_observations.unresolved(value),
                       published_captured_at=value['captured_at'],
                       reason='Published entry metadata still has unconfirmed/ambiguous scopes; no automatic adoption')
            if ownership:
                row['declared_entry_ownership_review'] = ownership
            if resource.get('manual_entry_preservation_review'):
                preservation = resource['manual_entry_preservation_review']
                row.update(manual_entry_preservation_review=preservation,
                           unresolved_locations=preservation['unreviewed_locations'])
        if files:
            row['reason'] += '; declared file managers are known for the listed resources only; installation history remains unconfirmed'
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
               for r in data['resources'] if r['manager'] == 'none' and not r.get('origin_owner') and not r.get('origin_owners') and
               not r.get('scope_exclusion') and not r.get('provenance_review_complete') and
               not r.get('observation_preservation_review', {}).get('complete_in_published_scope') and
               not r.get('declared_generator_input_review', {}).get('complete_in_published_scope') and
               not r.get('declared_entry_ownership_review', {}).get('complete_in_published_scope') and
               not r.get('manual_entry_preservation_review', {}).get('complete_in_published_scope') and
               not package_policy.review_complete(r) and
               not service_contracts.review_complete(r) and
               not r.get('generated_input_policy_review', {}).get('complete') and
               not r.get('generated_input_preservation_review', {}).get('complete_in_published_scope') and
               r['kind'] not in ('application', 'component')]
    units = [r for r in data['resources'] if r['kind'] == 'service']
    generated = [r for r in units if r.get('published_generation')]
    generation_summary = dict(published=len(generated),
        declared_input_contracts=sum(r.get('declared_generator_input_review', {}).get('complete_in_published_scope', False)
                                    for r in generated),
        metadata_unverified=sum(not r.get('published_generation', {}).get('metadata_complete') for r in units
            if r.get('published_observation', {}).get('state') == 'generated' or r.get('published_generation')),
        metadata_stale=sum(r['published_generation']['fresh'] is not True for r in generated),
        declared_input_references=sum(bool(r['published_generation']['input']['resource']) for r in generated),
        declared_input_policies=sum(r['responsibilities']['generation'].get('input_policy', {}).get('available', False) for r in generated),
        input_policy_reviewed=sum(r.get('generated_input_policy_review', {}).get('complete', False) for r in generated),
        input_preservation_reviewed=sum(r.get('generated_input_preservation_review', {}).get('complete_in_published_scope', False)
                                        for r in generated),
        preserved_input_resources=[r['id'] for r in generated
            if r.get('generated_input_preservation_review', {}).get('complete_in_published_scope')],
        source_input_not_reported=sum(r['published_generation']['input']['kind'] == 'not-reported' for r in generated),
        note='Loaded generated outputs and their reported inputs; ownership/intent review remains separate')
    responsibilities = dict(scope='Catalog units; offline declarations, explicit manual contracts and published RPM origin only',
        units=len(units), configuration_declared=sum(bool(r['responsibilities']['configuration']['resources']) for r in units),
        activation_declared=sum(bool(r['responsibilities']['activation']['declared']) for r in units),
        rpm_origin_observed=sum(bool(r.get('origin_owner') or r.get('origin_owners')) for r in units),
        rpm_origin_shared=sum(bool(r.get('origin_coownership')) for r in units),
        rpm_origin_ambiguous=sum(bool(r.get('origin_candidates')) and not r.get('origin_coownership') for r in units),
        declared_ownership_reviewed=sum(service_contracts.review_complete(r) for r in units),
        declared_ownership_resources=[r['id'] for r in units if service_contracts.review_complete(r)],
        manual_native_preservation=sum(bool(r.get('manual_service_preservation_review')) for r in units),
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
    return dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(),
        complete=not any(pending.values()), scope='Declared and explicitly audited resources',
        pending=pending, supported_sources_in_domains=not legacy, legacy_sources=legacy,
        unreferenced_sources=orphans,
        sources=len(mapping['resources']), unique_sources=len({r['source'] for r in mapping['resources']}), domains=rows,
        profile_variants=sum(len(e.get('profiles', {})) for e in catalog.read(root, 'files')['files']),
        live_audit_complete=live_complete,
        privileged_observation=privileged_observation,
        review_resources=reviews,
        scope_exclusions=[dict(resource=r['id'], **r['scope_exclusion'])
                          for r in data['resources'] if r.get('scope_exclusion')],
        observation_preservations=[dict(resource=r['id'], **r['observation_preservation_review'])
                                   for r in data['resources'] if r.get('observation_preservation_review')],
        package_responsibility_reviews=dict(
            resources=[r['id'] for r in data['resources'] if package_policy.review_complete(r)],
            scope='Reviewed native preservation/reconstruction decisions; not adoption or effective configuration proof',
            historical_installer='unknown-accepted', effective_configuration='not-verified'),
        service_responsibilities=responsibilities,
        configuration_query_aliases=[dict(alias=alias, resource=r['id'], authority=r['origin'])
            for r in data['resources'] if r['kind'] == 'home' for alias in r.get('query_aliases', [])],
        component_query_aliases=[dict(alias=alias, resource=r['id'], authority=r['origin'])
            for r in data['resources'] if r['kind'] == 'component' for alias in r.get('query_aliases', [])],
        generated_units=generation_summary,
        executable_names=dict(count=sum(r['kind'] == 'executable-name' for r in data['resources']),
            with_published_provenance=sum(bool(r.get('published_provenance')) for r in data['resources']),
            reviewed_in_published_scope=sum(bool(r.get('provenance_review_complete')) for r in data['resources']),
            with_declared_entry_ownership_review=sum(r.get('declared_entry_ownership_review', {}).get('complete_in_published_scope', False)
                                                     for r in data['resources']),
            with_manual_entry_preservation_review=sum(r.get('manual_entry_preservation_review', {}).get('complete_in_published_scope', False)
                                                       for r in data['resources']),
            scope='Published providers, declared file writers and manual preservation are separate; never installed-byte or historical-installer proof'),
        unresolved_relationships=len(data['unresolved_relationships']),
        limitations=['Domain source migration does not mean every Fedora resource has been adopted.',
            'Owner review, private/manual/external resources and unsupported checks remain explicit.',
            'Unknown/unavailable observations never imply absence; no host changes are applied.'])
