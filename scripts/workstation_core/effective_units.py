"""Bounded systemd relationship observations, separate from declared source graphs."""
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
from pathlib import Path
import subprocess

from . import audit, catalog, ownership, unit_configuration, unit_provenance, unit_relations

FORWARD = dict(unit_relations.DIRECTIVES['Unit'], Triggers='triggers')
REVERSE = {'Before': 'after', 'After': 'before', 'RequiredBy': 'requires',
           'WantedBy': 'wants', 'RequisiteOf': 'requisite', 'BoundBy': 'binds-to',
           'ConsistsOf': 'part-of', 'ConflictedBy': 'conflicts', 'OnFailureOf': 'on-failure',
           'TriggeredBy': 'triggers'}
METADATA = {'Id', 'Names', 'LoadState', 'Transient', 'NeedDaemonReload', 'FragmentPath', 'DropInPaths'}
MAX_UNITS = 64


def identifier(scope, name):
    if scope not in ('system', 'user') or len(name) > 255 or not unit_relations.UNIT.fullmatch(name):
        raise ValueError('Invalid scope or unit name')
    return 'service:' + scope + ':' + name


def selection(data, resource):
    selected = catalog.members(data, catalog.resolve(data, resource)['id'])
    units = set()
    for row in data['resources']:
        if row['id'] not in selected:
            continue
        if row['kind'] == 'service':
            _, scope, name = row['id'].split(':', 2)
            identifier(scope, name)
            units.add((scope, name))
        identity = unit_relations.unit_for_target(row.get('target', ''))
        if identity:
            units.add(identity)
    if len(units) > MAX_UNITS:
        raise ValueError('Live dependency scope exceeds 64 units; select a narrower component')
    return sorted(units)


def fragment_origin(value):
    return unit_configuration.origin(value)


def observe(scope, name, reverse, command, configuration_index=None, origin_probe=None):
    requested = identifier(scope, name)
    properties = REVERSE if reverse else FORWARD
    result = dict(requested=requested, scope=scope, unit=name, available=False,
                  complete=False, property_availability={p: False for p in properties}, relations=[])
    if name.rsplit('.', 1)[0].endswith('@'):
        return dict(result, reason='Template requires a concrete instance; no instance is guessed')
    argv = ['systemctl', *(['--user'] if scope == 'user' else []), '--no-ask-password',
            'show', '--no-pager', '--property=' + ','.join(sorted(METADATA | properties.keys())), '--', name]
    try:
        fields = {}
        for line in command(argv).splitlines():
            key, separator, value = line.partition('=')
            if separator and key in METADATA | properties.keys():
                if key in fields:
                    raise ValueError('Duplicate property')
                fields[key] = value
        names = fields.get('Names', '').split()
        canonical = fields.get('Id', '')
        if name not in names or not canonical or any(not unit_relations.UNIT.fullmatch(n) or len(n) > 255 for n in [canonical, *names]):
            raise ValueError('Unit identity is unavailable')
        result.update(id=identifier(scope, canonical), aliases=sorted(set(names)),
                      load_state=fields.get('LoadState') if fields.get('LoadState') in
                          ('loaded', 'not-found', 'masked', 'error', 'bad-setting', 'stub', 'merged') else 'unknown')
        result['configuration'] = unit_configuration.observe(fields, requested, configuration_index or ({}, {}))
        if origin_probe is not None:
            result['vendor_origins'] = unit_provenance.annotate(fields, scope, result['configuration'], origin_probe)
        if result['load_state'] != 'loaded':
            return dict(result, reason='Unit is not loaded; missing properties are not proof of absent dependencies')
        result['available'] = True
        result['transient'] = {'yes': True, 'no': False}.get(fields.get('Transient'))
        result['need_daemon_reload'] = {'yes': True, 'no': False}.get(fields.get('NeedDaemonReload'))
        result['fragment_origin'] = fragment_origin(fields.get('FragmentPath', ''))
        result['dropin_count'] = result['configuration']['dropin_count']
        for prop, relation in properties.items():
            if prop not in fields:
                continue
            endpoints = fields[prop].split()
            if any(not unit_relations.UNIT.fullmatch(n) or len(n) > 255 for n in endpoints):
                continue
            result['property_availability'][prop] = True
            for target in sorted(set(endpoints)):
                source_id, target_id = result['id'], identifier(scope, target)
                if reverse:
                    source_id, target_id = target_id, source_id
                result['relations'].append(dict(source=source_id, target=target_id, relation=relation,
                    confidence='confirmed', scope='effective-systemd', effective=True,
                    evidence=dict(method='systemctl show', property=prop, queried_unit=requested)))
        result['complete'] = (METADATA <= fields.keys() and result['transient'] is not None
                              and result['need_daemon_reload'] is not None
                              and result['configuration']['complete']
                              and all(result['property_availability'].values()))
        if not result['complete']:
            result['reason'] = 'Some selected metadata or relationship properties are unavailable or unsupported'
        return result
    except (OSError, ValueError, TypeError, AttributeError, subprocess.TimeoutExpired):
        return dict(requested=requested, scope=scope, unit=name, available=False, complete=False,
                    property_availability={p: False for p in properties}, relations=[],
                    reason='Read-only systemd relationship probe unavailable or unsupported')


def collect(data, resource, reverse=False, command=audit.command, home=None, origins=False, origin_probe=None):
    from .scope_exclusions import require_in_scope
    require_in_scope(catalog.resolve(data, resource))
    seeds = selection(data, resource)
    excluded = {r['id'] for r in data['resources'] if r.get('scope_exclusion')}
    seeds = [seed for seed in seeds if identifier(*seed) not in excluded]
    configuration_index = unit_configuration.declarations(data, home or Path.home())
    captured_at = dt.datetime.now(dt.timezone.utc).isoformat()
    provider = unit_provenance.lookup(origin_probe or ownership.rpm_candidates) if origins else None
    def one(identity):
        return observe(*identity, reverse, command, configuration_index, provider)
    with ThreadPoolExecutor(max_workers=4) as pool:
        units = list(pool.map(one, seeds))
    aliases, observed = {}, {}
    for unit in units:
        for name in unit.get('aliases', []):
            aliases[identifier(unit['scope'], name)] = unit.get('id', unit['requested'])
        observed[unit.get('id', unit['requested'])] = unit
    def canonical(identity):
        return aliases.get(identity, identity)
    edges = {}
    for unit in units:
        for edge in unit['relations']:
            edge = dict(edge, source=canonical(edge['source']), target=canonical(edge['target']), captured_at=captured_at)
            edges.setdefault((edge['source'], edge['target'], edge['relation']), edge)
    comparisons = []
    property_for = {relation: prop for prop, relation in (REVERSE if reverse else FORWARD).items()}
    for edge in data['relations']:
        if edge.get('scope') != 'declared-source':
            continue
        source, target = canonical(edge['source']), canonical(edge['target'])
        subject = target if reverse else source
        unit = observed.get(subject)
        if unit is None:
            continue
        prop = property_for.get(edge['relation'])
        state = ('excluded' if prop is None else 'unknown' if not unit['property_availability'].get(prop) else
                 'present' if (source, target, edge['relation']) in edges else 'not-reported')
        comparisons.append(dict(source=edge['source'], target=edge['target'], relation=edge['relation'],
                                status=state, evidence=edge['evidence']))
    identities = {canonical(u['requested']) for u in units}
    identities.update(e[key] for e in edges.values() for key in ('source', 'target'))
    resources = []
    for identity in sorted(identities):
        _, scope, name = identity.split(':', 2)
        unit = observed.get(identity, {})
        resources.append(dict(id=identity, name=name, scope=scope, kind='service',
            classification='DYNAMIC' if unit.get('transient') else 'OBSERVED', manager='external',
            declarative=False, observed='live' if unit.get('available') else 'endpoint-name-only'))
    for unit in units:
        unit.pop('relations')
    snapshot = dict(schema=1, captured_at=captured_at, completed_at=dt.datetime.now(dt.timezone.utc).isoformat(),
        resources=resources, relations=list(edges.values()),
        units=units, comparison=comparisons,
        complete=bool(units) and all(u['complete'] for u in units),
        fresh=bool(units) and all(u.get('need_daemon_reload') is False for u in units),
        selection=dict(resource=catalog.resolve(data, resource)['id'], reverse=reverse, depth=1,
                       units=[identifier(*identity) for identity in seeds], maximum_units=MAX_UNITS),
        limitations=[
            'Only selected component members or the requested unit; dependency endpoints are not recursively queried.',
            'Reads are per-unit and not atomic across units; relationships may change after collection.',
            'No unit contents, environments, credentials, workload internals or private fragment/drop-in paths are retained.',
            'Configuration references match declared lexical targets only; no symlink, content, alias-file or precedence verification.',
            'Uninspected path categories and not-reported declarations require review; neither implies persistent drift or automatic adoption.',
            'Manager properties include implicit dependencies and loaded overrides; this snapshot does not attribute each edge to a file.',
            'Not-reported is not drift: source resets, aliases outside this selection, masks and pending daemon reload need review.',
            'Incoming properties describe units known by the manager; unloaded units can remain visible only in the source graph.',
            'Install WantedBy/RequiredBy directives are excluded from runtime comparison; these are enablement instructions.',
            'Only the selected relationship properties and scopes are covered, not the full machine or all systemd dependency types.',
            'No reload/start, privilege escalation or persistent policy change. Observations never become desired state.'])
    if origins:
        snapshot['vendor_origins'] = dict(scope=unit_provenance.NOTE,
            complete=bool(units) and all(u.get('vendor_origins', {}).get('complete', False) for u in units))
        snapshot['limitations'].append('Opt-in origins: queries only canonical /usr/lib/systemd paths in the selected manager scope; '
            'unconfirmed, non-vendor and private paths are not published. RPM association never verifies unit contents.')
    return snapshot


def render(snapshot):
    lines = [f'Systemd snapshot: {snapshot["captured_at"]}',
        f'Units: {len(snapshot["units"])}; relations: {len(snapshot["relations"])}; '
        f'complete: {snapshot["complete"]}; cache fresh: {snapshot["fresh"]}',
        'Incoming, one hop' if snapshot['selection']['reverse'] else 'Outgoing, one hop']
    for unit in snapshot['units']:
        state = 'UNKNOWN' if not unit['complete'] else 'STALE' if unit.get('need_daemon_reload') else 'OK'
        lines.append(f'{state} {unit["requested"]}; reload={unit.get("need_daemon_reload", "unknown")}; '
                     + unit.get('reason', 'selected metadata available'))
    for edge in snapshot['relations']:
        lines.append(edge['source'] + ' --' + edge['relation'] + '--> ' + edge['target'])
    for comparison in snapshot['comparison']:
        if comparison['status'] in ('not-reported', 'unknown'):
            lines.append('SOURCE ' + comparison['status'].upper() + ' ' + comparison['source']
                         + ' --' + comparison['relation'] + '--> ' + comparison['target'])
    lines.append('Observed relationships only; not-reported is not drift. No state adopted or applied.')
    return '\n'.join(lines)
