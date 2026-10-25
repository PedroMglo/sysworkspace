"""Review source/index/evidence, then explicitly invoke native signed Git."""
import asyncio

from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Checkbox, Collapsible, Footer, Header, Input, Static

from .model import safe_text
from .native_versioning import commit, readiness
from .tui import OperationsScreen, TaskScreen, block, literal
from .versioning import prepare, prepare_metadata


class VersionReviewScreen(TaskScreen):
    def __init__(self, resource, machine_changed=None, backup=None):
        super().__init__()
        self.resource = resource
        self.machine_changed = machine_changed
        self.backup = backup
        self.plan = None
        self.writing = False
        self.ready = False

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id='body'):
            yield block('Guardar e versionar · fonte selecionada', classes='heading')
            yield block('A comparar referência, proposta e pré-requisitos nativos…', id='reading')
            yield block('', id='version-summary')
            with Collapsible(title='Fonte: referência aprovada → proposta do checkout', collapsed=False):
                yield block('', id='version-diff')
            with Collapsible(title='Proposta staged desta fonte', id='index-panel'):
                yield block('', id='index-diff')
            with Collapsible(title='Registo de validação: patch e motivo', id='metadata-panel'):
                yield block('', id='metadata-diff')
            yield Button('Preparar registo sem assinar', id='prepare-metadata', disabled=True)
            yield Checkbox('Revi também a proposta staged; substituir só este registo da fonte', id='replace-index')
            yield Input(placeholder='Descrição curta do commit', id='commit-message', max_length=240)
            with Horizontal(classes='actions'):
                yield Button('Guardar e assinar', id='commit', variant='warning', disabled=True)
                yield Button('Rever novamente', id='refresh')
            with Horizontal(classes='actions'):
                yield Button('Copiar revisão', id='copy')
                yield Button('Ver operações', id='operations')
                yield Button('Voltar', id='back')
            yield block('A assinatura usa os diálogos nativos do Git. Este passo versiona os ficheiros revistos; não aplica configuração nem faz push.')
        yield Footer()

    def on_mount(self):
        self.load()

    def review(self):
        return prepare(self.app.service, self.resource)

    def execute_commit(self, token, message, acknowledge):
        return commit(self.app.service, self.resource, token, message,
                      acknowledge_index=acknowledge, machine_changed=self.machine_changed)

    def recovery_hint(self):
        return 'Para retomar, rever novamente. Para recuperar, escolher uma operação explicitamente.'

    def load(self):
        self.plan = None
        self.query_one('#commit', Button).disabled = True
        self.query_one('#prepare-metadata', Button).disabled = True
        def evaluate():
            try:
                plan = self.review()
                try:
                    controls = readiness(self.app.service.context.root)
                except (OSError, ValueError) as error:
                    controls = dict(ready=False, reason=safe_text(error))
                return dict(plan=plan, controls=controls)
            except (OSError, ValueError) as error:
                return dict(error=safe_text(error))
        self.begin(evaluate, self.loaded)

    def loaded(self, result):
        if 'error' in result:
            self.query_one('#reading', Static).update(literal('Revisão indisponível: ' + result['error']))
            return
        data, controls = result['plan'], result['controls']
        self.plan, self.ready = data, controls['ready']
        self.query_one('#reading', Static).update(literal('Referência aprovada: ' + data['approved_revision'][:12] +
                                                         '\nLeitura: ' + data['captured_at']))
        summary = ['Ficheiros previstos: ' + ', '.join(data['paths']),
                   'Outras propostas preservadas: ' + str(data['unrelated_proposals']), data['scope']]
        if not self.ready:
            summary.append('Falta um pré-requisito: ' + controls['reason'])
        if self.machine_changed:
            summary.append('Máquina já alterada; falta concluir o registo Git desta intervenção.')
        metadata = data['metadata']
        if metadata['needed']:
            states = {'pending': 'será atualizado ao guardar', 'prepared': 'preparado, por assinar', 'manual-review': 'exige conciliação'}
            summary.append('Registo de validação: ' + states.get(metadata['status'], metadata['status']))
            summary.append('A revisão deste registo mantém a validação da reconstrução e preserva o contrato histórico.')
            if not metadata['supported']:
                summary.append(metadata.get('reason', ''))
        self.query_one('#version-summary', Static).update(literal('\n'.join(summary)))
        self.query_one('#version-diff', Static).update(literal(data['diff'] or 'Sem diferenças de conteúdo nesta fonte.'))
        self.query_one('#index-diff', Static).update(literal(data['index_diff'] or 'Sem proposta staged diferente da referência.'))
        self.query_one('#metadata-diff', Static).update(literal(metadata.get('diff') or metadata.get('reason', 'Não necessária.')))
        self.query_one('#metadata-panel', Collapsible).display = metadata['needed']
        self.query_one('#prepare-metadata', Button).display = metadata['needed']
        self.query_one('#prepare-metadata', Button).disabled = not (metadata['supported'] and metadata.get('status') == 'pending')
        checkbox = self.query_one('#replace-index', Checkbox)
        checkbox.display = data['index_conflict']
        checkbox.value = False
        self.copy_text = '\n'.join(summary) + '\n' + data['diff'] + '\n' + metadata.get('diff', '')
        self.update_confirmation()

    def update_confirmation(self):
        if self.plan is None:
            return
        metadata = self.plan['metadata']
        proof_ready = not metadata['needed'] or (metadata['supported'] and metadata['status'] in ('pending', 'prepared'))
        index_ready = not self.plan['index_conflict'] or self.query_one('#replace-index', Checkbox).value
        self.query_one('#commit', Button).disabled = not (self.ready and self.plan['proposed'] and proof_ready and index_ready
            and self.query_one('#commit-message', Input).value.strip() and not self.writing)

    def on_input_changed(self, event: Input.Changed):
        if event.input.id == 'commit-message' and self.is_mounted:
            self.update_confirmation()

    def on_checkbox_changed(self, event: Checkbox.Changed):
        self.update_confirmation()

    def set_writing(self, value):
        self.writing = value
        self.app.operation_running = value
        for control in self.query('Button, Input, Checkbox'):
            control.disabled = value
        if not value:
            self.query_one('#commit', Button).disabled = True
            self.query_one('#prepare-metadata', Button).disabled = True

    def action_back(self):
        if self.writing:
            self.notify('Registo em curso; esperar pelo resultado nativo antes de sair.')
        else:
            super().action_back()

    def action_cancel_read(self):
        if self.writing:
            self.notify('Uma escrita/assinatura iniciada não é uma leitura cancelável.')
        else:
            self.plan = None
            self.query_one('#commit', Button).disabled = True
            self.query_one('#prepare-metadata', Button).disabled = True
            super().action_cancel_read()

    def on_button_pressed(self, event: Button.Pressed):
        if self.writing:
            return
        if self.common_button(event):
            return
        if event.button.id == 'refresh':
            self.load()
        elif event.button.id == 'operations':
            self.app.push_screen(OperationsScreen())
        elif event.button.id == 'prepare-metadata' and self.plan:
            self.write_metadata()
        elif event.button.id == 'commit' and self.plan:
            self.commit()

    def write_metadata(self):
        plan = self.plan
        self.set_writing(True)
        async def write():
            try:
                result = await asyncio.to_thread(prepare_metadata, self.app.service, self.resource, plan['token'])
            except Exception as error:
                self.plan = None
                self.query_one('#reading', Static).update(literal('Prova não preparada: ' + safe_text(error)))
            else:
                self.notify(result.get('message', 'A prova já corresponde.'))
            finally:
                self.set_writing(False)
            self.load()
        self.app.run_worker(write, name='source-review-metadata', group='writes', exit_on_error=False)

    def commit(self):
        plan = self.plan
        message = self.query_one('#commit-message', Input).value
        acknowledge = self.query_one('#replace-index', Checkbox).value
        self.set_writing(True)
        try:
            # Leave the terminal to native Git/pinentry; credentials never enter a widget.
            with self.app.suspend():
                result = self.execute_commit(plan['token'], message, acknowledge)
        except Exception as error:
            self.query_one('#reading', Static).update(literal('Registo não concluído: ' + safe_text(error)))
            self.query_one('#version-summary', Static).update(literal(
                'Máquina alterada; registo Git pendente.' if self.machine_changed else
                'Fonte preservada; rever a operação Git antes de repetir.'))
        else:
            self.query_one('#reading', Static).update(literal(result['message']))
            self.query_one('#version-summary', Static).update(literal(
                'Versão: ' + str(result.get('revision') or 'pendente') +
                ('\nBackup da intervenção: ' + self.backup if self.backup else '') +
                '\n' + self.recovery_hint()))
        finally:
            self.plan = None
            self.set_writing(False)
