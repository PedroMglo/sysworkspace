"""Confirm only record disposition; native authentication stays outside widgets."""
import asyncio

from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Checkbox, Collapsible, Footer, Header, Static

from .model import safe_text
from .package_reviews import PackageReviews, review_text
from .tui import TaskScreen, block, literal


class PackageReviewScreen(TaskScreen):
    def __init__(self, journal):
        super().__init__()
        self.journal, self.plan = journal, None
        self.writing = False

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Rever efeitos e encerrar o registo RPM', classes='heading')
            yield block('A ler o registo exato e o estado RPM…', id='reading')
            yield block('Esta decisão não instala, remove ou reverte pacotes. '
                        'O estado de serviços, configurações e dados precisa de revisão manual.')
            with Collapsible(title='Evidência atual, efeitos, limites e recuperação'):
                yield block('', id='rpm-review-detail')
            yield Checkbox('Revi os efeitos; aceito o estado atual sem alegar rollback', id='ack-review')
            yield Checkbox('Confirmo os efeitos críticos listados nesta revisão', id='ack-critical')
            with Horizontal(classes='actions'):
                yield Button('Registar revisão', id='close-review', disabled=True, variant='warning')
                yield Button('Ler novamente', id='refresh')
            with Horizontal(classes='actions'):
                yield Button('Copiar plano', id='copy')
                yield Button('Voltar', id='back')
        yield Footer()

    def on_mount(self):
        self.operations = PackageReviews(self.app.service)
        self.load()

    def load(self):
        self.plan = None
        self.query_one('#close-review', Button).disabled = True
        self.query_one('#ack-review', Checkbox).value = False
        self.query_one('#ack-critical', Checkbox).value = False
        self.begin(lambda: self.operations.evaluate(self.journal), self.loaded)

    def loaded(self, data):
        if not data.get('evaluated'):
            self.plan = None
            self.query_one('#reading', Static).update(literal(data['reason']))
            return
        self.plan = data
        self.copy_text = review_text(data)
        risks = ', '.join(row['package'] + ' (' + row['action'] + ')' for row in data['critical'][:5])
        self.query_one('#reading', Static).update(literal(
            data['package'] + ' · ' + ('Rever e confirmar explicitamente' if data['supported'] else data['reason']) +
            ('\nEfeitos críticos: ' + risks + (' · restantes nos detalhes' if len(data['critical']) > 5 else '') if risks else '') +
            '\nA exclusão nativa DNF/RPM será verificada no lado root, depois da autenticação.'))
        self.query_one('#rpm-review-detail', Static).update(literal(self.copy_text))
        self.query_one('#ack-critical', Checkbox).display = bool(data['critical'])
        self.update_confirmation()

    def update_confirmation(self):
        self.query_one('#close-review', Button).disabled = not (self.plan and self.plan['supported'] and not self.writing
            and self.query_one('#ack-review', Checkbox).value
            and (not self.plan['critical'] or self.query_one('#ack-critical', Checkbox).value))

    def on_checkbox_changed(self, event: Checkbox.Changed):
        self.update_confirmation()

    def action_back(self):
        if self.writing:
            self.notify('Registo em curso; aguardar o resultado nativo.')
        else:
            super().action_back()

    def action_cancel_read(self):
        if self.writing:
            self.notify('Uma escrita de registos iniciada não é uma leitura cancelável.')
        else:
            self.plan = None
            self.query_one('#close-review', Button).disabled = True
            super().action_cancel_read()

    def on_button_pressed(self, event: Button.Pressed):
        if self.writing or self.common_button(event):
            return
        if event.button.id == 'refresh':
            self.load()
        elif event.button.id == 'close-review' and self.plan:
            self.execute()

    def execute(self):
        plan = self.plan
        ack = self.query_one('#ack-review', Checkbox).value
        critical = self.query_one('#ack-critical', Checkbox).value
        self.writing = self.app.operation_running = True
        for control in self.query('Button, Checkbox'):
            control.disabled = True
        async def write():
            try:
                with self.app.suspend():
                    result = await asyncio.to_thread(self.operations.execute, self.journal, plan['token'], ack, critical)
                self.query_one('#reading', Static).update(literal(result['message']))
                self.copy_text += '\n\n' + result['message']
            except Exception as error:
                self.query_one('#reading', Static).update(literal(
                    'Encerramento não confirmado: ' + safe_text(error) + '\nConservar os registos e reler antes de repetir.'))
            finally:
                self.plan = None
                self.app.native_history_revision += 1
                self.writing = self.app.operation_running = False
                for control in self.query('Button, Checkbox'):
                    control.disabled = False
                self.query_one('#close-review', Button).disabled = True
        self.app.run_worker(write, name='native-review', group='writes', exit_on_error=False)
