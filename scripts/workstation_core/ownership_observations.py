"""Closed RPM unit observations and offline projection, separate from host probes."""
import datetime as dt
import json
import os
import re
import stat

from . import unit_relations
from .paths import safe_path

RELATIVE = 'manifests/observed/ownership.json'
NOTE = 'RPM provider/summary are origin evidence, not desired enablement or complete ownership of overrides.'
MAX_UNITS = 4096
MAX_PROVIDERS = 16
MAX_BYTES = 2 * 1024 * 1024
PACKAGE = re.compile(r'[A-Za-z0-9][A-Za-z0-9+_.-]*\Z')
METHODS = {'rpm-fragment', 'rpm-load-path-candidate; not effective configuration'}
INSTANCE_METHOD = 'rpm-loaded-instance-template'
SHARED_METHOD = 'rpm-associated-file-sha256'


def shared_fragment(value, scope, unit, providers):
    """Dated public file/digest evidence; never a sole installer or activation policy."""
    if not isinstance(value, dict) or set(value) != {'method', 'captured_at', 'path', 'sha256', 'instances'}:
        raise ValueError('Unsupported shared RPM fragment evidence')
    try:
        date = dt.datetime.fromisoformat(value['captured_at'])
    except (TypeError, ValueError):
        raise ValueError('Invalid shared RPM observation date') from None
    expected = '/usr/lib/systemd/' + ('user' if scope == 'user' else 'system') + '/' + unit
    digest = value['sha256']
    instances = value['instances']
    if (value['method'] != SHARED_METHOD or date.tzinfo is None or value['path'] != expected
            or not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest)
            or not isinstance(instances, list) or not 2 <= len(instances) <= MAX_PROVIDERS):
        raise ValueError('Invalid shared RPM fragment identity or digest')
    names = []
    for item in instances:
        if not isinstance(item, dict) or set(item) != {'package', 'evr', 'arch', 'sha256', 'file_flags'}:
            raise ValueError('Unsupported shared RPM instance fields')
        if (not isinstance(item['package'], str) or not PACKAGE.fullmatch(item['package'])
                or not isinstance(item['evr'], str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.+~^:-]{0,127}', item['evr'])
                or not isinstance(item['arch'], str) or not re.fullmatch(r'[A-Za-z0-9_]{1,32}', item['arch'])
                or item['sha256'] != digest or type(item['file_flags']) is not int or item['file_flags'] != 0):
            raise ValueError('Invalid shared RPM instance or nonmatching file digest')
        names.append(item['package'])
    if names != sorted({p['package'] for p in providers}):
        raise ValueError('Shared fragment must account for every distinct published RPM candidate')
    return value


def with_shared_review(snapshot, row):
    """Attach only the selected review; preserve the older enumeration and all other rows."""
    row = checked_row(row, ambiguous=True)
    if 'shared_fragment' not in row:
        raise ValueError('A shared review needs matching file digest evidence')
    result = json.loads(json.dumps(validate(snapshot)))
    previous = next((item for item in result.get('ambiguous_units', []) if identity(item) == identity(row)), None)
    if previous is None or previous['providers'] != row['providers'] or previous.get('provider_evidence', 'rpm-fragment') != 'rpm-fragment':
        raise ValueError('Published candidates differ or are unavailable; refresh and review ownership metadata first')
    previous['shared_fragment'] = row['shared_fragment']
    return validate(result)


def provider(value):
    package, summary = value['package'], value['summary']
    if (not isinstance(package, str) or len(package) > 256 or not PACKAGE.fullmatch(package)
            or not isinstance(summary, str) or len(summary) > 500
            or any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in summary)):
        raise ValueError('Invalid RPM provider metadata')
    result = dict(package=package, summary=summary)
    if result != value:
        raise ValueError('Unsupported RPM provider fields')
    return result


def identity(row):
    scope, unit = row['scope'], row['unit']
    if (scope not in ('system', 'user') or not isinstance(unit, str) or len(unit) > 256
            or not unit_relations.UNIT.fullmatch(unit)):
        raise ValueError('Invalid ownership unit identity')
    return scope, unit


def instance_template_path(scope, unit):
    identity(dict(scope=scope, unit=unit))
    prefix, separator, instance = unit.removesuffix('.service').partition('@')
    if not unit.endswith('.service') or not separator or not prefix or not instance:
        raise ValueError('Select one instantiated service, not a template or ordinary unit')
    return '/usr/lib/systemd/' + scope + '/' + prefix + '@.service'


def loaded_template(value, scope, unit):
    if (not isinstance(value, dict) or set(value) != {'path', 'captured_at'}
            or value['path'] != instance_template_path(scope, unit)):
        raise ValueError('Invalid public loaded instance template evidence')
    try:
        date = dt.datetime.fromisoformat(value['captured_at'])
    except (TypeError, ValueError):
        raise ValueError('Invalid loaded instance observation date') from None
    if date.tzinfo is None:
        raise ValueError('Loaded instance observation needs a timezone')
    return dict(value)


def checked_row(row, ambiguous=False):
    scope, unit = identity(row)
    result = dict(unit=unit, scope=scope)
    if ambiguous:
        values = row['providers']
        if not isinstance(values, list) or not 2 <= len(values) <= MAX_PROVIDERS:
            raise ValueError('Invalid ambiguous RPM providers')
        providers = [provider(p) for p in values]
        if len({p['package'] for p in providers}) != len(providers):
            raise ValueError('Duplicate RPM provider name')
        result['providers'] = sorted(providers, key=lambda p: p['package'])
    else:
        result.update(provider({k: row[k] for k in ('package', 'summary')}))
    if 'provider_evidence' in row:
        if row['provider_evidence'] not in METHODS | {INSTANCE_METHOD}:
            raise ValueError('Invalid RPM evidence method')
        result['provider_evidence'] = row['provider_evidence']
    if row.get('provider_evidence') == INSTANCE_METHOD:
        result['loaded_template'] = loaded_template(row.get('loaded_template'), scope, unit)
    if 'shared_fragment' in row:
        if not ambiguous or row.get('provider_evidence', 'rpm-fragment') != 'rpm-fragment':
            raise ValueError('Shared fragment evidence requires multiple RPMs at the fragment path')
        result['shared_fragment'] = shared_fragment(row['shared_fragment'], scope, unit, result['providers'])
    if result != row:
        raise ValueError('Unsupported or non-canonical ownership unit fields')
    return result


def validate(data):
    """Schema 1 keeps unique origins in units; old readers ignore ambiguous_units."""
    try:
        if type(data['schema']) is not int or data['schema'] != 1 or data['note'] != NOTE:
            raise ValueError('Unsupported ownership observation schema')
        try:
            date = dt.datetime.fromisoformat(data['captured_at'])
        except ValueError:
            raise ValueError('Invalid ownership observation date') from None
        if date.tzinfo is None:
            raise ValueError('Ownership observation needs a timezone')
        rows, ambiguous = data['units'], data.get('ambiguous_units', [])
        if (not isinstance(rows, list) or not isinstance(ambiguous, list)
                or len(rows) + len(ambiguous) > MAX_UNITS):
            raise ValueError('Ownership observation unit limit exceeded')
        rows = [checked_row(row) for row in rows]
        ambiguous = [checked_row(row, ambiguous=True) for row in ambiguous]
        if len({identity(row) for row in rows + ambiguous}) != len(rows) + len(ambiguous):
            raise ValueError('Duplicate or conflicting ownership unit')
        scopes = data['scopes']
        if not isinstance(scopes, dict) or set(scopes) - {'system', 'user'}:
            raise ValueError('Invalid ownership observation scopes')
        for scope, value in scopes.items():
            if (set(value) != {'units_available', 'metadata_observed', 'listed', 'unit_paths_available'}
                    or any(type(value[k]) is not bool for k in ('units_available', 'unit_paths_available'))
                    or any(type(value[k]) is not int or not 0 <= value[k] <= MAX_UNITS
                           for k in ('metadata_observed', 'listed'))
                    or value['metadata_observed'] > value['listed']
                    or sum(row['scope'] == scope and row.get('provider_evidence') != INSTANCE_METHOD
                           for row in rows + ambiguous) > value['listed']):
                raise ValueError('Invalid ownership enumeration metadata')
        result = dict(schema=1, captured_at=data['captured_at'], note=NOTE, scopes=scopes, units=rows)
        if 'ambiguous_units' in data:
            result['ambiguous_units'] = ambiguous
        if result != data:
            raise ValueError('Unsupported ownership observation fields')
        return result
    except (KeyError, TypeError, AttributeError):
        raise ValueError('Invalid ownership observation; baseline preserved') from None


def with_instance_review(snapshot, row):
    """Refresh one dated instance without re-dating the earlier enumeration."""
    row = checked_row(row, ambiguous='providers' in row)
    if row.get('provider_evidence') != INSTANCE_METHOD:
        raise ValueError('Selected publication requires loaded instance template evidence')
    result = json.loads(json.dumps(validate(snapshot)))
    for key in ('units', 'ambiguous_units'):
        previous = next((item for item in result.get(key, []) if identity(item) == identity(row)), None)
        if previous is not None:
            date = previous.get('loaded_template', {}).get('captured_at', result['captured_at'])
            if dt.datetime.fromisoformat(row['loaded_template']['captured_at']) < dt.datetime.fromisoformat(date):
                raise ValueError('Selected instance observation is older; baseline preserved')
        if key in result:
            result[key] = [item for item in result[key] if identity(item) != identity(row)]
    result.setdefault('ambiguous_units' if 'providers' in row else 'units', []).append(row)
    return validate(result)


def with_capture(previous, current):
    """A fresh enumeration must not silently erase separately dated selections."""
    result = json.loads(json.dumps(validate(current)))
    if previous is not None:
        previous = validate(previous)
        present = {identity(row) for key in ('units', 'ambiguous_units') for row in result.get(key, [])}
        for key in ('units', 'ambiguous_units'):
            for row in previous.get(key, []):
                if row.get('provider_evidence') == INSTANCE_METHOD and identity(row) not in present:
                    result.setdefault(key, []).append(json.loads(json.dumps(row)))
    return validate(result)


def load(root):
    path = safe_path(root, RELATIVE)
    if path.is_symlink():
        raise ValueError('External ownership observation file')
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError('Ownership observation must be regular')
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError('Ownership observation size limit exceeded')
    try:
        return validate(json.loads(data.decode('utf-8')))
    except (UnicodeError, json.JSONDecodeError):
        raise ValueError('Invalid ownership observation encoding') from None


def project(root, resources, relations, add):
    snapshot = load(root)
    if snapshot is None:
        return

    def package_resource(value, ambiguous):
        identifier = 'package:' + value['package']
        observed = 'observed-package:' + value['package']
        if identifier not in resources and (ambiguous or observed in resources):
            identifier = observed
        if identifier not in resources:
            add(identifier, 'package', value['package'], 'packages', 'none' if ambiguous else 'external',
                'OBSERVED' if ambiguous else 'EXTERNAL',
                origin=RELATIVE, purpose=value['summary'])
        return identifier

    for ambiguous, rows in ((False, snapshot['units']), (True, snapshot.get('ambiguous_units', []))):
        for row in rows:
            identifier = 'service:' + row['scope'] + ':' + row['unit']
            if identifier not in resources:
                add(identifier, 'service', row['unit'], 'services', 'none', 'OBSERVED', scope=row['scope'], origin=RELATIVE)
            resource = resources[identifier]
            method = row.get('provider_evidence', 'rpm-fragment')
            date = row.get('loaded_template', {}).get('captured_at', snapshot['captured_at'])
            values = row['providers'] if ambiguous else [{k: row[k] for k in ('package', 'summary')}]
            resource.update(runtime_manager='systemd', activation_intent='declared' if resource.get('desired') else 'not-declared')
            if ambiguous:
                resource.update(origin_candidates=values,
                    origin_observation=dict(captured_at=date, method=method))
                if row.get('shared_fragment'):
                    resource['origin_coownership'] = row['shared_fragment']
                    resource['origin_owners'] = [value['package'] for value in values]
            for value in values:
                package = package_resource(value, ambiguous)
                if not ambiguous:
                    resource.update(origin_owner=value['package'], purpose=value['summary'],
                        purpose_source='RPM Summary at observation time')
                    if not resource['declarative'] and resources[package]['domain'] != 'packages':
                        resource['domain'] = resources[package]['domain']
                        resource['domain_documentation'] = 'domains/' + resource['domain'] + '/README.md'
                if row.get('loaded_template'):
                    resource['origin_observation'] = dict(captured_at=date, method=method,
                        public_fragment=row['loaded_template']['path'], content_verified=False)
                relations.append(dict(source=identifier, target=package,
                    relation='rpm-path-associated-with' if ambiguous else 'provided-by', confidence='confirmed',
                    scope='published-observation', captured_at=date, evidence=RELATIVE, method=method,
                    **({'attribution': 'shared-fragment' if row.get('shared_fragment') else 'ambiguous',
                        'effective': False} if ambiguous else {}),
                    **({'effective': False} if not ambiguous and method == INSTANCE_METHOD else {}),
                    **({'reviewed_at': row['shared_fragment']['captured_at'], 'review_method': SHARED_METHOD}
                       if row.get('shared_fragment') else {})))
