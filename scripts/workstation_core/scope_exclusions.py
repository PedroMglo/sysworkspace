"""User exclusions and observed-only decisions; never hide managed drift."""
from datetime import date
import re

from .executable_catalog import NAME as EXECUTABLE_NAME
from .sources import regular_source
from .unit_relations import UNIT


def decisions(root, resources, metadata, field):
    values = metadata.get(field, [])
    if not isinstance(values, list) or len(values) > 32:
        raise ValueError('Invalid scope exclusions')
    seen, identities = set(), set()
    for value in values:
        if (not isinstance(value, dict) or set(value) != {'id', 'resources', 'reason', 'reviewed_at', 'procedure'}
                or not isinstance(value['id'], str) or not re.fullmatch('[a-z][a-z0-9-]{0,63}', value['id'])
                or value['id'] in identities or not isinstance(value['reason'], str)
                or not value['reason'].strip() or len(value['reason']) > 2048
                or not isinstance(value['reviewed_at'], str)
                or date.fromisoformat(value['reviewed_at']).isoformat() != value['reviewed_at']
                or not isinstance(value['procedure'], str) or not value['procedure'].endswith('.md')
                or not isinstance(value['resources'], list) or not 1 <= len(value['resources']) <= 64
                or any(not isinstance(identifier, str) or (resources is not None and identifier not in resources) or identifier in seen
                       for identifier in value['resources'])
                or len(set(value['resources'])) != len(value['resources'])):
            raise ValueError('Invalid or duplicate scope exclusion')
        regular_source(root, value['procedure'])
        identities.add(value['id'])
        seen.update(value['resources'])
    return values


def observation_references(root, metadata):
    """Explicit symbolic lookups survive a missing snapshot; never imply presence."""
    result = []
    for decision in decisions(root, None, metadata, 'observation_preservations'):
        for identifier in decision['resources']:
            if identifier.startswith('binary:'):
                if not EXECUTABLE_NAME.fullmatch(identifier.removeprefix('binary:')):
                    raise ValueError('Invalid observed executable reference')
            else:
                fields = identifier.split(':', 2)
                if (len(fields) != 3 or fields[0] != 'service' or fields[1] not in ('system', 'user')
                        or len(fields[2]) > 255 or not UNIT.fullmatch(fields[2])):
                    raise ValueError('Invalid observed unit reference')
            result.append(identifier)
    return result


def annotate(root, resources, metadata):
    for value in decisions(root, resources, metadata, 'scope_exclusions'):
        for identifier in value['resources']:
            item = resources[identifier]
            if (item['manager'] not in ('none', 'external') or item.get('declarative') or 'desired' in item
                    or item['kind'] not in ('component', 'service', 'executable-name', 'python-distribution')):
                raise ValueError('Scope exclusion cannot hide a declared writer or desired resource')
            item['scope_exclusion'] = dict(id=value['id'], reason=value['reason'], reviewed_at=value['reviewed_at'],
                procedure=value['procedure'], authority='manifests/catalog.json',
                disposition='ignore-until-user-review', current_presence='not-verified',
                native_action='none', scope='Exact resource only; shared resources and historical observations remain')


def preserve_observations(root, resources, metadata):
    """A user's choice to retain observations is neither an owner nor a source."""
    for item in resources.values():
        previous = item.pop('observation_preservation_review', None)
        if previous and item.get('procedure') == previous['procedure']:
            item.pop('procedure', None)
    for value in decisions(root, resources, metadata, 'observation_preservations'):
        for identifier in value['resources']:
            item = resources[identifier]
            contract = item.get('responsibilities', {})
            if (item['manager'] != 'none' or item.get('declarative') or 'desired' in item
                    or item['classification'] != 'OBSERVED' or item.get('scope_exclusion')
                    or item['kind'] not in ('service', 'executable-name') or item.get('published_generation')
                    or item.get('declarations')
                    or contract.get('configuration', {}).get('resources')
                    or contract.get('configuration', {}).get('base_fragment')
                    or contract.get('activation', {}).get('declared')
                    or contract.get('activation', {}).get('policy_authority')):
                raise ValueError('Observed-only decision cannot hide an existing writer or conflicting scope')
            item['observation_preservation_review'] = dict(
                id=value['id'], reason=value['reason'], reviewed_at=value['reviewed_at'],
                procedure=value['procedure'], authority='manifests/catalog.json',
                disposition='preserve-observed', reconstruction='not-declared',
                complete_in_published_scope=True, effective=False, current_presence='not-verified',
                ownership='unverified', historical_origin='unverified', private_recovery='not-proved',
                native_action='none',
                scope='Exact observed resource only; not installation, configuration, activation or recovery proof')
            item['procedure'] = value['procedure']


def require_in_scope(item):
    if item.get('scope_exclusion'):
        raise ValueError('Resource excluded by user decision: ' + item['id'] + '; see ' + item['scope_exclusion']['procedure'])


def guided_write_holds(root, resources, relations, metadata):
    """Restrict new guided writers, preserving declarations and visible drift."""
    from .catalog import members
    data = dict(resources=list(resources.values()), relations=relations)
    for decision in decisions(root, resources, metadata, 'guided_write_holds'):
        selected = set()
        for identifier in decision['resources']:
            if resources[identifier]['kind'] != 'component':
                raise ValueError('Guided write hold requires an explicit component')
            selected.update(members(data, identifier))
            selected.add(identifier)
        for identifier in selected:
            item = resources[identifier]
            if item['kind'] not in ('home', 'component'):
                continue
            item['guided_write_hold'] = dict(id=decision['id'], reason=decision['reason'],
                reviewed_at=decision['reviewed_at'], procedure=decision['procedure'],
                authority='manifests/catalog.json', scope='Guided writes only; declaration, comparison and ownership remain visible')
