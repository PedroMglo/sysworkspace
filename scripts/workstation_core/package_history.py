"""Bounded, read-only projection of public native RPM operation records.

Never read logs, artifacts, private intent or RPM databases, authenticate, pick
the latest operation for execution, or treat a journal as a universal backup.
"""
from datetime import datetime
import os
from pathlib import Path
import re

from .package_records import ACTIVE as ACTIVE
from .package_records import STATUSES as STATUSES
from .package_records import STATE, UUID, marker, read as read_record, selected, trusted
from .package_selection import name
from .package_transactions import MAX_PACKAGES, identity, repository

HASH = re.compile('[0-9a-f]{64}')


def dated(value):
    if not isinstance(value, str) or len(value) > 64:
        raise ValueError('Data RPM indisponível')
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError('Data RPM sem fuso horário')
    return value


def operation(path, user_uid, *, root=Path('/')):
    path = selected(root, path)
    data = read_record(path, user_uid, root=root)
    if (type(data.get('verified')) is not bool or data.get('intent') not in ('permanent', 'experimental')
            or data.get('profile') not in ('original', 'portable')
            or not isinstance(data.get('source_revision'), str)
            or not re.fullmatch('[0-9a-f]{40,64}', data['source_revision'])
            or not isinstance(data.get('token'), str) or not HASH.fullmatch(data['token'])):
        raise ValueError('Registo RPM inválido ou de outro utilizador')
    package = name(data.get('package'))
    candidate = identity(data.get('candidate'))
    if candidate['name'] != package or (data['status'] == 'applied' and not data['verified']):
        raise ValueError('Resultado RPM contraditório')
    origin = repository(data.get('repository'))
    if not isinstance(data.get('rows'), list) or not 1 <= len(data['rows']) <= MAX_PACKAGES:
        raise ValueError('Âmbito RPM ausente ou demasiado grande')
    rows = []
    for row in data['rows']:
        if not isinstance(row, dict) or row.get('action') not in ('Install', 'Upgrade', 'Downgrade', 'Reinstall', 'Replaced'):
            raise ValueError('Efeito RPM desconhecido')
        parsed = identity(row.get('nevra'))
        if row.get('name') != parsed['name']:
            raise ValueError('Identidade RPM contraditória')
        rows.append(dict(package=parsed['name'], nevra=parsed['nevra'], action=row['action']))
    from .package_closure import pending_record
    review = pending_record(path, user_uid, root=root)
    active_marker = marker(root)
    finalization_pending = bool(data['status'] == 'applied' and active_marker
        and active_marker['operation_id'] == data['operation_id'] and active_marker['status'] in ('running', 'needs-review'))
    return dict(schema=1, kind='native-rpm-operation', journal=str(path), operation_id=data['operation_id'],
        package=package, candidate=candidate['nevra'], repository=origin, intent=data['intent'], profile=data['profile'],
        started=dated(data.get('started')), updated=dated(data.get('updated')), status=data['status'],
        verified=data['verified'], source_revision=data['source_revision'], token=data['token'], rows=rows,
        backup=None, automatic_rollback=False, review_state=review['status'] if review else None,
        requires_review=data['status'] in ('running', 'needs-review') or finalization_pending or bool(review and review['status'] == 'prepared'),
        finalization_pending=finalization_pending,
        verification_scope='Resultado DNF e inventário RPM na data da operação; runtime/scriptlets não auditados',
        recovery='Rever esta operação e o histórico DNF pela data/pacotes. Sem rollback HOME, repetição automática ou remoção de registos.',
        scope='Registo histórico; esta consulta não verifica o estado atual da aplicação ou dos pacotes')


def active(*, root=Path('/')):
    try:
        data = marker(root)
        if data is None:
            return dict(available=True, present=False, blocked=False)
        return dict(available=True, present=True, operation_id=data['operation_id'], status=data['status'],
                    blocked=data['status'] not in ('applied', 'reviewed'))
    except FileNotFoundError:
        return dict(available=True, present=False, blocked=False)
    except (OSError, ValueError, TypeError):
        return dict(available=False, present=None, blocked=None)


def history(user_uid, *, root=Path('/'), limit=256):
    if type(limit) is not int or not 1 <= limit <= 256:
        raise ValueError('Limite de histórico RPM inválido')
    directory = root / STATE.lstrip('/')
    operations, unavailable, truncated = [], 0, False
    state = active(root=root)
    try:
        trusted(root, directory, directory=True)
        with os.scandir(directory) as entries:
            for index, entry in enumerate(entries):
                if index >= limit:
                    truncated = True
                    break
                if not UUID.fullmatch(entry.name):
                    continue  # Includes private, interrupted snapshot staging areas.
                try:
                    operations.append(operation(directory / entry.name / 'journal.json', user_uid, root=root))
                except (OSError, ValueError, TypeError):
                    unavailable += 1
    except FileNotFoundError:
        pass
    except (OSError, ValueError):
        return dict(schema=1, available=False, operations=None, active=state, unavailable=None, truncated=False,
                    scope='Histórico RPM indisponível; não assumir ausência de operações')
    operations.sort(key=lambda row: (datetime.fromisoformat(row['updated']), row['operation_id']), reverse=True)
    return dict(schema=1, available=True, operations=operations, active=state, unavailable=unavailable, truncated=truncated,
        scope='Journals RPM públicos deste utilizador; metadados limitados, sem logs, backups de dados ou autenticação')
