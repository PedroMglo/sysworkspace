"""Selected native producer metadata; no backup jobs, credentials or database SQL."""
from pathlib import Path
import re
import urllib.request
import xml.etree.ElementTree as ET
from xml.parsers import expat

from .common import command, plain_path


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
    for name, reader in [('syncthing', syncthing), ('home-assistant', home_assistant)]:
        try:
            result[name] = reader(home)
        except (OSError, ValueError, KeyError, ET.ParseError):
            result[name] = {'ok': False, 'reason': 'producer-metadata-unavailable-or-invalid'}
    return result
