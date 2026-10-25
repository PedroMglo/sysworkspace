"""Prepare explicit content-review evidence without weakening migration proofs.

Existing before hashes/contracts remain immutable. Only the selected source's
approved after hash and review reason are proposed, alongside the source patch.
No native file, Git index or historical fixture is changed by this read API.
"""
from copy import deepcopy
import hashlib
import json

from .operations import checked_text, git_blob
from .read_service import git_read

POLICY = 'tests/fixtures/reviewed-home-policy-changes.json'
MANIFEST = 'manifests/files.json'


def optional_blob(root, reference, name):
    if not git_read(root, 'ls-tree', '-z', reference, '--', name):
        return None
    return git_blob(root, reference, name)


def propose(context, item, reference, source_path, source_sha256, reason):
    approved = optional_blob(context.root, reference, POLICY)
    if approved is None:
        return dict(needed=False, supported=True, status='not-applicable',
                    reason='Este repositório não declara a prova histórica de fontes HOME')
    current = checked_text(context.root / POLICY)
    base = dict(needed=True, supported=True, path=POLICY, approved=approved, current=current)
    try:
        expected_mode = git_read(context.root, 'ls-tree', reference, '--', POLICY).split()[0]
        current_mode = '100755' if (context.root / POLICY).stat().st_mode & 0o111 else '100644'
        if current_mode != expected_mode:
            raise ValueError('O modo da prova contém outra proposta local; preservar e rever separadamente')
        data = json.loads(approved)
        files = json.loads(git_blob(context.root, reference, MANIFEST))['files']
        entry, = [row for row in files if row['target'] == item['target']]
        if entry != item['desired'] or data.get('schema') != 1:
            raise ValueError('O manifesto também mudou; rever essa alteração separadamente para não a incluir silenciosamente')
        if entry['source'].startswith('home/'):
            raise ValueError('Revisão automática de provas exige mapeamento por domínio, sem overrides legados')
        profile_sources = {name: entry.get('profiles', {}).get(name, entry['source']) for name in ('original', 'portable')}
        before_sha = {name: hashlib.sha256(git_blob(context.root, reference, path).encode()).hexdigest()
                      for name, path in profile_sources.items()}
        affected = [name for name, path in profile_sources.items() if path == source_path]
        if not affected:
            raise ValueError('Fonte selecionada não corresponde ao perfil declarado')
        if all(before_sha[name] == source_sha256 for name in affected):
            return dict(needed=False, supported=True, status='unchanged', reason='Conteúdo da fonte já corresponde ao commit')
        migrations_text = optional_blob(context.root, reference, 'tests/fixtures/reviewed-home-target-migrations.json')
        migrations = json.loads(migrations_text)['changes'] if migrations_text else {}
        if any(record['after']['target'] == entry['target'] for record in migrations.values()):
            raise ValueError('Este alvo tem uma migração de namespace com prova própria; exige revisão específica')
        contract = {key: value for key, value in entry.items() if key not in ('source', 'domain', 'profiles')}
        target = entry['target']
        baseline_text = optional_blob(context.root, reference, 'tests/fixtures/source-layout-before.json')
        reconciliation_text = optional_blob(context.root, reference, 'tests/fixtures/source-reconciliation.json')
        baseline = json.loads(baseline_text) if baseline_text else {}
        reconciliation = json.loads(reconciliation_text) if reconciliation_text else {}
        skipped = (list(baseline.get('intentional_content_changes', [])) + list(baseline.get('subsequent_additions', []))
                   + list(reconciliation.get('additions', [])))
        if (target in skipped and target not in reconciliation.get('added_contracts', {})
                and target not in data.get('changes', {}) and target not in data.get('additions', {})):
            return dict(needed=False, supported=True, status='not-applicable', reason='Esta prova não fixa os bytes da fonte selecionada')
        changed = deepcopy(data)
        if target in changed.get('additions', {}):
            record = changed['additions'][target]
            if record['entry'] != contract or any(record['sha256'] != value for value in before_sha.values()):
                raise ValueError('Contrato da adição difere da referência; preservar a prova e rever')
            if len(set(profile_sources.values())) != 1:
                raise ValueError('A prova desta adição não suporta revisão separada por perfil')
            record.update(sha256=source_sha256, reason=reason)
        else:
            record = changed.setdefault('changes', {}).get(target)
            if record is not None:
                if record['after'] != contract:
                    raise ValueError('O contrato mudou para além dos bytes da fonte; não atualizar a prova automaticamente')
                resolved = {name: deepcopy(record.get('profiles', {}).get(name, record)) for name in profile_sources}
                if any(resolved[name]['after_sha256'] != before_sha[name] for name in profile_sources):
                    raise ValueError('A prova aprovada já não corresponde à fonte Git; investigar em vez de a normalizar')
            else:
                record = dict(before=deepcopy(contract), after=deepcopy(contract),
                              before_sha256=before_sha['original'], after_sha256=before_sha['original'], reason=reason)
                changed['changes'][target] = record
                resolved = {name: dict(before_sha256=value, after_sha256=value) for name, value in before_sha.items()}
            if len(set(profile_sources.values())) == 1:
                record['after_sha256'] = source_sha256
                for payload in record.get('profiles', {}).values():
                    payload['after_sha256'] = source_sha256
            else:
                # Snapshot each already-approved profile before modifying the shared
                # default, so a portable edit cannot alter the original contract.
                profiles = record.setdefault('profiles', {})
                for name, previous in resolved.items():
                    if name not in profiles:
                        profiles[name] = {key: previous[key] for key in
                            ('before_sha256', 'after_sha256', 'source_before', 'source_after') if key in previous}
                    if name in affected:
                        profiles[name]['after_sha256'] = source_sha256
                if 'original' in affected:
                    record['after_sha256'] = source_sha256
            record['reason'] = reason
        proposed = json.dumps(changed, ensure_ascii=False, indent=2) + '\n'
        if current not in (approved, proposed):
            raise ValueError('A prova de fontes contém outras propostas locais; preservá-las e conciliar antes de preparar esta revisão')
        return dict(base, proposed=proposed, status='prepared' if current == proposed else 'pending',
                    reason=reason, profiles=affected)
    except (KeyError, TypeError, ValueError) as error:
        return dict(needed=True, supported=False, path=POLICY, status='manual-review', reason=str(error),
                    current_sha256=hashlib.sha256(current.encode()).hexdigest())
