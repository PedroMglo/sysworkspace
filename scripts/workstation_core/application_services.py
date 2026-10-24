"""Reviewed application-owned user units, controlled by declared preferences."""
import tomllib

from . import application_state, toml_fragment, unit_relations
from .sources import home_source, regular_source

ORIGIN = 'manifests/applications.json'
FIELDS = {'scope', 'unit', 'preference_target', 'preference_key', 'procedure',
          'reason', 'references', 'reviewed_at'}
SCOPE = 'Administrative application writer policy; default Git preference only, not live content, origin or execution proof'


def policies(root, applications, entries):
    targets = {entry['target']: entry for entry in entries}
    result = {}
    for app in applications:
        values = app.get('service_policies', [])
        if not isinstance(values, list) or len(values) > 64:
            raise ValueError('Invalid application service policies')
        for value in values:
            if not isinstance(value, dict) or set(value) != FIELDS:
                raise ValueError('Invalid application service policy fields')
            if (value['scope'] != 'user' or not isinstance(value['unit'], str)
                    or not unit_relations.UNIT.fullmatch(value['unit']) or not value['unit'].endswith('.service')):
                raise ValueError('Only explicit application user services are supported')
            identifier = 'service:user:' + value['unit']
            if identifier in result:
                raise ValueError('Multiply owned application service')
            application_state.review_metadata(value)
            target, key = value['preference_target'], value['preference_key']
            if not isinstance(target, str) or target not in app['targets'] or target not in targets:
                raise ValueError('Service preference must reference this application HOME target')
            entry = targets[target]
            if entry.get('install_policy') != 'toml-fragment':
                raise ValueError('Service preference requires a reviewed partial TOML input')
            toml_fragment.initial_paths([key])
            if tuple(key) in toml_fragment.initial_paths(entry.get('toml_initial_keys', [])):
                raise ValueError('Service activation preference cannot be initial-only metadata')
            source = home_source(root, entry)
            if source.stat().st_size > toml_fragment.LIMIT:
                raise ValueError('Service preference source exceeds the size limit')
            raw = source.read_bytes()
            if len(raw) > toml_fragment.LIMIT:
                raise ValueError('Service preference source exceeds the size limit')
            try:
                desired = toml_fragment.lookup(tomllib.loads(raw.decode()), key)
            except (ValueError, UnicodeError):
                raise ValueError('Invalid service preference TOML; contents omitted') from None
            if type(desired) is not bool:
                raise ValueError('Service activation requires a selected boolean preference')
            procedure = value['procedure']
            if not isinstance(procedure, str) or not procedure.endswith('.md'):
                raise ValueError('Missing application service procedure')
            regular_source(root, procedure)
            result[identifier] = dict(value, application='app:' + app['id'], origin=ORIGIN,
                scope_description=SCOPE, preference=dict(resource='home:' + target, key=key,
                    source=entry['source'], profile='original', desired=desired, effective=False))
    return result


def project(resources, relations, policies):
    for identifier, policy in policies.items():
        item = resources.get(identifier)
        if not item or item['kind'] != 'service':
            raise ValueError('Application policy requires a known service resource')
        contract = item['responsibilities']
        if (any(row['role'] != 'drop-in' for row in contract['configuration']['resources'])
                or contract['activation']['declared'] or item.get('published_generation')
                or contract['configuration'].get('base_fragment') or contract['activation'].get('policy_authority')):
            raise ValueError('Application unit/activation writer conflicts with an existing declaration')
        item['service_ownership_policy'] = policy
        item['procedure'] = policy['procedure']
        item['purpose'] = policy['reason']
        item['purpose_source'] = 'Declared application service policy; not runtime evidence'
        # Other uninspected paths, RPM associations and runtime stay unknown.
        contract['configuration']['base_fragment'] = dict(manager='application', application=policy['application'],
                                                         content_policy='application-generated',
                                                         scope='declared-policy', effective=False)
        contract['activation']['declared'].append(dict(kind='application-preference', manager='application',
            application=policy['application'], scope='declared-source', **policy['preference']))
        item['activation_intent'] = 'declared'
        for target, relation in [(policy['application'], 'application-service-policy'),
                                 (policy['preference']['resource'], 'activation-input')]:
            relations.append(dict(source=identifier, target=target, relation=relation, confidence='confirmed',
                effective=False, scope='declared-application-policy',
                evidence=dict(path=ORIGIN, application=policy['application'], unit=policy['unit'])))
