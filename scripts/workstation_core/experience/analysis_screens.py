"""Incremental guided analysis and exact handoffs to the existing operations."""
import json
import threading

from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.message import Message
from textual.widgets import Button, Collapsible, Footer, Header, OptionList, Select, Static
from textual.widgets.option_list import Option

from .analysis_text import finding_text, summary_text
from .model import DOMAINS, FINDING_CATEGORIES
from .tui import ComponentScreen, FindingScreen, TaskScreen, block, literal


class AnalysisUpdate(Message):
    def __init__(self, generation, result):
        super().__init__()
        self.generation, self.result = generation, result


class AnalysisResultsScreen(TaskScreen):
    def __init__(self, domain='quick', component=None):
        super().__init__()
        self.domain, self.component = domain, component
        self.result = None
        self.stop_read = threading.Event()
        self.collecting = False

    def compose(self) -> ComposeResult:
        yield Header()
        yield block('Análise · ' + DOMAINS.get(self.domain, 'Verificação rápida'), classes='heading')
        yield block('A iniciar leituras selecionadas…', id='reading')
        yield Select([('Todas as categorias', 'all'), *[(label, key) for key, label in FINDING_CATEGORIES.items()]],
                     value='all', allow_blank=False, id='analysis-filter')
        yield OptionList(id='analysis-groups', markup=False)
        with Horizontal(classes='actions'):
            yield Button('Ler novamente', id='refresh', disabled=True)
            yield Button('Cancelar', id='cancel')
            yield Button('Cobertura e leituras', id='coverage', disabled=True)
        with Horizontal(classes='actions'):
            yield Button('Voltar', id='back')
            yield Button('Ajuda', id='help')
        yield Footer()

    def on_mount(self):
        self.load()

    def on_screen_resume(self):
        if self.result:
            self.result['stale'] = self.app.service.analysis.cached(self.result)['stale']
            self.query_one('#reading', Static).update(literal(summary_text(self.result, compact=True)))

    def load(self, refresh=False):
        self.stop_read.set()
        self.stop_read = threading.Event()
        stop = self.stop_read
        generation = self.read_generation + 1
        self.collecting = True
        self.query_one('#refresh', Button).disabled = True
        self.query_one('#cancel', Button).disabled = False
        self.query_one('#reading', Static).update(literal('Leituras selecionadas em curso; pode consultar ajuda, cancelar ou voltar.'))

        def collect():
            return self.app.service.analysis.run(self.domain, self.component, refresh=refresh,
                cancelled=stop.is_set, progress=lambda result: self.post_message(AnalysisUpdate(generation, result)))
        self.begin(collect, self.loaded)

    def on_analysis_update(self, message: AnalysisUpdate):
        if self.is_mounted and message.generation == self.read_generation and not self.stop_read.is_set():
            self.render_result(message.result)

    def loaded(self, result):
        self.collecting = False
        self.render_result(result)
        self.query_one('#refresh', Button).disabled = False
        self.query_one('#cancel', Button).disabled = True
        self.query_one('#analysis-groups', OptionList).focus()

    def render_result(self, result):
        self.result = result
        self.query_one('#reading', Static).update(literal(summary_text(result, compact=True)))
        self.query_one('#coverage', Button).disabled = False
        self.update_groups()

    def update_groups(self):
        if self.result is None:
            return
        options = self.query_one('#analysis-groups', OptionList)
        selected = options.get_option_at_index(options.highlighted).id if options.highlighted is not None else None
        options.clear_options()
        category = self.query_one('#analysis-filter', Select).value
        rows = [row for row in self.result['groups'] if category == 'all' or row['category'] == category]
        options.add_options([Option(literal(FINDING_CATEGORIES[row['category']] + ' · ' + row['title'] +
            ' (' + str(len(row['members'])) + ')\n' + DOMAINS.get(row['domain'], row['domain'] or 'Catálogo')),
            id=row['id']) for row in rows])
        if rows:
            options.highlighted = next((i for i, row in enumerate(rows) if row['id'] == selected), 0)
        else:
            options.add_option(Option(literal('Nenhum achado nesta categoria/âmbito. Consultar a cobertura; não é certificação de saúde.'),
                                      id='no-findings', disabled=True))

    def on_select_changed(self, event: Select.Changed):
        if event.select.id == 'analysis-filter' and self.query('#analysis-groups'):
            self.update_groups()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        if not self.result or event.option.id == 'no-findings':
            return
        group = next(row for row in self.result['groups'] if row['id'] == event.option.id)
        rows = [row for row in self.result['findings'] if row['id'] in group['members']]
        if len(rows) == 1:
            self.app.push_screen(AnalysisFindingScreen(rows[0], self.result))
        else:
            self.app.push_screen(AnalysisGroupScreen(group, rows, self.result))

    def action_cancel_read(self):
        self.stop_read.set()
        self.collecting = False
        super().action_cancel_read()
        if self.query('#refresh'):
            self.query_one('#refresh', Button).disabled = False
            self.query_one('#cancel', Button).disabled = True

    def on_unmount(self):
        self.stop_read.set()
        super().on_unmount()

    def on_button_pressed(self, event: Button.Pressed):
        if self.common_button(event):
            return
        if event.button.id == 'refresh':
            self.load(refresh=True)
        elif event.button.id == 'coverage' and self.result:
            self.app.push_screen(AnalysisEvidenceScreen(self.result))


class AnalysisGroupScreen(TaskScreen):
    def __init__(self, group, rows, result):
        super().__init__()
        self.group, self.rows, self.result = group, rows, result

    def compose(self) -> ComposeResult:
        yield Header()
        yield block(self.group['title'], classes='heading')
        yield block('Agrupados pela mesma categoria e descrição; isto não prova uma causa comum. Escolher um recurso exato.')
        yield OptionList(*[Option(literal(row['resource'] + '\n' + row['reason']), id=str(i))
                           for i, row in enumerate(self.rows)], id='analysis-members', markup=False)
        yield Button('Voltar', id='back')
        yield Footer()

    def on_mount(self):
        self.query_one('#analysis-members', OptionList).highlighted = 0
        self.query_one('#analysis-members', OptionList).focus()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        self.app.push_screen(AnalysisFindingScreen(self.rows[int(event.option.id)], self.result))

    def on_button_pressed(self, event: Button.Pressed):
        self.common_button(event)


class AnalysisFindingScreen(TaskScreen):
    def __init__(self, finding, result):
        super().__init__()
        self.finding, self.result = finding, result

    def compose(self) -> ComposeResult:
        row = self.finding
        self.copy_text = finding_text(row)
        yield Header()
        with VerticalScroll(id='body'):
            yield block(row['title'], classes='heading')
            yield block(finding_text(row), id='analysis-decision')
            yield block('A observação pode ter mudado. Cada ação obtém a sua própria revisão atual; esta evidência não autoriza escritas.')
            for i, action in enumerate(row['actions']):
                yield Button(action['label'], id='finding-action-' + str(i))
            with Collapsible(title='Evidência e distinção Git/checkout/máquina', collapsed=True):
                yield block('Fonte: ' + str(row['source']) + '\nDestino: ' + str(row['target']))
                yield block(json.dumps(row['evidence'], indent=2, ensure_ascii=False), id='finding-evidence')
            with Horizontal(classes='actions'):
                yield Button('Copiar decisão', id='copy')
                yield Button('Voltar', id='back')
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed):
        if self.common_button(event):
            return
        if event.button.id.startswith('finding-action-'):
            action = self.finding['actions'][int(event.button.id.rsplit('-', 1)[1])]
            self.open_action(action)

    def open_action(self, action):
        kind = action['kind']
        if kind == 'home-review':
            self.app.push_screen(FindingScreen(self.finding))
        elif kind == 'component':
            self.app.push_screen(ComponentScreen(action['resource']))
        elif kind == 'source':
            self.app.push_screen(ComponentScreen(action['resource']))
        elif kind == 'install-rpm':
            from .installation_screens import InstallationScreen
            self.app.push_screen(InstallationScreen(action['package']))
        elif kind == 'application':
            from .application_screens import ApplicationScreen
            self.app.push_screen(ApplicationScreen(package=action['package'], group=action.get('group') or 'apps'))
        elif kind == 'home-recovery':
            from .operation_screens import RecoveryPlanScreen
            self.app.push_screen(RecoveryPlanScreen(action['backup'], 'recover'))
        elif kind == 'rpm-operation':
            from .package_screens import PackageOperationScreen
            self.app.push_screen(PackageOperationScreen(action['journal']))
        elif kind == 'rpm-history':
            from .package_screens import PackageHistoryScreen
            self.app.push_screen(PackageHistoryScreen())
        elif kind == 'procedure':
            self.app.push_screen(ProcedureScreen(action['path']))
        else:
            self.notify('Esta ação não está suportada. Consultar o responsável e o procedimento; nada foi aplicado.')


class ProcedureScreen(TaskScreen):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.copy_text = path

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Procedimento do checkout · ' + self.path, classes='heading')
            yield block('A ler o documento selecionado; nenhum comando será executado.', id='reading')
            yield block('', id='procedure-text')
            with Horizontal(classes='actions'):
                yield Button('Copiar caminho', id='copy')
                yield Button('Voltar', id='back')
        yield Footer()

    def on_mount(self):
        from .analysis_documents import read_procedure
        self.begin(lambda: read_procedure(self.app.service.context.root, self.path), self.loaded)

    def loaded(self, text):
        self.query_one('#reading', Static).update(literal('Documento do checkout atual; pode conter propostas ainda não aprovadas em Git.'))
        self.query_one('#procedure-text', Static).update(literal(text))

    def on_button_pressed(self, event: Button.Pressed):
        self.common_button(event)


class AnalysisEvidenceScreen(TaskScreen):
    def __init__(self, result):
        super().__init__()
        self.result = result

    def compose(self) -> ComposeResult:
        data = self.result
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Cobertura e leituras selecionadas', classes='heading')
            yield block(summary_text(data))
            yield block('\n'.join(data['coverage'].get('unverified', [])))
            yield block('As sondas descrevem estado observado; sem intenção declarada não originam um problema confirmado. '
                        'O agrupamento não autoriza uma correção em massa.')
            with Collapsible(title='Metadados técnicos desta leitura', collapsed=True):
                yield block(json.dumps(dict(coverage=data['coverage'], observations=data['observations']),
                                       indent=2, ensure_ascii=False), id='analysis-evidence')
            with Horizontal(classes='actions'):
                yield Button('Copiar resumo', id='copy')
                yield Button('Voltar', id='back')
        yield Footer()
        self.copy_text = summary_text(data)

    def on_button_pressed(self, event: Button.Pressed):
        self.common_button(event)
