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
TIMER_CONTRACT = 'https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html'


def unit_for_target(target):
    for prefix, scope in (('.config/systemd/user/', 'user'), ('/etc/systemd/system/', 'system')):
        if target.startswith(prefix):
            name = target[len(prefix):].split('/')[0].removesuffix('.d')
            if UNIT.fullmatch(name):
                return scope, name
    return None


def activation_link(target, link):
    """Recognize only declared .wants/.requires links to the same named unit."""
    if not isinstance(link, str) or link == '/dev/null':
        return None
    for prefix, scope in (('.config/systemd/user/', 'user'), ('/etc/systemd/system/', 'system')):
        if not target.startswith(prefix):
            continue
        parts = target[len(prefix):].split('/')
        if len(parts) != 2 or not UNIT.fullmatch(parts[1]) or link.rsplit('/', 1)[-1] != parts[1]:
            return None
        for suffix, relation in (('.wants', 'wants'), ('.requires', 'requires')):
            parent = parts[0].removesuffix(suffix)
            if parts[0].endswith(suffix) and UNIT.fullmatch(parent):
                return dict(scope=scope, parent=parent, unit=parts[1], relation=relation)
    return None


def assignments(text):
    """Selected consumers share logical lines; values remain literal source text."""
    section, pending, first = None, '', ''
    for physical in text.splitlines():
        line = physical.strip()
        if not line or line.startswith(('#', ';')):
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
        if separator:
            yield section, key.strip(), value.strip(), first


def parse(text):
    settings = {}
    for section, key, value, first in assignments(text):
        if key not in DIRECTIVES.get(section, {}):
            continue
        slot = settings.setdefault((section, key), [])
        if not value:
            slot.clear()
        else:
            slot.extend((unit, first) for unit in value.split())
    return [dict(unit=unit, relation=DIRECTIVES[section][key], text=origin,
                 resolvable=bool(UNIT.fullmatch(unit)))
            for (section, key), values in settings.items() for unit, origin in values]


def timer_activation(text, unit, fragment=False):
    """Selected timer setting/default, never a merged or loaded trigger claim."""
    if not unit.endswith('.timer'):
        return []
    explicit = [(value, first) for section, key, value, first in assignments(text)
                if section == 'Timer' and key == 'Unit']
    if explicit:
        value, first = explicit[-1]
        # Do not guess scalar/reset semantics for multiple or empty assignments,
        # expand specifiers, or turn an invalid Unit= into the naming default.
        valid = (len(explicit) == 1 and len(value) <= 255 and bool(UNIT.fullmatch(value))
                 and not value.endswith('.timer') and not value.rsplit('.', 1)[0].endswith('@'))
        return [dict(unit=value or '<empty Unit=>', relation='triggers', text=first,
                     resolvable=valid, derivation='timer-unit-setting')]
    header = next((line for line in text.splitlines() if line.strip() == '[Timer]'), None)
    if not fragment or header is None:
        return []
    target = unit.removesuffix('.timer') + '.service'
    return [dict(unit=target, relation='triggers', text=header,
                 resolvable=bool(UNIT.fullmatch(target)) and len(target) <= 255
                            and not unit.removesuffix('.timer').endswith('@'),
                 derivation='systemd-timer-name-default')]


def collect(root, resources):
    records, unresolved = [], []
    by_target = {r['target']: r for r in resources if r.get('source') and r.get('target')}
    for target, resource in sorted(by_target.items()):
        identity = unit_for_target(target)
        if identity is None:
            continue
        scope, unit = identity
        text = regular_source(root, resource['source']).read_text()
        timer = timer_activation(text, unit, fragment=target.endswith('/' + unit))
        for relation in [*parse(text), *timer]:
            item = dict(source='service:' + scope + ':' + unit,
                target='service:' + scope + ':' + relation['unit'], relation=relation['relation'],
                confidence='confirmed', scope='declared-source', effective=False,
                evidence={'path': resource['source'], 'text': relation['text']})
            if relation.get('derivation'):
                item['derivation'] = relation['derivation']
                item['evidence']['contract'] = TIMER_CONTRACT
                if relation['derivation'] == 'systemd-timer-name-default':
                    item['scope'] = 'declared-timer-default'
            if relation['resolvable']:
                records.append(item)
            else:
                unresolved.append(item)
    return records, unresolved
