"""Explicit public certificate queries and declared service topology, without writes."""
from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Footer, Header, Input, OptionList, Select, Static
from textual.widgets.option_list import Option

from ..security_center import certificates
from ..security_center.audit import Center
from ..security_center.cli import certificate_text
from ..security_center.presentation import EVIDENCE
from ..security_center.registry import Registry
from .tui import TaskScreen, block, literal


class SecurityServicesScreen(TaskScreen):
    DEFAULT_CSS = 'SecurityServicesScreen #credential-services { height: 6; }'

    def __init__(self, report, *, registry=None):
        super().__init__()
        self.report = report
        self.registry = registry
        self.records = {}
        metadata = report.get('sections', {}).get('machine-credentials', {}).get('data') or {}
        self.rows = metadata.get('services') or []
        self.candidates = (metadata.get('certificate_candidates') or {}).get('candidates') or []

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Serviços e certificados · só leitura selecionada', classes='heading')
            yield block('Unidades declaradas não cobrem todas as credenciais do Fedora ou de projetos.', id='reading')
            yield OptionList(*(Option(literal(row['unit'] + ' · ' + row['scope'] + ' · ' + EVIDENCE[row['runtime_status']]),
                                      id=str(index)) for index, row in enumerate(self.rows)), id='credential-services')
            yield block('Consultar só o primeiro bloco público de um certificado PEM')
            yield Select([('Escolher candidato público ou indicar caminho', '')] +
                [(literal('Candidato Cockpit · ' + Path(row['path']).name), row['path']) for row in self.candidates],
                value='', allow_blank=False, id='certificate-candidate')
            yield Input(placeholder='Caminho exato .crt, .cert ou .pem; nunca uma chave', id='certificate-path', max_length=4096)
            yield Select([('Sem comparação com identidade', '')], value='', allow_blank=False, id='certificate-identity')
            yield block('Nenhum certificado é aberto automaticamente.', id='certificate-result')
        with Horizontal(classes='actions'):
            yield Button('Voltar', id='back')
            yield Button('Consultar público', id='certificate-read')
            yield Button('Guia', id='certificate-guide')
        yield Footer()

    def on_mount(self):
        context = self.app.service.context
        if self.registry is None and not Center(context.root, context.home).native:
            return
        def collect():
            registry = self.registry or Registry.for_repository(context.root)
            return registry.read()['state']['credentials']
        self.begin(collect, self.metadata_loaded)

    def metadata_loaded(self, records):
        self.records = records
        self.query_one('#certificate-identity', Select).set_options([('Sem comparação com identidade', '')] +
            [(literal(row['purpose'] + ' · ' + key), key) for key, row in records.items() if row['type'] == 'tls'])
        self.query_one('#certificate-identity', Select).value = ''

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        if event.option_list.id == 'credential-services':
            self.app.push_screen(SecurityServiceDetail(self.rows[int(event.option.id)]))

    def on_select_changed(self, event: Select.Changed):
        if event.select.id == 'certificate-candidate' and isinstance(event.value, str) and event.value:
            self.query_one('#certificate-path', Input).value = event.value

    def on_button_pressed(self, event: Button.Pressed):
        if self.common_button(event):
            return
        if event.button.id == 'certificate-guide':
            from .analysis_screens import ProcedureScreen
            self.app.push_screen(ProcedureScreen('domains/security/CENTER.md'))
        elif event.button.id == 'certificate-read':
            raw = self.query_one('#certificate-path', Input).value.strip()
            if not raw:
                self.query_one('#reading', Static).update(literal('Escolher um ficheiro público exato antes da consulta.'))
                return
            context = self.app.service.context
            path = context.home / raw[2:] if raw.startswith('~/') else Path(raw)
            if not path.is_absolute():
                path = context.home / path
            center = Center(context.root, context.home)
            if not center.native and not path.is_relative_to(context.home):
                self.query_one('#reading', Static).update(literal('HOME alternativo: não consultar certificados do anfitrião real.'))
                return
            key = self.query_one('#certificate-identity', Select).value
            record = self.records.get(key)
            self.query_one('#certificate-read', Button).disabled = True
            def collect():
                observed = certificates.inspect(path, center.reader)
                data = dict(certificate=observed, credentials_changed=False)
                if record:
                    data['metadata_comparison'] = certificates.compare(record, observed)
                return data
            self.begin(collect, self.certificate_loaded)

    def certificate_loaded(self, data):
        self.query_one('#certificate-result', Static).update(literal(certificate_text(data)))
        self.query_one('#reading', Static).update(literal('Leitura pública concluída; confiança e consumidor efetivo continuam por verificar.'))
        self.query_one('#certificate-read', Button).disabled = False

    def read_failed(self, error):
        super().read_failed(error)
        self.query_one('#certificate-read', Button).disabled = False

    def action_cancel_read(self):
        super().action_cancel_read()
        self.query_one('#certificate-read', Button).disabled = False


class SecurityServiceDetail(TaskScreen):
    def __init__(self, row):
        super().__init__()
        self.row = row

    def compose(self) -> ComposeResult:
        row = self.row
        yield Header()
        with VerticalScroll(id='body'):
            yield block(row['unit'], classes='heading')
            yield block(('Contexto do grupo: ' if row.get('purpose_evidence') == 'group-context-only' else 'Descrição declarada: ') +
                        row['declared_purpose'] if row.get('declared_purpose') else
                        'Finalidade não declarada nesta fonte; não foi inferida pelo nome.')
            yield block('Evidência de fontes/metadados, sem prova de todos os consumidores de credenciais.', id='reading')
            yield block('Gestor da fonte: ' + ('system.py' if row['scope'] == 'system' else 'manage.py') +
                        '\nFonte Git: ' + row['source'] +
                        ('\nSó controlo da unidade; o fragmento pode pertencer a um pacote.' if row.get('source_kind') == 'unit-control-only'
                         else '\nDestino Linux: ' + row['target']))
            for control in row.get('declared_controls', []):
                labels = {'enable': 'Arranque declarado', 'disable': 'Desativação declarada',
                          'restart': 'Reinício quando aplicado o grupo', 'requires-unit': 'Pré-requisito do grupo'}
                yield block(labels[control['control']] + ' · grupo ' + control['group'])
            yield block('Runtime · ' + EVIDENCE[row['runtime_status']] + '\n' + row.get('observed_at', 'data indisponível'))
            for key, value in (row.get('runtime') or {}).items():
                yield block(key + ': ' + (value or 'não declarado nesta propriedade'))
            yield block('Diretivas do fragmento: não inspecionadas; só controlo da unidade.' if row.get('source_kind') == 'unit-control-only' else
                        'Diretivas presentes na fonte, sem valores: ' +
                        (', '.join(row['credential_directive_presence']) or 'nenhuma destas diretivas'))
            for key, values in row['declared_relations'].items():
                yield block(key + ' declarado: ' + (', '.join(values) or 'sem relações suportadas'))
            yield block('Alterar a fonte pelo gestor existente e rever o seu plano/backup. Esta vista não aplica grupos, lê secrets ou prova uso de chaves.')
        with Horizontal(classes='actions'):
            yield Button('Voltar', id='back')
            yield Button('Ajuda', id='help')
        yield Footer()
