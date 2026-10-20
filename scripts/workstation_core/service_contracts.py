"""Derive service responsibilities from existing file/action declarations, offline."""
from collections import defaultdict

from . import unit_relations
from .sources import regular_source


def description(root, resource):
    """Literal Description in a reviewed source, not a merged/effective value."""
    found = None
    text = regular_source(root, resource['source']).read_text()
    for section, key, value, first in unit_relations.assignments(text):
        if section == 'Unit' and key == 'Description':
            found = dict(value=value, scope='declared-source', effective=False,
                         evidence={'path': resource['source'], 'text': first})
    return found


def annotate(root, resources, relations):
    configuration, activation = defaultdict(list), defaultdict(list)
    for edge in relations:
        if edge['relation'] == 'configured-by':
            configuration[edge['source']].append(resources[edge['target']])
        elif edge['relation'] == 'activation-configured-by':
            activation[edge['source']].append(resources[edge['target']])
    for item in resources.values():
        if item['kind'] != 'service':
            continue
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
            activation=dict(declared=intents, runtime_state='unknown'),
            runtime=dict(manager='systemd', scope=item['scope'], observed='unknown'),
            installation_origin=dict(provider=item.get('origin_owner'),
                                     status='published-rpm-observation' if item.get('origin_owner') else 'unknown'))
        if item.get('origin_candidates'):
            item['responsibilities']['installation_origin'].update(status='published-rpm-ambiguous',
                candidates=item['origin_candidates'], observation=item['origin_observation'])
        if item.get('published_generation'):
            generation = item['published_generation']
            item['responsibilities']['generation'] = dict(generation,
                generator_execution='unverified', remaining_input_configuration='unknown')
            if generation['confirmed_generated']:
                item['responsibilities']['installation_origin']['status'] = 'generated-output-observed'
        item['activation_intent'] = 'declared' if intents else 'not-declared'
        item['declared_descriptions'] = descriptions
        # Keep vendor origin evidence separate. A full source describes our unit;
        # a drop-in alone cannot explain the whole vendor unit or workload.
        full = [d for d in descriptions if d['role'] == 'fragment' and d['value']]
        if not item.get('origin_owner') and len(full) == 1:
            item.update(purpose=full[0]['value'], purpose_source='Description in declared fragment; not effective metadata')
