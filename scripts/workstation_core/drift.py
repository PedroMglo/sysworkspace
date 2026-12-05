"""Explicit desired/live comparisons, delegated to the existing read-only managers."""
import datetime as dt
from pathlib import Path

import manage
from .paths import safe_path

from . import catalog, repository_bootstrap, tool_state, verification


def repository_state(target, existing_key_link=None):
    if existing_key_link is not None:
        # The stdlib root helper also supplies the bounded, read-only key parser.
        # No privileged process, command, lock or transaction is started here.
        import system_root
        try:
            return system_root.bootstrap_state(system_root.Env(), target, existing_key_link)
        except system_root.StepError as error:
            raise ValueError(str(error)) from None
    path = safe_path(Path('/'), target.lstrip('/'))
    state = manage.state(path)
    if state['type'] == 'file':
        if target.startswith('/etc/yum.repos.d/') and target.endswith('.repo'):
            state['sha256'] = repository_bootstrap.repository_content_hash(path.read_bytes())
        info = path.stat()
        state.update(uid=info.st_uid, gid=info.st_gid)
    return state


def file_difference(current, desired):
    if not isinstance(current, dict) or not isinstance(desired, dict) or 'type' not in current or 'type' not in desired:
        return []
    if current['type'] != desired['type']:
        return ['type']
    return [label for key, label in (('sha256', 'content'), ('mode', 'mode'), ('uid', 'uid'), ('gid', 'gid'), ('link', 'link'))
            if current.get(key) != desired.get(key)]


def collect(adapter, home, profile, groups=(), todos=False, system_groups=(), component=None):
    import system

    data = catalog.build(adapter.ROOT)
    if component:
        item = catalog.resolve(data, component)
        if item.get('scope_exclusion'):
            return dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(),
                scope=dict(profile=profile, package_groups=[], system_groups=[], component=component),
                summary=dict(ok=0, drift=0, unknown=0, excluded=1, runtime_differences=0, persistent_drift=0),
                resources=[dict(resource=item['id'], status='excluded', desired=None, current=None,
                                reason=item['scope_exclusion']['reason'])],
                limitations=['Explicit user scope exclusion; no native comparison or change; not proof of absence.'])
    selected = catalog.members(data, catalog.resolve(data, component)['id']) if component else None
    rows = []

    def add(identifier, state, desired=None, current=None, reason=None, comparison_scope=None):
        if selected is None or identifier in selected:
            differences = file_difference(current, desired) if state == 'drift' else []
            if differences and reason is None:
                reason = 'Declared file differs in: ' + ', '.join(differences)
            rows.append(dict(resource=identifier, status=state, desired=desired, current=current, reason=reason))
            if differences:
                rows[-1]['difference_fields'] = differences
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
                # A missing manual package is an opt-in step (its recipe), not drift.
                add('package:' + name, 'unknown' if not installed['available'] else
                    'ok' if name in names else 'excluded' if manual else 'drift',
                    'installed manually' if manual else 'installed',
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
            isolated = []
            for resource in data['resources']:
                if resource['kind'] != 'home' or (selected is not None and resource['id'] not in selected):
                    continue
                single = adapter.section(adapter.collect_managed, home, profile, [resource['target']])
                matching = [row for row in single['data'] or [] if row['target'] == resource['target']] if single['available'] else []
                if len(matching) == 1:
                    isolated.extend(matching)
                else:
                    add(resource['id'], 'unknown', reason=single.get('error') or 'Incomplete HOME comparison for selected target')
            home_rows = dict(data=isolated)
        fragments = {r['target']: r['comparison_scope'] for r in data['resources']
                     if r.get('comparison_scope') in ('dms-user-window-rules', 'dms-layout-state', 'toml-keys')}
        for row in home_rows['data']:
            state = {'ok': 'ok', 'external': 'excluded'}.get(row['status'], 'drift')
            bootstrap = row['desired'].get('install_policy') == 'create-only'
            fragment = fragments.get(row['target'])
            add('home:' + row['target'], state, row['desired'], row['current'],
                reason=('Only a regular file is required; content and mode belong to the application after creation' if bootstrap
                        else 'User DMS-RULE blocks and file mode compared; reserved automatic rule output preserved' if fragment == 'dms-user-window-rules'
                        else 'Two xray inputs and file mode compared; generated geometry/targets preserved; DMS regeneration required for input changes' if fragment else None),
                comparison_scope='bootstrap-file' if bootstrap else fragment)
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
                python = resource['desired'].get('python') if kind == 'uv' else None
                scope = None
                if python and current and state == 'ok':
                    scope = 'uv-python-selector'
                    version = current.get('python_version')
                    if version is None:
                        state, reason = 'unknown', 'Package present; requested Python cannot be verified from public pyvenv metadata'
                    elif version != python and not version.startswith(python + '.'):
                        state, reason = 'drift', 'Installed tool Python metadata differs from the declared selector; no changes applied'
                    else:
                        reason = (reason + '; ' if reason else '') + 'Python matches selected pyvenv metadata; interpreter bytes/application not executed'
                add(resource['id'], state, resource['desired'], current, reason, scope)
    for resource in data['resources']:
        if resource['kind'] not in ('repository', 'public-key') or (selected is not None and resource['id'] not in selected):
            continue
        if resource['selection'] == 'group' and not set(resource['groups']) & set(wanted_groups):
            add(resource['id'], 'excluded', reason='Package group not selected')
            continue
        alias = resource.get('existing_key_link')
        actual = (adapter.section(repository_state, resource['target'], alias) if alias
                  else adapter.section(repository_state, resource['target']))
        expected = dict(type='file', **resource['desired'])
        current = actual['data']
        comparable = current.get('key_target', current) if current and alias else current
        state = 'unknown' if not actual['available'] else 'ok' if comparable == expected else 'drift'
        scope = 'reviewed-public-key-alias' if current and current.get('type') == 'symlink' and alias else None
        reason = actual.get('error')
        if scope:
            reason = ('Reviewed public key alias preserved; regular sibling hash/mode/owner compared; no signature/trust proof'
                      if state == 'ok' else 'Reviewed public key sibling differs in content, mode or owner; preserve and review')
        add(resource['id'], state, expected, current, reason, scope)
        if state == 'drift' and scope:
            rows[-1]['difference_fields'] = file_difference(comparable, expected)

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
                identifier = 'system:' + entry['path']
                if selected is not None and identifier not in selected:
                    continue
                # A refused path must not hide independent selected targets.
                # The strict group plan/apply and privilege boundary are unchanged.
                single = (adapter.section(system.compare_file, entry) if not result['available'] else
                          dict(available=True, data=next(row for row in result['data'] if row[1]['path'] == entry['path'])))
                if not single['available']:
                    add(identifier, 'unknown', reason=single.get('error'))
                else:
                    state = single['data'][0]
                    add('system:' + entry['path'], 'ok' if state == 'OK' else 'unknown' if state == 'ROOT?' else 'drift',
                        entry, state, {
                            'ROOT?': 'Current system file content is unknown without the required read access',
                            'CREATE': 'Declared system target is absent',
                            'UPDATE': 'Declared system file content differs',
                            'MODE': 'Declared system file mode or owner differs',
                            'SYMLINK': 'Expected a regular system file; symbolic target content was not read'}.get(state))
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
            elif not resource['declarative'] and resource['kind'] in ('python-distribution', 'python-runtime', 'package', 'tool'):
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
        r.get('comparison_scope') in ('runtime-zone', 'owned-kernel-rules', 'effective-unit',
                                     'effective-kernel-parameter', 'effective-driver-parameter',
                                     'effective-resolver-global') for r in rows)
    summary['persistent_drift'] = summary['drift'] - summary['runtime_differences']
    return dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(),
                scope=dict(profile=profile, package_groups=wanted_groups, system_groups=chosen, component=component),
                summary=summary,
                resources=rows, limitations=[
                    'Only selected package groups; optional unselected packages are not drift.',
                    'Owned routing, zone/socket/global LLMNR policies, numeric sysctl scalars and the declared NVIDIA S0ix parameter are checked; no runtime reconciliation is applied.',
                    'Summary drift includes both persistent drift and runtime differences, separated by comparison_scope.',
                    'Versions, process state, transient routes, external nftables/VPN policies and private state are not permanent drift.',
                    'Tool installation provenance and full service contents require separate review.',
                    'No changes applied. ROOT? and failed probes are unknown, not missing.'])
