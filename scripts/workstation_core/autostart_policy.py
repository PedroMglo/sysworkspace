"""Selected literal XDG autostart policy in reviewed sources; never evaluate it."""
import configparser
import hashlib

from .sources import regular_source

KEYS = ('Type', 'Exec', 'TryExec', 'Hidden', 'OnlyShowIn', 'NotShowIn', 'X-systemd-skip',
        'AutostartCondition', 'X-KDE-autostart-condition', 'X-GNOME-Autostart-Phase',
        'X-GNOME-Autostart-enabled', 'DBusActivatable')
BOOLEANS = ('Hidden', 'X-systemd-skip', 'X-GNOME-Autostart-enabled', 'DBusActivatable')
CONDITIONS = ('OnlyShowIn', 'NotShowIn', 'TryExec', 'AutostartCondition',
              'X-KDE-autostart-condition', 'X-GNOME-Autostart-Phase')
SCOPE = 'Selected literal policy in the default declared source; not live content, XDG precedence, condition evaluation or execution'


def declared(root, resource):
    result = dict(available=False, scope=SCOPE, effective=False, reason='Input is not a complete static HOME source')
    if (not resource or resource['kind'] != 'home' or resource['manager'] != 'manage'
            or not resource['declarative'] or not resource.get('source') or resource.get('overrides')
            or resource['desired'].get('install_policy') in ('toml-fragment', 'create-only')
            or not resource['target'].startswith('.config/autostart/')
            or any(key in resource['desired'] for key in ('link', 'ini_keys', 'json_keys',
                                                        'dms_window_rules', 'dms_layout_state'))):
        return result
    source = regular_source(root, resource['source'])
    if source.stat().st_size > 64 * 1024:
        return dict(result, reason='Autostart source exceeds the supported size')
    raw = source.read_bytes()
    if len(raw) > 64 * 1024:
        return dict(result, reason='Autostart source exceeds the supported size')
    try:
        text = raw.decode('utf-8')
        # Desktop-entry values use escapes, not INI continuation or defaults.
        if any(line[:1].isspace() and line.strip() and not line.lstrip().startswith('#') for line in text.splitlines()):
            return dict(result, reason='Unsupported indented desktop-entry syntax')
        parser = configparser.ConfigParser(interpolation=None, delimiters=('=',), comment_prefixes=('#',),
                                           inline_comment_prefixes=None, strict=True, empty_lines_in_values=False)
        parser.optionxform = str
        parser.read_string(text)
        if parser.defaults() or not parser.has_section('Desktop Entry'):
            return dict(result, reason='Desktop Entry group missing or INI defaults unsupported')
        keys = {key: parser['Desktop Entry'][key] for key in KEYS if key in parser['Desktop Entry']}
    except (UnicodeError, configparser.Error):
        return dict(result, reason='Unsupported or ambiguous desktop-entry syntax')
    if any(keys[key] not in ('true', 'false') for key in BOOLEANS if key in keys):
        return dict(result, reason='Unsupported desktop-entry boolean')
    if 'OnlyShowIn' in keys and 'NotShowIn' in keys:
        return dict(result, reason='Conflicting desktop selection keys')
    suppressed = [key for key in ('Hidden', 'X-systemd-skip') if keys.get(key) == 'true']
    if not suppressed and (keys.get('Type') != 'Application' or not keys.get('Exec')):
        return dict(result, reason='Application type and literal Exec required for this policy query')
    constraints = {key: keys[key] for key in CONDITIONS if key in keys}
    return dict(available=True, scope=SCOPE, effective=False, resource=resource['id'],
                manager=resource['manager'], source=resource['source'], target=resource['target'],
                source_sha256=hashlib.sha256(raw).hexdigest(), profile='original', keys=keys,
                intent='suppressed-by-declared-key' if suppressed else 'conditional-autostart-request'
                       if constraints else 'autostart-request', suppressed_by=suppressed, constraints=constraints,
                remaining_input_configuration='none-in-declared-source',
                change_plan=['sysworkspace', 'plan', '--layer', 'home', '--home-target', resource['target']],
                validation=['sysworkspace', 'drift', '--component', resource['id']],
                recovery='docs/RECOVERY.md')
