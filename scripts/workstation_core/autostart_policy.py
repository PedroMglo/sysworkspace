"""Selected literal XDG autostart policy in reviewed sources; never evaluate it."""
import configparser
import hashlib
from pathlib import Path, PurePosixPath
import re

from . import generated_input_policy
from .sources import regular_source

SYSTEM_ROOTS = (Path('/etc/xdg/autostart'), Path('/usr/share/autostart'))
DESKTOP = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]*\.desktop\Z')
KEYS = ('Type', 'Exec', 'TryExec', 'Hidden', 'OnlyShowIn', 'NotShowIn', 'X-systemd-skip',
        'AutostartCondition', 'X-KDE-autostart-condition', 'X-GNOME-Autostart-Phase',
        'X-GNOME-Autostart-enabled', 'DBusActivatable')
BOOLEANS = ('Hidden', 'X-systemd-skip', 'X-GNOME-Autostart-enabled', 'DBusActivatable')
CONDITIONS = ('OnlyShowIn', 'NotShowIn', 'TryExec', 'AutostartCondition',
              'X-KDE-autostart-condition', 'X-GNOME-Autostart-Phase')
SCOPE = 'Selected literal policy in the default declared source; not live content, XDG precedence, condition evaluation or execution'


def preservation_policy(data):
    """Compatibility lookup for the original optional XDG preservation decision."""
    return generated_input_policy.policies(data).get('system-autostart')


def vendor_preservation(generation, policy, declared_targets=()):
    """Associate a reviewed native input decision with complete published metadata."""
    if (policy is None or policy.get('kind') != 'system-autostart'
            or not generated_input_policy.matches_generator(generation, 'user', 'systemd-xdg-autostart-generator')):
        return None
    source = generation['input']
    path = source.get('path')
    if (source['kind'] != 'system-autostart' or not isinstance(path, str)
            or path in declared_targets or source.get('resource') is not None
            or source['provider_status'] != 'metadata-confirmed' or not source.get('package')):
        return None
    parsed = PurePosixPath(path)
    if (str(parsed) != path or parsed.parent not in SYSTEM_ROOTS or not DESKTOP.fullmatch(parsed.name)):
        return None
    generators = generation['documented_generators']
    return dict(policy, authority='manifests/capture-policy.json', complete_in_published_scope=True,
        input_path=path, input_package=source['package'], documented_generator=dict(generators[0]),
        metadata_source='manifests/observed/generated-units.json', captured_at=generation['captured_at'],
        desired_activation='not-declared', desired_installation='not-declared', effective=False,
        declared_input_overlap_check='lexical-targets-only',
        scope='Preservation of the RPM-associated vendor input; not full input policy, contents, precedence or execution',
        unverified=['historical-installer', 'package-authenticity', 'current-presence',
                    'current-content-and-overrides', 'link-targets-and-physical-aliases',
                    'condition-evaluation', 'generator-execution', 'application-state'],
        procedure='domains/services/PROVENANCE.md#preservação-dos-inputs-vendor--24-10-2026')


def bootstrap_preservation(generation, resource):
    """Existing create-only/application-writer contract, not private startup intent."""
    if (not resource or not generated_input_policy.matches_generator(
            generation, 'user', 'systemd-xdg-autostart-generator')):
        return None
    source, desired = generation['input'], resource.get('desired', {})
    if (source['kind'] != 'declared-account-autostart' or source['resource'] != resource['id']
            or resource['kind'] != 'home' or resource['manager'] != 'manage'
            or resource.get('installation_policy') != 'create-only' or not resource.get('source')
            or desired.get('install_policy') != 'create-only' or desired.get('capture') is not False
            or not isinstance(desired.get('application_writer'), str) or not desired['application_writer'].strip()
            or not resource['target'].startswith('.config/autostart/')
            or not DESKTOP.fullmatch(resource['target'].removeprefix('.config/autostart/'))
            or any(key in desired for key in ('link', 'ini_keys', 'json_keys', 'dms_window_rules', 'dms_layout_state'))):
        return None
    return dict(kind='declared-bootstrap-autostart', manager='manage', manager_scope='initial-creation-only',
        disposition='preserve-existing-private', authority='manifests/files.json',
        complete_in_published_scope=True, resource=resource['id'], source=resource['source'],
        existing_input_authority=desired['application_writer'], captured_at=generation['captured_at'],
        desired_activation='not-declared-for-existing-input', effective=False,
        scope='Declared bootstrap and retention policy only; not current private input or authentication intent',
        unverified=['historical-creator', 'current-presence-content-and-mode', 'physical-aliases',
                    'condition-evaluation', 'generator-execution', 'private-selection-and-identity'],
        procedure='domains/services/README.md#inputs-privados-de-inicialização')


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
