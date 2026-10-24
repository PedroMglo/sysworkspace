"""Explicit local-state responsibility policies; never filesystem observations."""
import re

from .review_metadata import review_metadata

ORIGIN = 'manifests/applications.json'
NAME = re.compile(r'[A-Za-z0-9_.-]{1,128}\Z')


def policies(applications, declared_targets, *, partial_targets=()):
    """Validate remainder policies using the HOME manifest's selection scopes."""
    declared_targets, partial_targets = set(declared_targets), set(partial_targets)
    if not partial_targets <= declared_targets:
        raise ValueError('Partial targets must be declared HOME targets')
    result = {}
    for app in applications:
        entries = app.get('local_config_namespaces', [])
        if not isinstance(entries, list) or len(entries) > 64:
            raise ValueError('Invalid application local-state policies')
        for entry in entries:
            if not isinstance(entry, dict) or set(entry) != {'name', 'reason', 'references', 'reviewed_at'}:
                raise ValueError('Invalid application local-state policy fields')
            name = entry['name']
            if not isinstance(name, str) or not NAME.fullmatch(name) or name in ('.', '..') or name in result:
                raise ValueError('Invalid or multiply owned configuration namespace')
            target = '.config/' + name
            if target in declared_targets and target not in partial_targets:
                raise ValueError('A complete declared file cannot be an application-local namespace')
            review_metadata(entry)
            result[name] = dict(entry, application='app:' + app['id'], origin=ORIGIN,
                                domain=app.get('domain', 'desktop'),
                                scope_kind='unselected-fields' if target in partial_targets else 'remaining-namespace',
                                scope='Declared preservation policy; not live creator, writer, integrity or installation proof')
    return result


def project(resource, policy, relations):
    """Delegate only the remaining state; declared file ownership stays intact."""
    resource.update(manager='external', declarative=False)
    resource['configuration_responsibilities'].update(
        remaining_configuration='application-local', remaining_configuration_policy=policy)
    if resource['domain_basis'] == 'unreviewed-fallback':
        resource['domain'] = policy['domain']
        resource['domain_basis'] = 'declared-application-local-policy'
    relations.append(dict(source=resource['id'], target=policy['application'],
        relation='local-state-policy', confidence='confirmed', effective=False,
        scope='declared-application-policy',
        evidence=dict(path=ORIGIN, application=policy['application'], namespace=policy['name'])))
