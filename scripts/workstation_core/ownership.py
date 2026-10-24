"""Read-only systemd/RPM provenance; file hashing requires an explicit shared review."""
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import hashlib
import os
from pathlib import Path
import stat
import subprocess

from . import ownership_observations
from .paths import safe_path

FIELDS = {'Id', 'Names', 'FragmentPath', 'UnitFileState', 'Transient', 'SourcePath', 'Documentation', 'NeedDaemonReload'}
RPM_OPTIONS = ['--noplugins', '--rcfile', '/usr/lib/rpm/rpmrc', '--macros', '/usr/lib/rpm/macros']


def execute(argv):
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=30,
                              stdin=subprocess.DEVNULL, env=dict(os.environ, LC_ALL='C', LANG='C'))
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError('Ownership probe unavailable: ' + type(error).__name__) from error


def unit_metadata(scope, names, *, include_load_state=False):
    if not names:
        return {}
    if len(names) > 1:
        # A template/generated unit can abort systemctl's whole multi-unit request.
        # Isolate requests so it cannot hide unrelated unit provenance.
        def one(name):
            try:
                return unit_metadata(scope, [name], include_load_state=include_load_state)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                return {}
        with ThreadPoolExecutor(max_workers=4) as pool:
            result = {}
            for item in pool.map(one, names):
                result.update(item)
        return result
    fields_requested = FIELDS | ({'LoadState'} if include_load_state else set())
    process = execute(['systemctl', *(['--user'] if scope == 'user' else []), '--no-ask-password', 'show', '--no-pager',
                       '--property=' + ','.join(sorted(fields_requested)), '--', *names])
    result = {}
    for block in process.stdout.split('\n\n'):
        fields = {}
        for line in block.splitlines():
            key, separator, value = line.partition('=')
            if separator and key in fields_requested:
                fields[key] = value
        candidates = set(fields.get('Names', '').split()) | {fields.get('Id')}
        for name in candidates & set(names):
            result[name] = fields
    # A partial response stays partial: a missing block never means a removed unit.
    return result


def rpm_candidates(path):
    """Distinct package names associated with a path; None means unconfirmed."""
    if not path or not Path(path).is_absolute():
        return None
    process = execute(['/usr/bin/rpm', *RPM_OPTIONS, '-qf', '--qf', '%{NAME}\t%{SUMMARY}\n', '--', path])
    if process.returncode or len(process.stdout.encode('utf-8')) > 65536:
        return None
    # Multiple installed architectures/versions can report the same file owner.
    records = set(process.stdout.splitlines())
    if not 1 <= len(records) <= ownership_observations.MAX_PROVIDERS:
        return None
    providers = []
    try:
        for record in records:
            fields = record.split('\t')
            if len(fields) != 2:
                return None
            providers.append(ownership_observations.provider(dict(package=fields[0], summary=fields[1][:500])))
    except ValueError:
        return None
    # Conflicting summaries for one package cannot establish a single record.
    if len({p['package'] for p in providers}) != len(providers):
        return None
    return sorted(providers, key=lambda p: p['package'])


def rpm_provider(path):
    """Compatibility API: only a single unambiguous provider is returned."""
    providers = rpm_candidates(path)
    return providers[0] if providers and len(providers) == 1 else None


def fragment_digest(path, owner=0):
    """Bounded regular file only, no redirects; bytes are hashed, never parsed/exported."""
    path = safe_path(Path('/'), str(Path(path).relative_to('/')))
    before = path.lstat()
    if (not stat.S_ISREG(before.st_mode) or before.st_uid != owner or before.st_mode & 0o22
            or before.st_size > 65536):
        raise ValueError('Unsupported public vendor fragment metadata')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        start = os.fstat(stream.fileno())
        if (start.st_dev, start.st_ino, start.st_mode, start.st_uid, start.st_size, start.st_mtime_ns) != (
                before.st_dev, before.st_ino, before.st_mode, before.st_uid, before.st_size, before.st_mtime_ns):
            raise ValueError('Vendor fragment changed before hashing')
        raw = stream.read(65537)
        end = os.fstat(stream.fileno())
    published = path.lstat()
    if len(raw) > 65536 or (start.st_size, start.st_mtime_ns, start.st_ctime_ns) != (end.st_size, end.st_mtime_ns, end.st_ctime_ns):
        raise ValueError('Vendor fragment changed during hashing or exceeds limit')
    if (published.st_dev, published.st_ino, published.st_mode, published.st_uid, published.st_size,
            published.st_mtime_ns, published.st_ctime_ns) != (end.st_dev, end.st_ino, end.st_mode, end.st_uid,
            end.st_size, end.st_mtime_ns, end.st_ctime_ns):
        raise ValueError('Vendor fragment path changed during hashing')
    return hashlib.sha256(raw).hexdigest()


def shared_instances(text, path):
    """Selected public record only; RPM owns header/array interpretation."""
    if not isinstance(text, str) or len(text.encode()) > 2 * 1024 * 1024:
        raise ValueError('Shared RPM metadata exceeds supported scope')
    current, result = None, []
    for line in text.splitlines():
        fields = line.split('\t')
        if len(fields) == 5 and fields[0] == 'P':
            _, name, evr, arch, algorithm = fields
            current = dict(package=name, evr=evr, arch=arch)
            if algorithm != '8':
                raise ValueError('Shared RPM evidence requires SHA256 metadata')
        elif len(fields) == 4 and fields[0] == 'F' and current is not None:
            if fields[1] == path:
                if fields[3] != '0':
                    raise ValueError('Shared review supports plain non-ghost vendor files only')
                result.append(dict(current, sha256=fields[2], file_flags=0))
        else:
            raise ValueError('Unsupported shared RPM query response')
    return sorted(result, key=lambda row: row['package'])


def review_shared(scope, unit):
    """Explicit one-unit proof; default owners collection still reads no file bytes."""
    ownership_observations.identity(dict(scope=scope, unit=unit))
    info = unit_metadata(scope, [unit], include_load_state=True).get(unit, {})
    expected = '/usr/lib/systemd/' + ('user' if scope == 'user' else 'system') + '/' + unit
    if info.get('LoadState') != 'loaded' or info.get('FragmentPath') != expected:
        raise ValueError('Shared review requires an exact loaded vendor fragment path, not a template, local override or symlink')
    providers = rpm_candidates(expected)
    if not providers or len(providers) < 2:
        raise ValueError('Shared review requires multiple distinct current RPM associations')
    query = 'P\t%{NAME}\t%{EVR}\t%{ARCH}\t%{FILEDIGESTALGO}\n[F\t%{FILENAMES}\t%{FILEDIGESTS}\t%{FILEFLAGS}\n]'
    process = execute(['/usr/bin/rpm', *RPM_OPTIONS, '-qf', '--qf', query, '--', expected])
    if process.returncode:
        raise ValueError('Shared RPM file metadata unavailable')
    evidence = dict(method=ownership_observations.SHARED_METHOD,
        captured_at=dt.datetime.now(dt.timezone.utc).isoformat(), path=expected,
        sha256=fragment_digest(expected), instances=shared_instances(process.stdout, expected))
    row = dict(scope=scope, unit=unit, providers=providers, provider_evidence='rpm-fragment', shared_fragment=evidence)
    return ownership_observations.checked_row(row, ambiguous=True)


def review_instance(scope, unit):
    """One exact loaded public template; never open files or scan other instances."""
    expected = ownership_observations.instance_template_path(scope, unit)
    info = unit_metadata(scope, [unit], include_load_state=True).get(unit, {})
    required = dict(Id=unit, LoadState='loaded', FragmentPath=expected, Transient='no', NeedDaemonReload='no')
    if any(info.get(key) != value for key, value in required.items()):
        raise ValueError('Instance review needs a loaded non-transient public template with no pending reload')
    providers = rpm_candidates(expected)
    if not providers:
        raise ValueError('Selected instance template RPM association unavailable')
    after = unit_metadata(scope, [unit], include_load_state=True).get(unit, {})
    if any(after.get(key) != value for key, value in required.items()):
        raise ValueError('Selected instance metadata changed during RPM association')
    row = dict(scope=scope, unit=unit, provider_evidence=ownership_observations.INSTANCE_METHOD,
               loaded_template=dict(path=expected, captured_at=dt.datetime.now(dt.timezone.utc).isoformat()))
    if len(providers) > 1:
        row['providers'] = providers
    else:
        row.update(providers[0])
    return ownership_observations.checked_row(row, ambiguous=len(providers) > 1)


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
                             provider_candidates=[], provider_status='unconfirmed',
                             provider_evidence=origin_evidence))
            if origin:
                paths.add(origin)
        if not listed['available']:
            rows.append(dict(unit=None, scope=scope, available=False, fragment=None, provider=None))
    def provider(path):
        return path, adapter.section(rpm_candidates, path)
    with ThreadPoolExecutor(max_workers=4) as pool:
        providers = dict(pool.map(provider, sorted(paths)))
    for row in rows:
        value = providers.get(row.get('origin_fragment'))
        if value:
            if value['available'] and value['data']:
                candidates = value['data']
                row.update(provider_candidates=candidates,
                    provider=candidates[0] if len(candidates) == 1 else None,
                    provider_status='metadata-confirmed' if len(candidates) == 1 else 'metadata-ambiguous')
            elif not value['available']:
                row['provider_status'] = 'unavailable'
    return dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(), units=rows, scopes=scopes,
                note=ownership_observations.NOTE)


def publishable(data):
    """Public metadata only: no HOME/project fragment paths or service configuration."""
    result = dict(schema=1, captured_at=data['captured_at'], note=data['note'],
                scopes=data.get('scopes', {}),
                units=[dict(unit=r['unit'], scope=r['scope'], **r['provider'],
                            **({'provider_evidence': r['provider_evidence']} if 'provider_evidence' in r else {}))
                       for r in data['units'] if r['unit'] and r['provider']])
    ambiguous = [dict(unit=r['unit'], scope=r['scope'], providers=r['provider_candidates'],
                      provider_evidence=r['provider_evidence']) for r in data['units']
                 if r['unit'] and r.get('provider_status') == 'metadata-ambiguous']
    if ambiguous:
        result['ambiguous_units'] = ambiguous
    return ownership_observations.validate(result)
