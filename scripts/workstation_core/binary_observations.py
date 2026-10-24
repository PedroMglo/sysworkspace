"""Closed, path-free executable provenance snapshots; never installation declarations."""
import datetime as dt
import json
import re

import tooling
from . import executable_catalog, python_user_provenance, uv_python_provenance
from .paths import safe_path

RELATIVE = 'manifests/observed/executables.json'
SCOPE = 'Published directory-entry metadata in six fixed global roots; not byte integrity or desired state'
LOCATIONS = set(executable_catalog.LOCATIONS.values())
KINDS = {'regular', 'symlink', 'non-program-entry', 'absent-in-this-location', 'unknown'}
TARGETS = {'external-uninspected', 'supported-namespace-unverified', 'uv-global-tool', 'pipx-global-tool', 'npm-global-package', 'global-directory', 'uv-python-report'}
RPM_NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9+_.-]*\Z')
NPM_NAME = re.compile(r'(?:@[A-Za-z0-9_.-]+/)?[A-Za-z0-9][A-Za-z0-9_.-]*\Z')


def provider(value):
    kind, package = value['kind'], value['package']
    if kind == 'uv-python':
        return uv_python_provenance.provider(value)
    pattern = RPM_NAME if kind == 'rpm' else NPM_NAME if kind == 'npm' else tooling.NAME
    if not isinstance(package, str) or not pattern.fullmatch(package):
        raise ValueError('Invalid provider identifier')
    result = dict(kind=kind, package=package)
    if kind == 'uv':
        environment, registry = value['environment'], value['registry']
        if not tooling.NAME.fullmatch(environment) or registry not in ('pypi', 'manual', 'unknown'):
            raise ValueError('Invalid uv provenance')
        result.update(environment=environment, registry=registry)
    elif kind in ('npm', 'python-user', 'pipx'):
        version = value['version']
        if not tooling.VERSION.fullmatch(version):
            raise ValueError('Invalid observed version')
        result['version'] = version
        if kind == 'pipx':
            environment = value['environment']
            if (not isinstance(environment, str) or not tooling.NAME.fullmatch(environment)
                    or re.sub(r'[-_.]+', '-', package).lower() != re.sub(r'[-_.]+', '-', environment).lower()
                    or value['registry'] != 'unknown'):
                raise ValueError('Invalid pipx provenance')
            result.update(environment=environment, registry='unknown')
        if kind == 'python-user':
            if (not re.fullmatch(r'3\.\d{1,2}t?', value['python']) or value['registry'] != 'unknown'
                    or value['installer'] not in ('pip', 'uv', 'installer', 'poetry', 'other', 'unknown')):
                raise ValueError('Invalid Python user provenance')
            result.update(python=value['python'], installer=value['installer'], registry='unknown')
    elif kind != 'rpm':
        raise ValueError('Unsupported provider kind')
    return result


def _entry(value):
    name = value['name']
    if not isinstance(name, str) or not executable_catalog.NAME.fullmatch(name):
        raise ValueError('Invalid executable name')
    date = dt.datetime.fromisoformat(value['captured_at'])
    if date.tzinfo is None:
        raise ValueError('Observation needs a timezone')
    metadata = value.get('python_user_metadata')
    complete = metadata['complete'] if metadata is not None else value.get('python_metadata_complete')
    if complete is not None and type(complete) is not bool:
        raise ValueError('Invalid metadata scope')
    candidates, seen = [], set()
    for row in value['candidates']:
        location, kind = row['location'], row['entry_type']
        if location not in LOCATIONS or location in seen or kind not in KINDS:
            raise ValueError('Invalid/duplicate global location')
        seen.add(location)
        if row['available'] is not True or kind == 'unknown':
            raise ValueError('Incomplete entry search; published baseline preserved')
        if row['execute_bits'] is not None and type(row['execute_bits']) is not bool:
            raise ValueError('Invalid entry metadata')
        record = dict(location=location, available=True, entry_type=kind, execute_bits=row['execute_bits'],
                      provider=provider(row['provider']) if row['provider'] else None,
                      provider_status=row['provider_status'])
        if record['provider_status'] not in ('metadata-confirmed', 'metadata-ambiguous', 'unconfirmed'):
            raise ValueError('Invalid provider status')
        if row.get('directory_alias_of') is not None:
            if row['directory_alias_of'] not in LOCATIONS or row['directory_alias_of'] == location:
                raise ValueError('Invalid global directory alias')
            record['directory_alias_of'] = row['directory_alias_of']
        if row.get('target_scope') is not None:
            if row['target_scope'] not in TARGETS:
                raise ValueError('Invalid target category')
            record['target_scope'] = row['target_scope']
        if record['provider'] and record['provider']['kind'] == 'uv-python':
            minor = uv_python_provenance.VERSION.fullmatch(record['provider']['version'])[1]
            if (location != 'account-local-bin' or kind != 'symlink' or record['execute_bits'] is not True
                    or record.get('target_scope') != 'uv-python-report' or name != 'python3.' + minor):
                raise ValueError('uv Python report requires the matching direct account symlink')
        if record['provider'] and record['provider']['kind'] == 'pipx':
            if (location != 'account-local-bin' or kind != 'symlink' or record['execute_bits'] is not True
                    or record.get('target_scope') != 'pipx-global-tool'):
                raise ValueError('pipx requires a matching direct account symlink')
        if row.get('provider_candidates'):
            values = [provider(p) for p in row['provider_candidates']]
            if not 2 <= len(values) <= 16 or record['provider_status'] != 'metadata-ambiguous' or record['provider']:
                raise ValueError('Invalid ambiguous providers')
            if any(p['kind'] in ('uv-python', 'pipx') for p in values):
                raise ValueError('Explicit runtime/receipt matches must be unique')
            record['provider_candidates'] = values
        elif record['provider_status'] == 'metadata-ambiguous':
            raise ValueError('Missing ambiguous providers')
        if bool(record['provider']) != (record['provider_status'] == 'metadata-confirmed'):
            raise ValueError('Provider evidence/status conflict')
        if kind not in ('regular', 'symlink') and (record['provider'] or record.get('provider_candidates')):
            raise ValueError('Non-program entry cannot establish a program provider')
        candidates.append(record)
    if seen != LOCATIONS:
        raise ValueError('Missing global location; published baseline preserved')
    if complete is None and any(p['kind'] == 'python-user' for r in candidates for p in
                                ([r['provider']] if r['provider'] else r.get('provider_candidates', []))):
        raise ValueError('Python provenance requires explicit metadata scope')
    return dict(name=name, captured_at=date.astimezone(dt.timezone.utc).isoformat(),
                python_metadata_complete=complete, candidates=sorted(candidates, key=lambda c: c['location']))


def entry(value):
    try:
        return _entry(value)
    except (KeyError, TypeError, AttributeError):
        raise ValueError('Invalid executable observation; baseline preserved') from None


def validate(data):
    if (not isinstance(data, dict) or data.get('schema') != 1 or data.get('scope') != SCOPE
            or not isinstance(data.get('entries'), list) or len(data['entries']) > 4096):
        raise ValueError('Unsupported executable observation schema')
    result = dict(schema=1, scope=SCOPE, entries=[entry(e) for e in data['entries']])
    names = [e['name'] for e in result['entries']]
    if len(names) != len(set(names)) or result != data:
        raise ValueError('Non-canonical or unsupported executable observations')
    return result


def load(root):
    path = safe_path(root, RELATIVE)
    if path.is_symlink():
        raise ValueError('External executable observation file')
    if not path.exists():
        return dict(schema=1, scope=SCOPE, entries=[])
    if path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError('Executable observation size limit exceeded')
    return validate(json.loads(path.read_text()))


def merge(previous, report):
    rows = report['results'] if 'results' in report else [report]
    if not isinstance(rows, list) or not rows or len(rows) > 512:
        raise ValueError('Empty/oversized provenance capture; baseline preserved')
    captured = [entry(value) for value in rows]
    if len({e['name'] for e in captured}) != len(captured):
        raise ValueError('Duplicate captured names')
    entries = {e['name']: e for e in validate(previous)['entries']}
    entries.update({e['name']: e for e in captured})
    return validate(dict(schema=1, scope=SCOPE, entries=[entries[name] for name in sorted(entries)]))


def unresolved(value):
    return [r['location'] for r in value['candidates'] if not r.get('directory_alias_of') and
            r['entry_type'] in ('regular', 'symlink') and
            (not r['provider'] or (r['provider']['kind'] == 'python-user' and value['python_metadata_complete'] is False))]


def declared_ownership(resource, record):
    """Match declared file writers, without claiming an observed file's installer."""
    locations = {row['location']: row for row in record['candidates']}
    aliases = {'system-local-sbin': 'system-local-bin', 'system-sbin': 'system-bin'}
    declarations = {}
    for item in resource.get('configuration_responsibilities', {}).get('resources', []):
        if item['scope'] != 'file' or not item.get('source'):
            continue
        location = item['location']
        alias = locations.get(location, {}).get('directory_alias_of')
        if alias is not None:
            if aliases.get(location) != alias or locations.get(alias, {}).get('directory_alias_of'):
                continue
            if any(locations[location].get(key) != locations[alias].get(key)
                   for key in ('entry_type', 'execute_bits', 'provider', 'provider_status',
                               'target_scope', 'provider_candidates')):
                continue
            location = alias
        declarations.setdefault(location, []).append(item['resource'])
    reviewed = []
    pending = unresolved(record)
    for location in pending:
        row = locations[location]
        if (row['entry_type'] == 'regular' and row['execute_bits'] is True
                and row['provider'] is None and row['provider_status'] == 'unconfirmed'
                and len(declarations.get(location, [])) == 1):
            reviewed.append(dict(location=location, resources=sorted(declarations[location])))
    covered = {row['location'] for row in reviewed}
    return dict(complete_in_published_scope=bool(pending) and covered == set(pending),
        declared_writers=reviewed, unreviewed_locations=sorted(set(pending) - covered),
        installation_history='not-established', live_integrity='not-verified',
        scope='Declared regular-file writers at the dated observed locations; not provider or installed-byte proof')


def identity(value):
    kind = value['kind']
    if kind == 'uv-python':
        return 'python-runtime:uv:' + value['installation_key']
    return ('package:' + value['package'] if kind == 'rpm' else 'tool:' + kind + ':' + value['environment'] if kind in ('uv', 'pipx') else
            python_user_provenance.resource_id(value) if kind == 'python-user' else 'tool:npm:' + value['package'])


def target(value, resources):
    identifier = identity(value)
    if identifier not in resources:
        kind = value['kind']
        identifier = ('observed-package:' + value['package'] if kind == 'rpm' else
                      'observed-tool:' + kind + ':' + (value['environment'] if kind in ('uv', 'pipx') else value['package'])
                      if kind in ('uv', 'pipx', 'npm') else identifier)
    return identifier


def project(resources, relations, add, preservations=None):
    """Publish observed edges without transferring provider installation ownership."""
    for resource in list(resources.values()):
        record = resource.get('published_provenance')
        resource.pop('manual_entry_preservation_review', None)
        if resource['kind'] != 'executable-name' or record is None:
            continue
        resource['provenance_review_complete'] = not unresolved(record)
        resource['declared_entry_ownership_review'] = declared_ownership(resource, record)
        preservation = executable_catalog.preservation_review(resource, record, preservations or {},
            resource['declared_entry_ownership_review']['unreviewed_locations'])
        if preservation is not None:
            resource['manual_entry_preservation_review'] = preservation
        for row in record['candidates']:
            value = row['provider']
            if not value or row.get('directory_alias_of'):
                continue
            kind, package = value['kind'], value['package']
            identifier = target(value, resources)
            if identifier not in resources:
                add(identifier, 'python-runtime' if kind == 'uv-python' else 'python-distribution' if kind == 'python-user' else 'tool' if kind in ('uv', 'pipx', 'npm') else 'package',
                    package, 'development' if kind in ('python-user', 'uv-python') else 'packages', 'external', 'OBSERVED',
                    origin=RELATIVE, purpose='Observed global provider metadata; not an installation requirement',
                    **({'tool_kind': kind} if kind in ('uv', 'pipx', 'npm') else {}), provider_metadata=value)
                if kind == 'pipx':
                    resources[identifier].update(procedure='domains/development/PIPX.md',
                        evidence_scope='Selected default main-package receipt and regular-target metadata only; source, receipt authenticity, installed bytes and historical installer unverified')
                if kind == 'uv-python':
                    resources[identifier].update(procedure='domains/development/PYTHON-RUNTIMES.md',
                        evidence_scope='Explicit uv-list report matched to a direct account link; report authenticity/freshness, installed bytes and historical installer unverified')
            relations.append(dict(source=resource['id'], target=identifier, relation='provided-by', confidence='confirmed',
                scope='published-provenance', effective=False, captured_at=record['captured_at'],
                location=row['location'], method='explicit-uv-python-report' if kind == 'uv-python' else kind + '-metadata', evidence=RELATIVE))
