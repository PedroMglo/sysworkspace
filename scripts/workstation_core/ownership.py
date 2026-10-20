"""Read-only systemd/RPM provenance; never reads unit contents or service environments."""
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import os
from pathlib import Path
import re
import subprocess

FIELDS = {'Id', 'Names', 'FragmentPath', 'UnitFileState', 'Transient', 'SourcePath', 'Documentation', 'NeedDaemonReload'}


def execute(argv):
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=30,
                              stdin=subprocess.DEVNULL, env=dict(os.environ, LC_ALL='C', LANG='C'))
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError('Ownership probe unavailable: ' + type(error).__name__) from error


def unit_metadata(scope, names):
    if not names:
        return {}
    if len(names) > 1:
        # A template/generated unit can abort systemctl's whole multi-unit request.
        # Isolate requests so it cannot hide unrelated unit provenance.
        def one(name):
            try:
                return unit_metadata(scope, [name])
            except (OSError, ValueError, subprocess.TimeoutExpired):
                return {}
        with ThreadPoolExecutor(max_workers=4) as pool:
            result = {}
            for item in pool.map(one, names):
                result.update(item)
        return result
    process = execute(['systemctl', *(['--user'] if scope == 'user' else []), '--no-ask-password', 'show', '--no-pager',
                       '--property=' + ','.join(sorted(FIELDS)), '--', *names])
    result = {}
    for block in process.stdout.split('\n\n'):
        fields = {}
        for line in block.splitlines():
            key, separator, value = line.partition('=')
            if separator and key in FIELDS:
                fields[key] = value
        candidates = set(fields.get('Names', '').split()) | {fields.get('Id')}
        for name in candidates & set(names):
            result[name] = fields
    # A partial response stays partial: a missing block never means a removed unit.
    return result


def rpm_provider(path):
    if not path or not Path(path).is_absolute():
        return None
    process = execute(['/usr/bin/rpm', '-qf', '--qf', '%{NAME}\t%{SUMMARY}\n', '--', path])
    if process.returncode:
        return None
    # Multiple installed architectures/versions can report the same file owner.
    records = set(process.stdout.strip().splitlines())
    if len(records) != 1:
        return None
    fields = records.pop().split('\t')
    if len(fields) != 2 or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9+_.-]*', fields[0]):
        return None
    return dict(package=fields[0], summary=fields[1][:500])


def unit_paths(scope):
    process = execute(['systemd-analyze', '--user' if scope == 'user' else '--system', 'unit-paths'])
    if process.returncode:
        raise ValueError('Unit load paths unavailable')
    paths = [Path(line) for line in process.stdout.splitlines() if line]
    if not paths or any(not p.is_absolute() for p in paths):
        raise ValueError('Invalid unit load paths')
    return paths


def origin_file(paths, name):
    """Origin-only lookup for templates/masked units; never open unit contents."""
    if not name or Path(name).name != name or name in ('.', '..') or any(c in name for c in '\n\r\0'):
        raise ValueError('Invalid unit filename')
    for directory in paths:
        candidate = directory / name
        try:
            candidate.lstat()
        except FileNotFoundError:
            continue
        if candidate.is_symlink() and candidate.readlink() == Path('/dev/null'):
            continue
        # RPM queries its file database, not the contents or target of this file.
        return str(candidate)
    return None


def collect(adapter):
    rows, paths, scopes = [], set(), {}
    for scope in ('system', 'user'):
        listed = adapter.section(adapter.collect_units, scope == 'user')
        names = [r['unit'] for r in listed['data'] or [] if r['state'] != 'transient']
        metadata = adapter.section(unit_metadata, scope, names)
        locations = adapter.section(unit_paths, scope)
        scopes[scope] = dict(units_available=listed['available'],
                             metadata_observed=len(metadata['data'] or {}), listed=len(names),
                             unit_paths_available=locations['available'])
        for name in names:
            info = (metadata['data'] or {}).get(name)
            path = info.get('FragmentPath') if info else None
            origin = path if path and path != '/dev/null' else None
            origin_evidence = 'rpm-fragment'
            if not origin and locations['available']:
                located = adapter.section(origin_file, locations['data'], name)
                origin = located['data']
                origin_evidence = 'rpm-load-path-candidate; not effective configuration'
            rows.append(dict(unit=name, scope=scope, available=info is not None,
                             fragment=path, origin_fragment=origin, provider=None,
                             provider_evidence=origin_evidence))
            if origin:
                paths.add(origin)
        if not listed['available']:
            rows.append(dict(unit=None, scope=scope, available=False, fragment=None, provider=None))
    def provider(path):
        return path, adapter.section(rpm_provider, path)
    with ThreadPoolExecutor(max_workers=4) as pool:
        providers = dict(pool.map(provider, sorted(paths)))
    for row in rows:
        value = providers.get(row.get('origin_fragment'))
        if value and value['available']:
            row['provider'] = value['data']
    return dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(), units=rows, scopes=scopes,
                note='RPM provider/summary are origin evidence, not desired enablement or complete ownership of overrides.')


def publishable(data):
    """Public metadata only: no HOME/project fragment paths or service configuration."""
    return dict(schema=1, captured_at=data['captured_at'], note=data['note'],
                scopes=data.get('scopes', {}),
                units=[dict(unit=r['unit'], scope=r['scope'], **r['provider'],
                            **({'provider_evidence': r['provider_evidence']} if 'provider_evidence' in r else {}))
                       for r in data['units'] if r['unit'] and r['provider']])
