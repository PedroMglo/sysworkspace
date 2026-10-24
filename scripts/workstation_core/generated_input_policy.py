"""Administrative decisions over generated inputs; never native configuration writers."""
from .review_metadata import review_metadata

TYPES = {'system-autostart': ('rpm-dnf', 'preserve-observed'),
         'fstab': ('manual-native', 'preserve-local'),
         'zram': ('manual-native', 'preserve-external-inputs'),
         'ssh-local': ('manual-native', 'preserve-native-inputs')}
DECLARED_INPUT_SCOPE = 'reviewed-declared-generator-input'


def policies(data):
    values = data.get('generated_inputs', [])
    if not isinstance(values, list) or len(values) > len(TYPES):
        raise ValueError('Invalid generated-input preservation policies')
    result = {}
    for value in values:
        if (not isinstance(value, dict) or set(value) != {
                'kind', 'manager', 'disposition', 'reason', 'references', 'reviewed_at'}
                or not isinstance(value['kind'], str) or value['kind'] not in TYPES or value['kind'] in result
                or (value['manager'], value['disposition']) != TYPES[value['kind']]):
            raise ValueError('Unsupported generated-input preservation policy')
        review_metadata(value)
        result[value['kind']] = value
    return result


def matches_generator(generation, scope, name):
    """Complete dated metadata, without claiming native execution or current input."""
    generators = generation['documented_generators']
    return (generation['scope'] == scope and generation['available'] is True
        and generation['confirmed_generated'] is True and generation['metadata_complete'] is True
        and generation['fresh'] is True and len(generators) == 1 and generators[0]['name'] == name
        and generators[0]['provider_status'] == 'metadata-confirmed' and bool(generators[0].get('package')))


def fstab_preservation(generation, policy, declared_targets=()):
    if (policy is None or policy.get('kind') != 'fstab'
            or not matches_generator(generation, 'system', 'systemd-fstab-generator')):
        return None
    source = generation['input']
    if (source['kind'] != 'fstab' or source['path'] != '/etc/fstab' or source['resource'] is not None
            or source['package'] is not None or source['provider_status'] != 'not-applicable'
            or '/etc/fstab' in declared_targets):
        return None
    return dict(policy, authority='manifests/capture-policy.json', complete_in_published_scope=True,
        input_path='/etc/fstab', configuration_owner='local-system-administration',
        metadata_source='manifests/observed/generated-units.json', captured_at=generation['captured_at'],
        documented_generator=dict(generation['documented_generators'][0]), effective=False,
        desired_mounts='not-declared', parameters='private-local; not captured',
        declared_input_overlap_check='lexical-targets-only',
        scope='Manual native input retained locally; not mount values, installation origin or runtime policy',
        unverified=['historical-creator', 'current-presence-and-content', 'physical-aliases',
                    'generator-execution-and-authenticity',
                    'boot-and-mount-effects', 'device-availability', 'permissions-and-data'],
        procedure='domains/storage/RECOVERY.md#preservação-administrativa-do-input--24-10-2026')


def zram_preservation(generation, policy, resources):
    """A supported declared input is distinct from an unreported native SourcePath."""
    if (policy is None or policy.get('kind') != 'zram' or generation['unit'] != 'dev-zram0.swap'
            or not matches_generator(generation, 'system', 'zram-generator')
            or generation['documented_generators'][0]['package'] != 'zram-generator'
            or generation['input'] != dict(kind='not-reported', path=None, resource=None,
                                           package=None, provider_status='not-applicable')):
        return None
    target = '/etc/systemd/zram-generator.conf'
    output = resources.get('service:system:dev-zram0.swap', {})
    source = resources.get('system:' + target, {})
    group = resources.get('system-group:zram', {})
    component = resources.get('component:zram', {})
    desired = source.get('desired', {})
    if (output.get('kind') != 'service' or output.get('manager') != 'none'
            or output.get('declarative') is not False or 'desired' in output
            or output.get('published_generation') != generation
            or output.get('responsibilities', {}).get('configuration', {}).get('resources')
            or output.get('responsibilities', {}).get('activation', {}).get('declared')
            or source.get('kind') != 'system' or source.get('manager') != 'system'
            or source.get('declarative') is not True or source.get('target') != target
            or not source.get('source') or desired.get('source') != source['source']
            or desired.get('path') != target or desired.get('group') != 'zram'
            or desired.get('validation') != 'zram-input' or desired.get('capture') is not False
            or desired.get('owner') != 'root:root' or desired.get('mode') != '0o644'
            or group.get('manager') != 'system' or group.get('desired', {}).get('activation') != 'deferred'
            or group.get('desired', {}).get('default') is not False
            or component.get('manager') != 'external' or component.get('kind') != 'component'):
        return None
    external = component.get('configuration_locations', [])
    # The component owns this reference list. Do not duplicate its paths or
    # silently delegate a future declared override to manual administration.
    if not external or any(r.get('declarative') and r.get('target') != target
            and any(r.get('target') == path or r.get('target', '').startswith(path.rstrip('/') + '/')
                    for path in external)
            for r in resources.values() if r['kind'] in ('system', 'home')):
        return None
    return dict(policy, authority='manifests/capture-policy.json', complete_in_published_scope=True,
        managed_input=dict(resource=source['id'], manager='system', source=source['source'], target=target,
                           declaration=source['origin'], activation='deferred', validation=desired['validation'],
                           validation_scope='Declared tag only; plan/root preflight validates source bytes'),
        external_input_references=dict(resource=component['id'], authority='manifests/catalog.json',
            configuration_owner='RPM/vendor and local-system-administration',
            disposition='preserve-external-inputs', values='not-adopted'),
        documented_generator=dict(generation['documented_generators'][0]),
        metadata_source='manifests/observed/generated-units.json', captured_at=generation['captured_at'],
        native_sourcepath='not-reported', effective=False, desired_swap_state='not-declared',
        declared_input_overlap_check='lexical-component-references-only',
        scope='Declared public input ownership and external-remainder preservation only; not native output causality or effective swap',
        unverified=['historical-creator', 'current-input-content-and-precedence', 'physical-aliases',
                    'generator-execution-and-authenticity', 'runtime-state', 'memory-pressure-and-device-effects'],
        procedure='domains/hardware/ZRAM.md')


def ssh_preservation(item, policy, resources):
    """Preserve native/private inputs; an empty SourcePath never proves absence."""
    generation = item.get('published_generation')
    if (policy is None or policy.get('kind') != 'ssh-local'
            or item.get('id') != 'service:system:sshd-unix-local.socket'
            or not generation or generation['unit'] != 'sshd-unix-local.socket'
            or not matches_generator(generation, 'system', 'systemd-ssh-generator')
            or generation['documented_generators'][0]['package'] != 'systemd'
            or generation['input'] != dict(kind='not-reported', path=None, resource=None,
                                           package=None, provider_status='not-applicable')
            or item.get('manager') != 'none' or item.get('declarative') is not False
            or item.get('classification') != 'DYNAMIC' or 'desired' in item):
        return None
    component = resources.get('component:ssh-local', {})
    contract = item['responsibilities']
    if (component.get('kind') != 'component' or component.get('manager') != 'external'
            or component.get('classification') != 'EXTERNAL'
            or component.get('external_repository') != 'systemd/systemd'
            or not component.get('configuration_locations')
            or contract['configuration']['resources'] or contract['activation']['declared']):
        return None
    for section, field in (('configuration', 'base_fragment'), ('activation', 'policy_authority'),
                           ('implementation', 'authority')):
        authority = contract.get(section, {}).get(field, {})
        if (authority.get('resource') != component['id'] or authority.get('manager') != 'external'
                or authority.get('scope') != 'reviewed-project-contract'
                or authority.get('effective') is not False or not authority.get('references')):
            return None
    locations = component['configuration_locations']
    if any(r.get('declarative') and any(r.get('target') == path
            or r.get('target', '').startswith(path.rstrip('/') + '/') for path in locations)
            for r in resources.values() if r['kind'] in ('home', 'system')):
        return None
    return dict(policy, authority='manifests/capture-policy.json', complete_in_published_scope=True,
        input_reference=dict(resource=component['id'], authority='manifests/catalog.json',
            configuration_owner='native-boot-administration-and-private-systemd-credentials',
            contract_references=contract['implementation']['authority']['references']),
        documented_generator=dict(generation['documented_generators'][0]),
        metadata_source='manifests/observed/generated-units.json', captured_at=generation['captured_at'],
        native_sourcepath='not-reported', input_values='native-private; not captured',
        desired_listener_state='not-declared', effective=False,
        declared_input_overlap_check='lexical-component-references-only',
        scope='Native input preservation decision only; not native source attribution, listener policy or authentication',
        unverified=['historical-creator', 'current-input-presence-content-and-precedence', 'physical-aliases',
                    'generator-execution-and-authenticity', 'all-listeners-and-request-routes',
                    'runtime-overrides', 'authentication-and-identities', 'private-input-recovery'],
        procedure='domains/security/SSH-LOCAL.md#preservação-dos-inputs-nativos')


def declaration_edges(resources, relations):
    """Consultation only: never expand deployment membership or forge SourcePath."""
    expected = {}
    for item in resources.values():
        review = item.get('declared_generator_input_review')
        if review and review['complete_in_published_scope']:
            expected[item['id']] = dict(source=item['id'], target=review['managed_input']['resource'],
                relation='uses-declared-generator-input', confidence='confirmed', effective=False,
                scope=DECLARED_INPUT_SCOPE, native_sourcepath='not-reported',
                evidence='manifests/system.json', policy_authority='manifests/capture-policy.json')
    result = []
    for edge in relations:
        if edge.get('scope') != DECLARED_INPUT_SCOPE:
            result.append(edge)
        elif edge['source'] in expected:
            result.append(expected.pop(edge['source']))
    result.extend(expected.values())
    return result
