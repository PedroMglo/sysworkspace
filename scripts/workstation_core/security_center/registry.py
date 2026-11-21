"""Private, revisioned metadata. This is never a credential or native-operation store."""
import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import subprocess

from ..home_transactions import makedirs, regular, sync_directory
from ..package_transactions import unique_object
from ..paths import safe_path
from .model import STAGES, credential, digest, timestamp
from .planning import rotation_plan

LIMIT = 256 * 1024
MAX_REVISIONS = 128


def metadata_file(path):
    """Explicit user-selected JSON only; reject symlinks, duplicates and broad reads."""
    path = Path(path).absolute()
    if path.suffix != '.json' or set(path.parts) & {'.ssh', '.gnupg', 'keyrings'}:
        raise ValueError('Selecionar apenas um ficheiro JSON de metadados; nunca cofres ou ficheiros de chaves')
    safe_path(path.parent, path.name)
    try:
        value = json.loads(regular(path, private=True, limit=LIMIT), object_pairs_hook=unique_object)
    except (UnicodeError, json.JSONDecodeError):
        raise ValueError('JSON de metadados inválido; conteúdo omitido') from None
    return value


def authority(root):
    """All linked worktrees share the main checkout's ignored metadata authority."""
    from ..experience.read_service import git_environment
    root = Path(root).absolute()
    result = subprocess.run(['/usr/bin/git', '-c', 'core.fsmonitor=false', '-C', str(root),
                             'rev-parse', '--path-format=absolute', '--git-common-dir'],
                            stdin=subprocess.DEVNULL, capture_output=True, text=True,
                            env=git_environment(), timeout=3)
    common = Path(result.stdout.strip())
    if result.returncode or not common.is_absolute() or common.name != '.git':
        raise ValueError('O registo exige um checkout principal com .git normal; não criar autoridade alternativa')
    main = common.parent
    safe_path(main, '.git/config')
    if not common.is_dir() or common.is_symlink():
        raise ValueError('Autoridade Git não suportada')
    relative = 'local/security-center'
    ignored = subprocess.run(['/usr/bin/git', '-c', 'core.fsmonitor=false', '-C', str(main),
                              'check-ignore', '--quiet', '--', relative + '/'],
                             stdin=subprocess.DEVNULL, capture_output=True, env=git_environment(), timeout=3)
    if ignored.returncode:
        raise ValueError('O registo privado tem de estar excluído do Git no checkout principal')
    return safe_path(main, relative)


def graph(records):
    if not isinstance(records, dict) or len(records) > 64:
        raise ValueError('Registo de identidades fora do limite')
    for key, row in records.items():
        if credential(row)['id'] != key or len(set(row['dependencies'])) != len(row['dependencies']):
            raise ValueError('Identidades ou relações ambíguas')
        if len(set(row['destinations'])) != len(row['destinations']):
            raise ValueError('Destinos repetidos')
        if any(dependency not in records for dependency in row['dependencies']):
            raise ValueError('Dependência sem identidade registada; não inferir um responsável')
    visited, pending = set(), set()

    def visit(key):
        if key in pending:
            raise ValueError('Dependências cíclicas; rever a relação antes de guardar')
        if key not in visited:
            pending.add(key)
            for dependency in records[key]['dependencies']:
                visit(dependency)
            pending.remove(key)
            visited.add(key)
    for key in records:
        visit(key)


def evidence(value, destinations):
    fields = {'stage', 'destination', 'result', 'proof_reference', 'proof_sha256'}
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError('Prova exige só etapa, destino, resultado e referência/hash; nunca conteúdo ou credenciais')
    if (value['stage'] not in (*STAGES, 'recovery')
            or value['result'] not in ('reported-success', 'reported-failure', 'pending')):
        raise ValueError('Etapa ou resultado de prova não suportado')
    if value['destination'] is not None and value['destination'] not in destinations:
        raise ValueError('Destino não pertence à seleção original do plano')
    if value['stage'] in ('distribute', 'validate') and value['destination'] is None:
        raise ValueError('Distribuição/validação exige um destino exato')
    reference = value['proof_reference']
    if (not isinstance(reference, str) or not re.fullmatch(r'local/[A-Za-z0-9_./-]{1,240}', reference)
            or '..' in Path(reference).parts or not isinstance(value['proof_sha256'], str)
            or not re.fullmatch(r'[0-9a-f]{64}', value['proof_sha256'])):
        raise ValueError('Escolher uma referência privada e SHA-256; o ficheiro nunca é aberto pelo registo')
    return dict(value, provenance='user-attestation', verified_by_sysworkspace=False,
                authorization_granted=False)


def review(operation, current):
    """Attestations can guide a review; they cannot grant or prove native execution."""
    latest = {(row['stage'], row['destination']): row['result'] for row in operation['events']}
    destinations = operation['credential_snapshot']['destinations']
    return dict(metadata_changed=digest(current) != operation['metadata_sha256'],
                dependencies=operation['credential_snapshot']['dependencies'],
                relationships='user-declared; not independently verified',
                destinations_pending=[name for name in destinations
                    if latest.get(('validate', name)) != 'reported-success'],
                independent_recovery_reported=latest.get(('recovery', None)) == 'reported-success',
                execution_supported=False, revocation_authorized=False,
                evidence='user-attestations; no native verification adapter')


def validate_state(state):
    if not isinstance(state, dict) or set(state) != {'credentials', 'rotations'}:
        raise ValueError('Estado de metadados não suportado')
    graph(state['credentials'])
    if not isinstance(state['rotations'], dict) or len(state['rotations']) > 32:
        raise ValueError('Planos privados fora do limite')
    for key, row in state['rotations'].items():
        if (not isinstance(key, str) or not re.fullmatch(r'rotation-[0-9a-f]{24}', key)
                or not isinstance(row, dict) or set(row) != {'id', 'credential_id', 'credential_snapshot',
                    'metadata_sha256', 'plan', 'events', 'execution_supported'}
                or row['id'] != key or row['execution_supported'] is not False
                or not isinstance(row['events'], list) or len(row['events']) > 64):
            raise ValueError('Plano privado inválido; não há execução de credenciais')
        selected = credential(row['credential_snapshot'])
        if row['credential_id'] != selected['id'] or row['metadata_sha256'] != digest(selected):
            raise ValueError('Identidade original do plano inconsistente')
        if (not isinstance(row['plan'], dict) or row['plan'].get('execution_supported') is not False
                or row['plan'].get('kind') != selected['type']):
            raise ValueError('Plano sem contrato de preparação')
        for event in row['events']:
            if not isinstance(event, dict):
                raise ValueError('Prova inválida')
            original = {name: event.get(name) for name in
                        ('stage', 'destination', 'result', 'proof_reference', 'proof_sha256')}
            if evidence(original, selected['destinations']) != event:
                raise ValueError('Prova não corresponde a uma declaração humana sem autorização')


class Registry:
    def __init__(self, directory):
        # Constructor/read/preview never create directories, locks or reports.
        self.directory = Path(directory).absolute()

    @classmethod
    def for_repository(cls, root):
        return cls(authority(root))

    def checked(self):
        safe_path(self.directory.parent, self.directory.name + '/check')
        # safe_path rejects symlink ancestors; check the store and owned parent.
        for path in (self.directory.parent, self.directory):
            if path.exists():
                info = path.lstat()
                if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
                        or info.st_mode & (0o022 if path != self.directory else 0o077)):
                    raise ValueError('Diretório de metadados sem privacidade/ownership seguros')

    def revisions(self):
        self.checked()
        if not self.directory.exists():
            return []
        rows, parent = [], None
        paths = sorted(self.directory.glob('[0-9]*.json'))
        if len(paths) > MAX_REVISIONS:
            raise ValueError('Limite de revisões atingido; não eliminar histórico automaticamente')
        for sequence, path in enumerate(paths, 1):
            value = metadata_file(path)
            if (path.name != f'{sequence:08}.json' or not isinstance(value, dict)
                    or set(value) != {'schema', 'revision', 'parent', 'recorded_at', 'state'}
                    or type(value['schema']) is not int or value['schema'] != 1
                    or type(value['revision']) is not int or value['revision'] != sequence
                    or value['parent'] != parent):
                raise ValueError('Histórico de metadados inconsistente; preservar ficheiros e rever recuperação')
            validate_state(value['state'])
            rows.append(value)
            parent = digest(value)
        return rows

    def read(self):
        rows = self.revisions()
        return dict(schema=1, authority=str(self.directory), revision=len(rows),
                    digest=digest(rows[-1]) if rows else None,
                    state=rows[-1]['state'] if rows else dict(credentials={}, rotations={}),
                    publication='private-only', credentials_changed=False)

    def preview(self, request):
        before = self.read()
        # Isolate the proposal from the observed immutable history.
        state = json.loads(json.dumps(before['state']))
        if not isinstance(request, dict):
            raise ValueError('Pedido de metadados inválido')
        request = json.loads(json.dumps(request))
        action = request.get('action')
        if action == 'identity' and set(request) == {'action', 'metadata'}:
            row = credential(request['metadata'])
            state['credentials'][row['id']] = row
            graph(state['credentials'])
        elif action == 'rotation' and set(request) == {'action', 'credential_id', 'reason', 'reference'}:
            key = request['credential_id']
            if not isinstance(key, str) or key not in state['credentials']:
                raise ValueError('Selecionar uma identidade já revista no registo privado')
            row = state['credentials'][key]
            identity = 'rotation-' + digest(dict(request=request, credential=row))[:24]
            if identity in state['rotations'] or len(state['rotations']) >= 32:
                raise ValueError('Plano já registado ou limite atingido; consultar o histórico existente')
            reference = request['reference']
            if reference is not None and (not isinstance(reference, str) or not Path(reference).is_absolute()
                    or '..' in Path(reference).parts or any(ord(c) < 32 for c in reference)):
                raise ValueError('Nova referência exige caminho absoluto sem controlos/traversal')
            plan = rotation_plan(row['type'], request['reason'], reference=reference)
            # Timestamp is supplied by the revision envelope only when saved.
            plan.pop('captured_at')
            plan.pop('token')
            state['rotations'][identity] = dict(id=identity, credential_id=key, credential_snapshot=row,
                metadata_sha256=digest(row), plan=plan, events=[], execution_supported=False)
        elif action == 'evidence' and set(request) == {'action', 'operation_id', 'evidence'}:
            key = request['operation_id']
            if not isinstance(key, str) or key not in state['rotations']:
                raise ValueError('Selecionar o plano exato já guardado')
            operation = state['rotations'][key]
            if len(operation['events']) >= 64:
                raise ValueError('Limite de provas atingido; preservar o histórico')
            operation['events'].append(evidence(request['evidence'], operation['credential_snapshot']['destinations']))
        elif action == 'restore-metadata' and set(request) == {'action', 'revision'}:
            revision = request['revision']
            rows = self.revisions()
            if type(revision) is not int or not 1 <= revision <= len(rows):
                raise ValueError('Revisão de metadados desconhecida')
            # Never rewind the evidence ledger or pretend to undo a revocation.
            state['credentials'] = rows[revision - 1]['state']['credentials']
        else:
            raise ValueError('Operação de metadados não suportada; não existe executor de credenciais')
        validate_state(state)
        if len(json.dumps(state, ensure_ascii=False).encode()) > LIMIT - 1024:
            raise ValueError('Estado de metadados excede o limite de revisão')
        proposal = dict(schema=1, operation='security-private-metadata', authority=str(self.directory),
                        previous_digest=before['digest'], request=request, state=state,
                        changed=state != before['state'],
                        native_execution=False, credentials_changed=False)
        proposal['token'] = digest(proposal)
        return proposal

    @contextlib.contextmanager
    def locked(self):
        self.checked()
        makedirs(self.directory)
        self.checked()
        fd = os.open(self.directory / 'metadata.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_nlink != 1 or info.st_mode & 0o077):
                raise ValueError('Lock privado de metadados inválido')
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError('Outra edição de metadados está em curso') from None
            yield
        finally:
            os.close(fd)

    def record(self, request, token, *, scanner):
        if not isinstance(token, str) or not re.fullmatch(r'[0-9a-f]{64}', token):
            raise ValueError('Confirmar o token exato da proposta de metadados')
        # Fail before writes (including locks) for stale/tampered previews or secrets.
        preview = self.preview(request)
        if preview['token'] != token:
            raise ValueError('A proposta ou o histórico mudou; rever novamente')
        scanner('security-metadata.json', json.dumps(preview['state'], ensure_ascii=False))
        if not preview['changed']:
            current = self.read()
            if current['digest'] != preview['previous_digest']:
                raise ValueError('O histórico mudou durante a revisão; reler a seleção')
            return current
        with self.locked():
            current = self.preview(request)
            if current['token'] != token:
                raise ValueError('O histórico mudou durante a revisão; nenhuma identidade alterada')
            rows = self.revisions()
            if len(rows) >= MAX_REVISIONS:
                raise ValueError('Limite de revisões atingido; preservar o histórico')
            value = dict(schema=1, revision=len(rows) + 1, parent=current['previous_digest'],
                         recorded_at=timestamp(), state=current['state'])
            raw = (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode()
            if len(raw) > LIMIT:
                raise ValueError('Estado de metadados excede o limite')
            from manage import atomic_file
            atomic_file(self.directory / f'{value["revision"]:08}.json', raw, 0o600, exclusive=True)
            sync_directory(self.directory)
            # Receipt is read under the same lock, before another compliant writer.
            result = self.read()
        return result
