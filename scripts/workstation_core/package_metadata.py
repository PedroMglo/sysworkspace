"""Pure public DNF/RPM metadata parsing; no installation or native commands."""
import hashlib
import os
import re
import stat

from .paths import safe_path

DEPENDENCY_REASONS = ('dependency', 'weak dependency', 'group')
INSTALLATION_REASONS = ('None', 'Dependency', 'User', 'Clean', 'Weak Dependency', 'Group', 'External User')
RPM_SNAPSHOT = 'manifests/observed/rpm.tsv'
MAX_SNAPSHOT_BYTES = 8 * 1024 * 1024


def observed_repository(value):
    """A historical installer label is not proof of the Fedora repository."""
    if value == 'anaconda' or re.fullmatch(r'[0-9a-fA-F]{32}', value):
        return 'installer-origin-unconfirmed'
    if not re.fullmatch(r'[A-Za-z0-9_@][A-Za-z0-9_@:.+-]{0,255}', value):
        return 'unknown'
    return value


def origin_rows(text, with_reason=False):
    """Validate selected DNF metadata; reject conflicting records, not arbitrary winners."""
    rows = {}
    for line in text.splitlines():
        if not line:
            continue
        fields = line.split('\t')
        if (len(fields) != (4 if with_reason else 3)
                or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9+_.-]*', fields[0])
                or not re.fullmatch(r'[A-Za-z0-9_.:+~^-]+', fields[1])):
            raise ValueError('Metadados de origem DNF inválidos; baseline preservada')
        name, version, repository = fields[:3]
        row = (name, version, observed_repository(repository))
        if with_reason:
            reason = fields[3] if fields[3] in INSTALLATION_REASONS else 'unknown'
            row += (reason,)
        key = (name, version)
        if key in rows and rows[key] != row:
            raise ValueError('Metadados de origem DNF contraditórios; baseline preservada')
        rows[key] = row
    return sorted(rows.values())


def rpm_snapshot(text):
    """Preserve every NEVRA; no latest-version, installer or desired-state inference."""
    lines = text.splitlines()
    if not lines or lines[0] != 'name\tevra\tarch\trepository\treason\tdisposition':
        raise ValueError('Invalid public RPM snapshot header')
    records = {}
    for line in lines[1:]:
        if not line:
            continue
        fields = line.split('\t')
        if (len(fields) != 6 or (not re.fullmatch(r'[A-Za-z0-9_]+', fields[2]) and fields[2] != '(none)')
                or not fields[1].endswith('.' + fields[2])
                or not re.fullmatch(r'[a-z][a-z-]{0,63}', fields[5])):
            raise ValueError('Invalid public RPM snapshot record')
        if fields[2] == '(none)':
            # RPM's public-key pseudo records are not DNF software packages.
            if fields[0] != 'gpg-pubkey' or not re.fullmatch(r'0:[0-9a-f]{8,64}-[0-9a-f]+\.\(none\)', fields[1]):
                raise ValueError('Unsupported architecture-less RPM record')
            name, evra, repository = fields[0], fields[1], observed_repository(fields[3])
            reason = fields[4] if fields[4] in INSTALLATION_REASONS else 'unknown'
        else:
            name, evra, repository, reason = origin_rows('\t'.join([fields[0], fields[1], fields[3], fields[4]]), with_reason=True)[0]
        record = dict(name=name, evra=evra, arch=fields[2], repository=repository,
                      installation_reason=reason, snapshot_disposition=fields[5])
        key = name, evra
        if key in records and records[key] != record:
            raise ValueError('Conflicting public RPM snapshot records')
        records[key] = record
    result = {}
    for key in sorted(records):
        result.setdefault(key[0], []).append(records[key])
    return result


def load_rpm_snapshot(root):
    path = safe_path(root, RPM_SNAPSHOT)
    try:
        info = path.lstat()
    except FileNotFoundError:
        return dict(available=False, records={}, sha256=None)
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_SNAPSHOT_BYTES:
        raise ValueError('RPM snapshot must be regular and bounded')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError('RPM snapshot must be regular')
        raw = stream.read(MAX_SNAPSHOT_BYTES + 1)
    if len(raw) > MAX_SNAPSHOT_BYTES:
        raise ValueError('RPM snapshot exceeds its bound')
    return dict(available=True, records=rpm_snapshot(raw.decode('utf-8')), sha256=hashlib.sha256(raw).hexdigest())


def project(resources, snapshot):
    for resource in resources.values():
        if resource['kind'] != 'package':
            continue
        records = snapshot['records'].get(resource['name'], [])
        resource['published_rpm'] = dict(source=RPM_SNAPSHOT, snapshot_available=snapshot['available'],
            status='records-published' if records else 'not-published', records=records,
            snapshot_sha256=snapshot.get('sha256'), snapshot_date=None,
            version_selection='all-published; no RPM ordering or latest choice',
            current_presence_verified=False, installer_verified=False,
            scope='Published RPM/DNF metadata only; date not stored, consult Git history; missing records do not prove absence, reasons do not identify installer or desired installation')
