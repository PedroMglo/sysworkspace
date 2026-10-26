"""Private metadata journeys. No native credential executor or secret entry forms."""
import asyncio

from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Checkbox, Footer, Header, Input, OptionList, Select, SelectionList, Static, TextArea
from textual.widgets.option_list import Option

from ..security_center.audit import Center
from ..security_center.metadata_operations import FIELDS, MetadataOperations, describe
from ..security_center.model import STAGES, TYPES, credential, timestamp
from ..security_center.presentation import REASON_LABELS, RESULT_LABELS, STAGE_LABELS, TYPE_LABELS, yes_no
from ..security_center.registry import Registry, review
from .model import safe_text
from .tui import TaskScreen, block, literal


class SecurityRegistryScreen(TaskScreen):
    DEFAULT_CSS = 'SecurityRegistryScreen #identities { height: 8; min-height: 4; }'

    def __init__(self, registry=None, *, scanner=None):
        super().__init__()
        self.registry = registry
        self._injected_registry = registry is not None
        self.scanner = scanner
        self.data = None
        self.operations = None

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Identidades e rotações · registo privado', classes='heading')
            yield block('A consultar metadados revistos…', id='reading')
            yield block('', id='security-registry')
            yield Input(placeholder='Pesquisar finalidade, responsável ou destino · só neste registo privado',
                        id='identity-search', max_length=512, disabled=True)
            yield OptionList(id='identities', disabled=True)
        with Horizontal(classes='actions'):
            yield Button('Voltar', id='back')
            yield Button('Registar identidade', id='identity-new', disabled=True)
            yield Button('Histórico', id='identity-history', disabled=True)
            yield Button('Atualizar', id='identity-refresh')
        yield Footer()

    def on_mount(self):
        self.load()

    def load(self):
        context = self.app.service.context
        if not self._injected_registry and not Center(context.root, context.home).native:
            self.query_one('#reading', Static).update(literal('HOME alternativo: registo da conta real não consultado.'))
            return
        self.query_one('#identity-refresh', Button).disabled = True
        def collect():
            registry = self.registry or Registry.for_repository(self.app.service.context.root)
            return registry, registry.read()
        self.begin(collect, self.loaded)

    def loaded(self, result):
        self.registry, self.data = result
        self.operations = MetadataOperations(self.registry, **({'scanner': self.scanner} if self.scanner else {}))
        data = self.data
        self.query_one('#reading', Static).update(literal('Leitura privada · revisão ' + str(data['revision']) + '\n' + data['authority']))
        self.query_one('#security-registry', Static).update(literal(
            'Nenhuma identidade revista. O inventário não é importado automaticamente.' if not data['state']['credentials'] else
            'Escolher uma identidade ou plano. Relações/provas declaradas; sem verificação nativa de acesso.'))
        self.query_one('#identity-search', Input).disabled = False
        self.filter_options()
        for name in ('identity-new', 'identity-history', 'identity-refresh'):
            self.query_one('#' + name, Button).disabled = False

    def filter_options(self):
        data = self.data
        if data is None:
            return
        needle = self.query_one('#identity-search', Input).value.casefold().split()
        options = self.query_one('#identities', OptionList)
        options.clear_options()
        for key, row in data['state']['credentials'].items():
            haystack = ' '.join([key, row['purpose'], row['owner'], row['provider'], row['fingerprint'] or '',
                                 *row['destinations']]).casefold()
            if all(token in haystack for token in needle):
                options.add_option(Option(literal(row['purpose'] + ' · ' + key), id='identity-' + key))
        for key, row in data['state']['rotations'].items():
            selected = row['credential_snapshot']
            haystack = ' '.join([key, row['credential_id'], selected['purpose'], selected['owner'],
                                *selected['destinations']]).casefold()
            if all(token in haystack for token in needle):
                options.add_option(Option(literal('Plano · ' + selected['purpose'] + ' · ' + key), id='operation-' + key))
        options.disabled = False

    def on_input_changed(self, event: Input.Changed):
        if event.input.id == 'identity-search':
            self.filter_options()

    def on_screen_resume(self):
        if self.data is not None:
            self.load()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        key = event.option.id or ''
        if key.startswith('identity-'):
            self.app.push_screen(SecurityIdentityScreen(self.operations, self.data, key[len('identity-'):]))
        elif key.startswith('operation-'):
            self.app.push_screen(SecurityEvidenceScreen(self.operations, self.data, key[len('operation-'):]))

    def on_button_pressed(self, event: Button.Pressed):
        if self.common_button(event):
            return
        if event.button.id == 'identity-refresh':
            self.load()
        elif event.button.id == 'identity-new' and self.data is not None:
            self.app.push_screen(SecurityIdentityEditor(self.operations, self.data))
        elif event.button.id == 'identity-history' and self.data is not None:
            self.app.push_screen(SecurityMetadataHistory(self.operations, self.data))


class SecurityIdentityScreen(TaskScreen):
    def __init__(self, operations, data, identifier):
        super().__init__()
        self.operations, self.data, self.identifier = operations, data, identifier

    def compose(self) -> ComposeResult:
        row = self.data['state']['credentials'][self.identifier]
        yield Header()
        with VerticalScroll(id='body'):
            yield block(row['purpose'], classes='heading')
            yield block('Revisão ' + str(self.data['revision']) + ' · metadados privados; acesso real não testado.', id='reading')
            for key, title in FIELDS.items():
                yield block(title + ': ' + describe(row[key]))
            yield block('Relações declaradas; não são provas de uso. Nenhum segredo deve ser introduzido nestes campos.')
        with Horizontal(classes='actions'):
            yield Button('Voltar', id='back')
            yield Button('Editar metadados', id='identity-edit')
            yield Button('Planear rotação', id='identity-rotation')
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed):
        if self.common_button(event):
            return
        if event.button.id == 'identity-edit':
            self.app.push_screen(SecurityIdentityEditor(self.operations, self.data, self.identifier))
        elif event.button.id == 'identity-rotation':
            self.app.push_screen(SecurityRotationEditor(self.operations, self.data, self.identifier))


class SecurityIdentityEditor(TaskScreen):
    DEFAULT_CSS = 'SecurityIdentityEditor TextArea { height: 5; } SecurityIdentityEditor SelectionList { height: 6; }'

    def __init__(self, operations, data, identifier=None):
        super().__init__()
        self.operations, self.data, self.identifier = operations, data, identifier
        self.original = data['state']['credentials'].get(identifier, dict(id='', type='ssh', purpose='', owner='',
            fingerprint=None, provider='', state='observed', reviewed_at=None, rotation='', dependencies=[], destinations=[]))

    def compose(self) -> ComposeResult:
        row = self.original
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Editar metadados privados' if self.identifier else 'Registar identidade · só metadados', classes='heading')
            yield block('Sem PINs, passwords, tokens ou conteúdo de chaves. Guardar não altera a identidade real.', id='reading')
            yield block('Identificador lógico, por exemplo ssh-pessoal')
            yield Input(row['id'], id='identity-id', disabled=self.identifier is not None, max_length=64)
            yield block('Tipo revisto; SSH sem fornecedor conhecido não é automaticamente FIDO2')
            yield Select([(TYPE_LABELS[kind], kind) for kind in TYPES], value=row['type'], allow_blank=False, id='identity-type')
            for key in ('purpose', 'owner', 'provider', 'fingerprint', 'state', 'rotation'):
                yield block(FIELDS[key])
                yield Input(row[key] or '', id='identity-' + key, max_length=512)
            yield block('Dependências declaradas · Espaço seleciona; nenhuma relação é inferida')
            yield SelectionList(*[(literal(other['purpose'] + ' · ' + key), key, key in row['dependencies'])
                for key, other in self.data['state']['credentials'].items() if key != self.identifier], id='identity-dependencies')
            yield block('Destinos lógicos conhecidos · um por linha; não se efetuam ligações')
            yield TextArea('\n'.join(row['destinations']), id='identity-destinations')
            yield Checkbox('Marcar estes metadados como revistos agora; não comprova acesso/recuperação', id='identity-reviewed')
        with Horizontal(classes='actions'):
            yield Button('Voltar sem guardar', id='back')
            yield Button('Rever diferenças', id='identity-preview')
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed):
        if self.common_button(event):
            return
        if event.button.id == 'identity-preview':
            row = dict(self.original)
            for key in ('id', 'purpose', 'owner', 'provider', 'fingerprint', 'state', 'rotation'):
                row[key] = self.query_one('#identity-' + key, Input).value.strip()
            row['fingerprint'] = row['fingerprint'] or None
            row['type'] = self.query_one('#identity-type', Select).value
            row['dependencies'] = self.query_one('#identity-dependencies', SelectionList).selected
            destinations = self.query_one('#identity-destinations', TextArea).text
            if len(destinations) > 64 * 513:
                self.query_one('#reading', Static).update(literal('Lista de destinos demasiado extensa; rever os limites do modelo.'))
                return
            row['destinations'] = [line.strip() for line in destinations.splitlines() if line.strip()]
            if self.query_one('#identity-reviewed', Checkbox).value:
                row['reviewed_at'] = timestamp()
            try:
                row = credential(row)
                if self.identifier is None and row['id'] in self.data['state']['credentials']:
                    raise ValueError('Este identificador já existe; selecionar a identidade e usar Editar metadados')
                if self.identifier is not None and row['id'] != self.identifier:
                    raise ValueError('A edição não pode mudar a identidade selecionada')
            except ValueError as error:
                self.query_one('#reading', Static).update(literal('Metadados inválidos: ' + str(error)))
                return
            self.app.push_screen(SecurityMetadataReview(self.operations, self.data, dict(action='identity', metadata=row)))


class SecurityMetadataReview(TaskScreen):
    def __init__(self, operations, data, request):
        super().__init__()
        self.operations, self.data, self.request = operations, data, request
        self.prepared = None
        self.writing = False
        self.completed = False

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Rever gravação privada · nenhuma operação de credenciais', classes='heading')
            yield block('A validar a proposta e verificar segredos…', id='reading')
            yield block('', id='metadata-diff')
            yield Checkbox('Confirmo guardar apenas estes metadados privados e preservar o histórico', id='metadata-ack', disabled=True)
        with Horizontal(classes='actions'):
            yield Button('Voltar sem guardar', id='back')
            yield Button('Guardar metadados', id='metadata-record', disabled=True)
        yield Footer()

    def on_mount(self):
        self.begin(lambda: self.operations.prepare(self.request, self.data['digest']), self.loaded)

    def loaded(self, prepared):
        self.prepared = prepared
        self.query_one('#metadata-diff', Static).update(literal(prepared['summary']))
        changed = prepared['proposal']['changed']
        self.query_one('#metadata-ack', Checkbox).disabled = not changed
        self.query_one('#reading', Static).update(literal('Proposta validada; rever diferenças e confirmar.' if changed else
                                                         'Sem diferenças. Nenhuma revisão será criada.'))

    def read_failed(self, error):
        self.prepared = None
        self.query_one('#reading', Static).update(literal('Proposta recusada: ' + safe_text(str(error)) +
            '\nNada foi gravado por este percurso. Voltar, rever campos/scanners ou atualizar o registo.'))

    def on_checkbox_changed(self, event: Checkbox.Changed):
        self.query_one('#metadata-record', Button).disabled = not (event.value and self.prepared and
            self.prepared['proposal']['changed'] and not self.writing)

    def action_back(self):
        if self.writing:
            self.notify('Gravação de metadados em curso; aguardar o resultado.')
        elif self.completed:
            async def finish():
                while len(self.app.screen_stack) > 1 and not isinstance(self.app.screen, SecurityRegistryScreen):
                    await self.app.pop_screen()
            self.app.run_worker(finish, name='security-return-to-registry', group='navigation', exit_on_error=False)
        else:
            super().action_back()

    def action_cancel_read(self):
        if self.writing:
            self.notify('Uma publicação iniciada não é uma leitura cancelável; não foi anunciado rollback.')
        else:
            self.prepared = None
            self.query_one('#metadata-record', Button).disabled = True
            super().action_cancel_read()

    def on_button_pressed(self, event: Button.Pressed):
        if self.writing or self.common_button(event):
            return
        if event.button.id == 'metadata-record' and self.prepared:
            self.execute()

    def execute(self):
        prepared = self.prepared
        acknowledge = self.query_one('#metadata-ack', Checkbox).value
        self.writing = self.app.operation_running = True
        for control in self.query('Button, Checkbox'):
            control.disabled = True
        self.query_one('#reading', Static).update(literal('A guardar e verificar apenas metadados privados…'))
        async def write():
            try:
                result = await asyncio.to_thread(self.operations.execute, prepared, acknowledge)
            except Exception as error:
                self.query_one('#reading', Static).update(literal('Gravação não confirmada: ' + safe_text(str(error))))
                self.query_one('#metadata-diff', Static).update(literal('Consultar o histórico antes de repetir. Uma publicação pode ter ocorrido antes de uma falha; não presumir rollback.'))
            else:
                self.completed = True
                self.query_one('#reading', Static).update(literal('Metadados guardados e verificados · revisão ' + str(result['revision'])))
                self.query_one('#metadata-diff', Static).update(literal('Autoridade privada: ' + result['authority'] +
                    '\nProvas e revisões anteriores preservadas. Credenciais reais intactas; nada publicado no Git.\nVoltar ao registo para consultar ou preparar recuperação.'))
                self.query_one('#back', Button).label = 'Voltar ao registo'
            finally:
                self.prepared = None
                self.writing = self.app.operation_running = False
                self.query_one('#back', Button).disabled = False
        self.app.run_worker(write, name='security-private-metadata', group='writes', exit_on_error=False)


class SecurityRotationEditor(TaskScreen):
    def __init__(self, operations, data, identifier):
        super().__init__()
        self.operations, self.data, self.identifier = operations, data, identifier

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Preparar rotação · ' + self.identifier, classes='heading')
            yield block('Guardar só o plano; enrolment, distribuição e revogação continuam bloqueados.', id='reading')
            yield Select([(label, key) for key, label in REASON_LABELS.items()],
                value='review', allow_blank=False, id='rotation-reason')
            row = self.data['state']['credentials'][self.identifier]
            if row['type'] == 'ssh-fido2':
                yield block('Nova referência SSH opcional, absoluta; não é criada')
                yield Input(id='rotation-reference', max_length=4096)
            yield block('O plano conserva a identidade e destinos desta revisão; não ganha autorização por ser guardado.')
        with Horizontal(classes='actions'):
            yield Button('Voltar', id='back')
            yield Button('Rever plano privado', id='rotation-preview')
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed):
        if self.common_button(event):
            return
        if event.button.id == 'rotation-preview':
            reference = self.query_one('#rotation-reference', Input).value.strip() if self.query('#rotation-reference') else None
            request = dict(action='rotation', credential_id=self.identifier,
                           reason=self.query_one('#rotation-reason', Select).value, reference=reference or None)
            self.app.push_screen(SecurityMetadataReview(self.operations, self.data, request))


class SecurityEvidenceScreen(TaskScreen):
    def __init__(self, operations, data, operation):
        super().__init__()
        self.operations, self.data, self.operation = operations, data, operation

    def compose(self) -> ComposeResult:
        operation = self.data['state']['rotations'][self.operation]
        status = review(operation, self.data['state']['credentials'].get(operation['credential_id']))
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Plano privado · ' + operation['credential_id'], classes='heading')
            yield block('Declarações humanas; nenhuma prova nativa de acesso ou autorização.', id='reading')
            yield block('Metadados mudaram: ' + yes_no(status['metadata_changed']) +
                '\nRecuperação independente declarada: ' + yes_no(status['independent_recovery_reported']) +
                '\nDestinos por validar: ' + describe(status['destinations_pending']))
            for event in operation['events']:
                yield block(STAGE_LABELS[event['stage']] + ' · ' + describe(event['destination']) + ' · ' + RESULT_LABELS[event['result']] + '\n' + event['proof_reference'])
            yield block('Registar declaração/prova sem abrir o ficheiro')
            yield Select([(STAGE_LABELS[stage], stage) for stage in (*STAGES, 'recovery')], value='validate', allow_blank=False, id='evidence-stage')
            yield Select([('Sem destino individual', '')] + [(name, name) for name in operation['credential_snapshot']['destinations']],
                         value='', allow_blank=False, id='evidence-destination')
            yield Select([(label, key) for key, label in RESULT_LABELS.items()],
                         value='pending', allow_blank=False, id='evidence-result')
            yield Input(placeholder='Referência privada: local/security/prova.json', id='evidence-reference', max_length=246)
            yield Input(placeholder='SHA-256 declarado do ficheiro da prova; não o seu conteúdo', id='evidence-sha256', max_length=64)
        with Horizontal(classes='actions'):
            yield Button('Voltar', id='back')
            yield Button('Rever declaração', id='evidence-preview')
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed):
        if self.common_button(event):
            return
        if event.button.id == 'evidence-preview':
            value = dict(stage=self.query_one('#evidence-stage', Select).value,
                         destination=self.query_one('#evidence-destination', Select).value or None,
                         result=self.query_one('#evidence-result', Select).value,
                         proof_reference=self.query_one('#evidence-reference', Input).value.strip(),
                         proof_sha256=self.query_one('#evidence-sha256', Input).value.strip())
            self.app.push_screen(SecurityMetadataReview(self.operations, self.data,
                dict(action='evidence', operation_id=self.operation, evidence=value)))


class SecurityMetadataHistory(TaskScreen):
    DEFAULT_CSS = 'SecurityMetadataHistory #metadata-history { height: 12; }'

    def __init__(self, operations, data):
        super().__init__()
        self.operations, self.data = operations, data

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Recuperar metadados privados', classes='heading')
            yield block('Selecionar uma revisão; as diferenças serão revistas antes de confirmar.', id='reading')
            yield block('Só identidades/metadados. Todos os planos/provas permanecem; nenhuma credencial é recuperada ou revogada.')
            yield OptionList(id='metadata-history', disabled=True)
        with Horizontal(classes='actions'):
            yield Button('Voltar', id='back')
        yield Footer()

    def on_mount(self):
        self.begin(self.operations.registry.revisions, self.loaded)

    def loaded(self, rows):
        options = self.query_one('#metadata-history', OptionList)
        for row in reversed(rows):
            options.add_option(Option(literal('Revisão ' + str(row['revision']) + ' · ' + row['recorded_at']), id=str(row['revision'])))
        options.disabled = False
        if not rows:
            self.query_one('#reading', Static).update(literal('Ainda não há revisões; nada para recuperar.'))

    def on_option_list_option_selected(self, event: OptionList.OptionSelected):
        self.app.push_screen(SecurityMetadataReview(self.operations, self.data,
                             dict(action='restore-metadata', revision=int(event.option.id))))
