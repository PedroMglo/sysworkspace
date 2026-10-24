"""Derive service responsibilities from existing file/action declarations, offline."""
from collections import defaultdict

from . import autostart_policy, generated_input_policy, unit_relations
from .sources import regular_source

REQUEST_SCOPES = {
    'triggers': {'declared-source', 'declared-timer-default'},
    'wants': {'declared-source', 'declared-link'},
    'requires': {'declared-source', 'declared-link'},
    'on-failure': {'declared-source'},
    'may-request-start': {'declared-command'},
}


def declaration_review(item):
    """Review declared writers only; historical origin and native state stay separate."""
    contract = item['responsibilities']
    deployment = contract['deployment_origin']
    source = None
    if deployment['status'] == 'declared' and len(deployment['candidates']) == 1:
        source = dict(kind='declared-fragment', authority=deployment['candidates'][0])
    fragment = contract['configuration'].get('base_fragment')
    if fragment and not source:
        if (fragment.get('manager') == 'external' and fragment.get('scope') == 'reviewed-project-contract'
                and fragment.get('effective') is False and fragment.get('references')):
            source = dict(kind='reviewed-project', authority=fragment)
        elif (fragment.get('manager') == 'application' and fragment.get('scope') == 'declared-policy'
                and item.get('service_ownership_policy')):
            source = dict(kind='application-policy', authority=fragment)
    activation = None
    if contract['activation']['declared']:
        activation = dict(kind='declared-policy', authorities=contract['activation']['declared'])
    else:
        authority = contract['activation'].get('policy_authority')
        if (authority and authority.get('manager') == 'external'
                and authority.get('scope') == 'reviewed-project-contract'
                and authority.get('effective') is False and authority.get('references')):
            activation = dict(kind='reviewed-project', authority=authority)
    missing = []
    if source is None:
        missing.append('fragment-authority')
    if activation is None:
        missing.append('activation-authority')
    if item.get('published_generation'):
        missing.append('generated-input-review')
    if item.get('origin_candidates') and not item.get('origin_coownership'):
        missing.append('ambiguous-published-provider')
    return dict(complete_in_scope=not missing, source=source, activation=activation, missing=missing,
        scope='Declared fragment and activation authorities only; not complete/native service configuration',
        historical_installer='unverified', effective=False,
        unverified=['native-content-and-drop-ins', 'runtime-state', 'additional-request-routes',
                    'dependent-application-state'])


def review_complete(item):
    return item.get('responsibilities', {}).get('declaration_review', {}).get('complete_in_scope') is True


def request_routes(resources, relations):
    """Direct evidenced requests only; no enablement, authorization or execution claim."""
    routes = defaultdict(list)
    for edge in relations:
        if (edge.get('confidence') != 'confirmed' or edge.get('effective') is not False
                or edge.get('scope') not in REQUEST_SCOPES.get(edge['relation'], set())
                or resources[edge['target']]['kind'] != 'service'):
            continue
        route = {key: edge[key] for key in ('source', 'relation', 'scope', 'evidence')}
        route['effective'] = False
        for key in ('condition', 'derivation'):
            if key in edge:
                route[key] = edge[key]
        if route not in routes[edge['target']]:
            routes[edge['target']].append(route)
    return routes


def deployment_origin(configuration):
    """Source authority is independent of the historical/native installer."""
    candidates = []
    for resource in configuration:
        desired = resource.get('desired', {})
        if not resource.get('declarative') or '.d/' in resource['target']:
            continue
        mask = desired.get('link') == '/dev/null'
        if not mask and (not resource.get('source') or any(key in desired for key in
                ('link', 'json_keys', 'ini_keys', 'dms_window_rules', 'dms_layout_state'))
                or desired.get('install_policy', 'replace') != 'replace'):
            continue
        candidates.append(dict(resource=resource['id'], manager=resource['manager'], source=resource.get('source'),
                               manifest=resource.get('origin'), target=resource['target'],
                               kind='mask-link' if mask else 'full-fragment'))
    return dict(status='declared' if len(candidates) == 1 else 'ambiguous' if candidates else 'not-declared',
                candidates=candidates, scope='Declared deployment authority only; not historical/native origin or effective content',
                historical_creator='unverified', effective_content='unverified')


def description(root, resource):
    """Literal Description in a reviewed source, not a merged/effective value."""
    found = None
    text = regular_source(root, resource['source']).read_text()
    for section, key, value, first in unit_relations.assignments(text):
        if section == 'Unit' and key == 'Description':
            found = dict(value=value, scope='declared-source', effective=False,
                         evidence={'path': resource['source'], 'text': first})
    return found


def annotate(root, resources, relations, *, input_preservation=None, manual_input_preservation=None):
    configuration, activation = defaultdict(list), defaultdict(list)
    requests = request_routes(resources, relations)
    for resource in resources.values():
        resource.pop('input_preservation_policy', None)
    declared_targets = {r['target'] for r in resources.values()
                        if r['kind'] in ('home', 'system') and r.get('declarative')}
    for edge in relations:
        if edge['relation'] == 'configured-by':
            configuration[edge['source']].append(resources[edge['target']])
        elif edge['relation'] == 'activation-configured-by':
            activation[edge['source']].append(resources[edge['target']])
    for item in resources.values():
        if item['kind'] != 'service':
            continue
        item.pop('generated_input_preservation_review', None)
        item.pop('generated_input_policy_review', None)
        files, descriptions, intents = [], [], []
        for source in configuration[item['id']]:
            target = source['target']
            mask = source.get('desired', {}).get('link') == '/dev/null'
            role = 'mask' if mask else 'drop-in' if '.d/' in target else 'fragment'
            files.append(dict(resource=source['id'], role=role, manager=source['manager']))
            if mask:
                intents.append(dict(kind='mask-link', manager=source['manager'], resource=source['id']))
            if source.get('source'):
                declared = description(root, source)
                if declared:
                    descriptions.append(dict(declared, role=role))
        for source in activation[item['id']]:
            link = unit_relations.activation_link(source['target'], source['desired']['link'])
            intents.append(dict(kind=link['relation'] + '-link', parent=link['parent'],
                                manager=source['manager'], resource=source['id']))
        if item.get('desired') in ('enable', 'disable'):
            intents.append(dict(kind=item['desired'], manager=item['manager'],
                                group=item['group'], evidence=item['origin']))
        item['responsibilities'] = dict(
            configuration=dict(resources=files, remaining_configuration='unknown'),
            deployment_origin=deployment_origin(configuration[item['id']]),
            activation=dict(declared=intents, request_routes=requests[item['id']],
                            runtime_state='unknown', authorization='unverified',
                            remaining_request_routes='unknown'),
            runtime=dict(manager='systemd', scope=item['scope'], observed='unknown'),
            installation_origin=dict(provider=item.get('origin_owner'),
                                     status='published-rpm-observation' if item.get('origin_owner') else 'unknown'))
        if item.get('origin_candidates'):
            item['responsibilities']['installation_origin'].update(status='published-rpm-ambiguous',
                candidates=item['origin_candidates'], observation=item['origin_observation'])
        if item.get('origin_coownership'):
            item['responsibilities']['installation_origin'].update(status='published-rpm-shared-fragment',
                providers=item['origin_owners'], shared_fragment=item['origin_coownership'],
                historical_installer='unverified', effective_configuration='unverified')
        if item.get('published_generation'):
            generation = item['published_generation']
            item['responsibilities']['generation'] = dict(generation,
                generator_execution='unverified', remaining_input_configuration='unknown')
            if generation['confirmed_generated']:
                item['responsibilities']['installation_origin']['status'] = 'generated-output-observed'
            preservation = autostart_policy.vendor_preservation(
                item['responsibilities']['generation'], input_preservation, declared_targets)
            preservation = preservation or generated_input_policy.fstab_preservation(
                item['responsibilities']['generation'], manual_input_preservation, declared_targets)
            if preservation:
                item['generated_input_preservation_review'] = preservation
                item.setdefault('procedure', preservation['procedure'])
                source = resources.get('generator-input:' + preservation['input_path'])
                if source:
                    source['input_preservation_policy'] = dict(preservation)
                    source.setdefault('procedure', preservation['procedure'])
            if generation['input']['kind'] == 'declared-account-autostart':
                input_resource = resources.get(generation['input']['resource'])
                retained = autostart_policy.bootstrap_preservation(item['responsibilities']['generation'], input_resource)
                if retained:
                    item['generated_input_preservation_review'] = retained
                    item.setdefault('procedure', retained['procedure'])
                    input_resource['input_preservation_policy'] = dict(retained)
                    input_resource.setdefault('procedure', retained['procedure'])
                policy = autostart_policy.declared(root, input_resource)
                contract = item['responsibilities']['generation']
                contract['input_policy'] = policy
                if policy['available']:
                    contract['remaining_input_configuration'] = policy['remaining_input_configuration']
                    intents.append(dict(kind='xdg-autostart-source-policy', manager=policy['manager'],
                                        resource=policy['resource'], intent=policy['intent'],
                                        scope='declared-source', effective=False))
                generators = generation['documented_generators']
                reviewed = (policy['available'] and generation['scope'] == 'user'
                    and generation['confirmed_generated'] and generation['metadata_complete']
                    and generation['fresh'] is True and len(generators) == 1
                    and generators[0]['name'] == 'systemd-xdg-autostart-generator'
                    and generators[0]['provider_status'] == 'metadata-confirmed')
                item['generated_input_policy_review'] = dict(complete=bool(reviewed),
                    scope='Declared autostart input ownership/intent and documented generator metadata only',
                    effective_input_content='unverified', generator_execution='unverified',
                    application_state='separate responsibility')
        item['activation_intent'] = 'declared' if intents else 'not-declared'
        item['declared_descriptions'] = descriptions
        # Keep vendor origin evidence separate. A full source describes our unit;
        # a drop-in alone cannot explain the whole vendor unit or workload.
        full = [d for d in descriptions if d['role'] == 'fragment' and d['value']]
        if not item.get('origin_owner') and len(full) == 1:
            item.update(purpose=full[0]['value'], purpose_source='Description in declared fragment; not effective metadata')
