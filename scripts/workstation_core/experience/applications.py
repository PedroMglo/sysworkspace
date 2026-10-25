"""Explicit adoption of one installed global RPM; no installation or removal.

Provider evidence comes from bounded cache-only DNF/RPM queries. It is not proof
of who originally installed an application, nor a universal DNF undo promise.
"""
from copy import deepcopy
from difflib import unified_diff
import hashlib
import json
import os
import stat

import manage
import packages
from .. import home_transactions, package_selection
from ..package_metadata import origin_rows
from ..package_review import Owner
from ..package_execution import completed_installation
from ..package_transactions import identity
from ..paths import safe_path
from .model import MAX_REVIEW_CHARS, safe_text, timestamp
from .operations import checked_text, fingerprint, git_blob, resolve_revision, scan_projection
from .read_service import git_read, git_state
from .versioning import index_entry

MANIFEST = 'manifests/packages.json'
INTENTS = ('permanent', 'experimental', 'project')
POLICIES = ('follow-repositories', 'exact')


def application_text(data):
    if 'message' in data:
        return data['message']
    if data['operation'] == 'prepare-focused-versioning':
        return '\n'.join((data['scope'], data['diff'], 'Token de revisão Git: ' + data['token']))
    lines = ['Aplicação: ' + data['package'],
             'Intenção: ' + {'permanent': 'requisito permanente', 'experimental': 'experiência', 'project': 'dependência de projeto'}[data['intent']],
             'Âmbito: ' + data['privileges']]
    if not data['supported']:
        return '\n'.join(lines + [data['reason']])
    observation = data['observation']
    if data.get('related_operation'):
        lines.extend(('Nova decisão com ligação ao registo: ' + data['related_operation']['journal'],
            'A intenção privada original não foi recuperada. Grupo, finalidade e versão são escolhas novas; presença/origem são relidas.'))
    lines.extend(('Observação: ' + observation['version'] + ' · origem DNF: ' + str(observation['repository']),
        'Finalidade: ' + data['requirement']['purpose'], 'Grupo: ' + data['group'],
        'Versão desejada: ' + data['requirement'].get('evra', 'acompanhar repositórios configurados'),
        'Efeitos: ' + '; '.join(data['effects']), 'Exclusões: ' + '; '.join(data['exclusions']),
        'Limites: ' + '; '.join(data['limitations']), 'Recuperação: ' + data['recovery'],
        data['diff'] or 'O requisito já corresponde.', 'Token de revisão: ' + data['token']))
    return '\n'.join(lines)


def observe(package):
    package_selection.name(package)
    installed = packages.installed_versions([package])
    result = packages.run(['dnf', '--cacheonly', 'repoquery', '--installed', '--qf',
                           '%{name}\t%{evr}.%{arch}\t%{from_repo}\t%{reason}\n', package], timeout=20)
    if result.returncode or len(result.stdout) > 65536:
        raise ValueError('Origem DNF indisponível; não inferir ausência nem promover observações antigas')
    rows = origin_rows(result.stdout, with_reason=True)
    if any(row[0] != package for row in rows) or len(rows) > 1:
        raise ValueError('A consulta RPM não identifica uma única versão/arquitetura; rever explicitamente')
    if not rows and package not in installed:
        # installed_versions() deliberately returns {} for missing RPM tooling
        # as well as no records. Do not turn that lack of evidence into absence.
        return dict(installed=None, package=package, manager='dnf-rpm', version=None,
                    repository=None, reason=None, presence='not-confirmed')
    if not rows or package not in installed or rows[0][1].removeprefix('0:') != installed[package].removeprefix('0:'):
        raise ValueError('RPM e DNF não concordam nesta leitura; atualizar a observação antes de decidir')
    return dict(installed=True, package=package, manager='dnf-rpm', version=installed[package],
                repository=rows[0][2], reason=rows[0][3])


def proposal(manifest, package, group, requirement):
    updated = deepcopy(manifest)
    owners = packages.owners(manifest)
    if package in manifest.get('manual_packages', []):
        raise ValueError('Pacote de gestão manual; preservar a receita e o responsável existentes')
    if group not in manifest['grupos'] or manifest['grupos'][group].get('manual'):
        raise ValueError('Escolher um grupo declarativo existente; grupos manuais não são promovidos pela UI')
    if package in owners and owners[package] != group:
        raise ValueError('Este pacote já tem outro grupo; a adoção não muda responsabilidades silenciosamente')
    if package not in owners:
        if package in manifest.get('sistema', []):
            raise ValueError('Pré-requisito da distribuição; uma nova gestão exige revisão específica')
        updated['grupos'][group]['pacotes'].append(package)
    updated.setdefault('requirements', {})[package] = requirement
    package_selection.validate_requirements(updated)
    return updated


class Applications:
    def __init__(self, service, *, observer=observe, scanner=scan_projection, after_installation=None, related_operation=None):
        if after_installation and related_operation:
            raise ValueError('Retomar intenção original e iniciar uma nova decisão são percursos distintos')
        self.service, self.observer, self.scanner = service, observer, scanner
        self.after_installation = after_installation
        self.related_operation = related_operation

    @property
    def installation_reference(self):
        return self.after_installation or self.related_operation

    def historical_context(self, package):
        if not self.related_operation:
            return None
        # The existing reader verifies root ownership, exact selection and UID;
        # this is historical evidence, never the missing private intention.
        record = self.service.package_operation(self.related_operation)
        if (record['package'] != package or record['profile'] != self.service.context.profile
                or record['status'] != 'applied' or record['verified'] is not True or record['requires_review']):
            raise ValueError('A nova decisão exige o registo aplicado/verificado deste pacote e perfil; operações incertas exigem revisão própria')
        return {key: record[key] for key in ('journal', 'operation_id', 'package', 'candidate', 'profile',
                                             'status', 'verified', 'token', 'updated')}

    def installation_proof(self, package):
        if not self.after_installation:
            return None
        context = self.service.context
        proof = completed_installation(Owner(os.getuid(), os.getgid(), context.home), self.after_installation)
        if (proof['record']['package'] != package or proof['context']['checkout'] != str(context.root)
                or proof['context']['profile'] != context.profile):
            raise ValueError('A prova de instalação pertence a outro pacote/checkout/perfil')
        return proof

    def evaluate(self, package, intent, group='apps', policy='follow-repositories', purpose=''):
        package_selection.name(package)
        if intent not in INTENTS or policy not in POLICIES:
            raise ValueError('Selecionar uma intenção e política de versão explícitas')
        root = self.service.context.root
        path = safe_path(root, MANIFEST)
        current = checked_text(path)
        manifest = json.loads(current)
        package_selection.validate_requirements(manifest)
        common = dict(schema=1, operation='adopt-global-rpm', package=package, intent=intent,
            captured_at=timestamp(), manager='packages', target=MANIFEST, execute=False,
            machine_changed=False, privileges='Utilizador; apenas proposta no Git',
            limitations=['A origem DNF é metadado atual; não identifica o instalador histórico.',
                'Esta operação não instala, remove, atualiza, reinicia serviços ou altera a máquina.',
                'A disponibilidade futura de versões nos repositórios não está garantida.'],
            recovery='Antes de versionar, rever e desfazer só este patch. Depois, reverter o commit focado. Instalações DNF exigem recuperação própria.')
        if intent != 'permanent':
            return dict(common, supported=False, token=None, diff='',
                reason='Dependências de projeto pertencem ao respetivo projeto; nenhum requisito global será criado.'
                    if intent == 'project' else
                    'Uma experiência não é um requisito permanente. A instalação experimental exige plano próprio; nada será acrescentado ao manifesto.')
        reference = resolve_revision(root, 'HEAD')
        approved = git_blob(root, reference, MANIFEST)
        indexed = index_entry(root, MANIFEST)
        if current != approved or git_read(root, 'cat-file', 'blob', indexed['object']) != approved:
            raise ValueError('O manifesto já tem propostas locais/staged; preservar e conciliar antes de adotar outra aplicação')
        approved_mode = git_read(root, 'ls-tree', reference, '--', MANIFEST).split()[0]
        if indexed['mode'] != approved_mode or ('100755' if path.stat().st_mode & 0o111 else '100644') != approved_mode:
            raise ValueError('O modo do manifesto mudou; rever antes de adotar')
        observed = self.observer(package)
        if observed.get('package') != package or observed.get('manager') != 'dnf-rpm' or not observed.get('installed'):
            raise ValueError('Adoção exige uma aplicação RPM instalada e identificada; instalação é um percurso separado')
        proof = self.installation_proof(package)
        related = self.historical_context(package)
        if proof and (observed['version'] != identity(proof['record']['candidate'])['evra']
                or (group, policy, purpose) != tuple(proof['context'][key] for key in ('group', 'version_policy', 'purpose'))):
            raise ValueError('A versão/intenção mudou após a instalação; rever antes de adotar outra proposta')
        requirement = dict(version_policy=policy, purpose=purpose)
        if policy == 'exact':
            requirement['evra'] = observed['version']
        updated = proposal(manifest, package, group, requirement)
        proposed = json.dumps(updated, indent=2, ensure_ascii=False) + '\n'
        self.scanner(MANIFEST, proposed)
        patch = ''.join(unified_diff(current.splitlines(True), proposed.splitlines(True),
            fromfile='aprovado/' + MANIFEST, tofile='proposta/' + MANIFEST))
        if len(patch) > MAX_REVIEW_CHARS:
            raise ValueError('Patch excede o limite de revisão integral; usar revisão manual')
        state = git_state(root)
        if not state['available'] or state['revision'] != reference:
            raise ValueError('Referência Git indisponível ou alterada durante a leitura')
        token = fingerprint(dict(root=str(root), reference=reference, before=current,
            mode=stat.S_IMODE(path.stat().st_mode), index=indexed, observation=observed,
            package=package, group=group, requirement=requirement,
            installation=proof['record']['token'] if proof else None, related_operation=related))
        return dict(common, supported=True, token=token, approved_revision=reference, observation=observed,
            related_operation=related, intention_basis='new-explicit-decision' if related else 'explicit-decision',
            group=group, requirement=requirement, proposed=proposed != current, diff=safe_text(patch, MAX_REVIEW_CHARS),
            source_state='proposed-checkout', versioning='pending',
            effects=['Declarar apenas ' + package + ' no grupo ' + group,
                     'Guardar intenção de versão separada das versões observadas em installed'],
            exclusions=['Índice Git e outros manifestos preservados', 'Sem aplicar o grupo nem instalar dependências'])

    def adopt(self, package, intent, group, policy, purpose, expected_token):
        if not expected_token:
            raise ValueError('Adoção exige o token do patch revisto')
        with home_transactions.locked(self.service.context.home):
            plan = self.evaluate(package, intent, group, policy, purpose)
            if not plan['supported'] or plan['token'] != expected_token:
                raise ValueError('Intenção, manifesto ou aplicação mudou; rever o plano antes de adotar')
            if not plan['proposed']:
                return dict(schema=1, status='unchanged', machine_changed=False, repository_changed=False,
                    message='O requisito já corresponde à intenção escolhida; nada foi alterado.')
            root = self.service.context.root
            path = safe_path(root, MANIFEST)
            manifest = json.loads(checked_text(path))
            proposed = json.dumps(proposal(manifest, package, group, plan['requirement']), indent=2, ensure_ascii=False) + '\n'
            def precondition(staged):
                if self.evaluate(package, intent, group, policy, purpose)['token'] != expected_token:
                    raise ValueError('O estado mudou antes da publicação; proposta concorrente preservada')
            try:
                manage.atomic_file(path, proposed.encode(), stat.S_IMODE(path.stat().st_mode), before_publish=precondition)
            finally:
                self.service.invalidate()
        return dict(schema=1, status='adopted', package=package, machine_changed=False, repository_changed=True,
            related_operation=plan['related_operation'], versioning='pending', paths=[MANIFEST],
            message=('Instalação anterior registada; nova decisão preparada no checkout. Registo Git pendente. '
                if plan['related_operation'] else 'Requisito preparado no checkout; registo Git pendente. ') +
                'A aplicação instalada e o índice não foram alterados.')

    def version_review(self, package):
        """Only a single-package delta; never sweep other manifest edits in."""
        from .versioning import prepare_paths
        package_selection.name(package)
        root = self.service.context.root
        reference = resolve_revision(root, 'HEAD')
        before = json.loads(git_blob(root, reference, MANIFEST))
        current = checked_text(safe_path(root, MANIFEST))
        after = json.loads(current)
        requirement = package_selection.validate_requirements(after).get(package)
        group = packages.owners(after).get(package)
        if not requirement or not group or proposal(before, package, group, requirement) != after:
            raise ValueError('O manifesto contém mudanças além desta aplicação; preservar e conciliar antes do commit focado')
        result = prepare_paths(root, 'package:' + package, [MANIFEST], self.scanner)
        if (result['approved_revision'] != reference
                or result['commit_files'][0]['sha256'] != hashlib.sha256(current.encode()).hexdigest()):
            raise ValueError('O manifesto mudou durante a revisão; comparar novamente')
        result['scope'] = 'Uma aplicação global; manifesto integral revisto, sem outras mudanças incluídas.'
        return result

    def commit(self, package, token, message, acknowledge_index=False):
        from .native_versioning import commit_plan
        proof = self.installation_proof(package)
        related = self.historical_context(package)
        try:
            return commit_plan(self.service.context.root, self.version_review(package), token, message,
                refresh=lambda: self.version_review(package), scanner=self.scanner,
                acknowledge_index=acknowledge_index, machine_changed=bool(proof or related))
        finally:
            self.service.invalidate()
