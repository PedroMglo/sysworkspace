"""Terminal tasks on the same read API as the CLI. No privileged startup work."""
import asyncio
import time

from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, Collapsible, Footer, Header, Input, OptionList, Static
from textual.widgets.option_list import Option

from .cli import component_text
from .model import CONFIDENCE, MANAGERS, RESULTS, SEVERITY, safe_text


def literal(value):
    return Text(safe_text(value, limit=100000))


def block(value='', **kwargs):
    return Static(literal(value), markup=False, **kwargs)


class HelpScreen(ModalScreen):
    BINDINGS = [Binding('escape', 'dismiss', 'Fechar')]

    def compose(self) -> ComposeResult:
        with VerticalScroll(id='help-panel'):
            yield block('Ajuda · sysworkspace', classes='heading')
            yield block('Tab / Shift+Tab: escolher controlo\nEnter: abrir ou ativar\n'
                        'Setas / PageUp / PageDown: percorrer listas\n'
                        'Esc: voltar · F1: ajuda · Ctrl+Q: sair\nCtrl+G: cancelar uma leitura\n\n'
                        'A pesquisa aproximada serve apenas para encontrar.\n'
                        'Git aprovado, propostas no checkout e máquina são estados distintos.\n'
                        'Consultas não pedem sudo nem alteram configurações ou índice Git.\n'
                        'Copiar envia um pedido ao terminal; depende do seu suporte.')
            yield Button('Fechar ajuda', id='close-help')

    def on_button_pressed(self, event: Button.Pressed):
        self.dismiss()


class TaskScreen(Screen):
    BINDINGS = [Binding('escape', 'back', 'Voltar'), Binding('f1', 'help', 'Ajuda'),
                Binding('ctrl+g', 'cancel_read', 'Cancelar leitura')]

    def __init__(self):
        super().__init__()
        self.read_generation = 0
        self.pending = None
        self.copy_text = ''

    def begin(self, operation, completed):
        self.read_generation += 1
        generation = self.read_generation

        async def collect():
            try:
                result = await asyncio.to_thread(operation)
            except asyncio.CancelledError:
                return
            except Exception as error:
                if self.is_mounted and generation == self.read_generation:
                    self.read_failed(error)
                return
            if self.is_mounted and generation == self.read_generation:
                completed(result)
        self.pending = self.run_worker(collect, group='read', exclusive=True, exit_on_error=False)

    def read_failed(self, error):
        self.query_one('#reading', Static).update(literal(
            'Leitura indisponível (' + type(error).__name__ + '). Nada foi alterado. Voltar ou tentar novamente.'))

    def action_cancel_read(self):
        self.read_generation += 1
        if self.pending is not None:
            self.pending.cancel()
        if self.query('#reading'):
            self.query_one('#reading', Static).update(literal(
                'Leitura cancelada. Nada foi aplicado. A sonda pode terminar em segundo plano; o resultado é descartado.'))

    def on_unmount(self):
        self.read_generation += 1
        if self.pending is not None:
            self.pending.cancel()

    def action_back(self):
        if len(self.app.screen_stack) > 1:
            self.app.pop_screen()
        else:
            self.action_cancel_read()

    def action_help(self):
        self.app.push_screen(HelpScreen())

    def copy(self):
        self.app.copy_to_clipboard(safe_text(self.copy_text, limit=100000))
        self.notify('Pedido de cópia enviado ao terminal; verificar o suporte da área de transferência.')

    def common_button(self, event):
        action = event.button.id
        if action == 'back':
            self.action_back()
        elif action == 'help':
            self.action_help()
        elif action == 'copy':
            self.copy()
        elif action == 'cancel':
            self.action_cancel_read()
        else:
            return False
        return True


class HomeScreen(TaskScreen):
    def compose(self) -> ComposeResult:
        yield Header(show_clock=False)
        with VerticalScroll(id='body'):
            yield block('A sua estação · configuração e decisões', classes='heading')
            yield block('A carregar catálogo e referência Git…', id='reading')
            yield block('Máquina: ainda não analisada. Problemas confirmados: por verificar.\n'
                        'Diferenças na máquina / verificações indisponíveis: por verificar.', id='observation')
            yield block('', id='proposals')
            with Horizontal(classes='actions'):
                yield Button('Pesquisar', id='search', variant='primary', disabled=True)
                yield Button('Alterações', id='changes', disabled=True)
            with Horizontal(classes='actions'):
                yield Button('Analisar máquina', id='analyze', disabled=True)
                yield Button('Recuperar', id='operations', disabled=True)
            yield Button('Aplicações globais', id='applications', disabled=True)
            yield Button('Casa inteligente', id='household', disabled=True)
            yield Button('Segurança', id='security')
            with Horizontal(classes='actions'):
                yield Button('Recarregar resumo', id='refresh')
                yield Button('Ajuda', id='help')
            yield block('Consultas sem sudo. Rede, autenticação e serviços não são alterados ao abrir.', classes='muted')
        yield Footer()

    def on_mount(self):
        self.load()

    def on_screen_resume(self):
        if self.app.service.data is not None and not self.app.service.cache_current:
            self.load()
        self.render_observations()

    def render_observations(self):
        sections = []
        analysis = self.app.service.analysis_summary()
        if analysis:
            from .analysis_text import summary_text
            from .model import DOMAINS
            sections.append('Análise · ' + DOMAINS.get(analysis['domain'], 'Verificação rápida') + '\n' +
                            summary_text(analysis, compact=True))
        observed = self.app.last_observation
        if observed:
            stale = (observed.get('generation') != self.app.service.observation_generation
                     or time.monotonic() - observed.get('monotonic_at', 0) > 60)
            sections.append('Última leitura HOME em memória' + (' [desatualizada]' if stale else '') + ': ' + observed['captured_at'] + '\n' +
                str(observed['decisions']) + ' diferenças por decidir · ' + str(observed['unknown']) +
                ' indisponíveis · ' + str(observed['excluded']) + ' preservados. Só o âmbito lido.')
        if sections and self.query('#observation'):
            self.query_one('#observation', Static).update(literal('\n\n'.join(sections)))

    def load(self, refresh=False):
        self.started = time.monotonic()
        for name in ('search', 'changes', 'analyze', 'operations', 'applications', 'household'):
            self.query_one('#' + name, Button).disabled = True
        self.query_one('#reading', Static).update(literal('A atualizar catálogo e referência Git…'))
        self.begin(lambda: self.app.service.overview(refresh=refresh), self.loaded)

    def read_failed(self, error):
        super().read_failed(error)
        self.query_one('#operations', Button).disabled = False

    def action_cancel_read(self):
        super().action_cancel_read()
        self.query_one('#operations', Button).disabled = False

    def loaded(self, data):
        git = data['git']
        revision = git['branch'] + ' · ' + git['revision'][:12] if git['available'] else 'Git indisponível'
        lines = [data['machine'] + ' · perfil ' + data['profile'],
                 'Checkout: ' + data['checkout'], 'Referência: ' + revision,
                 'Catálogo/Git em memória desde ' + data['captured_at']]
        if data['registered_checkout'] != data['checkout']:
            lines.append('Launcher global: ' + (data['registered_checkout'] or 'registo indisponível'))
        self.query_one('#reading', Static).update(literal('\n'.join(lines)))
        count = str(data['proposals']) if data['proposals'] is not None else 'desconhecido'
        self.query_one('#proposals', Static).update(literal('Propostas no checkout: ' + count + ' (não são problemas do Fedora).'))
        self.render_observations()
        for name in ('search', 'changes', 'analyze', 'operations', 'applications', 'household'):
            self.query_one('#' + name, Button).disabled = False
        self.app.metrics['initial_read_seconds'] = time.monotonic() - self.started
        self.query_one('#search', Button).focus()

    def on_button_pressed(self, event: Button.Pressed):
        if self.common_button(event):
            return
        if event.button.id == 'search':
            self.app.push_screen(SearchScreen())
        elif event.button.id == 'changes':
            self.app.push_screen(ChangesScreen())
        elif event.button.id == 'operations':
            self.app.push_screen(OperationsScreen())
        elif event.button.id == 'analyze':
            self.app.push_screen(AnalysisScreen())
        elif event.button.id == 'applications':
            from .application_screens import ApplicationScreen
            self.app.push_screen(ApplicationScreen())
        elif event.button.id == 'household':
            self.app.push_screen(HouseholdScreen())
        elif event.button.id == 'security':
            from .security_screens import SecurityScreen
            self.app.push_screen(SecurityScreen())
        elif event.button.id == 'refresh':
            self.load(refresh=True)


class HouseholdScreen(TaskScreen):
    """Passive household view; no runtime calls, service activation or active probes."""
    def compose(self) -> ComposeResult:
        yield Header(show_clock=False)
        with VerticalScroll(id='body'):
            yield block('Casa inteligente', classes='heading')
            yield block('A consultar estado passivo…', id='reading')
            yield Button('Estado', id='household-status')
            yield Button('Arquitetura e dependências', id='household-plan')
            yield block('CLI: sysworkspace home doctor --active\n'
                        'Home Assistant: sysworkspace home service plan\n'
                        'Abrir este ecrã não arranca serviços nem executa sondas ativas.')
        yield Footer()

    def on_mount(self):
        self.load('status')

    def load(self, action):
        from workstation_core import household
        root = self.app.service.context.root
        operation = (lambda: household.architecture(root)) if action == 'plan' else (lambda: household.observe(root))
        self.begin(operation, lambda data: self.query_one('#reading', Static).update(literal(household.render(data))))

    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == 'household-status':
            self.load('status')
        elif event.button.id == 'household-plan':
            self.load('plan')


class SearchScreen(TaskScreen):
    def compose(self) -> ComposeResult:
        yield Header()
        yield block('Pesquisar componentes · nome, finalidade, comando ou caminho', classes='heading')
        yield Input(placeholder='VPN, som, arranque, discos, atalhos…', id='query', max_length=512, disabled=True)
        yield block('Enter abre o resultado. Tab entra na lista. Aproximações são assinaladas.', id='reading')
        yield OptionList(id='results', markup=False)
        with Horizontal(classes='actions'):
            yield Button('Voltar', id='back')
            yield Button('Atualizar catálogo', id='refresh')
            yield Button('Ajuda', id='help')
        yield Footer()

    def on_mount(self):
        self.load()

    def on_screen_resume(self):
        if not self.app.service.cache_current:
            self.load()

    def load(self, refresh=False):
        self.query_one('#query', Input).disabled = True
        self.query_one('#results', OptionList).clear_options()
        self.query_one('#reading', Static).update(literal('A atualizar o catálogo; sem analisar a máquina…'))
        def collect():
            if refresh:
                self.app.service.invalidate()
            self.app.service.initialize()
        self.begin(collect, self.loaded)

    def loaded(self, result):
        query = self.query_one('#query', Input)
        query.disabled = False
        self.update_results(query.value)
        query.focus()

    def update_results(self, query):
        if not self.app.service.cache_current:
            return
        started = time.monotonic()
        rows = self.app.service.search(query)
        options = self.query_one('#results', OptionList)
        options.clear_options()
        options.add_options([Option(literal(row['name'] + ' · ' + row['domain'] +
                                           (' · aproximado' if row['approximate'] else '')), id=row['id']) for row in rows])
        options.highlighted = 0 if rows else None
        self.query_one('#reading', Static).update(literal(
            str(len(rows)) + ' resultados' if rows else 'Sem resultados. Tentar outra finalidade, comando ou caminho.'))
        self.app.metrics['last_search_seconds'] = time.monotonic() - started

    def on_input_changed(self, event: Input.Changed):
        self.update_results(event.value)

    def on_input_submitted(self, event: Input.Submitted):
        options = self.query_one('#results', OptionList)
        if options.highlighted is not None:
            self.app.push_screen(ComponentScreen(options.get_option_at_index(options.highlighted).id))

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        self.app.push_screen(ComponentScreen(event.option.id))

    def on_button_pressed(self, event: Button.Pressed):
        if not self.common_button(event) and event.button.id == 'refresh':
            self.load(refresh=True)


class ComponentScreen(TaskScreen):
    def __init__(self, resource):
        super().__init__()
        self.resource = resource
        self.related_ids = []
        self.sources = []
        self.component_loaded = False

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id='body'):
            yield block('A ler componente…', id='reading', classes='heading')
            yield block('', id='component-summary')
            with Horizontal(classes='actions'):
                yield Button('Comparar HOME', id='compare')
                yield Button('Copiar resumo', id='copy')
            yield Button('Fontes e ações', id='source-actions')
            yield Button('Analisar este componente', id='analyze-component')
            with Collapsible(title='Onde alterar · fontes e destinos', id='sources'):
                yield block('', id='source-detail')
            with Collapsible(title='Relações e impacto conhecido', id='relations'):
                yield block('As relações preservam direção, confiança e evidência; não são um mapa de impacto completo.')
                yield OptionList(id='related', markup=False)
                yield block('', id='evidence')
            with Collapsible(title='Como alterar, validar e recuperar'):
                yield block('', id='procedures')
            with Horizontal(classes='actions'):
                yield Button('Voltar', id='back')
                yield Button('Ajuda', id='help')
        yield Footer()

    def on_mount(self):
        self.begin(lambda: self.app.service.component(self.resource), self.loaded)

    def on_screen_resume(self):
        if self.component_loaded:
            # Cached evidence/source projection only; never a host recollection.
            self.begin(lambda: self.app.service.component(self.resource), self.loaded)

    def loaded(self, data):
        self.component_loaded = True
        self.sources = data['sources']
        self.query_one('#reading', Static).update(literal(data['name'] + ' · ' + data['domain']))
        summary = [data['purpose'], data['machine_state'],
                   'Responsável: ' + data['manager'] + ' · ' + data['classification']]
        if data['exclusion']:
            summary.append('Preservação/exclusão explícita: ' + str(data['exclusion'].get('reason', data['exclusion'])))
        if data.get('write_hold'):
            summary.append('Escrita guiada suspensa: ' + data['write_hold']['reason'])
        self.query_one('#component-summary', Static).update(literal('\n'.join(summary)))
        self.query_one('#source-detail', Static).update(literal('\n\n'.join(
            str(row.get('source') or 'Link declarado no manifesto') + '\n→ ' + str(row.get('native_target'))
            for row in data['sources']) or 'Não há uma fonte de deployment neste âmbito.'))
        related = self.query_one('#related', OptionList)
        related.clear_options()
        related.add_options([Option(literal(('← ' if row['direction'] == 'incoming' else '→ ') +
                                           row['relation'] + ': ' + row['name'] + ' · ' + CONFIDENCE.get(row['confidence'], row['confidence'])),
                                    id=str(index)) for index, row in enumerate(data['relations'])])
        self.related_ids = [row['id'] for row in data['relations']]
        self.query_one('#evidence', Static).update(literal('\n'.join(str(row['evidence']) for row in data['relations'])))
        self.query_one('#procedures', Static).update(literal('\n'.join(
            label + ': ' + str(data['procedures'][key]) for key, label in
            (('change', 'Alterar'), ('validate', 'Validar'), ('recover', 'Recuperar')))))
        self.copy_text = component_text(data)

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        self.app.push_screen(ComponentScreen(self.related_ids[int(event.option.id)]))

    def on_button_pressed(self, event: Button.Pressed):
        if not self.common_button(event) and event.button.id == 'compare':
            self.app.push_screen(ChangesScreen(self.resource))
        elif event.button.id == 'source-actions':
            from .source_screens import SourcesScreen
            self.app.push_screen(SourcesScreen(self.sources))
        elif event.button.id == 'analyze-component':
            from .analysis_screens import AnalysisResultsScreen
            self.app.push_screen(AnalysisResultsScreen(component=self.resource))


class FindingScreen(TaskScreen):
    def __init__(self, finding):
        super().__init__()
        self.finding = finding

    def compose(self) -> ComposeResult:
        item = self.finding
        self.copy_text = '\n'.join(str(item.get(k, '')) for k in
                                   ('title', 'resource', 'reason', 'source', 'target', 'captured_at', 'scope', 'recovery'))
        yield Header()
        with VerticalScroll(id='body'):
            yield block(item['title'], classes='heading')
            yield block(item['reason'])
            yield block('Responsável: ' + MANAGERS.get(item['owner'], item['owner']) + ' · Gravidade: ' + SEVERITY.get(item['severity'], item['severity']) +
                        ' · Confiança: ' + CONFIDENCE.get(item['confidence'], item['confidence']))
            yield block('Leitura: ' + item['captured_at'] + '\nÂmbito: ' + item['scope'])
            yield block('Origem: ' + str(item.get('source')) + '\nDestino: ' + str(item.get('target')))
            yield block('Dimensões: ' + ', '.join(item.get('dimensions', ())))
            yield block('Recuperação: ' + item['recovery'])
            yield block('Decisão pendente. Manter localmente não grava nem ignora a diferença. Outras ações exigem rever e confirmar um plano.')
            if item['category'] == 'difference':
                from .operations import HomeOperations
                try:
                    resource = HomeOperations(self.app.service).resource(item['resource'])
                except ValueError as error:
                    yield block('Operação guiada indisponível: ' + str(error))
                else:
                    with Horizontal(classes='actions'):
                        yield Button('Repor commit escolhido', id='restore')
                        yield Button('Adotar campos locais', id='adopt', disabled=not resource['desired'].get('capture'))
                    yield Button('Aplicar proposta do checkout', id='apply-proposal')
            with Horizontal(classes='actions'):
                yield Button('Manter localmente por agora', id='keep')
            with Horizontal(classes='actions'):
                yield Button('Copiar detalhes', id='copy')
                yield Button('Voltar', id='back')
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed):
        if self.common_button(event):
            return
        if event.button.id == 'keep':
            self.notify('Configuração preservada. Diferença continua visível e não foi versionada.')
            self.action_back()
        elif event.button.id in ('restore', 'adopt', 'apply-proposal'):
            from .operation_screens import HomePlanScreen
            action = {'restore': 'restore-approved', 'adopt': 'adopt-local', 'apply-proposal': 'apply-checkout'}[event.button.id]
            self.app.push_screen(HomePlanScreen(self.finding['resource'], action))


class ChangesScreen(TaskScreen):
    def __init__(self, component=None):
        super().__init__()
        self.component = component
        self.findings = []
        self.last_reading = None
        self.last_generation = None
        self.read_started = None

    def compose(self) -> ComposeResult:
        yield Header()
        yield block('Alterações · comparar fontes do checkout com HOME', classes='heading')
        yield block('Leitura seletiva em curso… Sem sudo; não recolhe ficheiros privados recursivamente.', id='reading')
        yield OptionList(id='findings', markup=False)
        with Horizontal(classes='actions'):
            yield Button('Voltar', id='back')
            yield Button('Cancelar leitura', id='cancel')
            yield Button('Ler novamente', id='refresh')
        yield Footer()

    def on_mount(self):
        self.load()

    def load(self):
        self.read_started = time.monotonic()
        self.query_one('#reading', Static).update(literal('A comparar os alvos declarados… ' +
            ('A lista anterior está em cache; não autoriza escritas.' if self.last_reading else 'Sem alterações à máquina.')))
        self.begin(lambda: self.app.service.changes(self.component, refresh=True) if self.last_reading else
                   self.app.service.changes(self.component), self.loaded)

    def on_screen_resume(self):
        if self.last_reading:
            self.query_one('#reading', Static).update(literal('Resultado anterior em cache: ' + self.last_reading +
                (' [desatualizado]' if self.last_generation != self.app.service.observation_generation else '') +
                '\nUsar “Ler novamente” após alterar um ficheiro. Só HOME selecionado; não prova saúde global.'))

    def loaded(self, data):
        self.last_reading = data['captured_at']
        self.last_generation = data['observation_generation']
        self.findings = data['findings']
        counts = {kind: sum(row['category'] == kind for row in self.findings)
                  for kind in ('problem', 'difference', 'unknown', 'excluded')}
        self.app.last_observation = dict(captured_at=data['captured_at'], decisions=counts['difference'],
            unknown=counts['unknown'], excluded=counts['excluded'], scope=data['scope'],
            generation=data['observation_generation'], monotonic_at=self.read_started or time.monotonic())
        self.query_one('#reading', Static).update(literal(
            'Leitura ' + data['captured_at'] + (' [desatualizada durante a recolha]' if data['stale'] else '') + '\n' + data['scope'] + '\n' +
            'Nesta comparação: ' + str(counts['difference']) + ' diferenças por decidir · ' +
            str(counts['unknown']) + ' indisponíveis · ' + str(counts['excluded']) + ' preservados.\n'
            'Diferença não prova defeito; aplicar checkout não é repor um commit aprovado.'))
        options = self.query_one('#findings', OptionList)
        options.clear_options()
        labels = dict(problem='Problema', difference='Por decidir', unknown='Indisponível', excluded='Preservado')
        options.add_options([Option(literal(labels.get(row['category'], row['category']) + ' · ' +
                                            str(row.get('target') or row['resource'])), id=str(index))
                             for index, row in enumerate(self.findings)])
        if self.findings:
            options.highlighted = 0
            options.focus()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        self.app.push_screen(FindingScreen(self.findings[int(event.option.id)]))

    def on_button_pressed(self, event: Button.Pressed):
        if not self.common_button(event) and event.button.id == 'refresh':
            self.load()


class OperationsScreen(TaskScreen):
    def __init__(self):
        super().__init__()
        self.operations = []

    def compose(self) -> ComposeResult:
        yield Header()
        yield block('Recuperar · escolher uma operação HOME', classes='heading')
        yield block('A consultar metadados dos journals…', id='reading')
        yield Button('Consultar operações RPM', id='rpm-history')
        yield OptionList(id='operations-list', markup=False)
        with Horizontal(classes='actions'):
            yield Button('Voltar', id='back')
            yield Button('Ajuda', id='help')
        yield Footer()

    def on_mount(self):
        self.begin(self.app.service.operations, self.loaded)

    def loaded(self, data):
        self.operations = data['operations'] or []
        self.query_one('#reading', Static).update(literal(data['scope'] + '\nLeitura: ' + data['captured_at'] +
            ('\nSem operações legíveis neste âmbito.' if data['available'] and not self.operations else '')))
        options = self.query_one('#operations-list', OptionList)
        options.add_options([Option(literal(str(row.get('updated') or 'Data indisponível') + ' · ' +
                                            RESULTS.get(row.get('status'), str(row.get('status'))) + ' · ' +
                                            ', '.join(row.get('targets', [])) + '\n' + str(row.get('backup'))), id=str(index))
                             for index, row in enumerate(self.operations)])
        if self.operations:
            options.highlighted = 0
            options.focus()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        self.app.push_screen(OperationScreen(self.operations[int(event.option.id)]))

    def on_button_pressed(self, event: Button.Pressed):
        if not self.common_button(event) and event.button.id == 'rpm-history':
            from .package_screens import PackageHistoryScreen
            self.app.push_screen(PackageHistoryScreen())


class OperationScreen(TaskScreen):
    def __init__(self, operation):
        super().__init__()
        self.operation = operation

    def compose(self) -> ComposeResult:
        row = self.operation
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Operação HOME selecionada', classes='heading')
            yield block('Backup: ' + str(row.get('backup')) + '\nResultado: ' + RESULTS.get(row.get('status'), str(row.get('status'))) +
                        '\nRegistos: ' + str(row.get('records', 'indisponível')))
            yield block('Reaplicar uma referência Git, desfazer esta transação e recuperar uma interrupção são ações diferentes.\n'
                        'Esta consulta não testa conflitos nem autoriza recuperação. Não seleciona automaticamente a última operação.')
            yield block('Procedimento: docs/RECOVERY.md. CLI existente: sysworkspace rollback home --help')
            if row.get('status') not in ('unknown', 'external-or-missing-uninspected'):
                with Horizontal(classes='actions'):
                    yield Button('Desfazer esta transação', id='rollback-selected', disabled=row.get('status') != 'applied')
                    yield Button('Recuperar interrupção', id='recover-selected', disabled=not row.get('incomplete'))
            yield Button('Voltar', id='back')
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed):
        if not self.common_button(event) and event.button.id in ('rollback-selected', 'recover-selected'):
            from .operation_screens import RecoveryPlanScreen
            action = 'rollback' if event.button.id == 'rollback-selected' else 'recover'
            self.app.push_screen(RecoveryPlanScreen(self.operation['backup'], action))


class AnalysisScreen(TaskScreen):
    def compose(self) -> ComposeResult:
        from .model import DOMAINS
        yield Header()
        yield block('Analisar máquina · escolher âmbito', classes='heading')
        yield block('Enter inicia leituras selecionadas. Até quatro sondas em simultâneo, com limite de tempo.\n'
                    'Sem sudo, alterações ou diálogos de autenticação. Dados privados/workloads excluídos.')
        yield OptionList(Option(literal('Verificação rápida · declarações principais e operações pendentes'), id='quick'),
                         *[Option(literal(label), id=domain) for domain, label in DOMAINS.items()],
                         id='analysis-domains', markup=False)
        with Horizontal(classes='actions'):
            yield Button('Voltar', id='back')
            yield Button('Ajuda', id='help')
        yield Footer()

    def on_mount(self):
        self.query_one('#analysis-domains', OptionList).highlighted = 0
        self.query_one('#analysis-domains', OptionList).focus()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        from .analysis_screens import AnalysisResultsScreen
        self.app.push_screen(AnalysisResultsScreen(event.option.id))

    def on_button_pressed(self, event: Button.Pressed):
        self.common_button(event)


class WorkspaceApp(App):
    TITLE = 'sysworkspace'
    BINDINGS = [Binding('ctrl+q', 'quit', 'Sair', priority=True)]
    ENABLE_COMMAND_PALETTE = False
    CSS = """
    Screen { layout: vertical; }
    #body { height: 1fr; padding: 0 2; }
    Static { height: auto; margin-bottom: 1; }
    HomeScreen Static { margin-bottom: 0; }
    .heading { text-style: bold; margin: 1 0; }
    .muted { color: $text-muted; }
    .actions { height: auto; min-height: 3; }
    .actions Button { margin-right: 1; min-width: 12; }
    OptionList { height: 1fr; min-height: 3; }
    #related { height: 8; }
    Collapsible { height: auto; }
    #help-panel { width: 74; max-width: 95%; height: auto; max-height: 95%;
                  border: solid $accent; background: $surface; padding: 1 2; }
    HelpScreen { align: center middle; }
    """

    def __init__(self, service, **kwargs):
        super().__init__(**kwargs)
        self.service = service
        self.metrics = {}
        self.operation_running = False
        self.last_observation = None
        self.native_history_revision = 0

    def action_quit(self):
        if self.operation_running:
            self.notify('Transação em curso; esperar pelo resultado. Os journals permitem recuperação após interrupção externa.')
        else:
            self.exit()

    def get_default_screen(self):
        return HomeScreen()
