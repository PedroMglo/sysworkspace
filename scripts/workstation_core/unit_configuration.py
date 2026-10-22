"""Match loaded unit path metadata to declarations, without opening host files."""
from collections import Counter, defaultdict
from pathlib import Path
import shlex

MAX_DROPINS = 128
MAX_FIELD_BYTES = 65536


def declarations(data, home):
    targets, expected = defaultdict(list), defaultdict(set)
    for resource in data['resources']:
        if resource['kind'] not in ('home', 'system') or not resource.get('declarative'):
            continue
        target = resource.get('target')
        if not isinstance(target, str):
            continue
        path = home / target if resource['kind'] == 'home' else Path(target)
        if not path.is_absolute() or '..' in path.parts:
            raise ValueError('Invalid declared configuration target')
        targets[str(path)].append(dict(resource=resource['id'], manager=resource['manager'],
                                      default_source=resource.get('source')))
    for edge in data['relations']:
        if edge['relation'] == 'configured-by':
            expected[edge['source']].add(edge['target'])
    return targets, expected


def origin(path):
    if not path:
        return 'none'
    for prefix, label in (('/usr/lib/', 'vendor'), ('/etc/', 'system-local'), ('/run/', 'runtime')):
        if path.startswith(prefix):
            return label
    return 'account-or-external'


def reference(value, targets):
    if not isinstance(value, str) or len(value.encode()) > MAX_FIELD_BYTES:
        raise ValueError('Unsupported path metadata')
    if not value:
        return dict(status='not-reported', category='none', declarations=[])
    path = Path(value)
    # No unescaping, resolving symlinks, stat or host-file reads. A noncanonical
    # representation cannot prove an exact lexical match to a deployment target.
    if not path.is_absolute() or str(path) != value or '..' in path.parts or any(ord(c) < 32 for c in value):
        raise ValueError('Unsupported path metadata')
    found = targets.get(value, [])
    return dict(status='declared-target' if len(found) == 1 else 'ambiguous-declaration' if found else 'uninspected',
                category=origin(value), declarations=found)


def observe(fields, requested, index):
    targets, expected = index
    result = dict(scope='Loaded FragmentPath/DropInPaths metadata only; not merged settings or content integrity',
                  complete=False, fragment=None, dropins=None, dropin_count=None,
                  declared_not_reported=None, uninspected_categories={}, content_verified=False)
    try:
        result['fragment'] = reference(fields['FragmentPath'], targets)
    except (KeyError, ValueError):
        pass
    try:
        raw = fields['DropInPaths']
        if not isinstance(raw, str) or len(raw.encode()) > MAX_FIELD_BYTES:
            raise ValueError('Unsupported drop-in metadata')
        paths = shlex.split(raw)
        if len(paths) > MAX_DROPINS or len(paths) != len(set(paths)):
            raise ValueError('Unsupported drop-in metadata')
        result['dropins'] = [reference(path, targets) for path in paths]
        result['dropin_count'] = len(paths)
    except (KeyError, ValueError):
        pass
    references = [row for row in [result['fragment'], *(result['dropins'] or [])] if row is not None]
    result['complete'] = (result['fragment'] is not None and result['dropins'] is not None
                          and all(row['status'] != 'ambiguous-declaration' for row in references))
    result['uninspected_categories'] = dict(Counter(row['category'] for row in references if row['status'] == 'uninspected'))
    # A masked/missing/unloaded unit cannot report the effective file set. Keep
    # known references, but never interpret its empty list as absent declarations.
    if result['complete'] and fields.get('LoadState') == 'loaded':
        seen = {r['resource'] for row in references for r in row['declarations']}
        result['declared_not_reported'] = sorted(expected.get(requested, set()) - seen)
    return result


def render(units):
    lines = ['Loaded configuration references; lexical matches only, content not verified.']
    for unit in units:
        value = unit.get('configuration', {})
        lines.append(f'{unit["requested"]}: {unit.get("load_state", "unknown")}; '
                     f'path metadata complete={value.get("complete", False)}; '
                     f'reload={unit.get("need_daemon_reload", "unknown")}')
        references = [('fragment', value.get('fragment')), *[('drop-in', r) for r in value.get('dropins') or []]]
        for role, reference in references:
            for declaration in (reference or {}).get('declarations', []):
                lines.append(f'  {role}: {declaration["resource"]}; manager={declaration["manager"]}; '
                             + ('default source=' + declaration['default_source'] if declaration['default_source'] else 'link declared in manifest'))
            rpm = (reference or {}).get('rpm_origin')
            if rpm:
                names = ', '.join(p['package'] for p in rpm.get('providers', []))
                lines.append(f'  {role} RPM: {rpm["status"]}' + ('; ' + rpm['public_path'] if rpm.get('public_path') else '')
                             + ('; candidates=' + names if names else '') + '; content not verified')
        categories = value.get('uninspected_categories', {})
        if categories:
            lines.append('  Uninspected references: ' + ', '.join(f'{k}={v}' for k, v in sorted(categories.items())))
        for identifier in value.get('declared_not_reported') or []:
            lines.append('  Declaration not reported (review, not drift): ' + identifier)
        if not unit.get('complete'):
            lines.append('  ' + unit.get('reason', 'Selected metadata incomplete'))
    return '\n'.join(lines)
