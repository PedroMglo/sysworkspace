"""Explicit desired/live comparisons, delegated to the existing read-only managers."""
import datetime as dt

from . import catalog


def collect(adapter, home, profile, groups=(), todos=False, system_groups=(), component=None):
    import system

    data = catalog.build(adapter.ROOT)
    selected = catalog.members(data, catalog.resolve(data, component)['id']) if component else None
    rows = []

    def add(identifier, state, desired=None, current=None, reason=None):
        if selected is None or identifier in selected:
            rows.append(dict(resource=identifier, status=state, desired=desired, current=current, reason=reason))

    def relevant(prefix):
        return selected is None or any(r.startswith(prefix) for r in selected)

    manifest = adapter.packages.load()
    wanted_groups = adapter.packages.select(manifest, list(groups), todos)
    if relevant('package:'):
        installed = adapter.section(adapter.collect_rpm)
        names = {r['name'] for r in installed['data'] or []}
        for group in wanted_groups:
            for name in manifest['grupos'][group]['pacotes']:
                add('package:' + name, 'unknown' if not installed['available'] else
                    'ok' if name in names else 'drift', 'installed',
                    'installed' if name in names else None, installed.get('error'))
        if selected is not None:
            for resource in data['resources']:
                if resource['kind'] == 'package' and resource.get('group') not in wanted_groups:
                    add(resource['id'], 'excluded', reason='Package group not selected')
    if relevant('flatpak:'):
        installed = adapter.section(adapter.collect_flatpak)
        keys = {(r['scope'], r['id'], r['branch']) for r in installed['data'] or []}
        for app in catalog.read(adapter.ROOT, 'flatpak').get('apps', []):
            key = tuple(app[k] for k in ('instalacao', 'id', 'branch'))
            add('flatpak:' + ':'.join(key), 'unknown' if not installed['available'] else
                'ok' if key in keys else 'drift', 'installed',
                'installed' if key in keys else None, installed.get('error'))
    if relevant('home:'):
        home_rows = adapter.section(adapter.collect_managed, home, profile)
        if not home_rows['available']:
            for resource in data['resources']:
                if resource['kind'] == 'home':
                    add(resource['id'], 'unknown', reason=home_rows.get('error'))
        else:
            for row in home_rows['data']:
                state = {'ok': 'ok', 'external': 'excluded'}.get(row['status'], 'drift')
                add('home:' + row['target'], state, row['desired'], row['current'])

    chosen = list(system_groups) or [g for g, spec in system.MANIFEST['groups'].items() if spec.get('default')]
    unknown = set(chosen) - system.MANIFEST['groups'].keys()
    if unknown:
        raise ValueError('Unknown system groups: ' + ', '.join(sorted(unknown)))
    if relevant('system:') or relevant('service:system:'):
        units = adapter.section(adapter.collect_units, False)
        states = {r['unit']: r['state'] for r in units['data'] or []}
        applicable = []
        for group in chosen:
            if selected is not None:
                group_resources = {'system:' + f['path'] for f in system.files_for([group])}
                group_resources.update('service:system:' + unit for action in ('enable', 'disable')
                                       for unit in system.MANIFEST['groups'][group].get(action, []))
                if not selected & group_resources:
                    continue
            requirement = system.MANIFEST['groups'][group].get('requires_unit')
            if requirement and (not units['available'] or requirement not in states):
                for entry in system.files_for([group]):
                    add('system:' + entry['path'], 'unknown' if not units['available'] else 'excluded',
                        reason='requires_unit: ' + requirement)
            else:
                applicable.append(group)
        for group in applicable:
            result = adapter.section(system.diff, [group])
            for entry in system.files_for([group]):
                if not result['available']:
                    add('system:' + entry['path'], 'unknown', reason=result.get('error'))
                else:
                    state = next(state for state, item, content in result['data'] if item['path'] == entry['path'])
                    add('system:' + entry['path'], 'ok' if state == 'OK' else 'unknown' if state == 'ROOT?' else 'drift',
                        entry, state)
            for action in ('enable', 'disable'):
                for unit in system.MANIFEST['groups'][group].get(action, []):
                    current = states.get(unit, 'not-found') if units['available'] else None
                    enabled = current in ('enabled', 'enabled-runtime', 'static', 'alias')
                    ok = enabled if action == 'enable' else current not in ('enabled', 'enabled-runtime')
                    add('service:system:' + unit, 'unknown' if current is None else 'ok' if ok else 'drift',
                        action, current, 'Enablement only; running state is dynamic.')
    if selected is not None:
        evaluated = {r['resource'] for r in rows}
        for resource in data['resources']:
            if resource['id'] not in selected or resource['id'] in evaluated:
                continue
            if resource['kind'] == 'tool' and resource['declarative']:
                add(resource['id'], 'unknown', reason='Tool drift verification not implemented')
            elif resource['kind'] in ('system', 'service'):
                add(resource['id'], 'excluded', reason='Group not selected or enablement not declared')
    return dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(),
                scope=dict(profile=profile, package_groups=wanted_groups, system_groups=chosen, component=component),
                summary={state: sum(r['status'] == state for r in rows) for state in ('ok', 'drift', 'unknown', 'excluded')},
                resources=rows, limitations=[
                    'Only selected package groups; optional unselected packages are not drift.',
                    'Versions, process state, routes, firewall runtime rules and private state are not reconciled.',
                    'Tool installation provenance and full service contents require separate review.',
                    'No changes applied. ROOT? and failed probes are unknown, not missing.'])
