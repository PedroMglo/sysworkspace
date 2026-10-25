"""Choose the source before editing; ownership and deployment scopes stay explicit."""
from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Footer, Header, OptionList
from textual.widgets.option_list import Option

from .editing import execute_editor
from .model import MANAGERS
from .operations import HomeOperations
from .tui import TaskScreen, block, literal


class SourcesScreen(TaskScreen):
    def __init__(self, sources):
        super().__init__()
        self.sources = sources

    def compose(self) -> ComposeResult:
        yield Header()
        yield block('Fontes · escolher o recurso exato', classes='heading')
        yield block('Configuração privilegiada pode exigir um grupo; selecionar um ficheiro nunca aplica esse grupo silenciosamente.')
        yield OptionList(*[Option(literal(str(row.get('source') or 'Link declarado') + '\n→ ' + str(row.get('native_target'))),
                                  id=str(index)) for index, row in enumerate(self.sources)], id='source-list', markup=False)
        with Horizontal(classes='actions'):
            yield Button('Voltar', id='back')
        yield Footer()

    def on_mount(self):
        if self.sources:
            self.query_one('#source-list', OptionList).highlighted = 0
            self.query_one('#source-list', OptionList).focus()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        self.app.push_screen(SourceActionsScreen(self.sources[int(event.option.id)]))

    def on_button_pressed(self, event: Button.Pressed):
        self.common_button(event)


class SourceActionsScreen(TaskScreen):
    def __init__(self, source):
        super().__init__()
        self.source = source

    def compose(self) -> ComposeResult:
        row = self.source
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Fonte selecionada', classes='heading')
            yield block(str(row.get('source')) + '\n→ ' + str(row.get('native_target')))
            yield block('Responsável: ' + MANAGERS.get(row['manager'], str(row['manager'])))
            self.copy_text = str(row.get('absolute_source') or row.get('source'))
            try:
                HomeOperations(self.app.service).resource(row['resource'])
            except ValueError as error:
                yield block('Operação guiada indisponível: ' + str(error) + '\nConsultar o procedimento do gestor. Nada foi aplicado.')
            else:
                yield block('Editar muda apenas a fonte do checkout. A aplicação exige avaliar e confirmar um plano separado.', id='editor-result')
                yield Button('Editar esta fonte', id='edit-source', variant='primary')
                yield Button('Avaliar aplicação da proposta', id='evaluate-source')
                yield Button('Repor referência Git no destino', id='restore-source')
                yield Button('Rever registo Git desta fonte', id='version-review')
            with Horizontal(classes='actions'):
                yield Button('Copiar path da fonte', id='copy')
                yield Button('Voltar', id='back')
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed):
        if self.common_button(event):
            return
        if event.button.id == 'edit-source':
            try:
                with self.app.suspend():
                    result = execute_editor(self.app.service, self.source['resource'])
            except Exception as error:
                self.query_one('#editor-result').update(literal('Editor indisponível (' + type(error).__name__ + '). Fonte preservada; nada aplicado.'))
            else:
                self.query_one('#editor-result').update(literal(
                    'Editor terminou com código ' + str(result['returncode']) + '. Rever e avaliar a proposta antes de aplicar.'))
        elif event.button.id in ('evaluate-source', 'restore-source'):
            from .operation_screens import HomePlanScreen
            action = 'apply-checkout' if event.button.id == 'evaluate-source' else 'restore-approved'
            self.app.push_screen(HomePlanScreen(self.source['resource'], action))
        elif event.button.id == 'version-review':
            from .version_screen import VersionReviewScreen
            self.app.push_screen(VersionReviewScreen(self.source['resource']))
