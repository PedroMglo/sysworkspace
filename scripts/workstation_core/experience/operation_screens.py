"""Reviewed HOME writes; reading may cancel, an active transaction may not."""
import asyncio

from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Checkbox, Collapsible, Footer, Header, Input, Static

from .cli import plan_text
from .model import ACTION_LABELS, RESULTS, SOURCE_STATES, safe_text
from .operations import HomeOperations
from .tui import TaskScreen, block, literal

LABELS = ACTION_LABELS


class HomePlanScreen(TaskScreen):
    def __init__(self, resource, action):
        super().__init__()
        self.resource = resource
        self.action = action
        self.plan = None
        self.writing = False
        self.operations = None
        self.requested_reference = None
        self.last_result = None

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id='body'):
            yield block(LABELS[self.action], classes='heading')
            yield block(self.resource)
            if self.action == 'restore-approved':
                yield Input('HEAD', placeholder='Commit/tag exato a repor', id='reference')
            yield block('A avaliar alvo, campos suportados, precondições e recuperação…', id='reading')
            yield block('', id='plan-summary')
            with Collapsible(title='Diferenças, exclusões e pré-requisitos', id='plan-details'):
                yield block('', id='plan-detail')
            yield Checkbox('Confirmo especificamente o risco deste alvo crítico', id='critical', value=False)
            with Horizontal(classes='actions'):
                yield Button('Confirmar este plano', id='execute', variant='warning', disabled=True)
                yield Button('Avaliar novamente', id='evaluate')
            with Horizontal(classes='actions'):
                yield Button('Voltar sem aplicar', id='back')
                yield Button('Copiar plano', id='copy')
            yield Button('Rever registo Git da fonte', id='version-review', disabled=not self.resource.startswith('home:'))
            yield block('Não cria commits, não faz push e não recarrega a sessão. A execução pode criar um backup HOME.')
        yield Footer()

    def on_mount(self):
        self.operations = self.create_operations()
        self.load()

    def create_operations(self):
        return HomeOperations(self.app.service)

    def evaluate_request(self, reference):
        return self.operations.evaluate(self.resource, self.action, reference).public

    def execute_request(self, plan, acknowledge):
        reference = plan['approved_revision'] if self.action == 'restore-approved' else 'HEAD'
        return self.operations.execute(self.resource, self.action, plan['token'], reference, acknowledge)

    def reference(self):
        return self.query_one('#reference', Input).value if self.action == 'restore-approved' else 'HEAD'

    def load(self):
        self.plan = None
        self.query_one('#execute', Button).disabled = True
        reference = self.reference()
        self.requested_reference = reference
        def evaluate():
            try:
                return self.evaluate_request(reference)
            except (OSError, ValueError) as error:
                return dict(error=safe_text(error))
        self.begin(evaluate, self.loaded)

    def loaded(self, plan):
        if 'error' in plan:
            self.query_one('#reading', Static).update(literal('Plano indisponível: ' + plan['error']))
            return
        self.plan = plan
        self.copy_text = plan_text(plan)
        self.query_one('#reading', Static).update(literal('Plano avaliado em ' + plan['captured_at']))
        self.query_one('#plan-summary', Static).update(literal('\n'.join((
            'Alvo exato: ' + plan['target'],
            'Fonte: ' + SOURCE_STATES.get(plan['source_state'], plan['source_state']) + (' · commit ' + plan['approved_revision'][:12] if
                                              plan['approved_revision'] else ' · journal selecionado'),
            'Efeitos: ' + '; '.join(plan['effects']), 'Recuperação: ' + plan['recovery'],
            'Há alterações neste âmbito.' if plan['changed'] else 'Já corresponde neste âmbito; nada a aplicar.'))))
        self.query_one('#plan-detail', Static).update(literal(self.copy_text))
        critical = self.query_one('#critical', Checkbox)
        critical.display = plan['critical']
        critical.value = False
        self.query_one('#execute', Button).disabled = not plan['changed'] or plan['critical']
        self.query_one('#plan-details', Collapsible).collapsed = False

    def on_input_changed(self, event: Input.Changed):
        if (event.input.id == 'reference' and self.is_mounted and self.requested_reference is not None
                and event.value != self.requested_reference):
            self.action_cancel_read()
            self.query_one('#reading', Static).update(literal('Referência alterada; avaliar novamente antes de confirmar.'))

    def on_checkbox_changed(self, event: Checkbox.Changed):
        if self.plan and not self.writing:
            self.query_one('#execute', Button).disabled = not self.plan['changed'] or (self.plan['critical'] and not event.value)

    def on_button_pressed(self, event: Button.Pressed):
        if self.writing:
            self.notify('Transação em curso; esperar pelo resultado ou consultar recuperação após uma interrupção externa.')
            return
        if self.common_button(event):
            return
        if event.button.id == 'evaluate':
            self.load()
        elif event.button.id == 'execute' and self.plan:
            self.execute()
        elif event.button.id == 'version-review' and self.resource.startswith('home:'):
            from .version_screen import VersionReviewScreen
            result = self.last_result or {}
            self.app.push_screen(VersionReviewScreen(self.resource, result.get('machine_changed'), result.get('backup')))

    def action_back(self):
        if self.writing:
            self.notify('A escrita já começou. A recuperação depende do journal; não a cancelar como uma leitura.')
        else:
            super().action_back()

    def action_cancel_read(self):
        if self.writing:
            self.notify('Transação em curso; não foi anunciado cancelamento ou rollback.')
        else:
            self.plan = None
            self.query_one('#execute', Button).disabled = True
            super().action_cancel_read()

    def execute(self):
        plan = self.plan
        acknowledge = self.query_one('#critical', Checkbox).value
        self.writing = True
        self.app.operation_running = True
        for button in self.query(Button):
            button.disabled = True
        self.query_one('#reading', Static).update(literal('A executar só o plano confirmado. Aguardar verificação e backup…'))

        async def write():
            try:
                result = await asyncio.to_thread(self.execute_request, plan, acknowledge)
            except Exception as error:
                self.query_one('#reading', Static).update(literal('Operação interrompida/recusada: ' + safe_text(error)))
                self.query_one('#plan-summary', Static).update(literal(
                    'Não presumir rollback completo. O gestor preserva journals e backups; consultar Recuperar.\n'
                    'Se o plano mudou, avaliar novamente. Não foi criado um commit.'))
            else:
                self.last_result = result
                self.query_one('#reading', Static).update(literal('Resultado: ' + RESULTS.get(result['status'], result['status']) +
                    (' · verificação passou' if result['verified'] else ' · precisa de revisão')))
                self.query_one('#plan-summary', Static).update(literal(
                    (result.get('message') or ('Máquina alterada; registo Git pendente de revisão.' if result['machine_changed'] and
                     result['versioning'] == 'pending-review' else 'Fonte atualizada; registo Git pendente de revisão.' if
                     result['repository_changed'] else 'Referência identificada; nenhuma nova versão foi criada.')) +
                    '\nBackup: ' + str(result['backup'] or 'fonte anterior identificada no commit') + '\n' + result['recovery']))
            finally:
                self.writing = False
                self.app.operation_running = False
                self.plan = None
                for name in ('back', 'evaluate', 'copy'):
                    self.query_one('#' + name, Button).disabled = False
                self.query_one('#version-review', Button).disabled = not self.resource.startswith('home:')
        # Owned by the app, not by a cancelable read/screen worker.
        self.app.run_worker(write, name='home-transaction', group='writes', exit_on_error=False)


class RecoveryPlanScreen(HomePlanScreen):
    def create_operations(self):
        from .recovery import HomeRecovery
        return HomeRecovery(self.app.service)

    def evaluate_request(self, reference):
        return self.operations.evaluate(self.resource, self.action)

    def execute_request(self, plan, acknowledge):
        return self.operations.execute(self.resource, self.action, plan['token'], acknowledge)
