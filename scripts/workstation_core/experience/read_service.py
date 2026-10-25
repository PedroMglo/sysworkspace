"""Read-only task API shared by CLI and TUI; never starts authentication or writes."""
from difflib import SequenceMatcher
import os
from pathlib import Path
import platform
import stat
import subprocess
import threading

import manage
from .. import catalog, coverage
from .. import home_transactions
from ..drift import file_difference
from ..paths import safe_path
from ..sources import home_source
from .model import CLASSES, DOMAINS, MANAGERS, MAX_SELECTED_BYTES, RELATIONS, Context, Finding, normalized, timestamp


_GIT_ENV = ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_COMMON_DIR', 'GIT_OBJECT_DIRECTORY',
            'GIT_ALTERNATE_OBJECT_DIRECTORIES', 'GIT_PREFIX', 'GIT_CONFIG', 'GIT_CONFIG_COUNT')
_WORDS = {'vpn': ('vpn', 'proton', 'tailscale'), 'som': ('audio', 'pipewire', 'wireplumber', 'microfone'),
          'discos': ('storage', 'disco', 'montagem'), 'arranque': ('boot', 'arranque', 'autostart'),
          'atalhos': ('atalhos', 'shortcut', 'bind'), 'rede': ('networking', 'rede', 'vpn')}


def git_environment(read_only=True):
    env = os.environ.copy()
    for key in list(env):
        if key in (*_GIT_ENV, 'GIT_CONFIG_PARAMETERS') or key.startswith(('GIT_CONFIG_KEY_', 'GIT_CONFIG_VALUE_')):
            env.pop(key, None)
    env['LC_ALL'] = 'C'
    if read_only:
        env.update(GIT_OPTIONAL_LOCKS='0', GIT_TERMINAL_PROMPT='0')
    return env


def git_read(root, *args):
    result = subprocess.run(['git', '-c', 'core.fsmonitor=false', '-c', 'core.untrackedCache=false',
                             '--no-pager', '-C', str(root), *args], capture_output=True,
                            stdin=subprocess.DEVNULL, timeout=2, env=git_environment())
    if result.returncode:
        raise ValueError('Metadados Git indisponíveis')
    return result.stdout.decode('utf-8', errors='replace')


def git_state(root):
    captured = timestamp()
    try:
        revision = git_read(root, 'rev-parse', '--verify', 'HEAD^{commit}').strip()
        branch = git_read(root, 'rev-parse', '--abbrev-ref', 'HEAD').strip()
        records = git_read(root, 'status', '--porcelain=v1', '-z', '--untracked-files=normal').split('\0')
        changes = []
        index = 0
        while index < len(records):
            row = records[index]
            index += 1
            if not row:
                continue
            if len(row) < 4:
                raise ValueError('Formato Git inesperado')
            state, path = row[:2], row[3:]
            item = dict(path=path, staged=state[0] not in (' ', '?'),
                        unstaged=state[1] != ' ', untracked=state == '??', status=state)
            if 'R' in state or 'C' in state:
                if index >= len(records) or not records[index]:
                    raise ValueError('Rename Git incompleto')
                item['previous_path'] = records[index]
                index += 1
            changes.append(item)
        return dict(available=True, revision=revision, branch=branch, changes=changes,
                    captured_at=captured, scope='HEAD e propostas no checkout; não estado da máquina')
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return dict(available=False, revision=None, branch=None, changes=None,
                    captured_at=captured, scope='Metadados Git indisponíveis; não assumir checkout limpo')


def registered_repository(home):
    """Read the one declared registry file, never an external link or credentials."""
    try:
        path = safe_path(home, '.config/sysworkspace/repository')
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return None
            raw = stream.read(4097)
        text = raw.decode().strip()
        return text if len(raw) <= 4096 and Path(text).is_absolute() and '\n' not in text else None
    except (OSError, ValueError, UnicodeError):
        return None


class ReadService:
    def __init__(self, context: Context, factory=catalog.build):
        self.context = context
        self.factory = factory
        self.data = None
        self.resources = {}
        self.git = None
        self.loaded_at = None
        self.registered = None
        self._index = []
        self._lock = threading.Lock()
        self._generation = 0
        self._loaded_generation = -1
        self.observation_generation = 0
        self._analysis = None

    @property
    def analysis(self):
        from .analysis import Analysis
        with self._lock:
            if self._analysis is None:
                self._analysis = Analysis(self)
            return self._analysis

    def invalidate_observations(self):
        with self._lock:
            self.observation_generation += 1

    def analysis_summary(self):
        return self._analysis.summary() if self._analysis is not None else None

    @property
    def cache_current(self):
        return self.data is not None and self._loaded_generation == self._generation

    def invalidate(self):
        """Discard authority of the cached projection; the next worker rebuilds it."""
        with self._lock:
            self._generation += 1
            self.observation_generation += 1

    def initialize(self):
        """Build once per invalidation, in a worker; never collect the host."""
        with self._lock:
            if self.cache_current:
                return
            data = self.factory(self.context.root)
            self.resources = {r['id']: r for r in data['resources']}
            self._index = [(r, normalized(' '.join(str(r.get(k, '')) for k in
                            ('id', 'name', 'purpose', 'domain', 'target', 'source', 'query_aliases', 'notes'))))
                           for r in data['resources']]
            self.git = git_state(self.context.root)
            self.registered = registered_repository(self.context.home)
            self.loaded_at = timestamp()
            self.data = data
            self._loaded_generation = self._generation

    def overview(self, refresh=False):
        if refresh:
            self.invalidate()
        self.initialize()
        changes = self.git['changes']
        analysis = self.analysis_summary()
        return dict(schema=1, captured_at=self.loaded_at, cached=True,
                    machine=platform.node(), profile=self.context.profile, checkout=str(self.context.root),
                    registered_checkout=self.registered, git=self.git,
                    proposals=None if changes is None else len(changes),
                    machine_observation=dict(status=analysis['status'], captured_at=analysis['captured_at'],
                        scope=analysis['scope'], stale=analysis['stale']) if analysis else
                        dict(status='not-observed', captured_at=None,
                             scope='Nenhuma análise da máquina foi iniciada nesta leitura'),
                    analysis=analysis,
                    confirmed_problems=analysis['counts']['problem'] if analysis else None,
                    unavailable_checks=analysis['counts']['unknown'] if analysis else None,
                    note='Diferenças, desconhecidos e problemas confirmados são distintos. Não é um índice de saúde.')

    def search(self, query='', limit=60):
        if not self.cache_current:
            raise ValueError('Catálogo a carregar ou invalidado; atualizar a leitura antes de pesquisar')
        if not 1 <= limit <= 100:
            raise ValueError('Limite de pesquisa inválido')
        if len(query) > 512:
            raise ValueError('Pesquisa limitada a 512 caracteres; escolher um nome, finalidade ou caminho')
        needle = normalized(query).strip()
        tokens = needle.split()
        ranked = []
        for resource, bag in self._index:
            kind = resource['kind']
            if not tokens:
                if kind != 'component':
                    continue
                score = 1
            else:
                scores = []
                for token in tokens:
                    variants = _WORDS.get(token, (token,))
                    scores.append(max((10 if v in normalized(resource['name']) else 3 if v in bag else 0)
                                      for v in variants))
                if not all(scores):
                    continue
                score = sum(scores) + (30 if kind == 'component' else 10 if kind == 'application' else 0)
                if needle in (normalized(resource['name']), normalized(resource['id'].split(':', 1)[-1])):
                    score += 50
            ranked.append((score, resource, False))
        if not ranked and 3 <= len(needle) <= 64:
            for resource, _ in self._index:
                words = normalized(resource['name']).split() + [normalized(resource['id'].split(':', 1)[-1])]
                ratios = []
                for word in words:
                    matcher = SequenceMatcher(None, needle, word)
                    if matcher.real_quick_ratio() >= .72 and matcher.quick_ratio() >= .72:
                        ratios.append(matcher.ratio())
                ratio = max(ratios, default=0)
                if ratio >= 0.72:
                    ranked.append((ratio * 10, resource, True))
        ranked.sort(key=lambda row: (-row[0], row[1]['name'].casefold(), row[1]['id']))
        return [dict(id=r['id'], name=r['name'], domain=DOMAINS.get(r['domain'], r['domain']),
                     classification=CLASSES.get(r['classification'], r['classification']),
                     manager=MANAGERS.get(r['manager'], r['manager']), approximate=approximate)
                for _, r, approximate in ranked[:limit]]

    def component(self, query):
        self.initialize()
        item = catalog.resolve(self.data, query)
        identifiers = catalog.members(self.data, item['id'])
        related = []
        for edge in self.data['relations']:
            if item['id'] not in (edge['source'], edge['target']):
                continue
            other = edge['target'] if edge['source'] == item['id'] else edge['source']
            resource = self.resources.get(other)
            if resource is None:
                continue
            related.append(dict(id=other, name=resource['name'],
                relation=RELATIONS.get(edge['relation'], edge['relation']), raw_relation=edge['relation'],
                direction='outgoing' if edge['source'] == item['id'] else 'incoming',
                confidence=edge['confidence'], evidence=edge['evidence']))
        related.sort(key=lambda r: (self.resources[r['id']]['kind'] != 'component', r['name']))
        paths = coverage.paths(self.context.root, self.data, self.context.profile, item['id'])
        sources = [dict(row, native_target=str(self.context.home / row['target'])
                       if row.get('target') and not row['target'].startswith('/') else row.get('target'))
                   for row in paths['resources'] + paths['declared_links']]
        observed = self._analysis.resource_summary(identifiers) if self._analysis is not None else None
        machine_state = 'Não verificado nesta sessão; declaração não prova execução.'
        if observed:
            machine_state = ('Última análise ' + observed['captured_at'] + ': ' + str(observed['observed_resources']) +
                ' recursos abrangidos pelas tarefas; ' + str(observed['counts']['problem']) + ' problemas, ' +
                str(observed['counts']['difference']) + ' diferenças, ' + str(observed['counts']['unknown']) +
                ' por verificar. Âmbito parcial; funcionamento não certificado.' +
                (' Cache desatualizada; reler antes de decidir.' if observed['stale'] else ' Resultado em memória.'))
        return dict(schema=1, captured_at=self.loaded_at, resource=item['id'], name=item['name'],
                    purpose=('Finalidade ainda não documentada; consultar as relações do componente.'
                             if item['purpose'].startswith('Unknown;') else item['purpose']),
                    domain=DOMAINS.get(item['domain'], item['domain']),
                    manager=MANAGERS.get(item['manager'], item['manager']),
                    classification=CLASSES.get(item['classification'], item['classification']),
                    machine_state=machine_state, analysis=observed,
                    exclusion=item.get('scope_exclusion') or item.get('observation_preservation_review'),
                    write_hold=item.get('guided_write_hold'),
                    sources=sources, relations=related, notes=item.get('notes', []),
                    resource_count=len(identifiers),
                    procedures=dict(change=item.get('procedure', catalog.GUIDES[item['manager']]),
                                    validate=item.get('procedure', 'docs/OPERATIONS.md'), recover='docs/RECOVERY.md'),
                    scope='Membros e relações declarados; não prova funcionamento ou impacto completo')

    def changes(self, component=None, *, refresh=False):
        """Compare only declared HOME resources, by existing formats; export no bodies."""
        if refresh:
            self.invalidate()
        self.initialize()
        if self.context.root != manage.ROOT:
            raise ValueError('O gestor HOME carregado pertence a outro checkout')
        captured = timestamp()
        generation = self.observation_generation
        chosen = None
        if component:
            item = catalog.resolve(self.data, component)
            if item.get('scope_exclusion'):
                return dict(schema=1, captured_at=captured, cached=False, findings=[Finding(
                    item['id'], 'excluded', 'Preservado por decisão explícita', item['scope_exclusion']['reason'],
                    captured, 'Recurso excluído; sem leitura do destino', item['manager']).data()],
                    scope='HOME declarado do componente; sem sistema ou pacotes',
                    observation_generation=generation, stale=generation != self.observation_generation)
            chosen = catalog.members(self.data, item['id'])
        findings = []
        compared = 0
        for item in self.data['resources']:
            if item['kind'] != 'home' or (chosen is not None and item['id'] not in chosen):
                continue
            target = item['target']
            if item['desired'].get('repository_template') and self.registered != str(self.context.root):
                findings.append(Finding(item['id'], 'excluded', 'Outro checkout está registado',
                    'Esta sessão pré-visualiza uma versão diferente; o registo global foi preservado.',
                    captured, 'Registo da CLI, sem proposta de substituição', item['manager'],
                    source=item.get('source'), target=target).data())
                continue
            selected_source = None
            try:
                if item.get('source'):
                    selected_source = str(home_source(self.context.root, item['desired'], self.context.profile).relative_to(self.context.root))
                try:
                    path = manage.safe_path(self.context.home, target)
                except ValueError:
                    path = None  # The manager owns the reviewed external-parent policy.
                if path is not None:
                    try:
                        info = path.lstat()
                    except FileNotFoundError:
                        info = None
                    if info and stat.S_ISREG(info.st_mode) and info.st_size > MAX_SELECTED_BYTES:
                        raise ValueError('Selected file exceeds UI read bound')
                row, = manage.items(self.context.home, self.context.profile, targets=[target])
                _, _, current, desired, _ = row
                compared += 1
                if current['type'] == 'external':
                    category, title, reason = 'excluded', 'Namespace externo preservado', 'Destino não seguido ou comparado.'
                elif manage.matches(current, desired):
                    continue
                else:
                    category, title = 'difference', 'Configuração declarada diferente'
                    reason = 'Decidir entre manter localmente, adotar os campos suportados ou repor uma referência revista.'
                dimensions = tuple(file_difference(current, desired)) if category == 'difference' else ()
                findings.append(Finding(item['id'], category, title, reason, captured,
                    item.get('managed_scope', 'Preferências HOME declaradas; não o restante estado da aplicação'),
                    item['manager'], source=selected_source, target=target, dimensions=dimensions).data())
            except (OSError, ValueError, KeyError, TypeError) as error:
                findings.append(Finding(item['id'], 'unknown', 'Verificação indisponível',
                    'Não foi possível comparar: ' + type(error).__name__, captured,
                    'Alvo HOME declarado; falha não significa ausência', item['manager'],
                    confidence='unknown', source=selected_source, target=target).data())
        return dict(schema=1, captured_at=captured, cached=False, findings=findings, compared=compared,
                    observation_generation=generation, stale=generation != self.observation_generation,
                    scope='HOME declarado, segundo os formatos existentes. Pacotes/sistema/runtime não analisados.',
                    git_proposals=self.git)

    def operations(self):
        captured = timestamp()
        try:
            rows = home_transactions.history(self.context.home, details=True)
            return dict(schema=1, captured_at=captured, available=True, operations=rows,
                        scope='Journals HOME legíveis; não é histórico universal. Escolher operação explicitamente.')
        except (OSError, ValueError):
            return dict(schema=1, captured_at=captured, available=False, operations=None,
                        scope='Histórico HOME indisponível; não assumir ausência de operações.')

    def package_operations(self):
        from ..package_history import history
        return dict(history(os.getuid()), captured_at=timestamp(), cached=False)

    def package_operation(self, journal):
        from ..package_history import operation
        return dict(operation(journal, os.getuid()), captured_at=timestamp(), cached=False)
