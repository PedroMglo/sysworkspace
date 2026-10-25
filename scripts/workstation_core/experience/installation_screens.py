"""Exact provider/candidate selection and an evaluated native DNF preparation."""
from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Checkbox, Collapsible, Footer, Header, Input, OptionList, Select, Static
from textual.widgets.option_list import Option

from .installation import Installation, execution_text, plan_text
from .model import safe_text, timestamp
from .tui import TaskScreen, block, literal


class InstallationScreen(TaskScreen):
    def __init__(self, package=''):
        super().__init__()
        self.package = package
        self.operations = None
        self.candidates = []
        self.selected = None
        self.plan = None
        self.repositories = []
        self.execution = None
        self.writing = False
        self.outcome = None
        self.preparation_directory = None

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Instalar aplicação · preparar e compreender', classes='heading')
            yield block('A preparação usa DNF5 dentro de um filesystem de leitura. Pode descarregar metadados/RPM para uma área privada; não instala na máquina.')
            yield Input(value=self.package, placeholder='Nome RPM exato', id='install-name', max_length=200)
            yield Input(placeholder='ID da origem já configurada (por exemplo: fedora)', id='install-repository', max_length=200)
            yield Button('Escolher entre origens configuradas', id='install-repositories')
            yield OptionList(id='install-providers', markup=False)
            yield Select([('Experiência, sem requisito Git', 'experimental'), ('Requisito permanente da estação', 'permanent'),
                          ('Dependência de projeto; gerir no projeto', 'project')],
                         value='experimental', allow_blank=False, id='install-intent')
            yield Input(value='apps', placeholder='Grupo do requisito permanente', id='install-group', max_length=64)
            yield Input(placeholder='Finalidade do requisito permanente', id='install-purpose', max_length=500)
            yield Select([('Acompanhar os repositórios no requisito', 'follow-repositories'),
                          ('Exigir a versão escolhida no requisito', 'exact')], value='follow-repositories', allow_blank=False,
                         id='install-policy')
            yield Checkbox('Autorizar descargas de metadados/RPM apenas para preparar este plano', id='install-download')
            yield Button('Consultar versões desta origem', id='install-query', variant='primary')
            yield block('Sem a autorização acima, só cache privada e rede isolada. A consulta não escolhe uma versão para escrita.', id='reading')
            yield OptionList(id='install-candidates', markup=False)
            yield Button('Preparar plano desta versão', id='install-prepare', disabled=True)
            with Collapsible(title='Efeitos, dependências e recuperação', collapsed=False):
                yield block('', id='install-plan')
            yield Button('Rever condições de execução', id='install-review', disabled=True)
            yield block('', id='install-execution')
            yield Checkbox('Preparei backup/teste/recuperação aplicáveis e confirmo estas alterações críticas', id='install-critical')
            yield Button('Instalar esta revisão', id='install-execute', variant='warning', disabled=True)
            yield block('', id='install-outcome')
            yield Button('Adotar o requisito instalado', id='install-adopt', disabled=True)
            with Horizontal(classes='actions'):
                yield Button('Copiar plano', id='copy')
                yield Button('Cancelar leitura', id='cancel')
                yield Button('Voltar', id='back')
        yield Footer()

    def on_mount(self):
        self.operations = Installation(self.app.service)
        self.query_one('#install-name', Input).focus()
        self.query_one('#install-critical', Checkbox).display = False

    def invalidate(self, candidates=False):
        if self.writing:
            return
        self.read_generation += 1
        if self.pending:
            self.pending.cancel()
        self.plan = None
        self.execution = None
        if self.is_mounted and self.query('#install-prepare'):
            if candidates:
                self.selected = None
                self.candidates = []
                self.query_one('#install-candidates', OptionList).clear_options()
            self.query_one('#install-prepare', Button).disabled = self.selected is None
            self.query_one('#install-execute', Button).disabled = True
            self.query_one('#install-review', Button).disabled = True
            self.query_one('#install-adopt', Button).disabled = True
            self.query_one('#install-plan', Static).update(literal('Dados alterados; preparar e rever novamente.'))

    def on_input_changed(self, event: Input.Changed):
        self.invalidate(event.input.id in ('install-name', 'install-repository'))

    def on_select_changed(self, event: Select.Changed):
        self.invalidate(event.select.id == 'install-intent')

    def on_checkbox_changed(self, event: Checkbox.Changed):
        if event.checkbox.id == 'install-critical':
            self.update_execution()
        else:
            self.invalidate()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        if event.option_list.id == 'install-providers':
            self.query_one('#install-repository', Input).value = self.repositories[int(event.option.id)]['id']
            return
        self.selected = self.candidates[int(event.option.id)]
        self.invalidate()

    def request(self):
        return dict(package=self.query_one('#install-name', Input).value,
            repository=self.query_one('#install-repository', Input).value,
            intent=self.query_one('#install-intent', Select).value,
            group=self.query_one('#install-group', Input).value,
            purpose=self.query_one('#install-purpose', Input).value,
            policy=self.query_one('#install-policy', Select).value,
            download=self.query_one('#install-download', Checkbox).value)

    def action_cancel_read(self):
        if self.writing:
            self.notify('Uma instalação iniciada não é uma leitura cancelável; aguardar o resultado e preservar o registo.')
            return
        self.invalidate()
        super().action_cancel_read()

    def action_back(self):
        if self.writing:
            self.notify('Instalação em curso; aguardar pelo resultado nativo antes de sair.')
        else:
            super().action_back()

    def on_button_pressed(self, event: Button.Pressed):
        if self.writing or self.common_button(event):
            return
        if event.button.id == 'install-repositories':
            intent = self.request()['intent']
            self.begin(lambda: self.operations.repositories(intent), self.loaded_repositories)
        elif event.button.id == 'install-query':
            self.invalidate(candidates=True)
            request = self.request()
            def query():
                try:
                    return self.operations.candidates(request['package'], request['repository'], request['intent'], request['download'])
                except (OSError, ValueError) as error:
                    return dict(status='unavailable', reason=safe_text(error))
            self.begin(query, self.loaded_candidates)
        elif event.button.id == 'install-prepare' and self.selected:
            self.invalidate()
            request = self.request()
            request['candidate'] = self.selected['candidate']
            def prepare():
                try:
                    return self.operations.prepare(**request)
                except (OSError, ValueError) as error:
                    return dict(status='unavailable', reason=safe_text(error))
            self.begin(prepare, self.loaded_plan)
        elif event.button.id == 'install-review' and self.preparation_directory:
            self.execution = None
            self.update_execution()
            directory = self.preparation_directory
            def review():
                try:
                    return self.operations.review_execution(directory)
                except (OSError, ValueError) as error:
                    return dict(error=safe_text(error))
            self.begin(review, self.loaded_execution)
        elif event.button.id == 'install-execute' and self.execution:
            self.execute()
        elif event.button.id == 'install-adopt' and self.outcome:
            from .application_screens import ApplicationScreen
            try:
                context = self.operations.adoption_context(self.outcome)
            except (OSError, ValueError) as error:
                self.query_one('#install-outcome', Static).update(literal('Adoção indisponível: ' + safe_text(error)))
            else:
                self.app.push_screen(ApplicationScreen(context))

    def loaded_repositories(self, result):
        self.repositories = result.get('repositories', [])
        listing = self.query_one('#install-providers', OptionList)
        listing.clear_options()
        listing.add_options([Option(literal(row['name'] + ' · ' + row['id']), id=str(index))
            for index, row in enumerate(self.repositories)])
        self.query_one('#reading', Static).update(literal(result.get('reason') or
            'Selecionar uma origem configurada; nenhuma foi acrescentada ou ativada.'))

    def loaded_candidates(self, result):
        self.candidates = result.get('candidates', [])
        listing = self.query_one('#install-candidates', OptionList)
        listing.clear_options()
        listing.add_options([Option(literal(row['candidate'] + ' · ' + row['repository']), id=str(index))
                             for index, row in enumerate(self.candidates)])
        message = result.get('reason') or ('Selecionar explicitamente uma versão antes de preparar.' if self.candidates else
            'Sem candidatos nos metadados consultados; não inferir ausência noutros repositórios.')
        self.query_one('#reading', Static).update(literal(message))
        self.selected = None
        self.query_one('#install-prepare', Button).disabled = True

    def loaded_plan(self, result):
        self.plan = result
        self.copy_text = plan_text(result)
        self.query_one('#install-plan', Static).update(literal(self.copy_text))
        self.query_one('#reading', Static).update(literal(
            'Plano preparado em ' + result['captured_at'] + '. Nenhum pacote instalado.' if result['status'] == 'prepared'
            else self.copy_text))
        if result['status'] == 'prepared':
            self.preparation_directory = result['native']['preparation_directory']
            self.query_one('#install-review', Button).disabled = False

    def loaded_execution(self, result):
        if 'error' in result:
            self.execution = None
            self.query_one('#install-execution', Static).update(literal('Revisão indisponível: ' + result['error']))
            return
        self.execution = result
        summary = execution_text(result)
        self.copy_text += '\n\n' + summary
        self.query_one('#install-execution', Static).update(literal(summary))
        self.query_one('#reading', Static).update(literal('Revisão de execução lida em ' + result.get('captured_at', timestamp())))
        checkbox = self.query_one('#install-critical', Checkbox)
        checkbox.display = bool(result['critical'])
        checkbox.value = False
        self.update_execution()

    def update_execution(self):
        if self.is_mounted and self.query('#install-execute'):
            self.query_one('#install-execute', Button).disabled = not (self.execution and self.execution['ready'] and
                (not self.execution['critical'] or self.query_one('#install-critical', Checkbox).value) and not self.writing)

    def execute(self):
        plan = self.execution
        acknowledge = self.query_one('#install-critical', Checkbox).value
        if not plan or not plan['ready'] or (plan['critical'] and not acknowledge):
            return
        self.writing = self.app.operation_running = True
        for control in self.query('Button, Input, Select, Checkbox'):
            control.disabled = True
        try:
            with self.app.suspend():
                result = self.operations.execute(self.preparation_directory, plan['token'], acknowledge)
        except Exception as error:
            self.outcome = None
            self.query_one('#install-outcome', Static).update(literal('Resultado não concluído: ' + safe_text(error) +
                '\nVerificar o journal RPM antes de repetir; não presumir rollback.'))
        else:
            self.outcome = result
            summary = (result['message'] + '\nRegisto: ' + str(result.get('journal') or 'consultar a revisão selecionada') +
                       '\n' + result.get('recovery', ''))
            self.copy_text += '\n\n' + summary
            self.query_one('#install-outcome', Static).update(literal(summary))
        finally:
            self.execution = None
            self.writing = self.app.operation_running = False
            for control in self.query('Button, Input, Select, Checkbox'):
                control.disabled = False
            self.query_one('#install-execute', Button).disabled = True
            self.query_one('#install-adopt', Button).disabled = not (self.outcome and self.outcome.get('verified')
                and self.outcome.get('intent') == 'permanent')
