"""Global RPM intention → evidence → exact adoption → native version review."""
import asyncio

from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Collapsible, Footer, Header, Input, Select, Static

from .applications import Applications, application_text
from .model import safe_text
from .tui import TaskScreen, block, literal
from .version_screen import VersionReviewScreen


class ApplicationVersionScreen(VersionReviewScreen):
    def __init__(self, operations, package):
        super().__init__('package:' + package, machine_changed=bool(operations.installation_reference))
        self.operations, self.package = operations, package

    def review(self):
        return self.operations.version_review(self.package)

    def on_mount(self):
        self.query_one('#operations', Button).display = False
        super().on_mount()

    def recovery_hint(self):
        if self.operations.installation_reference:
            return 'Instalação já efetuada; registo RPM: ' + str(self.operations.installation_reference) + '. Reverter o requisito Git não desinstala a aplicação.'
        return 'Reverter o requisito Git não desinstala a aplicação; esta adoção não tem uma transação HOME.'

    def execute_commit(self, token, message, acknowledge):
        return self.operations.commit(self.package, token, message, acknowledge)


class ApplicationScreen(TaskScreen):
    def __init__(self, installation=None, *, package='', group='apps', related_operation=None):
        super().__init__()
        if installation and related_operation:
            raise ValueError('Selecionar intenção original ou nova decisão')
        self.plan = None
        self.request = None
        self.operations = None
        self.writing = False
        self.adopted_package = None
        self.installation = installation
        self.related_operation = related_operation
        self.selected_package, self.selected_group = package, group

    def compose(self) -> ComposeResult:
        selected = self.installation['context'] if self.installation else {}
        record = self.installation['record'] if self.installation else {}
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Aplicação global · adotar com intenção explícita', classes='heading')
            yield block('Este percurso adota um RPM já instalado. Para uma aplicação nova, preparar a instalação, rever os efeitos e confirmar a execução separadamente.')
            if self.related_operation:
                yield block('Nova decisão ligada ao registo ' + str(self.related_operation) + '.\n'
                    'A intenção privada original não foi recuperada. Escolher de novo intenção, grupo, finalidade e versão; '
                    'a presença/origem atuais serão consultadas. Nada será reinstalado.', id='new-intention')
            yield Button('Preparar instalação de uma aplicação', id='prepare-installation')
            yield Input(value=record.get('package', self.selected_package), placeholder='Nome RPM exato (não um comando ou pesquisa)', id='application-name', max_length=200)
            yield Select([('Experiência; não declarar requisito', 'experimental'),
                          ('Requisito permanente do Fedora', 'permanent'),
                          ('Dependência de um projeto', 'project')], value='permanent' if self.installation else 'experimental', allow_blank=False, id='application-intent')
            yield Input(value=selected.get('group', self.selected_group), placeholder='Grupo declarativo existente', id='application-group', max_length=64)
            yield Input(value=selected.get('purpose', ''), placeholder='Para que serve esta aplicação nesta estação?', id='application-purpose', max_length=500)
            yield Select([('Acompanhar os repositórios configurados', 'follow-repositories'),
                          ('Exigir exatamente a versão RPM observada', 'exact')], value=selected.get('version_policy', 'follow-repositories'), allow_blank=False,
                         id='application-policy')
            yield Button('Avaliar adoção', id='evaluate-application', variant='primary')
            yield block('Escolher a intenção antes de avaliar. Nada será promovido automaticamente.', id='reading')
            with Collapsible(title='Plano e patch integral', collapsed=False):
                yield block('', id='application-plan')
            with Horizontal(classes='actions'):
                yield Button('Adotar este requisito', id='adopt-application', disabled=True)
                yield Button('Rever registo Git', id='application-version', disabled=True)
            with Horizontal(classes='actions'):
                yield Button('Copiar plano', id='copy')
                yield Button('Voltar', id='back')
        yield Footer()

    def on_mount(self):
        if self.installation:
            self.operations = Applications(self.app.service, after_installation=self.installation['journal'])
        else:
            self.operations = Applications(self.app.service, related_operation=self.related_operation)
        self.query_one('#application-name', Input).focus()

    def invalidate(self):
        self.read_generation += 1
        if self.pending:
            self.pending.cancel()
        self.plan = None
        self.adopted_package = None
        if self.is_mounted and self.query('#adopt-application'):
            self.query_one('#adopt-application', Button).disabled = True
            self.query_one('#application-version', Button).disabled = True
            self.query_one('#application-plan', Static).update(literal('Campos alterados; avaliar de novo antes de adotar.'))

    def on_input_changed(self, event: Input.Changed):
        self.invalidate()

    def on_select_changed(self, event: Select.Changed):
        self.invalidate()

    def read_request(self):
        return (self.query_one('#application-name', Input).value,
                self.query_one('#application-intent', Select).value,
                self.query_one('#application-group', Input).value,
                self.query_one('#application-policy', Select).value,
                self.query_one('#application-purpose', Input).value)

    def loaded(self, data):
        if 'error' in data:
            self.query_one('#reading', Static).update(literal('Adoção indisponível: ' + data['error']))
            return
        self.plan = data
        self.copy_text = application_text(data)
        self.query_one('#reading', Static).update(literal('Leitura: ' + data['captured_at'] + ' · sem alterações na máquina'))
        self.query_one('#application-plan', Static).update(literal(self.copy_text))
        self.query_one('#adopt-application', Button).disabled = not (data['supported'] and data['proposed'])

    def action_back(self):
        if self.writing:
            self.notify('Aguardar a publicação do requisito e o resultado antes de sair.')
        else:
            super().action_back()

    def action_cancel_read(self):
        if self.writing:
            self.notify('A publicação iniciada não é uma leitura cancelável.')
        else:
            self.invalidate()
            super().action_cancel_read()

    def on_button_pressed(self, event: Button.Pressed):
        if self.writing or self.common_button(event):
            return
        if event.button.id == 'evaluate-application':
            self.invalidate()
            self.request = self.read_request()
            request = self.request
            def evaluate():
                try:
                    return self.operations.evaluate(*request)
                except (OSError, ValueError) as error:
                    return dict(error=safe_text(error))
            self.begin(evaluate, self.loaded)
        elif event.button.id == 'adopt-application' and self.plan:
            self.adopt()
        elif event.button.id == 'application-version' and self.adopted_package:
            self.app.push_screen(ApplicationVersionScreen(self.operations, self.adopted_package))
        elif event.button.id == 'prepare-installation':
            from .installation_screens import InstallationScreen
            self.app.push_screen(InstallationScreen(self.query_one('#application-name', Input).value))

    def adopt(self):
        plan, request = self.plan, self.request
        if request != self.read_request():
            self.invalidate()
            return
        self.writing = self.app.operation_running = True
        for control in self.query('Button, Input, Select'):
            control.disabled = True
        async def write():
            try:
                result = await asyncio.to_thread(self.operations.adopt, *request, plan['token'])
            except Exception as error:
                self.query_one('#reading', Static).update(literal('Requisito não preparado: ' + safe_text(error)))
            else:
                self.adopted_package = plan['package']
                self.query_one('#reading', Static).update(literal(result['message']))
            finally:
                self.plan = None
                self.writing = self.app.operation_running = False
                for control in self.query('Button, Input, Select'):
                    control.disabled = False
                self.query_one('#adopt-application', Button).disabled = True
                self.query_one('#application-version', Button).disabled = self.adopted_package is None
        self.app.run_worker(write, name='application-adoption', group='writes', exit_on_error=False)
