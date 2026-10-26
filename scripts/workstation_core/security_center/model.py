"""Credential metadata is not secret storage or evidence of successful migration."""
from datetime import datetime, timezone
import hashlib
import json
import re


STATUSES = ('confirmed', 'unknown', 'unsupported', 'not-checked')
RESPONSIBILITIES = ('hardware-identity', 'personal-vault', 'ssh-and-signing',
                    'machine-credentials', 'control-plane')
TYPES = ('ssh-fido2', 'ssh', 'openpgp', 'piv', 'tls', 'api-token', 'service-password')
STAGES = ('discover', 'assess', 'plan', 'enroll', 'distribute', 'validate', 'revoke', 'verify', 'record')
FIELDS = {'id', 'type', 'purpose', 'owner', 'fingerprint', 'provider', 'state',
          'reviewed_at', 'rotation', 'dependencies', 'destinations'}


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def observation(status, summary, data=None, *, limits=()):
    if status not in STATUSES:
        raise ValueError('Estado de evidência desconhecido')
    return dict(status=status, summary=summary, data=data, limitations=list(limits))


def credential(value):
    if not isinstance(value, dict) or set(value) != FIELDS:
        raise ValueError('Só são permitidos os campos explícitos de metadados; nunca segredos')
    if (not isinstance(value['id'], str) or not re.fullmatch(r'[a-z][a-z0-9-]{0,63}', value['id'])
            or not isinstance(value['type'], str) or value['type'] not in TYPES):
        raise ValueError('Identidade ou tipo de credencial inválido')
    for key in ('purpose', 'owner', 'provider', 'state', 'rotation'):
        if (not isinstance(value[key], str) or not value[key] or len(value[key]) > 512
                or any(ord(c) < 32 for c in value[key])):
            raise ValueError('Metadado inválido: ' + key)
    if value['fingerprint'] is not None and (not isinstance(value['fingerprint'], str) or not re.fullmatch(
            r'(?:SHA256:[A-Za-z0-9+/]{20,100}|[0-9A-Fa-f]{40,64})', value['fingerprint'])):
        raise ValueError('Fingerprint público inválido')
    if value['reviewed_at'] is not None:
        try:
            parsed = datetime.fromisoformat(value['reviewed_at']) if isinstance(value['reviewed_at'], str) else None
        except ValueError:
            raise ValueError('Data de revisão inválida') from None
        if parsed is None:
            raise ValueError('Data de revisão inválida')
        if parsed.utcoffset() is None:
            raise ValueError('Data de revisão sem fuso horário')
    for key in ('dependencies', 'destinations'):
        if (not isinstance(value[key], list) or len(value[key]) > 64
                or any(not isinstance(item, str) or not item or len(item) > 512
                       or any(ord(c) < 32 for c in item) for item in value[key])):
            raise ValueError('Referências inválidas: ' + key)
    return dict(value, dependencies=list(value['dependencies']), destinations=list(value['destinations']))


def public_projection(value, approvals, *, scanner=None):
    """Approvals bind individual values, not a blanket permission to publish."""
    value = credential(value)
    if not isinstance(approvals, dict) or set(approvals) - FIELDS:
        raise ValueError('Aprovação de publicação inválida')
    selected = {}
    for key, expected in approvals.items():
        if digest(value[key]) != expected:
            raise ValueError('O valor aprovado mudou; rever antes de publicar')
        selected[key] = value[key]
    if selected:
        if scanner is None:
            raise ValueError('Publicação exige o scanner existente, além da aprovação explícita')
        scanner('security-metadata.json', json.dumps(selected, ensure_ascii=False))
    return selected
