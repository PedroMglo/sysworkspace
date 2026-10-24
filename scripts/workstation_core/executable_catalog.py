"""Names and declared providers, derived offline; a name does not prove installation."""
from pathlib import PurePosixPath
import re

from .review_metadata import review_metadata
from .sources import regular_source

NAME = re.compile(r'[A-Za-z0-9_@][A-Za-z0-9_.+@-]{0,127}\Z')
LOCATIONS = {'.local/bin': 'account-local-bin', 'bin': 'account-bin',
             '/usr/local/bin': 'system-local-bin', '/usr/local/sbin': 'system-local-sbin',
             '/usr/bin': 'system-bin', '/usr/sbin': 'system-sbin'}


def preservation_policies(root, data):
    """Exact administrative decisions, never providers or installation requests."""
    values = data.get('executables', [])
    if not isinstance(values, list) or len(values) > 128:
        raise ValueError('Invalid executable preservation policies')
    policies = {}
    for value in values:
        link_scope = isinstance(value, dict) and value.get('entry_type') == 'symlink'
        if (not isinstance(value, dict) or set(value) != {'names', 'locations', 'manager', 'disposition',
                'historical_origin', 'reconstruction', 'recovery', 'procedure', 'reason', 'references', 'reviewed_at'}
                | ({'entry_type'} if link_scope else set())
                or value['manager'] != 'manual-native' or value['disposition'] != 'preserve-observed'
                or value['historical_origin'] != 'unknown-accepted' or value['reconstruction'] != 'not-requested'
                or value['recovery'] != 'manual-verified-backup'):
            raise ValueError('Unsupported executable preservation decision')
        names, locations = value['names'], value['locations']
        if (not isinstance(names, list) or not 1 <= len(names) <= 32
                or any(not isinstance(name, str) or not NAME.fullmatch(name) for name in names)
                or len(set(names)) != len(names) or any(name in policies for name in names)
                or not isinstance(locations, list) or not 1 <= len(locations) <= len(LOCATIONS)
                or any(not isinstance(location, str) or location not in LOCATIONS.values() for location in locations)
                or len(set(locations)) != len(locations)):
            raise ValueError('Invalid or duplicate executable decision scope')
        if link_scope and locations != ['account-local-bin']:
            raise ValueError('Manual symlink preservation supports the direct account-local entry only')
        review_metadata(value)
        procedure = value['procedure']
        if not isinstance(procedure, str) or not procedure.endswith('.md'):
            raise ValueError('Executable preservation needs a procedure')
        regular_source(root, procedure)
        policies.update({name: value for name in names})
    return policies


def preservation_review(resource, record, policies, pending):
    policy = policies.get(resource['name'])
    if policy is None:
        return None
    declared = {item['location'] for item in resource['configuration_responsibilities']['resources']}
    declared.update(row['directory_alias_of'] for row in record['candidates']
                    if row['location'] in declared and row.get('directory_alias_of'))
    entry_type = policy.get('entry_type', 'regular')
    reviewed = sorted(row['location'] for row in record['candidates']
        if row['location'] in policy['locations'] and row['location'] in pending
        and row['location'] not in declared and not row.get('directory_alias_of')
        and row['available'] is True and row['entry_type'] == entry_type
        and (row['execute_bits'] is True if entry_type == 'regular' else
             row['execute_bits'] is None and row.get('target_scope') == 'external-uninspected')
        and row['provider'] is None and row['provider_status'] == 'unconfirmed')
    remaining = sorted(set(pending) - set(reviewed))
    return dict(policy, authority='manifests/capture-policy.json', reviewed_locations=reviewed,
        unreviewed_locations=remaining, complete_in_published_scope=bool(reviewed) and not remaining,
        metadata_source='manifests/observed/executables.json', captured_at=record['captured_at'], effective=False,
        configuration_scope='selected-symlink-entries-only' if entry_type == 'symlink' else 'selected-regular-executable-entries-only', live_integrity='not-verified',
        scope='Explicit manual preservation of dated entries; not provider, global installation requirement or historical-installer proof',
        unverified=['historical-installer', 'current-path-type-and-bytes', 'other-configuration-and-consumers',
                    'runtime-behaviour', 'manual-native-recovery']
                   + (['link-destination-and-external-installation'] if entry_type == 'symlink' else []))


def observed_paths(resource):
    """Project dated entry locations, without resolving HOME, PATH or link targets."""
    name = resource['name']
    if not NAME.fullmatch(name):
        return []
    roots = {label: root for root, label in LOCATIONS.items()}
    provenance = resource.get('published_provenance')
    if provenance is not None:
        candidates = [dict(row, captured_at=provenance['captured_at'], observation_kind='directory-entry-metadata')
                      for row in provenance['candidates'] if row['available'] is True
                      and row['entry_type'] in ('regular', 'symlink', 'non-program-entry')]
    else:
        published = resource.get('published_name_observation') or {}
        candidates = [dict(location=location, captured_at=published['captured'], observation_kind='name-only',
                           entry_type='unknown', execute_bits=None, provider_status='unconfirmed')
                      for location in published.get('locations', [])]
    rows = []
    for candidate in candidates:
        root = roots.get(candidate['location'])
        if root is None:
            continue
        rows.append(dict(anchor='filesystem-root' if root.startswith('/') else 'HOME', target=root + '/' + name,
            **{key: candidate[key] for key in ('location', 'captured_at', 'observation_kind', 'entry_type',
                'execute_bits', 'provider_status', 'directory_alias_of', 'target_scope') if key in candidate}))
    return rows


def definitions(resources, observations, provenance=(), published_origin=None, *, query_names=()):
    entries = {}

    def entry(name, domain='development', origin='manifests/observed/coverage.json'):
        return entries.setdefault(name, dict(id='binary:' + name, name=name, domain=domain,
            origin=origin, declarations=[], published_name_observation=None,
            configuration_responsibilities=dict(resources=[], remaining_entries='unreviewed',
                live_integrity='not-verified', installation_history='not-established')))

    for resource in resources:
        target = PurePosixPath(resource.get('target', ''))
        if str(target.parent) in LOCATIONS and NAME.fullmatch(target.name):
            item = entry(target.name, resource['domain'], resource['origin'])
            item['declarations'].append(dict(resource=resource['id'], relation='configured-by',
                                            location=LOCATIONS[str(target.parent)]))
            if resource['kind'] in ('home', 'system'):
                scope = ('bootstrap-file' if resource.get('installation_policy') == 'create-only'
                         else 'link-only' if 'link' in resource.get('desired', {}) else 'file')
                item['configuration_responsibilities']['resources'].append(dict(
                    resource=resource['id'], manager=resource['manager'], domain=resource['domain'],
                    location=LOCATIONS[str(target.parent)], target=str(target), scope=scope,
                    source=resource.get('source'), evidence=resource['origin']))
        if resource['kind'] == 'command' and NAME.fullmatch(resource['name']):
            entry(resource['name'], resource['domain'], resource['origin'])['declarations'].append(
                dict(resource=resource['id'], relation='declared-provider', location=None))
    for key, location in (('local_programs', 'account-local-bin'), ('home_bin', 'account-bin')):
        for name in observations.get(key, []):
            if not isinstance(name, str) or not NAME.fullmatch(name):
                continue
            item = entry(name)
            published = item['published_name_observation']
            if published is None:
                published = item['published_name_observation'] = dict(
                    captured=observations['captured'], locations=[], type='name-only; file type unknown')
            published['locations'].append(location)
    for record in provenance:
        entry(record['name'], origin=published_origin)['published_provenance'] = record
    for name in query_names:
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise ValueError('Invalid executable query reference')
        if name not in entries:
            entry(name, origin='manifests/catalog.json')['query_reference'] = True
    return [entries[name] for name in sorted(entries)]
