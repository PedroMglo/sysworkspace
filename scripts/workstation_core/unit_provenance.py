"""Opt-in RPM association for loaded vendor paths, without unit file reads."""
from pathlib import Path
import re
import shlex
from threading import Lock

from . import ownership_observations, unit_configuration, unit_relations

NAME = re.compile(r'[A-Za-z0-9@_.:\\-]{1,255}\Z')
MAX_QUERIES = 256
NOTE = 'RPM database association only, at most 256 distinct vendor queries; not content integrity, historical installer, effective settings or authority over local overrides'


def lookup(probe):
    """One query per public path within a bounded, concurrent unit selection."""
    cache, lock, unavailable = {}, Lock(), False
    def find(path):
        nonlocal unavailable
        with lock:
            if path not in cache:
                if unavailable or len(cache) >= MAX_QUERIES:
                    return None
                try:
                    values = probe(path)
                    if (not isinstance(values, list) or not 1 <= len(values) <= ownership_observations.MAX_PROVIDERS):
                        values = None
                    else:
                        values = [ownership_observations.provider(value) for value in values]
                        if len({value['package'] for value in values}) != len(values):
                            values = None
                    cache[path] = sorted(values, key=lambda value: value['package']) if values else None
                except (OSError, ValueError, TypeError):
                    cache[path] = None
                    unavailable = True
            return cache[path]
    return find


def public_vendor_path(value, scope):
    if scope not in ('user', 'system') or not isinstance(value, str) or len(value.encode()) > unit_configuration.MAX_FIELD_BYTES:
        return False
    root = '/usr/lib/systemd/' + ('user' if scope == 'user' else 'system') + '/'
    path = Path(value)
    if (not value.startswith(root) or str(path) != value or '..' in path.parts
            or any(not NAME.fullmatch(part) for part in path.parts[5:])):
        return False
    relative = value[len(root):].split('/')
    return (len(relative) == 1 and bool(unit_relations.UNIT.fullmatch(relative[0]))
            or len(relative) == 2 and relative[0].endswith('.d') and relative[1].endswith('.conf')
            and (relative[0][:-2] in ('service', 'socket', 'target', 'timer', 'path', 'mount', 'automount', 'swap', 'slice')
                 or bool(unit_relations.UNIT.fullmatch(relative[0][:-2]))))


def annotate(fields, scope, configuration, probe):
    result = dict(scope=NOTE, complete=False, references=0, associated=0, ambiguous=0, unconfirmed=0, unsupported=0)
    if fields.get('LoadState') != 'loaded':
        return dict(result, reason='Unit is not loaded; vendor path absence is unverified')
    rows = []
    fragment = configuration.get('fragment')
    if fragment is not None:
        rows.append((fields.get('FragmentPath'), fragment))
    dropins = configuration.get('dropins')
    if dropins is not None:
        paths = shlex.split(fields['DropInPaths'])
        rows.extend(zip(paths, dropins))  # observe already validated shape/limits.
    for value, reference in rows:
        if reference['category'] != 'vendor':
            continue
        result['references'] += 1
        if not public_vendor_path(value, scope):
            reference['rpm_origin'] = dict(status='unsupported-vendor-path', scope=NOTE)
            result['unsupported'] += 1
            continue
        providers = probe(value)
        if not providers:
            reference['rpm_origin'] = dict(status='unconfirmed', scope=NOTE)
            result['unconfirmed'] += 1
            continue
        status = 'associated' if len(providers) == 1 else 'ambiguous'
        reference['rpm_origin'] = dict(status=status, public_path=value,
                                       providers=providers, scope=NOTE)
        result[status] += 1
    result['complete'] = fields.get('LoadState') == 'loaded' and bool(configuration.get('complete')) and not any(
        result[key] for key in ('ambiguous', 'unconfirmed', 'unsupported'))
    return result
