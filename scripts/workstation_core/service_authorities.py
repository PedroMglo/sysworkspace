"""Reviewed external/manual unit authorities; references never deploy resources."""
from pathlib import PurePosixPath
import re

from .review_metadata import review_metadata

ROLES = {'unit-fragment-authority': ('configuration', 'base_fragment'),
         'unit-activation-authority': ('activation', 'policy_authority'),
         'unit-implementation-authority': ('implementation', 'authority')}
SCOPE = 'reviewed-project-contract'
MANUAL_ROLE = 'unit-manual-preservation-authority'
MANUAL_SCOPE = 'reviewed-manual-native-contract'


def repository(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}/[A-Za-z0-9][A-Za-z0-9_.-]{0,127}', value):
        raise ValueError('Invalid external repository identity')
    return value


def reference(value):
    if not isinstance(value, dict) or set(value) != {'repository', 'revision', 'path', 'sha256'}:
        raise ValueError('Invalid external source reference fields')
    repository(value['repository'])
    revision, path, digest = (value[k] for k in ('revision', 'path', 'sha256'))
    if (not isinstance(revision, str) or not re.fullmatch('[0-9a-f]{40}', revision)
            or not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest)
            or not isinstance(path, str) or not 1 <= len(path) <= 512
            or not re.fullmatch(r'[A-Za-z0-9_./-]+', path)):
        raise ValueError('Invalid pinned external source reference')
    relative = PurePosixPath(path)
    if (relative.is_absolute() or str(relative) != path or '..' in relative.parts or relative == PurePosixPath('.')
            or any(part in ('.git', '.local', '.env', 'private', 'secrets', 'credentials', 'receipts', 'data', 'volumes')
                   or part.startswith('.env.') for part in relative.parts)):
        raise ValueError('External references must identify public source paths')
    return dict(value)


def references(values):
    if not isinstance(values, list) or not 1 <= len(values) <= 8:
        raise ValueError('Unit authority needs bounded external source references')
    result = [reference(value) for value in values]
    identities = {(value['repository'], value['revision'], value['path']) for value in result}
    if len(identities) != len(result):
        raise ValueError('Duplicate external source reference')
    return result


def project(resources, relations):
    seen = set()
    for edge in relations:
        role = edge['relation']
        if role not in ROLES:
            continue
        unit, owner = resources[edge['source']], resources[edge['target']]
        if (unit['kind'] != 'service' or owner['kind'] != 'component'
                or owner['manager'] != 'external' or owner['classification'] != 'EXTERNAL'
                or edge.get('scope') != SCOPE or edge.get('effective') is not False):
            raise ValueError('External unit authority requires a scoped external component reference')
        source_references = references(edge['evidence'].get('external_references'))
        owner_repository = repository(owner.get('external_repository'))
        if not any(value['repository'] == owner_repository for value in source_references):
            raise ValueError('Unit authority reference does not identify the owning repository')
        # Keep hypotheses visible in the graph without turning them into authority.
        if edge['confidence'] != 'confirmed':
            continue
        identity = (unit['id'], role)
        if identity in seen:
            raise ValueError('Multiple authorities for the same unit responsibility')
        seen.add(identity)
        contract = unit['responsibilities']
        section, field = ROLES[role]
        if role == 'unit-fragment-authority' and any(
                r['role'] != 'drop-in' for r in contract['configuration']['resources']):
            raise ValueError('External fragment authority conflicts with a local unit or mask writer')
        if role == 'unit-activation-authority' and contract['activation']['declared']:
            raise ValueError('External activation authority conflicts with a local activation declaration')
        slot = contract.setdefault(section, {})
        if field in slot:
            raise ValueError('Unit authority conflicts with an existing responsibility contract')
        slot[field] = dict(manager='external', resource=owner['id'], scope=SCOPE, effective=False,
                           references=source_references, evidence=edge['evidence']['path'])
        if role == 'unit-fragment-authority':
            procedure = owner.get('procedure') or owner.get('documentation')
            if not procedure:
                raise ValueError('External fragment authority requires a consultation procedure')
            unit['procedure'] = procedure


def project_manual(resources, relations):
    """Explicit native administration with candidate sources, not installed bytes."""
    seen = set()
    for edge in relations:
        if edge['relation'] != MANUAL_ROLE:
            continue
        unit, owner = resources[edge['source']], resources[edge['target']]
        policy = edge.get('policy')
        if (unit['kind'] != 'service' or unit.get('scope') != 'system'
                or not unit['name'].endswith('.service') or '@' in unit['name']
                or owner['kind'] != 'component' or owner['manager'] != 'external'
                or owner['classification'] != 'EXTERNAL' or not owner.get('procedure')
                or edge.get('scope') != MANUAL_SCOPE or edge.get('effective') is not False
                or not isinstance(policy, dict) or set(policy) != {'manager', 'disposition', 'historical_origin',
                    'reconstruction', 'recovery', 'reason', 'references', 'reviewed_at'}
                or policy['manager'] != 'manual-native' or policy['disposition'] != 'preserve-local'
                or policy['historical_origin'] != 'unknown-accepted'
                or policy['reconstruction'] != 'private-candidate-only'
                or policy['recovery'] != 'manual-verified-backup'):
            raise ValueError('Invalid manual native service authority')
        review_metadata(policy)
        candidates = owner.get('reconstruction_sources', [])
        fragment = [row for row in candidates if row['target'] == '/etc/systemd/system/' + unit['name']]
        if len(fragment) != 1:
            raise ValueError('Manual service authority needs its exact reconstruction fragment')
        if edge['confidence'] != 'confirmed':
            continue
        if unit['id'] in seen:
            raise ValueError('Multiple manual native authorities for the same unit')
        seen.add(unit['id'])
        contract = unit['responsibilities']
        if (unit['manager'] != 'none' or unit.get('declarative') or unit.get('published_generation')
                or unit.get('origin_owner') or unit.get('origin_owners') or unit.get('origin_candidates')
                or any(row['role'] != 'drop-in' for row in contract['configuration']['resources'])
                or contract['activation']['declared'] or contract['configuration'].get('base_fragment')
                or contract['activation'].get('policy_authority')):
            raise ValueError('Manual native authority conflicts with an existing writer or observed provider')
        authority = dict(policy, resource=owner['id'], scope=MANUAL_SCOPE, effective=False,
                         evidence=edge['evidence'], procedure=owner['procedure'])
        contract['configuration']['base_fragment'] = dict(authority, reconstruction_source=dict(fragment[0]),
                                                          installed_content='not-verified')
        contract['activation']['policy_authority'] = dict(authority, desired_enablement='not-declared')
        unit['manual_service_preservation_review'] = dict(authority,
            reconstruction_sources=[dict(row) for row in candidates], deployment=False,
            native_path_verified=False,
            unverified=['historical-installer', 'native-content-and-drop-ins', 'current-activation-and-runtime',
                        'private-parameters', 'event-rule-effects', 'consumers-and-data', 'manual-native-recovery'])
        unit['procedure'] = owner['procedure']
        unit['purpose'] = policy['reason']
        unit['purpose_source'] = 'Explicit manual preservation contract; not runtime evidence'
