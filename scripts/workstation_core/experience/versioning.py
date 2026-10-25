"""Focused, read-only Git review. A proposed patch is not an approved commit."""
from difflib import unified_diff
import hashlib
import stat

import manage

from ..sources import home_source
from ..paths import safe_path
from .model import MAX_REVIEW_CHARS, MAX_SELECTED_BYTES, safe_text, timestamp
from .operations import HomeOperations, checked_text, fingerprint, git_blob, resolve_revision, scan_projection, scan_projections
from .read_service import git_read, git_state
from . import source_reviews

REVIEW_REASON = 'Revisão explícita de conteúdo pelo fluxo sysworkspace; ver patch e mensagem do commit. Contrato e origem histórica preservados.'


def index_entry(root, relative):
    rows = git_read(root, 'ls-files', '--stage', '-z', '--', relative).split('\0')
    if len(rows) != 2 or not rows[0] or '\t' not in rows[0]:
        raise ValueError('Fonte tem de estar declarada num único registo do índice')
    metadata, name = rows[0].split('\t', 1)
    mode, oid, stage = metadata.split()
    if name != relative or mode not in ('100644', '100755') or stage != '0':
        raise ValueError('Conflito ou tipo de fonte no índice exige revisão específica')
    return dict(mode=mode, object=oid, stage=stage)


def prepare_paths(root, identifier, paths, scanner=scan_projection):
    """Shared content/index review; adapters supply exact authoritative paths.

    No source discovery or component expansion is performed here. Callers must
    validate the resource-specific delta before allowing native publication.
    """
    if not paths or len(paths) != len(set(paths)) or len(paths) > 8:
        raise ValueError('Selecionar um conjunto pequeno de fontes autoritativas exatas')
    reference = resolve_revision(root, 'HEAD')
    state = git_state(root)
    if not state['available'] or state['revision'] != reference:
        raise ValueError('Git indisponível ou alterado durante a revisão')
    files, entries, patches, staged_patches, projections = [], {}, [], [], []
    conflicts, changed = False, False
    for relative in paths:
        source = safe_path(root, relative)
        approved = git_blob(root, reference, relative)
        proposed = checked_text(source)
        indexed = index_entry(root, relative)
        if int(git_read(root, 'cat-file', '-s', indexed['object'])) > MAX_SELECTED_BYTES:
            raise ValueError('Proposta staged excede o limite de revisão')
        staged = git_read(root, 'cat-file', 'blob', indexed['object'])
        if '\ufffd' in staged:
            raise ValueError('Proposta staged sem texto UTF-8 suportado')
        mode = '100755' if source.stat().st_mode & 0o111 else '100644'
        approved_mode = git_read(root, 'ls-tree', reference, '--', relative).split()[0]
        selected = [row for row in state['changes'] if row['path'] == relative]
        if any(r['status'][0] in 'URCDA' or r['status'][1] in 'UD' or r.get('previous_path') for r in selected):
            raise ValueError('Conflito, rename ou remoção exige revisão específica')
        conflicts |= staged not in (approved, proposed) or indexed['mode'] not in (approved_mode, mode)
        changed |= proposed != approved or mode != approved_mode
        patch = ''.join(unified_diff(approved.splitlines(True), proposed.splitlines(True),
            fromfile='aprovado/' + relative, tofile='checkout/' + relative))
        index_patch = ''.join(unified_diff(approved.splitlines(True), staged.splitlines(True),
            fromfile='aprovado/' + relative, tofile='staged/' + relative))
        if mode != approved_mode or indexed['mode'] != approved_mode:
            detail = '\nModo Git aprovado: ' + approved_mode + '; staged: ' + indexed['mode'] + '; checkout: ' + mode + '\n'
            patch += detail
            index_patch += detail
        patches.append(patch)
        staged_patches.append(index_patch)
        entries[relative] = indexed
        files.append(dict(path=relative, sha256=hashlib.sha256(proposed.encode()).hexdigest(), mode=mode))
        projections.extend((relative, text) for text in (approved, proposed, staged))
    if max(len(''.join(patches)), len(''.join(staged_patches))) > MAX_REVIEW_CHARS:
        raise ValueError('Patch excede o limite de revisão integral')
    if scanner is scan_projection:
        scan_projections(projections)
    else:
        for relative, text in projections:
            scanner(relative, text)
    token = fingerprint(dict(root=str(root), resource=identifier, reference=reference, files=files, index=entries))
    return dict(schema=1, operation='prepare-focused-versioning', resource=identifier,
        execute=False, captured_at=timestamp(), approved_revision=reference, proposed=changed,
        paths=list(paths), commit_files=files, token=token, index_entry=entries,
        index_conflict=conflicts, diff=safe_text(''.join(patches), MAX_REVIEW_CHARS),
        index_diff=safe_text(''.join(staged_patches), MAX_REVIEW_CHARS),
        unrelated_proposals=sum(row['path'] not in paths for row in state['changes']),
        selected_changes=[row for row in state['changes'] if row['path'] in paths],
        metadata=dict(needed=False, supported=True, status='not-needed'))


def prepare(service, identifier, scanner=scan_projection):
    item = HomeOperations(service).resource(identifier, fresh=True)
    context = service.context
    source = home_source(context.root, item['desired'], context.profile)
    relative = str(source.relative_to(context.root))
    reference = resolve_revision(context.root, 'HEAD')
    approved = git_blob(context.root, reference, relative)
    proposed = checked_text(source)
    projections = [(relative, approved), (relative, proposed)]
    state = git_state(context.root)
    if not state['available'] or state['revision'] != reference:
        raise ValueError('Referência Git alterada ou indisponível; rever novamente')
    selected = [r for r in state['changes'] if r['path'] == relative]
    indexed = index_entry(context.root, relative)
    oid = indexed['object']
    if int(git_read(context.root, 'cat-file', '-s', oid)) > MAX_SELECTED_BYTES:
        raise ValueError('Proposta staged excede o limite de revisão')
    staged = git_read(context.root, 'cat-file', 'blob', oid)
    if '\ufffd' in staged:
        raise ValueError('Proposta staged sem texto UTF-8 suportado')
    projections.append((relative, staged))
    source_git_mode = '100755' if source.stat().st_mode & 0o111 else '100644'
    approved_mode = git_read(context.root, 'ls-tree', reference, '--', relative).split()[0]
    index_conflict = staged not in (approved, proposed) or indexed['mode'] not in (approved_mode, source_git_mode)
    index_patch = ''.join(unified_diff(approved.splitlines(keepends=True), staged.splitlines(keepends=True),
                                      fromfile='commit ' + reference[:12], tofile='proposta staged'))
    if indexed['mode'] != approved_mode or source_git_mode != approved_mode:
        index_patch += '\nModo Git aprovado: ' + approved_mode + '; staged: ' + indexed['mode'] + '; checkout: ' + source_git_mode + '\n'
    if any(r['status'][0] in 'URCDA' or r['status'][1] in 'UD' or r.get('previous_path') for r in selected):
        raise ValueError('Conflito, rename ou substituição de fonte exige revisão específica')
    patch = ''.join(unified_diff(approved.splitlines(keepends=True), proposed.splitlines(keepends=True),
                                 fromfile='commit ' + reference[:12] + '/' + relative,
                                 tofile='proposta do checkout/' + relative))
    if max(len(patch), len(index_patch)) > MAX_REVIEW_CHARS:
        raise ValueError('Patch demasiado grande para revisão integral; não preparar uma versão com diferenças ocultadas')
    source_digest = hashlib.sha256(proposed.encode()).hexdigest()
    metadata = source_reviews.propose(context, item, reference, relative, source_digest, REVIEW_REASON)
    paths = [relative]
    commit_files = [dict(path=relative, sha256=source_digest, mode=source_git_mode)]
    if metadata['needed'] and metadata['supported']:
        for text in (metadata['approved'], metadata['current'], metadata['proposed']):
            projections.append((metadata['path'], text))
        metadata_index = index_entry(context.root, metadata['path'])
        staged_metadata = git_read(context.root, 'cat-file', 'blob', metadata_index['object'])
        metadata_mode = git_read(context.root, 'ls-tree', reference, '--', metadata['path']).split()[0]
        if staged_metadata not in (metadata['approved'], metadata['proposed']) or metadata_index['mode'] != metadata_mode:
            metadata = dict(needed=True, supported=False, path=metadata['path'], status='manual-review',
                            reason='A prova tem outra proposta staged; preservar e conciliar antes de versionar',
                            current_sha256=hashlib.sha256(metadata['current'].encode()).hexdigest())
        else:
            metadata_patch = ''.join(unified_diff(metadata['approved'].splitlines(keepends=True),
                metadata['proposed'].splitlines(keepends=True), fromfile='prova aprovada', tofile='prova revista'))
            if len(metadata_patch) > MAX_REVIEW_CHARS:
                raise ValueError('Patch da prova excede o limite de revisão; requer procedimento específico')
            paths.append(metadata['path'])
            commit_files.append(dict(path=metadata['path'], sha256=hashlib.sha256(metadata['proposed'].encode()).hexdigest(),
                                     mode='100755' if (context.root / metadata['path']).stat().st_mode & 0o111 else '100644'))
            metadata = dict(metadata, index_entry=metadata_index, diff=safe_text(metadata_patch, MAX_REVIEW_CHARS))
    metadata_token = {key: metadata.get(key) for key in ('needed', 'supported', 'path', 'status', 'current', 'proposed', 'current_sha256', 'index_entry')}
    token = fingerprint(dict(root=str(context.root), profile=context.profile, reference=reference,
                             resource=identifier, source=proposed, source_mode=source_git_mode, selected_index=indexed,
                             metadata=metadata_token,
                             policy=item.get('guided_write_hold')))
    # Raw policy text is only used internally. The user reviews the bounded patch;
    # there is no second desired configuration or hidden fixture rewrite.
    public_metadata = {key: value for key, value in metadata.items() if key not in ('current', 'approved', 'proposed')}
    if scanner is scan_projection:
        scan_projections(projections)
    else:
        for name, text in projections:
            scanner(name, text)
    return dict(schema=1, operation='prepare-focused-versioning', execute=False, captured_at=timestamp(),
                resource=identifier, paths=paths, approved_revision=reference, token=token,
                proposed=proposed != approved or source_git_mode != approved_mode, selected_changes=selected,
                index_entry=indexed, metadata=public_metadata, commit_files=commit_files,
                index_diff=safe_text(index_patch, limit=MAX_REVIEW_CHARS), index_conflict=index_conflict,
                source_sha256=source_digest, source_git_mode=source_git_mode,
                unrelated_proposals=sum(row['path'] not in paths for row in state['changes']), diff=safe_text(patch, limit=MAX_REVIEW_CHARS),
                scope='Revisão da fonte completa e, quando necessária, da prova de conteúdo. Sem add, commit ou push.',
                decision='review-required',
                limitations=['Esta proposta ainda não foi versionada.',
                             'Execução exige os controlos nativos publicados e assinatura ativa; falhas deixam o registo pendente.',
                             'A prova de conteúdo proposta é um ficheiro adicional explícito; outras propostas no mesmo ficheiro exigem conciliação.'])


def prepare_metadata(service, identifier, expected_token, scanner=scan_projection):
    plan = prepare(service, identifier, scanner)
    if plan['token'] != expected_token:
        raise ValueError('Revisão alterada; comparar novamente antes de preparar a prova')
    if not plan['metadata']['needed'] or not plan['metadata']['supported']:
        raise ValueError('Não existe uma prova suportada para preparar: ' + plan['metadata'].get('reason', ''))
    if plan['metadata']['status'] == 'prepared':
        return dict(schema=1, status='unchanged', machine_changed=False, repository_changed=False)
    item = HomeOperations(service).resource(identifier, fresh=True)
    source_path = str(home_source(service.context.root, item['desired'], service.context.profile).relative_to(service.context.root))
    metadata = source_reviews.propose(service.context, item, plan['approved_revision'], source_path,
                                     plan['source_sha256'], REVIEW_REASON)
    if not metadata['supported'] or metadata['status'] != 'pending':
        raise ValueError('A prova mudou; preservar propostas e rever novamente')
    path = service.context.root / metadata['path']
    def validate(staged):
        if prepare(service, identifier, scanner)['token'] != expected_token:
            raise ValueError('Fonte/prova/índice mudou antes da publicação; proposta concorrente preservada')
    try:
        manage.atomic_file(path, metadata['proposed'].encode(), stat.S_IMODE(path.stat().st_mode), before_publish=validate)
    finally:
        service.invalidate()
    return dict(schema=1, status='prepared', path=metadata['path'], machine_changed=False, repository_changed=True,
                message='Prova preparada no checkout; rever o patch conjunto. Nada foi staged, aplicado ou versionado.')
