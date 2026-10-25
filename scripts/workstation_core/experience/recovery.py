"""Explicit journal selection and evaluated recovery, never 'undo latest'."""
from pathlib import Path

import manage
from .. import home_transactions as tx
from .model import timestamp
from .operations import PlannedHomeAPI, fingerprint


class HomeRecovery:
    def __init__(self, service):
        self.service = service
        self.context = service.context

    def evaluate(self, backup, action):
        if action not in ('rollback', 'recover'):
            raise ValueError('Escolher desfazer transação ou recuperar interrupção')
        if not backup:
            raise ValueError('Escolher uma operação explicitamente; nunca a última por omissão')
        path = Path(backup)
        if not path.is_absolute() or str(path) != backup or '..' in path.parts:
            raise ValueError('Escolher o backup exato apresentado no histórico')
        self.service.initialize()
        resources = {r['id']: r for r in self.service.factory(self.context.root)['resources']}
        rows = tx.history(self.context.home, details=True)
        row = next((r for r in rows if r['backup'] == backup), None)
        if row is None or row['status'] in ('unknown', 'external-or-missing-uninspected'):
            raise ValueError('Operação não pertence ao histórico legível; preservar e usar o procedimento manual')
        data = tx.load(self.context.home, path)
        preview = tx.preview(manage, self.context.home, path, False, action)
        if preview.get('legacy_review_required'):
            raise ValueError('Journal legado exige revisão explícita de propriedade na CLI de recuperação')
        current = [tx.observed_inode(manage, self.context.home, r) for r in data['records']]
        targets = [r['target'] for r in preview['records']]
        if any(resources.get('home:' + target, {}).get('guided_write_hold') for target in targets):
            raise ValueError('A transação inclui inputs com escrita guiada suspensa. Não reduzir ou ampliar o journal; rever o procedimento específico sem alterar os alvos.')
        critical = any(resources.get('home:' + target, {}).get('domain') not in
                       ('desktop', 'automation', 'development') for target in targets)
        token = fingerprint(dict(checkout=str(self.context.root), home=str(self.context.home),
                                 backup=backup, action=action, journal=data, current=current,
                                 policies=[{key: resources.get('home:' + target, {}).get(key) for key in
                                            ('domain', 'manager', 'guided_write_hold')} for target in targets]))
        return dict(schema=1, operation=action, evaluated=True, captured_at=timestamp(), token=token,
            resource='transaction:' + path.name, target=', '.join(targets) or 'Nenhum alvo elegível',
            targets=targets, manager='manage', layer='home', profile=data.get('profile'),
            target_home=str(self.context.home), checkout=str(self.context.root), backup=backup,
            approved_revision=None, source_state='recorded-transaction', source=backup,
            proposed_source=None, changed=bool(targets), critical=critical,
            diff='\n'.join(r['target'] + ': ' + r['action'] for r in preview['records']),
            privileges='Conta atual; sem sudo',
            effects=['Só os alvos elegíveis da transação escolhida, sem --force', 'Sem recarregar serviços ou aplicações'],
            exclusions=['Restantes transações/alvos, pacotes, discos, workloads, /etc e estado de execução'],
            prerequisites=['Backup íntegro e preflight de conflitos passou nesta leitura',
                           'Journal e destinos ainda iguais ao plano; revalidar sob o lock antes de escrever'],
            recovery='Journals e backups originais preservados; interrupções continuam pelo gestor HOME',
            limitations=preview.get('limitations', []) + ['Não é restauro universal nem reaplicação de um commit Git'],
            updated=data.get('updated'), status=data['status'], coverage=preview.get('metadata_scope'))

    def execute(self, backup, action, expected_token, acknowledge_critical=False):
        plan = self.evaluate(backup, action)
        if plan['token'] != expected_token:
            raise ValueError('Plano de recuperação invalidado; rever a operação selecionada')
        if plan['critical'] and not acknowledge_critical:
            raise ValueError('Confirmar especificamente os alvos críticos desta recuperação')

        def validate():
            if self.evaluate(backup, action)['token'] != expected_token:
                raise ValueError('Recuperação invalidada antes da escrita; preservar alterações concorrentes')

        adapter = PlannedHomeAPI((), validate)
        try:
            if action == 'rollback':
                tx.rollback(adapter, self.context.home, Path(backup), precondition=validate)
            else:
                tx.recover(adapter, self.context.home, Path(backup), precondition=validate)
        finally:
            self.service.invalidate_observations()
        data = tx.load(self.context.home, Path(backup))
        verified = data['status'] in tx.TERMINAL or not tx.unfinished(data)
        return dict(schema=1, operation=action, resource=plan['resource'], status=data['status'],
                    verified=verified, machine_changed=plan['changed'], repository_changed=False,
                    backup=backup, approved_revision=None, source=None, versioning='recorded-transaction',
                    recovery=plan['recovery'], captured_at=timestamp(),
                    message='Recuperação da operação escolhida verificada; journals preservados.' if verified else
                            'Resultado precisa de revisão; conservar backup e journal.')
