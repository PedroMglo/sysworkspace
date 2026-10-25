"""Global application intent and exact native preparation, shared CLI/TUI API."""
import hashlib
import json
import os
from pathlib import Path

import packages
from ..package_preparation import Preparation, Request
from ..package_review import Owner, engine_fingerprint, job_directory, load_inputs, private_json, review as review_execution
from ..package_selection import validate_requirements
from ..package_transactions import identity
from ..paths import safe_path
from .applications import INTENTS, MANIFEST, POLICIES, proposal
from .model import timestamp
from .operations import checked_text, git_blob, resolve_revision
from .versioning import index_entry
from .read_service import git_read


def plan_text(data):
    if not data.get('supported', True):
        return data['reason']
    if data['status'] != 'prepared':
        return data.get('reason') or 'Preparação não concluída; nenhum pacote foi instalado.'
    plan = data['native']
    lines = ['Plano DNF avaliado · nenhum pacote instalado',
        'Aplicação: ' + plan['request']['candidate'], 'Origem escolhida: ' + plan['request']['repository'],
        'Checkout: ' + data['checkout'] + ' · referência Git ' + data['approved_revision'][:12],
        'Intenção: ' + ('requisito permanente' if data['intent'] == 'permanent' else 'experiência sem requisito Git'),
        'Área privada: ' + plan['preparation_directory'],
        'RPM preparados: ' + str(len(plan['inspection']['artifacts'])) + ' · ' + str(plan['inspection']['download_bytes']) + ' bytes',
        'Efeitos resolvidos:']
    actions = {'Install': 'Instalar', 'Upgrade': 'Atualizar', 'Replaced': 'Substituir versão anterior',
               'Downgrade': 'Recuar versão', 'Reinstall': 'Reinstalar'}
    for row in plan['inspection']['rows']:
        lines.append('  ' + actions[row['action']] + ': ' + row['nevra'] + ' · ' + row['repository'] + ' · ' + row['reason'])
    lines.extend(['Exclusões: ' + '; '.join(plan['exclusions']),
        'Privilégios: preparação sem sudo; futura execução DNF como root.',
        'Pré-requisitos da execução: estado RPM e fontes inalterados; assinaturas confiáveis; nenhuma atualização offline pendente.',
        'Riscos: RPM podem executar scriptlets e ativar integrações do sistema.',
        'Recuperação: ' + plan['recovery'],
        'Registo Git: nenhum requisito foi publicado ou versionado.',
        'A execução exige rever as condições atuais e confirmar separadamente.'])
    return '\n'.join(lines)


def execution_text(data):
    lines = ['Revisão de execução · ' + ('pronta para confirmação' if data['ready'] else 'bloqueada; nada será instalado'),
        'Leitura: ' + data.get('captured_at', 'revalidada nesta chamada'),
        'Plataforma compatível: ' + ('sim' if data['platform_compatible'] else 'não'),
        'Base RPM igual à preparação: ' + ('sim' if data['rpm_unchanged'] else 'não'),
        'Atualização offline: ' + data['offline']['status'],
        'Pacotes/ações críticos que exigem confirmação específica:']
    lines.extend('  ' + row['package'] + ' · ' + row['action'] + ' · ' + row['reason'] for row in data['critical'])
    if not data['critical']:
        lines.append('  Nenhum conhecido neste âmbito; RPM podem executar scriptlets e ativar integrações.')
    lines.extend(['Antes de instalar: autenticação nativa e nova validação das fontes, artefactos e estado sob lock.',
        'Se houver impacto crítico, rever o procedimento do domínio e preparar backup, teste e recuperação aplicáveis antes de confirmar.',
        'Recuperação: registo RPM e histórico DNF; sem rollback universal ou remoções automáticas.',
        'Token de execução: ' + data['token']])
    return '\n'.join(lines)


class Installation:
    def __init__(self, service, *, preparation=None):
        self.service = service
        self.preparation = preparation or Preparation(service.context.home)

    @staticmethod
    def intent(intent):
        if intent not in INTENTS:
            raise ValueError('Escolher experiência, requisito permanente ou dependência de projeto')
        if intent == 'project':
            return dict(schema=1, supported=False, status='external', execute=False, machine_changed=False,
                reason='A dependência pertence ao projeto; não consultar ambientes nem instalar globalmente por este percurso.')
        return None

    def candidates(self, package, repository, intent, download_metadata=False):
        if external := self.intent(intent):
            return external
        # Protected recipes must not be replaced by a generic repository lookup.
        manifest = json.loads(checked_text(safe_path(self.service.context.root, MANIFEST)))
        if package in manifest.get('manual_packages', []):
            raise ValueError('Aplicação de gestão manual; usar a receita e o responsável existentes')
        return self.preparation.candidates(package, repository, download_metadata=download_metadata)

    def repositories(self, intent):
        return self.intent(intent) or self.preparation.repositories()

    def review_execution(self, directory):
        owner = Owner(os.getuid(), os.getgid(), self.service.context.home)
        directory = job_directory(owner, Path(directory))
        _, context = load_inputs(owner, directory)
        if context['checkout'] != str(self.service.context.root) or context['profile'] != self.service.context.profile:
            raise ValueError('A preparação pertence a outro checkout/perfil; abrir a versão correta')
        return dict(review_execution(owner, directory), captured_at=timestamp())

    def execute(self, directory, token, acknowledge_critical=False):
        owner = Owner(os.getuid(), os.getgid(), self.service.context.home)
        directory = job_directory(owner, Path(directory))
        envelope = private_json(owner, directory, 'execution.json')
        if envelope.get('token') != token:
            raise ValueError('A revisão mudou; avaliar e confirmar de novo')
        _, context = load_inputs(owner, directory)
        if context['checkout'] != str(self.service.context.root) or context['profile'] != self.service.context.profile:
            raise ValueError('Selecionar o checkout/perfil que preparou esta instalação')
        if envelope['critical'] and not acknowledge_critical:
            raise ValueError('Confirmar especificamente os pacotes críticos apresentados')
        # This explicit operation alone invokes native authentication. Root
        # revalidates all evidence after authentication and under its lock.
        try:
            return packages.apply_prepared(directory, token, acknowledge_critical)
        finally:
            self.service.invalidate_observations()

    def adoption_context(self, outcome):
        from ..package_execution import completed_installation
        owner = Owner(os.getuid(), os.getgid(), self.service.context.home)
        proof = completed_installation(owner, outcome['journal'])
        if proof['context']['checkout'] != str(self.service.context.root):
            raise ValueError('Abrir o checkout da instalação para continuar a adoção')
        return dict(proof, journal=outcome['journal'])

    def prepare(self, package, repository, candidate, intent, *, group='apps', policy='follow-repositories',
                purpose='', download=False):
        if external := self.intent(intent):
            return external
        if policy not in POLICIES:
            raise ValueError('Escolher política de versão explícita')
        root = self.service.context.root
        current = checked_text(safe_path(root, MANIFEST))
        manifest = json.loads(current)
        validate_requirements(manifest)
        selected = identity(candidate)
        request = Request(package, repository, candidate, tuple(manifest.get('manual_packages', [])))
        request.validate()
        reference = resolve_revision(root, 'HEAD')
        engine_hash = engine_fingerprint()
        approved = git_blob(root, reference, MANIFEST)
        indexed = index_entry(root, MANIFEST)
        if intent == 'permanent':
            # Validate the future requirement without promoting an observation or
            # writing it before installation and the separate adoption review.
            requirement = dict(version_policy=policy, purpose=purpose)
            if policy == 'exact':
                requirement['evra'] = selected['evra']
            proposal(manifest, package, group, requirement)
            if current != approved or git_read(root, 'cat-file', 'blob', indexed['object']) != approved:
                raise ValueError('Há propostas no manifesto; preservar e conciliar antes de preparar um requisito permanente')
        native = self.preparation.prepare(request, download=download)
        if native['status'] == 'prepared':
            context = dict(schema=1, checkout=str(root), revision=reference,
                package_manifest_sha256=hashlib.sha256(current.encode()).hexdigest(),
                package_index=indexed, profile=self.service.context.profile,
                engine_sha256=engine_hash,
                intent=intent, group=group if intent == 'permanent' else None,
                version_policy=policy if intent == 'permanent' else None,
                purpose=purpose if intent == 'permanent' else None)
            self.preparation.save_context(native['preparation_directory'], context)
        return dict(schema=1, supported=True, status=native['status'], operation='prepare-global-installation',
            execute=False, captured_at=timestamp(), intent=intent, group=group if intent == 'permanent' else None,
            version_policy=policy if intent == 'permanent' else None, purpose=purpose if intent == 'permanent' else None,
            package=package, native=native, reason=native.get('reason'),
            checkout=str(root), approved_revision=reference, source_sha256=hashlib.sha256(current.encode()).hexdigest(),
            machine_changed=False, repository_changed=False, versioning='not-prepared',
            execution_supported=True, execution_requires_review=True)
