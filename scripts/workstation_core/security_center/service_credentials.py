"""Service topology from existing manifests; credential values are never queried."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import time

from ..sources import home_source, system_source
from ..paths import safe_path
from .helpers import selected_bytes
from .model import observation, timestamp

PROPERTIES = 'LoadState,ActiveState,SubState,FragmentPath,DropInPaths,User,DynamicUser'
UNIT = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.@-]{0,200}\.(?:service|socket)\Z')
CREDENTIALS = {'LoadCredential', 'LoadCredentialEncrypted', 'ImportCredential',
               'SetCredential', 'SetCredentialEncrypted', 'EnvironmentFile'}
RELATIONS = {'Requires', 'Wants', 'After', 'Before', 'BindsTo', 'PartOf', 'Requisite'}


def query_arguments(scope, unit):
    if scope not in ('system', 'user') or not UNIT.fullmatch(unit):
        raise ValueError('Selecionar apenas a unidade exata do manifesto')
    return (*(['--user'] if scope == 'user' else []), '--no-pager', '--no-ask-password', 'show',
            '--property=' + PROPERTIES, unit)


def declarations(root):
    rows = []
    for manifest, scope, target_key, prefix, loader in (
            ('system.json', 'system', 'path', '/etc/systemd/system/', system_source),
            ('files.json', 'user', 'target', '.config/systemd/user/', home_source)):
        data = json.loads((root / 'manifests' / manifest).read_text())
        for entry in data['files']:
            target = entry[target_key]
            if not target.startswith(prefix) or not target.endswith(('.service', '.socket')):
                continue
            unit = Path(target).name
            if not UNIT.fullmatch(unit) or len(rows) >= 64:
                raise ValueError('Seleção de unidades declaradas fora dos limites')
            source = loader(root, entry)
            raw, _ = selected_bytes(root, str(source.relative_to(root)), 65536)
            counts, relations, purpose = {}, {}, None
            for line in raw.decode().splitlines():
                key, separator, value = line.strip().partition('=')
                if not separator:
                    continue
                if key in CREDENTIALS:
                    counts[key] = counts.get(key, 0) + 1
                elif key == 'Description':
                    purpose = value[:1024]
                elif key in RELATIONS:
                    # Explicit source declarations only; no executable expansion.
                    tokens = value.split()
                    relations[key] = [token for token in tokens[:64]
                        if re.fullmatch(r'[A-Za-z0-9_.@:-]{1,200}', token)]
            rows.append(dict(unit=unit, scope=scope, target=target, source=str(source.relative_to(root)),
                source_kind='managed-unit-file', declared_controls=[], declared_purpose=purpose, purpose_evidence='unit-description',
                source_sha256=hashlib.sha256(raw).hexdigest(), credential_directive_presence=counts,
                declared_relations=relations, relationship_evidence='declared-source; effective graph not checked'))
    # Activation/refresh controls are already authoritative in system.json.
    # They do not make a package-provided fragment into a managed file.
    data = json.loads((root / 'manifests/system.json').read_text())
    indexed = {(row['scope'], row['unit']): row for row in rows}
    for group, settings in data.get('groups', {}).items():
        controls = [(kind, unit) for kind in ('enable', 'disable') for unit in settings.get(kind, [])]
        controls += [('restart', item['unit']) for item in settings.get('restart', [])]
        if settings.get('requires_unit'):
            controls.append(('requires-unit', settings['requires_unit']))
        for kind, unit in controls:
            if not UNIT.fullmatch(unit):
                continue
            key = ('system', unit)
            if key not in indexed:
                if len(rows) >= 64:
                    raise ValueError('Seleção declarada excede o limite')
                row = dict(unit=unit, scope='system', target=unit, source='manifests/system.json',
                    source_kind='unit-control-only', declared_controls=[], declared_purpose=settings.get('description'),
                    purpose_evidence='group-context-only', credential_directive_presence={},
                    declared_relations={}, relationship_evidence='Unit control declaration; fragment contents not checked')
                rows.append(row)
                indexed[key] = row
            indexed[key]['declared_controls'].append(dict(group=group, control=kind))
    return rows


def certificate_candidates(host_root):
    if host_root is None:
        return dict(status='not-checked', candidates=[], truncated=False)
    candidates, truncated = [], False
    try:
        directory = safe_path(Path(host_root), 'etc/cockpit/ws-certs.d/check').parent
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid not in (0, os.getuid()) or info.st_mode & 0o022:
            raise ValueError('Diretório de certificados não suportado')
        for index, path in enumerate(directory.iterdir()):
            if index >= 32:
                truncated = True
                break
            if path.suffix.lower() not in ('.cert', '.crt', '.pem'):
                continue
            info = path.lstat()
            if stat.S_ISREG(info.st_mode):
                if len(candidates) >= 16:
                    truncated = True
                else:
                    candidates.append(dict(path=str(path), provider='cockpit-conventional-directory',
                        effective_consumer='not-checked', content_read=False))
        return dict(status='confirmed', candidates=sorted(candidates, key=lambda row: row['path']), truncated=truncated)
    except (OSError, ValueError):
        return dict(status='unknown', candidates=[], truncated=False)


def collect(root, reader, *, deadline=float('inf'), host_root=None):
    rows = declarations(Path(root))
    for row in rows:
        row.update(runtime_status='not-checked', runtime=None, observed_at=timestamp(), credential_values_read=False,
                   effective_credential_usage='not-checked')
        if time.monotonic() > deadline:
            continue
        try:
            code, text = reader('systemctl', *query_arguments(row['scope'], row['unit']))
            values = {}
            for line in text.splitlines():
                key, separator, value = line.partition('=')
                if separator and key in PROPERTIES.split(','):
                    if key in values:
                        raise ValueError('Metadados de unidade ambíguos')
                    values[key] = value
            row.update(runtime_status='confirmed' if code == 0 and values.get('LoadState') else 'unknown',
                       runtime=values if code == 0 else None)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            row['runtime_status'] = 'unknown'
    return observation('confirmed' if rows else 'unknown',
        'Só unidades declaradas nos manifestos: ficheiros/controlo e metadados runtime; sem valores de credenciais.',
        dict(services=rows, selection='Existing HOME/system service inputs and unit-control declarations only',
             certificate_candidates=certificate_candidates(host_root) if time.monotonic() <= deadline else
                dict(status='not-checked', candidates=[], truncated=False),
             complete_host_credential_inventory=False, all_consumers_verified=False),
        limits=('Ausência de diretivas numa unidade não prova ausência de chaves, certificados ou secrets na aplicação.',
                'Não lê Environment/SetCredential efetivos, ficheiros de credenciais, scripts ou configurações de workloads.',
                'Não inicia unidades nem consulta TLS/SSH pela rede. Serviços de pacotes sem input declarado não são enumerados aqui.'))
