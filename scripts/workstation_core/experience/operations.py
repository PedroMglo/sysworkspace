"""Evaluated exact-target HOME operations through the existing transaction engine.

Git references supply data, never executable historical code. Plans contain only
reviewed projections and fingerprints, not private application state or xattrs.
"""
from dataclasses import dataclass
from difflib import unified_diff
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import tomllib

import manage
import security_setup
from .. import home_metadata, home_transactions
from ..content_policy import content_issues
from ..sources import home_source
from .model import MAX_REVIEW_CHARS, MAX_SELECTED_BYTES, safe_text, timestamp
from .read_service import git_read

LIMIT = MAX_SELECTED_BYTES
ACTIONS = ('apply-checkout', 'restore-approved', 'adopt-local')


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def checked_text(path):
    """Bounded, non-following selected source read; never recursive."""
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > LIMIT:
        raise ValueError('A fonte tem de ser regular e ter até 2 MiB')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        if (before.st_dev, before.st_ino, before.st_ctime_ns) != (opened.st_dev, opened.st_ino, opened.st_ctime_ns):
            raise ValueError('Fonte alterada durante a leitura')
        data = stream.read(LIMIT + 1)
    after = path.lstat()
    if len(data) > LIMIT or (before.st_ino, before.st_ctime_ns) != (after.st_ino, after.st_ctime_ns):
        raise ValueError('Fonte alterada ou demasiado grande')
    return data.decode('utf-8')


def resolve_revision(root, reference):
    if not reference or any(c in reference for c in '\0\n\r'):
        raise ValueError('Escolher uma referência Git explícita')
    revision = git_read(root, 'rev-parse', '--verify', '--end-of-options', reference + '^{commit}').strip()
    if not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', revision):
        raise ValueError('Referência Git inválida')
    return revision


def git_blob(root, revision, relative):
    name = str(Path(relative))
    if Path(name).is_absolute() or '..' in Path(name).parts or name != relative:
        raise ValueError('Caminho Git não canónico')
    row = git_read(root, 'ls-tree', '-z', revision, '--', name).split('\0')
    if len(row) != 2 or not row[0] or '\t' not in row[0]:
        raise ValueError('Fonte não encontrada na referência escolhida')
    metadata, found = row[0].split('\t', 1)
    mode, kind, oid = metadata.split()
    if found != name or mode not in ('100644', '100755') or kind != 'blob':
        raise ValueError('Referências só podem fornecer ficheiros regulares, sem seguir symlinks')
    size = int(git_read(root, 'cat-file', '-s', oid).strip())
    if not 0 <= size <= LIMIT:
        raise ValueError('Fonte Git excede o limite de leitura')
    text = git_read(root, 'cat-file', 'blob', oid)
    if '\ufffd' in text:
        raise ValueError('Fonte Git sem texto UTF-8 suportado')
    return text


def scan_projection(name, text):
    """Reuse the actual hook policy and pinned scanner; no values reach logs."""
    return scan_projections([(name, text)])


def scan_projections(projections):
    """One scanner process, separate private files, no cross-file regex changes.

Neutral input names retain stdin's absence of path exceptions. Original names
still pass the content policy. Only explicit reviewed projections are written,
never source directories, native private fields or Git objects.
"""
    blobs, seen = [], set()
    for name, text in projections:
        data = text.encode()
        if len(data) > LIMIT or len(blobs) >= 16:
            raise ValueError('Projeção excede o limite de revisão')
        if safe_text(text, limit=len(text)) != text:
            raise ValueError('A projeção contém controlos de terminal/formatação; requer revisão manual sem ocultar bytes')
        if content_issues(name, data):
            raise ValueError('A projeção contém conteúdo proibido; valores omitidos')
        key = name, hashlib.sha256(data).hexdigest()
        if key not in seen:
            seen.add(key)
            blobs.append(data)
    if not blobs:
        raise ValueError('Nenhuma projeção selecionada para verificar')
    scanner = security_setup.checked_binary('gitleaks')
    with tempfile.TemporaryDirectory(prefix='sysworkspace-projection-check-') as temp:
        for index, data in enumerate(blobs):
            fd = os.open(Path(temp) / f'input-{index:02}.txt', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(data)
        result = subprocess.run([scanner, 'dir', temp, '--no-banner', '--no-color', '--redact=100',
                                 '--ignore-gitleaks-allow', '--timeout', '5', '--config',
                                 str(security_setup.ROOT / '.gitleaks.toml')],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=8)
    if result.returncode:
        raise ValueError('Verificação de segredos recusou a projeção ou ficou indisponível; conteúdo omitido')


@dataclass
class Evaluated:
    public: dict
    rows: tuple


class PlannedHomeAPI:
    """Small adapter contract: the mature manager still writes/journals/recovers."""
    def __init__(self, rows, validate):
        self.rows = rows
        self.validate = validate

    @staticmethod
    def output(*args, **kwargs):
        pass  # Journal/result is authoritative; do not redirect another thread's stdout.

    def __getattr__(self, name):
        return getattr(manage, name)

    def plan(self, home, profile, targets=None):
        self.validate()  # invoked under the existing HOME lock, before a journal/write
        if [row[0] for row in self.rows] != targets:
            raise ValueError('A seleção do gestor não corresponde ao plano revisto')
        return [row for row in self.rows if not manage.matches(row[2], row[3])]


class HomeOperations:
    def __init__(self, service, scanner=scan_projection):
        self.service = service
        self.context = service.context
        self.scanner = scanner

    def resource(self, identifier, *, fresh=False):
        self.service.initialize()
        # No fuzzy or component-to-group expansion in writing operations.
        resources = ({r['id']: r for r in self.service.factory(self.context.root)['resources']}
                     if fresh else self.service.resources)
        item = resources.get(identifier)
        if item is None or item['kind'] != 'home' or item['manager'] != 'manage':
            raise ValueError('Escolher um alvo HOME exato declarado, não um grupo ou resultado aproximado')
        entry = item['desired']
        if item.get('guided_write_hold'):
            raise ValueError(item['guided_write_hold']['reason'] + '; ' + item['guided_write_hold']['procedure'])
        if ('link' in entry or item.get('scope_exclusion') or entry.get('repository_template') or entry.get('dms_window_rules')
                or entry.get('dms_layout_state') or entry.get('install_policy') == 'create-only'):
            raise ValueError('Este recurso exige o procedimento próprio; a UI preserva a exclusão/gerador/registo')
        return item

    def evaluate(self, identifier, action, reference='HEAD'):
        if action not in ACTIONS:
            raise ValueError('Operação HOME não suportada')
        item = self.resource(identifier, fresh=True)
        context = self.context
        target = item['target']
        native_path = manage.safe_path(context.home, target)
        try:
            native_info = native_path.lstat()
        except FileNotFoundError:
            native_info = None
        if native_info and stat.S_ISREG(native_info.st_mode) and native_info.st_size > LIMIT:
            raise ValueError('O alvo excede 2 MiB; a interface recusa a leitura e exige um procedimento específico')
        manifest_path = manage.safe_path(context.root, 'manifests/files.json')
        proposed_manifest = checked_text(manifest_path)
        head = resolve_revision(context.root, 'HEAD')
        revision = resolve_revision(context.root, reference) if action == 'restore-approved' else head
        selected_manifest = git_blob(context.root, revision, 'manifests/files.json') if action == 'restore-approved' else proposed_manifest
        manifest = json.loads(selected_manifest)
        entries = manage.selected_entries(manifest, [target])
        entry, = entries
        if any(entry.get(key) for key in ('repository_template', 'dms_window_rules', 'dms_layout_state')) or entry.get('install_policy') == 'create-only':
            raise ValueError('A referência escolhida exige um procedimento específico')
        if 'link' in entry:
            raise ValueError('Alterar links exige revisão do destino; este percurso suporta ficheiros HOME')
        source_name = entry.get('profiles', {}).get(context.profile, entry['source'])
        # Legacy profile overrides must be resolved explicitly too.
        if entry['source'].startswith('home/') and context.profile not in entry.get('profiles', {}):
            raise ValueError('Migrar/rever o override legado antes de usar este percurso')
        proposed_entry, = manage.selected_entries(json.loads(proposed_manifest), [target])
        proposed_source = home_source(context.root, proposed_entry, context.profile)
        proposed_text = checked_text(proposed_source)
        desired_text = git_blob(context.root, revision, source_name) if action == 'restore-approved' else proposed_text
        if source_name.endswith('.json') or entry.get('json_keys'):
            json.loads(desired_text)
        elif source_name.endswith('.toml') or entry.get('install_policy') == 'toml-fragment':
            tomllib.loads(desired_text)
        with tempfile.TemporaryDirectory(prefix='sysworkspace-reviewed-source-') as temp:
            frozen = Path(temp)
            (frozen / 'manifests').mkdir()
            (frozen / 'manifests/files.json').write_text(selected_manifest)
            source = manage.safe_path(frozen, source_name)
            if source.is_relative_to(frozen / 'manifests'):
                raise ValueError('Fonte não pode substituir o manifesto')
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text(desired_text)
            row, = manage.items(context.home, context.profile, [target], source_root=frozen)
            before, after = row[2:4]
            if before['type'] not in ('absent', 'file'):
                raise ValueError('Destino externo, link ou tipo não suportado; nada foi seguido/substituído')
            metadata = home_metadata.prepare(row[1], before, after)
            native = None
            if before['type'] == 'file':
                info = row[1].lstat()
                native = [info.st_dev, info.st_ino, info.st_ctime_ns]
            projection = None
            if entry.get('capture') and before['type'] == 'file':
                updates = manage.capture_updates(context.home, [target], source_root=frozen, profile=context.profile)
                projection = updates[0][1] if updates else desired_text
            if action == 'adopt-local':
                if projection is None or not entry.get('capture'):
                    raise ValueError('Captura não suportada ou destino ausente; não há adoção automática')
                approved_source = str(proposed_source.relative_to(context.root))
                if proposed_text != git_blob(context.root, head, approved_source):
                    raise ValueError('A fonte já contém propostas locais; preservar/rever antes de adotar')
                staged = git_read(context.root, 'diff', '--cached', '--name-only', '-z', '--', approved_source)
                if staged:
                    raise ValueError('A fonte tem alterações staged; a adoção não as substitui')
            self.scanner(source_name, desired_text)
            if projection is not None:
                self.scanner(source_name, projection)
            first, second = ((desired_text, projection) if action == 'adopt-local' else (projection or '', desired_text))
            patch = ''.join(unified_diff(first.splitlines(keepends=True), second.splitlines(keepends=True),
                                         fromfile='campos atuais' if action != 'adopt-local' else 'fonte do checkout',
                                         tofile='referência escolhida' if action != 'adopt-local' else 'campos locais suportados'))
            if projection is None and before['type'] != 'absent':
                patch = 'Conteúdo local não exportável pela política deste recurso. Comparação de hashes/modo apenas.'
            if len(patch) > MAX_REVIEW_CHARS:
                raise ValueError('Patch demasiado grande para revisão integral nesta interface; dividir/rever pelo procedimento específico')
            changed = (projection != desired_text) if action == 'adopt-local' else not manage.matches(before, after)
            basis = dict(action=action, resource=identifier, home=str(context.home), profile=context.profile,
                         checkout=str(context.root), head=head, reference=revision, manifest=manage.digest(proposed_manifest.encode()),
                         source=manage.digest(proposed_text.encode()), current=before, wanted=after,
                         policy=fingerprint({key: item.get(key) for key in
                                             ('manager', 'domain', 'desired', 'guided_write_hold', 'scope_exclusion')}),
                         native=native, metadata=fingerprint(metadata), projected=fingerprint(projection))
            public = dict(schema=1, operation=action, evaluated=True, captured_at=timestamp(), token=fingerprint(basis),
                resource=identifier, target=target, manager='manage', layer='home', profile=context.profile,
                checkout=str(context.root), target_home=str(context.home), approved_revision=revision,
                source_state='approved-reference' if action == 'restore-approved' else 'checkout-proposal',
                source=source_name, proposed_source=str(proposed_source.relative_to(context.root)),
                changed=changed,
                before=manage.state(proposed_source) if action == 'adopt-local' else before,
                after=dict(type='file', sha256=manage.digest(projection.encode()),
                           mode=stat.S_IMODE(proposed_source.stat().st_mode)) if action == 'adopt-local' else after,
                diff=safe_text(patch, limit=MAX_REVIEW_CHARS),
                critical=item['domain'] in ('networking', 'security', 'hardware', 'system', 'storage', 'services'),
                privileges='Conta atual; sem sudo',
                effects=['Só a fonte selecionada no checkout; máquina preservada'] if action == 'adopt-local' else
                        ['Só este ficheiro HOME; sem recarregar serviços ou aplicações',
                         'Aplicações podem ler o ficheiro imediatamente ou no próximo arranque'],
                exclusions=['Projetos, dados privados, restantes alvos, pacotes, /etc e serviços em execução'],
                prerequisites=['Fonte, perfil, referência e destino ainda iguais ao plano',
                               'Sem transação HOME interrompida; lock exclusivo verificado ao executar',
                               'Projeção revista e verificada contra segredos'],
                recovery=('Fonte anterior disponível no commit ' + head + '; registo Git pendente') if action == 'adopt-local' else
                         'Backup/journal HOME com ownership, SELinux, ACL e xattrs; rollback pode recusar conflitos',
                limitations=['Preflight de leitura; não testa permissões de escrita ou alterações futuras',
                             'Sintaxe JSON/TOML validada quando aplicável; sem executar configurações ou prometer validação semântica dos restantes formatos',
                             'O plano não prova funcionamento da aplicação nem recarrega a sessão'])
            return Evaluated(public, (row,))

    def execute(self, identifier, action, expected_token, reference='HEAD', acknowledge_critical=False):
        evaluated = self.evaluate(identifier, action, reference)
        plan = evaluated.public
        if plan['token'] != expected_token:
            raise ValueError('Plano invalidado por alterações; comparar e confirmar novamente')
        if plan['critical'] and not acknowledge_critical:
            raise ValueError('Este alvo exige confirmação específica do risco antes de executar')

        def validate():
            if self.evaluate(identifier, action, reference).public['token'] != expected_token:
                raise ValueError('Plano invalidado antes da publicação; nada novo foi aplicado')

        if action == 'adopt-local':
            if self.context.root != manage.ROOT:
                raise ValueError('A captura pertence a outro checkout; usar o seu entrypoint')
            try:
                manage.capture(self.context.home, True, [plan['target']], profile=self.context.profile,
                               precondition=validate, output=PlannedHomeAPI.output)
            finally:
                self.service.invalidate()
            backup = None
            verified = not manage.capture_updates(self.context.home, [plan['target']], profile=self.context.profile)
        else:
            adapter = PlannedHomeAPI(evaluated.rows, validate)
            try:
                backup = home_transactions.apply(adapter, self.context.home, self.context.profile, [plan['target']])
            finally:
                self.service.invalidate_observations()
            verified = manage.matches(manage.state(evaluated.rows[0][1]), evaluated.rows[0][3])
        # No implicit Git commit/push, reload or retry after a failed transaction.
        return dict(schema=1, operation=action, resource=identifier,
                    status=('applied' if plan['changed'] else 'unchanged') if verified else 'applied-needs-review',
                    verified=verified,
                    machine_changed=action != 'adopt-local' and plan['changed'],
                    repository_changed=action == 'adopt-local' and plan['changed'],
                    backup=str(backup) if backup else None, approved_revision=plan['approved_revision'],
                    versioning='pending-review' if action != 'restore-approved' and plan['changed'] else 'reference-identified',
                    source=plan['proposed_source'], recovery=plan['recovery'], captured_at=timestamp())
