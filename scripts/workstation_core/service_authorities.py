"""Reviewed external unit authorities; references do not deploy project resources."""
from pathlib import PurePosixPath
import re

ROLES = {'unit-fragment-authority': ('configuration', 'base_fragment'),
         'unit-activation-authority': ('activation', 'policy_authority'),
         'unit-implementation-authority': ('implementation', 'authority')}
SCOPE = 'reviewed-project-contract'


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
