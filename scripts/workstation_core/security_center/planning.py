"""Rotation plans only. No native enrollment, distribution or revocation executor."""
import os
from pathlib import Path

from .model import STAGES, TYPES, digest, timestamp

PROCEDURES = {
    'ssh': 'Rever algoritmo, fornecedor e consumidores; uma chave pública sem SK não prova uma chave privada exportável no disco. Preparar migração FIDO2 só com compatibilidade e recuperação confirmadas.',
    'ssh-fido2': 'Nova credencial física; distribuir a chave pública, testar destino por destino e conservar acesso antigo/recuperação.',
    'openpgp': 'Rever chave principal/subchaves, certificados de revogação privados e consumidores; operar pelo GnuPG nativo após aprovação.',
    'piv': 'Rever slot, certificado, cadeia de confiança e consumidores; não resetar PIV ou substituir chaves automaticamente.',
    'tls': 'Rever emissor, SANs, validade e consumidores; renovar pelo fornecedor e testar cadeia antes de retirar o certificado antigo.',
    'api-token': 'Rever capacidades do fornecedor. Sem API suportada, distribuição/validação/revogação são procedimentos assistidos.',
    'service-password': 'Rever todos os consumidores e recuperação. Serviços automáticos não devem depender de presença humana na YubiKey.',
}


def rotation_plan(kind, reason, *, reference=None, recovery_confirmed=False, hardware=None, algorithm='ed25519-sk'):
    if kind not in TYPES or reason not in ('review', 'loss', 'compromise', 'access-removal', 'renewal'):
        raise ValueError('Tipo ou motivo de planeamento desconhecido')
    if algorithm not in ('ed25519-sk', 'ecdsa-sk') or (kind != 'ssh-fido2' and
            (reference is not None or algorithm != 'ed25519-sk')):
        raise ValueError('Referência/algoritmo são opções explícitas de SSH FIDO2')
    blockers = []
    commands = []
    if not recovery_confirmed:
        blockers.append('Rever e confirmar uma via de recuperação independente antes de qualquer revogação.')
    if kind == 'ssh-fido2':
        if reference is None:
            blockers.append('Escolher o novo ficheiro de referência sem substituir uma identidade existente.')
        else:
            reference = Path(reference).absolute()
            if os.path.lexists(reference) or os.path.lexists(str(reference) + '.pub'):
                blockers.append('O destino já existe; preservar a chave/referência atual.')
            elif any(parent.is_symlink() for parent in reference.parents):
                blockers.append('O destino atravessa um symlink; requer revisão separada.')
            elif not hardware or hardware.get(('ed25519' if algorithm == 'ed25519-sk' else 'ecdsa') + '_resident_uv') is not True:
                blockers.append('Capacidades ' + algorithm + '/resident/UV ainda não confirmadas para a chave selecionada; não escolher fallback silencioso.')
            else:
                commands.append(dict(executed=False, requires_explicit_confirmation=True,
                    argv=['ssh-keygen', '-t', algorithm, '-O', 'resident', '-O', 'verify-required', '-f', str(reference)]))
    stages = [dict(stage=stage, status='planned' if stage in ('discover', 'assess', 'plan') else 'blocked',
                   execution_supported=False) for stage in STAGES]
    data = dict(schema=1, kind=kind, reason=reason, captured_at=timestamp(), operation='credential-rotation-plan',
                execution_supported=False, machine_changed=False, stages=stages, blockers=blockers,
                ssh_algorithm=algorithm if kind == 'ssh-fido2' else None,
                procedure=PROCEDURES[kind], commands=commands,
                recovery=dict(confirmed_by_user=bool(recovery_confirmed), automatic_rollback=False,
                    instruction='Conservar identidades antigas até validar a nova e uma via independente. FIDO2 não permite clonar a chave privada.'),
                limits=['Plano não é prova de execução, compatibilidade remota ou recuperação testada.',
                        'UV exige verificação do utilizador, por exemplo PIN; presença/toque é uma propriedade distinta.',
                        'Não há expiração universal nem revogação automática. PINs/passwords são tratados apenas por frontends nativos.'])
    data['token'] = digest(data)
    return data
