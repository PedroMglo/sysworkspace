"""Task navigation for security evidence; no native credential execution."""
from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Footer, Header, Input, OptionList, Select, Static
from textual.widgets.option_list import Option

from ..security_center.audit import Center
from ..security_center.cli import plan_text
from ..security_center.model import TYPES
from ..security_center.planning import rotation_plan
from ..security_center.presentation import GROUPS, TYPE_LABELS, details_text, overview_text
from .tui import TaskScreen, block, literal
from .security_registry_screens import SecurityRegistryScreen


class SecurityScreen(TaskScreen):
    DEFAULT_CSS = 'SecurityScreen #security-groups { height: 10; min-height: 5; }'

    def __init__(self, center=None):
        super().__init__()
        self.center = center
        self.result = None

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Segurança · consultar, planear e recuperar', classes='heading')
            yield block('Leitura privada, sem cofres/PINs ou alteração de agentes.', id='reading')
            yield block('A consultar evidência selecionada…', id='security-summary')
            yield OptionList(*(Option(title, id=key) for key, title in GROUPS), id='security-groups', disabled=True)
        with Horizontal(classes='actions'):
            yield Button('Voltar', id='back')
            yield Button('Planear rotação', id='security-plan')
            yield Button('Atualizar', id='security-refresh')
            yield Button('Ajuda', id='help')
        yield Footer()

    def on_mount(self):
        if self.center is None:
            context = self.app.service.context
            self.center = Center(context.root, context.home)
        self.load()

    def load(self):
        self.query_one('#security-refresh', Button).disabled = True
        self.begin(self.center.audit, self.loaded)

    def loaded(self, data):
        self.result = data
        self.query_one('#security-summary', Static).update(literal(overview_text(data)))
        self.query_one('#reading', Static).update(literal('Observação privada em memória · ' + data['captured_at']))
        self.query_one('#security-refresh', Button).disabled = False
        options = self.query_one('#security-groups', OptionList)
        options.disabled = False
        if self.app.screen is self:
            options.focus()

    def read_failed(self, error):
        super().read_failed(error)
        self.query_one('#security-refresh', Button).disabled = False

    def action_cancel_read(self):
        super().action_cancel_read()
        self.query_one('#security-refresh', Button).disabled = False

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        if self.result is not None and event.option.id in dict(GROUPS):
            if event.option.id == 'services':
                from .security_service_screens import SecurityServicesScreen
                self.app.push_screen(SecurityServicesScreen(self.result))
            else:
                self.app.push_screen(SecurityRegistryScreen() if event.option.id == 'registry' else
                                     SecurityDetailScreen(event.option.id, self.result))

    def on_button_pressed(self, event: Button.Pressed):
        if self.common_button(event):
            return
        if event.button.id == 'security-refresh':
            self.load()
        elif event.button.id == 'security-plan':
            self.app.push_screen(SecurityPlanScreen(self.result))


class SecurityDetailScreen(TaskScreen):
    def __init__(self, group, result):
        super().__init__()
        self.group = group
        self.result = result
        self.copy_text = details_text(result, group)

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id='body'):
            yield block(dict(GROUPS)[self.group], classes='heading')
            yield block('Dados privados da leitura selecionada; não é publicação Git.', id='reading')
            yield block(self.copy_text, id='security-detail')
        with Horizontal(classes='actions'):
            yield Button('Voltar', id='back')
            yield Button('Guia e recuperação', id='security-guide')
            yield Button('Copiar', id='copy')
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed):
        if self.common_button(event):
            return
        if event.button.id == 'security-guide':
            from .analysis_screens import ProcedureScreen
            self.app.push_screen(ProcedureScreen('domains/security/CENTER.md'))


class SecurityPlanScreen(TaskScreen):
    def __init__(self, result=None):
        super().__init__()
        self.result = result

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Planear rotação · nenhuma execução de credenciais', classes='heading')
            yield block('Escolher o tipo e, para SSH, uma nova referência opcional.', id='reading')
            yield Select([(TYPE_LABELS[kind], kind) for kind in TYPES], value='ssh-fido2', allow_blank=False, id='security-kind')
            yield Input(placeholder='Nova referência SSH, por exemplo .ssh/id_novo; não será criada', id='security-reference')
            yield block('Gerar, distribuir e revogar exigem confirmação nativa e suporte próprios.', id='security-result')
        with Horizontal(classes='actions'):
            yield Button('Voltar', id='back')
            yield Button('Preparar plano', id='security-prepare')
            yield Button('Ajuda', id='help')
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed):
        if self.common_button(event):
            return
        if event.button.id == 'security-prepare':
            kind = self.query_one('#security-kind', Select).value
            value = self.query_one('#security-reference', Input).value.strip()
            home = self.app.service.context.home
            reference = (home / value[2:] if value.startswith('~/') else
                         Path(value) if Path(value).is_absolute() else home / value) if value else None
            row = (self.result or {}).get('sections', {}).get('hardware', {})
            plan = rotation_plan(kind, 'review', reference=reference if kind == 'ssh-fido2' else None, hardware=row.get('data'))
            self.query_one('#security-result', Static).update(literal(plan_text(plan)))
            self.query_one('#reading', Static).update(literal('Plano sem execução; nenhum estado real foi alterado.'))

    def on_select_changed(self, event: Select.Changed):
        if event.select.id == 'security-kind':
            self.query_one('#security-reference', Input).disabled = event.value != 'ssh-fido2'
