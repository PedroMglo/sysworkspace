"""Relations explicitly written in reviewed unit sources, never effective live state."""
import re

from .sources import regular_source

DIRECTIVES = {
    'Unit': {'After': 'after', 'Before': 'before', 'Wants': 'wants', 'Requires': 'requires',
             'Requisite': 'requisite', 'PartOf': 'part-of', 'BindsTo': 'binds-to',
             'Conflicts': 'conflicts', 'OnFailure': 'on-failure'},
    'Install': {'WantedBy': 'wanted-by', 'RequiredBy': 'required-by'},
}
UNIT = re.compile(r'[A-Za-z0-9@_.:\\-]+\.(?:service|socket|target|timer|path|mount|automount|swap|slice)\Z')


def parse(text):
    section, pending, first = None, '', ''
    settings = {}
    for physical in text.splitlines():
        line = physical.strip()
        if not pending and (not line or line.startswith(('#', ';'))):
            continue
        if not pending:
            first = physical
        if line.endswith('\\'):
            pending += line[:-1] + ' '
            continue
        line, pending = pending + line, ''
        if line.startswith('[') and line.endswith(']'):
            section = line[1:-1]
            continue
        key, separator, value = line.partition('=')
        key = key.strip()
        if not separator or key not in DIRECTIVES.get(section, {}):
            continue
        slot = settings.setdefault((section, key), [])
        if not value.strip():
            slot.clear()
        else:
            slot.extend((unit, first) for unit in value.split())
    return [dict(unit=unit, relation=DIRECTIVES[section][key], text=origin,
                 resolvable=bool(UNIT.fullmatch(unit)))
            for (section, key), values in settings.items() for unit, origin in values]


def collect(root, resources):
    records, unresolved = [], []
    by_target = {r['target']: r for r in resources if r.get('source') and r.get('target')}
    for target, resource in sorted(by_target.items()):
        for prefix, scope in (('.config/systemd/user/', 'user'), ('/etc/systemd/system/', 'system')):
            if not target.startswith(prefix):
                continue
            unit = target[len(prefix):].split('/')[0].removesuffix('.d')
            if not UNIT.fullmatch(unit):
                continue
            for relation in parse(regular_source(root, resource['source']).read_text()):
                item = dict(source='service:' + scope + ':' + unit,
                    target='service:' + scope + ':' + relation['unit'], relation=relation['relation'],
                    confidence='confirmed', scope='declared-source', effective=False,
                    evidence={'path': resource['source'], 'text': relation['text']})
                if relation['resolvable']:
                    records.append(item)
                else:
                    unresolved.append(item)
    return records, unresolved
