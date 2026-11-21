"""Incremental bounded reads, classified evidence and an explicitly dated cache."""
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from copy import deepcopy
import hashlib
import json
import subprocess
import threading
import time

from .analysis_plan import Plan
from .analysis_rules import Rules
from .model import DOMAINS, Finding, timestamp
from .observations import Observations, Unavailable
from .read_service import git_read, git_state


def identifier(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True).encode()).hexdigest()[:20]


def groups(findings):
    result = {}
    for row in findings:
        row['id'] = identifier((row['resource'], row['category'], row['title'], row['actions']))
        # Presentation grouping; it does not assert a shared technical cause.
        key = (row['category'], row['domain'], row['owner'], row['title'], row['reason'])
        group = result.setdefault(key, dict(id=identifier(key), category=row['category'], domain=row['domain'],
            title=row['title'], reason=row['reason'], members=[], severity=row['severity']))
        group['members'].append(row['id'])
    order = {'problem': 0, 'difference': 1, 'unknown': 2, 'improvement': 3, 'unsupported': 4, 'excluded': 5}
    return sorted(result.values(), key=lambda row: (order[row['category']], row['domain'] or '', row['title']))


class Analysis:
    def __init__(self, service, observations=None, *, clock=time.monotonic):
        self.service = service
        self.observations = observations or Observations(service)
        self.clock = clock
        self.cache = {}
        self.last = None
        self._lock = threading.Lock()

    def summary(self):
        with self._lock:
            if self.last is None:
                return None
            value = self.cached(self.last)
        return {key: value[key] for key in ('domain', 'component', 'captured_at', 'cached', 'stale', 'counts',
                                           'scope', 'status', 'coverage', 'cancelled', 'budget_exhausted') if key in value}

    def resource_summary(self, identifiers):
        with self._lock:
            if self.last is None:
                return None
            value = self.cached(self.last)
        covered = set(value.get('observed_resources', [])) & set(identifiers)
        findings = [row for row in value['findings'] if row['resource'] in identifiers]
        if not covered and not findings:
            return None
        return dict(captured_at=value['captured_at'], cached=True, stale=value['stale'],
            observed_resources=len(covered), catalog_resources=len(identifiers),
            counts={kind: sum(row['category'] == kind for row in findings) for kind in ('problem', 'difference', 'unknown')},
            scope='Leituras selecionadas, não certificação de funcionamento da aplicação')

    def cached(self, value):
        result = deepcopy(value)
        result['cached'] = True
        result['stale'] = (value['observation_generation'] != self.service.observation_generation
                           or self.clock() - value['monotonic_finished'] > 60)
        return result

    def run(self, domain='quick', component=None, *, refresh=False, progress=None, cancelled=None, budget=None):
        if domain not in ('quick', *DOMAINS):
            raise ValueError('Domínio de análise inválido')
        budget = (12 if domain == 'quick' else 30) if budget is None else budget
        if not isinstance(budget, (int, float)) or isinstance(budget, bool) or not 0 < budget <= 60:
            raise ValueError('Orçamento de leitura inválido')
        if refresh:
            self.service.invalidate()  # Explicit refresh includes externally edited declarations.
        key = (domain, component)
        with self._lock:
            if not refresh and key in self.cache:
                return self.cached(self.cache[key])
        generation = self.service.observation_generation
        started, captured = self.clock(), timestamp()
        try:
            plan = Plan(self.service, domain, component)
            git = git_state(self.service.context.root)
            tracked = git_read(self.service.context.root, 'ls-files', '-z').split('\0') if git['available'] else []
        except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as error:
            result = self.unavailable(domain, component, captured, type(error).__name__)
            result.update(observation_generation=generation, monotonic_finished=self.clock())
            with self._lock:
                result['stale'] = generation != self.service.observation_generation
                if not result['stale']:
                    self.last = result
            return result
        rules, results = Rules(plan, git, tracked), {}
        pending = list(plan.tasks)
        running = {}
        pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix='sysworkspace-analysis')
        last_progress = started - 1
        stopped = False
        try:
            while pending or running:
                if (cancelled and cancelled()) or self.clock() - started >= budget:
                    stopped = True
                    break
                while len(running) < 4:
                    ready = next((task for task in pending if not plan.prerequisite(task)
                                  or 'inventory:units:system' in results), None)
                    if ready is None:
                        break
                    pending.remove(ready)
                    requirement = plan.prerequisite(ready)
                    units = results.get('inventory:units:system') if requirement else None
                    if requirement and units and (not units['available'] or requirement not in {row['unit'] for row in units['data']}):
                        results[ready.identifier] = dict(available=units['available'], data=None,
                            captured_at=timestamp(), excluded=units['available'], scope='Pré-requisito declarado do grupo',
                            reason='Requer a unidade ' + requirement + '; ausência ou leitura indisponível não seleciona este grupo.')
                        continue
                    running[pool.submit(self.execute, plan, ready)] = ready
                if not running:
                    if pending:
                        stopped = True
                    break
                completed, _ = wait(running, timeout=.05, return_when=FIRST_COMPLETED)
                for future in completed:
                    task = running.pop(future)
                    results[task.identifier] = future.result()
                if progress and (self.clock() - last_progress >= .1 or not pending and not running):
                    progress(self.snapshot(plan, rules, results, captured, generation, started, False))
                    last_progress = self.clock()
        finally:
            for future in running:
                future.cancel()
            pool.shutdown(wait=False, cancel_futures=True)
        for task in plan.tasks:
            if task.identifier not in results:
                results[task.identifier] = dict(available=False, data=None, captured_at=timestamp(),
                    scope='Leitura não concluída', reason='Análise cancelada ou orçamento de leitura atingido; nenhum resultado presumido.')
        result = self.snapshot(plan, rules, results, captured, generation, started, True)
        result['cancelled'] = bool(cancelled and cancelled())
        result['budget_exhausted'] = stopped and not result['cancelled']
        if not result['cancelled']:
            with self._lock:
                if generation == self.service.observation_generation:
                    self.cache[key] = deepcopy(result)
                    self.last = result
        return result

    def execute(self, plan, task):
        captured = timestamp()
        resource = plan.resources.get(task.resource)
        try:
            method = task.kind
            if method in ('excluded', 'unit-limit'):
                data = None
            elif method in ('home', 'system', 'repository'):
                data = getattr(self.observations, method)(resource)
            elif method == 'verification':
                data = self.observations.verify(resource)
            elif method == 'unit':
                data = self.observations.unit(resource, plan.data)
            elif method == 'units':
                data = self.observations.units(task.argument == 'user')
            elif method == 'probe':
                data = self.observations.probe(task.argument)
            elif method == 'tools':
                data = self.observations.tools(task.argument)
            elif method == 'rpm':
                names = {plan.resources[i]['name'] for i in plan.selected if plan.resources[i]['kind'] == 'package'}
                data = self.observations.rpm(names)
            elif method == 'flatpak':
                data = self.observations.flatpak()
            elif method == 'journals':
                data = self.observations.journals()
            elif method == 'events':
                data = self.observations.events(task.argument)
            else:
                raise Unavailable('Não existe um adaptador de leitura para esta tarefa')
            if len(json.dumps(data, ensure_ascii=True).encode()) > 2 * 1024 * 1024:
                raise Unavailable('Observação excede o limite de metadados; selecionar um âmbito menor')
            return dict(available=True, data=data, captured_at=captured,
                scope='Recurso declarado selecionado' if resource else 'Metadados do domínio selecionado')
        except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as error:
            return dict(available=False, data=None, captured_at=captured,
                scope='Leitura selecionada sem autenticação',
                reason=str(error) if isinstance(error, Unavailable) else
                    'Leitura indisponível (' + type(error).__name__ + '); detalhes privados omitidos.')

    def snapshot(self, plan, rules, results, captured, generation, started, finished):
        findings = []
        for task in plan.tasks:
            if task.identifier not in results:
                continue
            observed = results[task.identifier]
            try:
                findings.extend(rules.interpret(task, observed, results))
            except (ValueError, TypeError, KeyError):
                findings.append(rules.finding(task, 'unknown', 'Resposta de verificação não suportada',
                    'O formato não permite uma conclusão; dados não interpretados como ausência.', observed, confidence='unknown'))
        grouped = groups(findings)
        counts = {category: sum(row['category'] == category for row in findings)
                  for category in ('problem', 'difference', 'improvement', 'unknown', 'excluded', 'unsupported')}
        stale = generation != self.service.observation_generation
        observed_resources = {task.resource for task in plan.tasks if task.resource and task.identifier in results}
        inventory_kinds = {'rpm': 'package', 'flatpak': 'flatpak', 'tools': 'tool'}
        for task in plan.tasks:
            if task.kind in inventory_kinds and task.identifier in results:
                observed_resources.update(i for i in plan.selected if plan.resources[i]['kind'] == inventory_kinds[task.kind])
        return dict(schema=1, operation='guided-analysis', domain=plan.domain, component=plan.component,
            captured_at=captured, finished_at=timestamp() if finished else None, cached=False, stale=stale,
            status='partial' if not finished or counts['unknown'] or counts['unsupported'] or stale else 'complete-in-selected-scope',
            scope='Só declarações e sondas selecionadas; não é uma auditoria global de saúde.',
            counts=counts, findings=findings, groups=grouped,
            coverage=dict(tasks_total=len(plan.tasks), tasks_finished=len(results),
                reads_available=sum(row['available'] for row in results.values()),
                selected_resources=len(plan.selected), completed=finished,
                unverified=['Dados privados, workloads, credenciais e internals de aplicações excluídos',
                            'Sonda bem-sucedida sem estado desejado não prova conformidade',
                            'Fontes/estado podem mudar entre leituras; nenhuma escrita é autorizada por este cache']),
            observations={name: deepcopy(value) for name, value in results.items()},
            observed_resources=sorted(observed_resources),
            git=rules.git, observation_generation=generation, monotonic_finished=self.clock(),
            duration_seconds=self.clock() - started)

    @staticmethod
    def unavailable(domain, component, captured, reason):
        row = Finding('catalog', 'unknown', 'Declarações indisponíveis para análise',
            'Não foi possível carregar as fontes selecionadas (' + reason + '); não assumir sistema limpo.',
            captured, 'Catálogo e manifestos do checkout', 'none', confidence='unknown',
            proposal='Rever a validação do repositório e repetir a leitura. Nenhum destino foi aplicado.').data()
        return dict(schema=1, operation='guided-analysis', domain=domain, component=component, status='unavailable',
            captured_at=captured, cached=False, stale=False, findings=[row], groups=groups([row]),
            counts=dict(problem=0, difference=0, improvement=0, unknown=1, excluded=0, unsupported=0),
            observations={}, coverage=dict(tasks_total=0, tasks_finished=0, completed=False),
            scope='As declarações não puderam ser carregadas; máquina não analisada')
