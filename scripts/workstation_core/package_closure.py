"""Explicit human disposition of one uncertain native operation, never RPM undo.

Fresh public evidence is reviewed without privilege. Only the root entrypoint
writes records, under the existing lock and native DNF/RPM exclusion. Each
attempt keeps its own metadata snapshots; incomplete finalization can be reviewed
again without deleting a marker or repeating an installation.
"""
import json
from pathlib import Path
import re
import subprocess

from . import package_native_locks
from .package_execution import durable, timestamp
from .package_records import ACTIVE, marker, read as read_record, selected, trusted
from .package_review import engine_fingerprint
from .package_selection import name
from .package_transactions import digest, identity, records_state, regular_bytes, rpm_records, unique_object

DECISION = 'accept-current-state-after-manual-review'
FINALIZE = 'finish-verified-applied-record'
HASH = re.compile('[0-9a-f]{64}')


def optional_record(path, *, root):
    try:
        trusted(root, path)
    except FileNotFoundError:
        return None
    return json.loads(regular_bytes(path.parent, path.name, limit=65536), object_pairs_hook=unique_object)


def pending_record(path, uid, *, root):
    value = optional_record(path.parent / 'review-pending.json', root=root)
    if value is not None and (not isinstance(value, dict) or set(value) != {'schema', 'token', 'status', 'user_uid'}
            or type(value['schema']) is not int or value['schema'] != 1
            or type(value['user_uid']) is not int or value['user_uid'] != uid or value['status'] not in ('prepared', 'complete')
            or not isinstance(value['token'], str) or not HASH.fullmatch(value['token'])):
        raise ValueError('Metadados de revisão incompleta inválidos; preservar os registos')
    return value


def state(value):
    if (not isinstance(value, dict) or set(value) != {'sha256', 'count'}
            or not isinstance(value['sha256'], str) or not HASH.fullmatch(value['sha256'])
            or type(value['count']) is not int or value['count'] < 0):
        raise ValueError('Inventário RPM do registo inválido')
    return value


def review(path, uid, *, root=Path('/'), run=subprocess.run):
    path = selected(root, path)
    record = read_record(path, uid, root=root)
    package = name(record.get('package'))
    candidate = identity(record.get('candidate'))
    if candidate['name'] != package:
        raise ValueError('A identidade do registo RPM é contraditória')
    locks = package_native_locks.validate(record.get('native_locks'))
    pending = pending_record(path, uid, root=root)
    active = marker(root)
    critical = record.get('critical')
    if not isinstance(critical, list) or len(critical) > 512:
        raise ValueError('Âmbito crítico do registo inválido')
    risks = []
    for row in critical:
        if (not isinstance(row, dict) or row.get('action') not in ('Install', 'Upgrade', 'Downgrade', 'Reinstall', 'Replaced')
                or row.get('domain') not in ('networking', 'security', 'hardware', 'storage', 'system', 'services',
                                             'packages', 'desktop', 'development', 'automation', 'containers')):
            raise ValueError('Âmbito crítico do registo inválido')
        risks.append(dict(package=name(row.get('package')), action=row['action'], domain=row['domain']))
    current = records_state(rpm_records(run=run, root=root))
    incomplete = record['status'] == 'reviewed' and pending and pending['status'] == 'prepared'
    finishing = (record['status'] == 'applied' and record.get('verified') is True
        and type(record.get('native_returncode')) is int and record['native_returncode'] == 0
        and current == state(record.get('after')) == record['expected_after']
        and (bool(active and active['operation_id'] == record['operation_id'] and active['status'] in ('running', 'needs-review'))
             or bool(pending and pending['status'] == 'prepared' and record.get('review', {}).get('decision') == FINALIZE)))
    supported = record['status'] in ('running', 'needs-review') or bool(incomplete) or finishing
    evidence = dict(schema=1, operation='review-native-rpm-record', journal=str(path),
        operation_id=record['operation_id'], user_uid=uid, journal_sha256=digest(record),
        marker=active, pending_review=pending, current_rpm=current, native_locks=locks,
        engine_sha256=engine_fingerprint(), decision=FINALIZE if finishing else DECISION)
    return dict(evidence, token=digest(evidence), evaluated=True, execute=False, supported=supported,
        status=record['status'], package=package, candidate=candidate['nevra'],
        critical=risks, recorded_before=state(record.get('before')), recorded_expected=state(record.get('expected_after')),
        matches_before=current == record['before'], matches_expected=current == record['expected_after'],
        action='finish-applied-record' if finishing else 'finish-review-record' if incomplete else 'accept-current-state',
        reason=(('Finalização não comprovada neste estado RPM; preservar os registos e rever manualmente sem repetir DNF.'
                 if record['status'] == 'applied' and active and active['operation_id'] == record['operation_id']
                 and active['status'] in ('running', 'needs-review') else
                 'Revisão já encerrada ou operação concluída; não há novo encerramento a aplicar') if not supported else None),
        affects_active_marker=bool(active and active['operation_id'] == record['operation_id']),
        machine_changed=False, automatic_rollback=False,
        privileges='Consulta sem sudo. Confirmação explícita e autenticação nativa para escrever só os registos.',
        prerequisites=['O processo nativo tem de ter terminado: exclusão DNF/RPM verificada no lado root.',
                       'Se o motor DNF/RPM foi atualizado, o contrato anterior exige confirmação manual; não adivinhar locks antigos.',
                       'Rever manualmente os serviços, configurações e dados afetados; o inventário RPM não os valida.'],
        effects=['Arquivar metadados anteriores e inventário RPM desta revisão, sem backup de dados de aplicações.',
                 'Conservar o resultado aplicado já verificado; finalizar só os registos.' if finishing else
                 'Registar a decisão humana sem declarar instalação verificada ou rollback.',
                 'Libertar apenas o marcador desta operação, se ainda for o selecionado; preservar outro marcador.'],
        exclusions=['Sem instalar/remover/repetir RPM, executar scriptlets, reiniciar serviços ou alterar fontes/índice Git.'],
        recovery='Snapshots de metadados e recibos de cada tentativa são preservados; uma finalização parcial pode ser revista novamente. Não desfaz dados/scriptlets.')


def once(api, root, path, value, mode):
    try:
        trusted(root, path)
    except FileNotFoundError:
        durable(api, path, value, mode)
    else:
        existing = json.loads(regular_bytes(path.parent, path.name), object_pairs_hook=unique_object)
        if existing != value:
            raise ValueError('Já existe outra prova nesta tentativa; conservar snapshots e rever novamente')


def outcome(path, token, *, unchanged=False):
    return dict(schema=1, operation='review-native-rpm-record', status='already-reviewed' if unchanged else 'reviewed',
        journal=str(path), token=token, machine_changed=False, operation_records_changed=not unchanged,
        record_verified=True, verified=False, automatic_rollback=False,
        message='Revisão humana já registada; nada foi repetido.' if unchanged else
                'Revisão humana registada; só os metadados foram alterados. O estado da aplicação não foi certificado nem revertido.',
        recovery='Consultar os recibos/snapshots desta operação. Dados, scriptlets e versões exigem os seus procedimentos próprios.')


def close(api, env, owner, path, token, acknowledge_review=False, acknowledge_critical=False, *, run=subprocess.run,
          native_locked=package_native_locks.locked):
    if not isinstance(token, str) or not HASH.fullmatch(token) or acknowledge_review is not True:
        raise ValueError('Encerrar exige token e confirmação explícita da revisão manual dos efeitos')
    path = selected(env.root, path)
    with api.locked(env):
        record = read_record(path, owner.uid, root=env.root)
        pending = pending_record(path, owner.uid, root=env.root)
        active = marker(env.root)
        if (record['status'] in ('reviewed', 'applied') and pending and pending['status'] == 'complete'
                and pending['token'] == token and record.get('review', {}).get('token') == token
                and (record['status'] != 'applied' or not active
                     or active['operation_id'] != record['operation_id'] or active['status'] == 'applied')):
            directory = path.parent / 'reviews'
            receipt = optional_record(directory / (token + '.json'), root=env.root)
            trusted(env.root, directory / (token + '-before.json'))
            trusted(env.root, directory / (token + '-rpm.json'))
            prior = json.loads(regular_bytes(directory, token + '-before.json'), object_pairs_hook=unique_object)
            inventory = json.loads(regular_bytes(directory, token + '-rpm.json'), object_pairs_hook=unique_object)
            if (not isinstance(receipt, dict) or receipt.get('status') != 'complete' or receipt.get('token') != token
                    or receipt.get('user_uid') != owner.uid or receipt.get('operation_id') != record['operation_id']
                    or receipt.get('journal_sha256') != digest(prior) or not isinstance(inventory, list)
                    or receipt.get('current_rpm') != records_state(inventory)
                    or record['review'].get('current_rpm') != receipt['current_rpm']):
                raise ValueError('A prova da revisão está incompleta; preservar os registos, sem alegar verificação')
            return outcome(path, token, unchanged=True)
        locks = package_native_locks.validate(record.get('native_locks'))
        with native_locked(env.root, locks):
            plan = review(path, owner.uid, root=env.root, run=run)
            if not plan['supported'] or plan['token'] != token:
                raise ValueError('Registo, marcador, código ou estado RPM mudou; rever e confirmar novamente')
            if plan['critical'] and acknowledge_critical is not True:
                raise ValueError('Confirmar especificamente os efeitos críticos desta operação antes de encerrar')
            before = read_record(path, owner.uid, root=env.root)
            current = rpm_records(run=run, root=env.root)
            if digest(before) != plan['journal_sha256'] or records_state(current) != plan['current_rpm']:
                raise ValueError('O estado mudou antes do registo da revisão; nada novo foi encerrado')
            directory = path.parent / 'reviews'
            api.no_symlink_parents(directory, include_self=True)
            directory.mkdir(mode=0o755, exist_ok=True)
            trusted(env.root, directory, directory=True)
            receipt = dict(schema=1, kind='native-rpm-review', token=token, user_uid=owner.uid,
                operation_id=record['operation_id'], decision=plan['decision'], journal_sha256=plan['journal_sha256'],
                current_rpm=plan['current_rpm'], critical_acknowledged=bool(acknowledge_critical),
                native_locks=locks, previous_review=pending, status='prepared', updated=timestamp())
            once(api, env.root, directory / (token + '-before.json'), before, 0o600)
            once(api, env.root, directory / (token + '-rpm.json'), current, 0o600)
            durable(api, directory / (token + '.json'), receipt)
            pointer = dict(schema=1, token=token, status='prepared', user_uid=owner.uid)
            durable(api, path.parent / 'review-pending.json', pointer)
            record.update(status='applied' if plan['decision'] == FINALIZE else 'reviewed', updated=timestamp(),
                review=dict(token=token, decision=plan['decision'], user_uid=owner.uid, current_rpm=plan['current_rpm'],
                            original_status=before.get('review', {}).get('original_status', before['status'])))
            durable(api, path, record)
            if plan['affects_active_marker']:
                durable(api, env.p(ACTIVE), dict(operation_id=record['operation_id'], status=record['status']))
            receipt.update(status='complete', updated=timestamp())
            durable(api, directory / (token + '.json'), receipt)
            pointer['status'] = 'complete'
            durable(api, path.parent / 'review-pending.json', pointer)
            return outcome(path, token)
