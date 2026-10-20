"""Report measurable coverage instead of claiming that an inventory is full adoption."""
from collections import Counter
from pathlib import Path

from . import audit, catalog, privileged_audit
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
    return dict(repository=str(root), profile=profile, domain=domain, resources=rows)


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
    reviews = [dict(resource=r['id'], domain=r['domain'], kind=r['kind'], classification=r['classification'],
                    evidence=r['origin'], disposition=r.get('observation', {}).get('kind'),
                    reason='No confirmed installation origin or complete responsibility review; do not adopt automatically')
               for r in data['resources'] if r['manager'] == 'none' and not r.get('origin_owner') and
               r['kind'] not in ('application', 'component')]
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
    live_complete = all(s['available'] for s in observation['sections'].values()) if observation else None
    pending = dict(owner_review=sum(r['owner_review'] for r in rows),
                   unresolved_relationships=len(data['unresolved_relationships']),
                   legacy_sources=len(legacy), unreferenced_sources=len(orphans),
                   live_observations_unverified=live_complete is not True)
    return dict(schema=1, complete=not any(pending.values()), scope='Declared and explicitly audited resources',
        pending=pending, supported_sources_in_domains=not legacy, legacy_sources=legacy,
        unreferenced_sources=orphans,
        sources=len(mapping['resources']), domains=rows,
        profile_variants=sum(len(e.get('profiles', {})) for e in catalog.read(root, 'files')['files']),
        live_audit_complete=live_complete,
        privileged_observation=privileged_observation,
        review_resources=reviews,
        unresolved_relationships=len(data['unresolved_relationships']),
        limitations=['Domain source migration does not mean every Fedora resource has been adopted.',
            'Owner review, private/manual/external resources and unsupported checks remain explicit.',
            'Unknown/unavailable observations never imply absence; no host changes are applied.'])
