"""Explicit desired/live comparisons, delegated to the existing read-only managers."""
import datetime as dt
from pathlib import Path

import manage
from .paths import safe_path

from . import catalog, tool_state, verification


def repository_state(target):
    path = safe_path(Path('/'), target.lstrip('/'))
    state = manage.state(path)
    if state['type'] == 'file':
        info = path.stat()
        state.update(uid=info.st_uid, gid=info.st_gid)
    return state


def collect(adapter, home, profile, groups=(), todos=False, system_groups=(), component=None):
    import system

    data = catalog.build(adapter.ROOT)
    selected = catalog.members(data, catalog.resolve(data, component)['id']) if component else None
    rows = []

    def add(identifier, state, desired=None, current=None, reason=None, comparison_scope=None):
        if selected is None or identifier in selected:
            rows.append(dict(resource=identifier, status=state, desired=desired, current=current, reason=reason))
            if comparison_scope:
                rows[-1]['comparison_scope'] = comparison_scope

    def relevant(prefix):
        return selected is None or any(r.startswith(prefix) for r in selected)

    manifest = adapter.packages.load()
    wanted_groups = adapter.packages.select(manifest, list(groups), todos)
    if relevant('package:'):
        installed = adapter.section(adapter.collect_rpm)
        names = {r['name'] for r in installed['data'] or []}
        for group in wanted_groups:
            for name in manifest['grupos'][group]['pacotes']:
                manual = name in manifest.get('manual_packages', [])
                add('package:' + name, 'unknown' if not installed['available'] else
                    'ok' if name in names else 'drift', 'installed manually' if manual else 'installed',
                    'installed' if name in names else None, installed.get('error') or (
                        'Manual prerequisite; presence does not verify build provenance; never installed by package apply'
                        if manual else None))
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
        targets = [r['target'] for r in data['resources'] if r['kind'] == 'home' and r['id'] in selected] if selected is not None else None
        home_rows = adapter.section(adapter.collect_managed, home, profile, targets) if targets else adapter.section(adapter.collect_managed, home, profile)
        if not home_rows['available']:
            for resource in data['resources']:
                if resource['kind'] == 'home':
                    add(resource['id'], 'unknown', reason=home_rows.get('error'))
        else:
            for row in home_rows['data']:
                state = {'ok': 'ok', 'external': 'excluded'}.get(row['status'], 'drift')
                add('home:' + row['target'], state, row['desired'], row['current'])
    if relevant('tool:'):
        tool_resources = [r for r in data['resources'] if r['kind'] == 'tool' and
                          (selected is None or r['id'] in selected)]
        for kind in sorted({r['tool_kind'] for r in tool_resources}):
            observed = adapter.section(tool_state.observe, kind, home, adapter.query)
            for resource in (r for r in tool_resources if r['tool_kind'] == kind):
                if not resource['declarative']:
                    add(resource['id'], 'excluded', reason='Manual origin; no automatic adoption')
                    continue
                name = resource['name'].lower().replace('_', '-') if kind == 'uv' else resource['name'].lower() if kind == 'vscode' else resource['name']
                current = (observed['data'] or {}).get(name)
                state = 'unknown' if not observed['available'] or (kind == 'uv' and current and current['registry'] != 'pypi') else 'ok' if current else 'drift'
                reason = observed.get('error') or ('Origin requires review' if state == 'unknown' else
                    'Version change is informational' if current and current['version'] != resource['desired']['version'] else None)
                add(resource['id'], state, resource['desired'], current, reason)
    for resource in data['resources']:
        if resource['kind'] not in ('repository', 'public-key') or (selected is not None and resource['id'] not in selected):
            continue
        if resource['selection'] == 'group' and not set(resource['groups']) & set(wanted_groups):
            add(resource['id'], 'excluded', reason='Package group not selected')
            continue
        actual = adapter.section(repository_state, resource['target'])
        expected = dict(type='file', **resource['desired'])
        add(resource['id'], 'unknown' if not actual['available'] else 'ok' if actual['data'] == expected else 'drift',
            expected, actual['data'], actual.get('error'))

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
    for resource in data['resources']:
        if resource['kind'] == 'verification' and (selected is None or resource['id'] in selected):
            if resource['group'] not in chosen:
                add(resource['id'], 'excluded', reason='System group not selected')
            else:
                result = verification.observe(resource, adapter.ROOT)
                add(resource['id'], result['status'], resource['desired'], result['current'], result['reason'], resource['comparison_scope'])
        if resource['kind'] == 'selinux' and (selected is None or resource['id'] in selected):
            add(resource['id'], 'unknown' if resource['group'] in chosen else 'excluded',
                reason='Effective module/content verification needs privileged review')
    if selected is not None:
        evaluated = {r['resource'] for r in rows}
        for resource in data['resources']:
            if resource['id'] not in selected or resource['id'] in evaluated:
                continue
            if resource['kind'] == 'executable-name':
                add(resource['id'], 'excluded', reason='Name is not a desired installation; use the binary provenance query for providers')
            elif not resource['declarative'] and resource['kind'] in ('python-distribution', 'package', 'tool'):
                add(resource['id'], 'excluded', reason='Observed provider has no desired installation declaration')
            elif resource.get('configuration_locations'):
                add(resource['id'], 'excluded', reason='External configuration has no desired sysworkspace declaration; use the documented observation command')
            elif resource.get('published_generation', {}).get('confirmed_generated') and not resource['declarative']:
                add(resource['id'], 'excluded', reason='Generated unit output is runtime metadata; inspect its reported input and documented generator')
                continue
            if resource['kind'] in ('system', 'service'):
                intents = resource.get('responsibilities', {}).get('activation', {}).get('declared', [])
                reason = ('Activation/mask links are checked as files; effective runtime is not permanent drift'
                          if any(i['kind'].endswith('-link') for i in intents) else
                          'Group not selected or enablement not declared')
                add(resource['id'], 'excluded', reason=reason)
    summary = {state: sum(r['status'] == state for r in rows) for state in ('ok', 'drift', 'unknown', 'excluded')}
    summary['runtime_differences'] = sum(r['status'] == 'drift' and
        r.get('comparison_scope') in ('runtime-zone', 'owned-kernel-rules', 'effective-unit', 'effective-kernel-parameter') for r in rows)
    summary['persistent_drift'] = summary['drift'] - summary['runtime_differences']
    return dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(),
                scope=dict(profile=profile, package_groups=wanted_groups, system_groups=chosen, component=component),
                summary=summary,
                resources=rows, limitations=[
                    'Only selected package groups; optional unselected packages are not drift.',
                    'Owned routing, declared zone/socket policies and selected numeric sysctl scalars are checked; no runtime reconciliation is applied.',
                    'Summary drift includes both persistent drift and runtime differences, separated by comparison_scope.',
                    'Versions, process state, transient routes, external nftables/VPN policies and private state are not permanent drift.',
                    'Tool installation provenance and full service contents require separate review.',
                    'No changes applied. ROOT? and failed probes are unknown, not missing.'])
