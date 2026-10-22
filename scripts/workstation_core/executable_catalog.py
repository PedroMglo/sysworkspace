"""Names and declared providers, derived offline; a name does not prove installation."""
from pathlib import PurePosixPath
import re

NAME = re.compile(r'[A-Za-z0-9_@][A-Za-z0-9_.+@-]{0,127}\Z')
LOCATIONS = {'.local/bin': 'account-local-bin', 'bin': 'account-bin',
             '/usr/local/bin': 'system-local-bin', '/usr/local/sbin': 'system-local-sbin',
             '/usr/bin': 'system-bin', '/usr/sbin': 'system-sbin'}


def definitions(resources, observations, provenance=(), published_origin=None):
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
    return [entries[name] for name in sorted(entries)]
