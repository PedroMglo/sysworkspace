"""Explicit user scope decisions; never remove resources or hide managed drift."""
from datetime import date
import re

from .sources import regular_source


def annotate(root, resources, metadata):
    values = metadata.get('scope_exclusions', [])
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
                or any(not isinstance(identifier, str) or identifier not in resources or identifier in seen
                       for identifier in value['resources'])
                or len(set(value['resources'])) != len(value['resources'])):
            raise ValueError('Invalid or duplicate scope exclusion')
        regular_source(root, value['procedure'])
        identities.add(value['id'])
        for identifier in value['resources']:
            item = resources[identifier]
            if (item['manager'] not in ('none', 'external') or item.get('declarative') or 'desired' in item
                    or item['kind'] not in ('component', 'service', 'executable-name', 'python-distribution')):
                raise ValueError('Scope exclusion cannot hide a declared writer or desired resource')
            seen.add(identifier)
            item['scope_exclusion'] = dict(id=value['id'], reason=value['reason'], reviewed_at=value['reviewed_at'],
                procedure=value['procedure'], authority='manifests/catalog.json',
                disposition='ignore-until-user-review', current_presence='not-verified',
                native_action='none', scope='Exact resource only; shared resources and historical observations remain')


def require_in_scope(item):
    if item.get('scope_exclusion'):
        raise ValueError('Resource excluded by user decision: ' + item['id'] + '; see ' + item['scope_exclusion']['procedure'])
