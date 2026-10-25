"""Explicit selection of RPM records; HOME rollback stays a separate flow."""
from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Collapsible, Footer, Header, OptionList, Static
from textual.widgets.option_list import Option

from .package_operation_text import history_text, operation_text, status_text
from .tui import TaskScreen, block, literal


class PackageHistoryScreen(TaskScreen):
    def __init__(self):
        super().__init__()
        self.operations = []
        self.loaded_revision = None

    def compose(self) -> ComposeResult:
        yield Header()
        yield block('Operações de aplicações RPM · escolher registo', classes='heading')
        yield block('A ler metadados públicos, sem sudo…', id='reading')
        yield OptionList(id='package-operations', markup=False)
        with Horizontal(classes='actions'):
            yield Button('Ler novamente', id='refresh')
            yield Button('Voltar', id='back')
        yield Footer()

    def on_mount(self):
        self.load()

    def on_screen_resume(self):
        if self.loaded_revision is not None and self.loaded_revision != self.app.native_history_revision:
            self.load()

    def load(self):
        self.operations = []
        self.query_one('#package-operations', OptionList).clear_options()
        self.begin(self.app.service.package_operations, self.loaded)

    def loaded(self, data):
        self.loaded_revision = self.app.native_history_revision
        self.operations = data['operations'] or []
        self.copy_text = history_text(data)
        self.query_one('#reading', Static).update(literal(history_text(data, include_operations=False)))
        options = self.query_one('#package-operations', OptionList)
        options.add_options([Option(literal(row['updated'] + ' · ' + row['package'] + '\n' + status_text(row)),
                                    id=str(i)) for i, row in enumerate(self.operations)])
        if self.operations:
            options.highlighted = 0
            options.focus()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        self.app.push_screen(PackageOperationScreen(self.operations[int(event.option.id)]['journal']))

    def on_button_pressed(self, event: Button.Pressed):
        if not self.common_button(event) and event.button.id == 'refresh':
            self.load()


class PackageOperationScreen(TaskScreen):
    def __init__(self, journal):
        super().__init__()
        self.journal = journal
        self.operation = None

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Operação RPM selecionada', classes='heading')
            yield block('A verificar o registo escolhido…', id='reading')
            yield block('', id='package-operation-summary')
            yield Button('Continuar adoção no Git', id='continue-adoption', disabled=True)
            yield Button('Iniciar nova decisão de adoção', id='new-adoption', disabled=True)
            yield Button('Rever e encerrar registo', id='review-record', disabled=True)
            with Collapsible(title='Efeitos, evidência e recuperação'):
                yield block('', id='package-operation-detail')
            with Horizontal(classes='actions'):
                yield Button('Copiar registo', id='copy')
                yield Button('Voltar', id='back')
        yield Footer()

    def on_mount(self):
        self.begin(lambda: self.app.service.package_operation(self.journal), self.loaded)

    def on_screen_resume(self):
        if self.operation is not None:
            self.operation = None
            self.query_one('#review-record', Button).disabled = True
            self.query_one('#continue-adoption', Button).disabled = True
            self.query_one('#new-adoption', Button).disabled = True
            self.on_mount()

    def loaded(self, data):
        self.operation = data
        self.copy_text = operation_text(data)
        self.query_one('#reading', Static).update(literal(data['package'] + ' · ' + status_text(data)))
        self.query_one('#package-operation-summary', Static).update(literal(
            'Data: ' + data['updated'] + '\nVersão: ' + data['candidate'] + '\n' +
            ('Finalizar os registos desta instalação; não repetir DNF.' if data.get('finalization_pending') else
             'Requer revisão; efeitos podem ter ocorrido.' if data['requires_review'] else data['scope']) +
            '\nSem backup de ficheiros/dados ou rollback universal.'))
        self.query_one('#package-operation-detail', Static).update(literal(self.copy_text))
        self.query_one('#continue-adoption', Button).disabled = not (
            data['status'] == 'applied' and data['verified'] and data['intent'] == 'permanent' and not data['requires_review'])
        self.query_one('#review-record', Button).disabled = not data['requires_review']
        self.query_one('#new-adoption', Button).disabled = not (
            data['status'] == 'applied' and data['verified'] and not data['requires_review'])

    def on_button_pressed(self, event: Button.Pressed):
        if self.common_button(event) or not self.operation:
            return
        if event.button.id == 'review-record':
            from .package_review_screen import PackageReviewScreen
            self.app.push_screen(PackageReviewScreen(self.journal))
        elif event.button.id == 'new-adoption':
            from .application_screens import ApplicationScreen
            self.app.push_screen(ApplicationScreen(package=self.operation['package'], related_operation=self.journal))
        elif event.button.id == 'continue-adoption':
            from .installation import Installation
            def prepare():
                try:
                    return Installation(self.app.service).adoption_context(self.operation)
                except (OSError, ValueError):
                    return dict(unsupported=True)
            self.begin(prepare, self.continue_adoption)

    def continue_adoption(self, context):
        if context.get('unsupported'):
            self.query_one('#reading', Static).update(literal(
                'Adoção indisponível: é necessária a intenção privada original e o checkout da instalação. '
                'O journal público não a substitui. Pode iniciar uma nova decisão com campos novos e RPM atual, '
                'preservando a ligação a este registo; não reinstala nem recupera a intenção antiga.'))
            return
        from .application_screens import ApplicationScreen
        self.app.push_screen(ApplicationScreen(context))
