"""Administrative decisions over generated inputs; never native configuration writers."""
from .review_metadata import review_metadata

TYPES = {'system-autostart': ('rpm-dnf', 'preserve-observed'),
         'fstab': ('manual-native', 'preserve-local')}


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
