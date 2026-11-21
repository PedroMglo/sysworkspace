"""Review/confirm adapter for private metadata, not native identity operations."""
import json

from ..experience.model import safe_text
from ..experience.operations import scan_projection
from .model import digest, timestamp
from .presentation import REASON_LABELS, RESULT_LABELS, STAGE_LABELS, TYPE_LABELS

FIELDS = {'id': 'Identificador', 'type': 'Tipo', 'purpose': 'Finalidade', 'owner': 'Responsável lógico',
          'provider': 'Fornecedor', 'fingerprint': 'Fingerprint público', 'state': 'Estado declarado',
          'reviewed_at': 'Data de revisão', 'rotation': 'Política de rotação',
          'dependencies': 'Dependências declaradas', 'destinations': 'Destinos declarados'}


def describe(value):
    if value is None:
        return 'não declarado'
    if isinstance(value, list):
        return '\n'.join(value) if value else 'nenhum declarado'
    return str(value)


def changes(before, after):
    lines = []
    for identifier in sorted(set(before) | set(after)):
        old, new = before.get(identifier, {}), after.get(identifier, {})
        if old == new:
            continue
        lines.append(identifier + (' · acrescentar' if not old else ' · retirar dos metadados' if not new else ' · editar'))
        for field, title in FIELDS.items():
            if old.get(field) != new.get(field):
                previous, proposed = old.get(field), new.get(field)
                if field == 'type':
                    previous, proposed = TYPE_LABELS.get(previous), TYPE_LABELS.get(proposed)
                if not old:
                    lines.append(title + ': ' + describe(proposed))
                elif not new:
                    lines.append(title + ' anterior: ' + describe(previous))
                else:
                    lines.extend((title, 'Anterior: ' + describe(previous), 'Proposto: ' + describe(proposed)))
        lines.append('')
    return lines


class MetadataOperations:
    def __init__(self, registry, *, scanner=scan_projection):
        self.registry = registry
        self.scanner = scanner

    def prepare(self, request, expected_digest):
        before = self.registry.read()
        if before['digest'] != expected_digest:
            raise ValueError('Os metadados mudaram desde a seleção; voltar e atualizar o registo')
        proposal = self.registry.preview(request)
        if proposal['previous_digest'] != expected_digest:
            raise ValueError('O histórico mudou durante a preparação; selecionar novamente')
        # Before presenting user-entered fields, use the same pinned scanner as CLI.
        self.scanner('security-metadata.json', json.dumps(proposal['state'], ensure_ascii=False))
        lines = ['Autoridade privada: ' + proposal['authority'],
                 'Base: revisão ' + str(before['revision']),
                 'Efeito: guardar só metadados locais; não publicar no Git nem alterar credenciais.',
                 'Recuperação: revisões anteriores preservadas; provas nunca são recuadas.']
        action = request['action']
        if action in ('identity', 'restore-metadata'):
            lines.extend(changes(before['state']['credentials'], proposal['state']['credentials']))
            if action == 'restore-metadata':
                lines.append('Repor os metadados da revisão ' + str(request['revision']) + '; todos os planos/provas atuais são conservados.')
        elif action == 'rotation':
            lines.extend(('Preparar plano privado para: ' + request['credential_id'],
                          'Motivo: ' + REASON_LABELS[request['reason']], 'Nova referência: ' + describe(request['reference']),
                          'Criar, distribuir, validar e revogar credenciais: execução não suportada.'))
        elif action == 'evidence':
            event = request['evidence']
            lines.extend(('Plano selecionado: ' + request['operation_id'],
                          'Etapa: ' + STAGE_LABELS[event['stage']], 'Destino: ' + describe(event['destination']),
                          'Resultado declarado: ' + RESULT_LABELS[event['result']], 'Prova privada: ' + event['proof_reference'],
                          'SHA-256 declarado: ' + event['proof_sha256'],
                          'O ficheiro da prova não é aberto. Declaração humana; não comprova execução ou concede autorização.'))
        if not proposal['changed']:
            lines.append('Sem diferenças; não será criada outra revisão.')
        text = '\n'.join(lines)
        if len(text) > 180000:
            raise ValueError('Plano demasiado extenso para esta vista; rever a seleção pela CLI com saída privada')
        return dict(proposal=proposal, summary=safe_text(text, limit=180000),
                    captured_at=timestamp(), native_execution=False)

    def execute(self, prepared, acknowledge):
        if acknowledge is not True:
            raise ValueError('Confirmar especificamente a gravação privada destes metadados')
        proposal = prepared['proposal']
        original = {key: value for key, value in proposal.items() if key != 'token'}
        if proposal['token'] != digest(original):
            raise ValueError('A proposta foi alterada; rever novamente')
        result = self.registry.record(proposal['request'], proposal['token'], scanner=self.scanner)
        if result['state'] != proposal['state']:
            raise ValueError('A publicação não corresponde ao plano; consultar as revisões antes de repetir')
        return dict(status='recorded' if proposal['changed'] else 'unchanged',
                    revision=result['revision'], authority=result['authority'],
                    verified_metadata=True, verified_at=timestamp(), native_execution=False,
                    credentials_changed=False, publication='private-only')
