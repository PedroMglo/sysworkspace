"""Selected native producer metadata; no backup jobs, credentials or database SQL."""
import datetime as dt
import json
from pathlib import Path
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from xml.parsers import expat

from .common import command, plain_path


def small_json(path):
    path = plain_path(path)
    if path.stat().st_size > 1_000_000 or not path.is_file():
        raise ValueError('producer metadata size/type unavailable')
    value = json.loads(path.read_text())
    if not isinstance(value, dict):
        raise ValueError('producer metadata is not an object')
    return value


def postgres(home):
    path = plain_path(home / '.config/containers/Postgres/postgres-ops/scripts/postgresctl.py')
    if not path.is_file():
        return {'ok': False, 'reason': 'native-reader-not-installed'}
    probe = command(['/usr/bin/python3', str(path), 'backup-status', '--json'], timeout=20)
    # Native rc=2 denotes an unhealthy backup with a valid status document.
    if probe.get('returncode') not in (0, 2) or probe.get('error'):
        return {'ok': False, 'reason': 'native-backup-status-failed'}
    value = json.loads(probe['stdout'])
    status = value.get('status')
    if status not in ('OK', 'STALE', 'MISSING'):
        raise ValueError('unknown native backup-status contract')
    result = {'ok': True, 'status': status, 'source': str(path), 'returncode': probe['returncode'],
              'contract': 'native read-only backup-status'}
    for key in ('age_hours', 'count', 'bytes'):
        if isinstance(value.get(key), (int, float)):
            result[key] = value[key]
    result['independent_copy'] = value.get('independent_copy') if value.get('independent_copy') in ('VERIFIED', 'MISSING') else 'UNKNOWN'
    attempt = value.get('last_attempt', {})
    result['last_attempt_status'] = attempt.get('status') if attempt.get('status') in ('PASS', 'FAILED') else 'UNKNOWN'
    return result


def pdkp(home):
    base = home / '_projects/personal-document-knowledge-platform/local/production/daily-backups'
    pointer = small_json(base / 'latest.private.json')
    operation = plain_path(pointer['directory'])
    if operation.parent != base:
        raise ValueError('producer pointer escaped the approved backup directory')
    receipt = small_json(operation / 'maintenance.private.json')
    status = receipt.get('status', 'UNKNOWN')
    if status not in ('PASS', 'FAILED', 'RECOVERY_REQUIRED', 'DEGRADED_OFFSITE_UNAVAILABLE', 'FAILED_BEFORE_CAPTURE', 'RUNNING'):
        status = 'UNKNOWN'
    archive = receipt.get('archive', '')
    match = re.fullmatch(r'pdkp-(\d{8}T\d{12}Z)\.enc', archive)
    age = None
    if match:
        when = dt.datetime.strptime(match[1], '%Y%m%dT%H%M%S%fZ').replace(tzinfo=dt.timezone.utc)
        age = (time.time() - when.timestamp()) / 3600
    return {'ok': True, 'status': status, 'age_hours': age,
            'offsite_verified': receipt.get('offsite_verified') is True,
            'restart_required': receipt.get('restart_required') is True,
            'source': str(operation / 'maintenance.private.json'),
            'local_retention_count': 7, 'external_retention_count': 14,
            'limits': 'retained receipt is not a new restore test; stale PASS remains stale'}


def bounded_xml(data):
    """Parse a native config without DTD/entity expansion."""
    def reject(*args):
        raise ValueError('DTD/entity declarations are not allowed in producer metadata')
    parser, builder = expat.ParserCreate(), ET.TreeBuilder()
    parser.StartElementHandler = builder.start
    parser.EndElementHandler = builder.end
    parser.StartDoctypeDeclHandler = reject
    parser.EntityDeclHandler = reject
    parser.ExternalEntityRefHandler = reject
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    try:
        parser.Parse(data, True)
    except expat.ExpatError as error:
        raise ValueError('invalid producer XML') from error
    return builder.close()


def syncthing(home):
    probe = command(['syncthing', 'paths'], timeout=5)
    if not probe['ok']:
        return {'ok': False, 'reason': 'native-path-reader-unavailable'}
    match = re.search(r'^Configuration file:\s*\n\s*(/[^\n]+)', probe['stdout'], re.M)
    if not match:
        return {'ok': False, 'reason': 'native-path-contract-unavailable'}
    path = plain_path(match[1].strip())
    if path.stat().st_size > 1_000_000:
        raise ValueError('Syncthing configuration exceeds metadata bound')
    root = bounded_xml(path.read_bytes())
    folders = [{'path': row.get('path'), 'paused': row.get('paused'), 'type': row.get('type')}
               for row in root.findall('{*}folder')]
    # No device IDs, API keys, certificates, passwords or remote addresses.
    return {'ok': True, 'configuration_path': str(path), 'folders': folders,
            'authority': 'native default paths; custom service overrides require separate reconciliation'}


def home_assistant(home):
    root = home / 'home-infrastructure/.state/config'
    files = []
    for name in ('home-assistant_v2.db', 'home-assistant_v2.db-wal', 'home-assistant_v2.db-shm'):
        path = plain_path(root / name)
        if path.is_file():
            info = path.stat()
            files.append({'path': str(path), 'apparent_bytes': info.st_size,
                          'accounted_bytes': info.st_blocks * 512, 'mtime': info.st_mtime})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    status = None
    try:
        with opener.open(urllib.request.Request('http://127.0.0.1:18123/', method='HEAD'), timeout=3) as response:
            status = response.status
    except OSError:
        pass
    return {'ok': root.is_dir(), 'config_volume': str(root), 'database_metadata': files,
            'local_http_status': status, 'recorder_retention': 'owner configuration; not inferred',
            'limits': 'HTTP reachability and database size are not full application/restore verification'}


def collect(home=None):
    home = home or Path.home()
    result = {}
    for name, reader in [('postgres-ops', postgres), ('pdkp', pdkp), ('syncthing', syncthing), ('home-assistant', home_assistant)]:
        try:
            result[name] = reader(home)
        except (OSError, ValueError, KeyError, ET.ParseError):
            result[name] = {'ok': False, 'reason': 'producer-metadata-unavailable-or-invalid'}
    return result
