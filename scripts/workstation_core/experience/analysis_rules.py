"""Interpret explicit observations; no heuristic reconciliation or health score."""
from ..drift import file_difference
from .model import Finding

SOURCE_UNSET = object()


class Rules:
    def __init__(self, plan, git, tracked=()):
        self.plan, self.git = plan, git
        self.resources = plan.resources
        self.changed = {row['path'] for row in git.get('changes') or []}
        self.tracked = set(tracked)

    def basis(self, resource):
        paths = {resource.get('source'), resource.get('origin')} - {None}
        if not self.git.get('available') or not paths:
            return 'unknown'
        proposed = any(path not in self.tracked or any(path == changed or path.startswith(changed.rstrip('/') + '/')
                       for changed in self.changed) for path in paths)
        return 'checkout-proposal' if proposed else 'approved-reference'

    def finding(self, task, category, title, reason, observed, *, consequence=None, proposal=None,
                severity='info', confidence='confirmed', actions=(), evidence=None, dimensions=(), source=SOURCE_UNSET):
        resource = self.resources.get(task.resource, {})
        compared = dict(resource, source=source) if source is not SOURCE_UNSET else resource
        parents = self.plan.parents.get(task.resource, [])
        procedure = resource.get('procedure', 'domains/' + task.domain + '/README.md')
        row = Finding(task.resource or task.identifier, category, title, reason, observed['captured_at'],
            observed.get('scope', 'Leitura selecionada; não certifica o restante sistema'), resource.get('manager', 'none'),
            severity=severity, confidence=confidence, domain=task.domain, component=parents[0] if parents else None,
            source=compared.get('source'), target=resource.get('target'), dimensions=dimensions,
            evidence=(dict(method=task.kind, source_basis=self.basis(compared), approved_revision=self.git.get('revision'), data=evidence,
                           declared_components=parents),), actions=tuple(actions) or (
                               dict(kind='procedure', path=procedure, label='Consultar procedimento'),),
            recovery=resource.get('recovery', 'Consultar o gestor e a operação escolhida em docs/RECOVERY.md. Sem rollback universal.'),
            decision='preserved' if category == 'excluded' else 'review-required',
            risk='A consulta não aplica alterações. Uma correção exige plano e confirmação próprios.').data()
        if consequence:
            row['consequence'] = consequence
        if proposal:
            row['proposal'] = proposal
        if parents:
            row['actions'] = (*row['actions'], dict(kind='component', resource=parents[0], label='Compreender componente'))
        return row

    def interpret(self, task, observed, all_results):
        if not observed['available']:
            return [self.finding(task, 'unknown', 'Verificação indisponível', observed['reason'], observed,
                confidence='unknown', consequence='Não foi possível concluir esta comparação; falha não significa ausência.',
                proposal='Rever o motivo e o procedimento; repetir só quando houver condições de leitura.')]
        if observed.get('excluded'):
            return [self.finding(task, 'excluded', 'Condição de aplicação não selecionada', observed['reason'], observed,
                proposal='Preservar o âmbito opcional; não instalar dependências ou promover esta observação automaticamente.')]
        value = observed['data']
        resource = self.resources.get(task.resource, {})
        if task.kind == 'excluded':
            return [self.finding(task, 'excluded', 'Recurso preservado por decisão explícita',
                resource['scope_exclusion']['reason'], observed, proposal='Manter a fronteira existente; sem leitura dos destinos.')]
        if task.kind == 'unit-limit':
            return [self.finding(task, 'unsupported', 'Âmbito de unidades limitado',
                'A leitura de metadados é limitada a 64 unidades declaradas; selecionar um componente para aprofundar.', observed)]
        if task.kind == 'home':
            findings = []
            for original in value['findings']:
                row = self.finding(task, original['category'], original['title'], original['reason'], observed,
                    confidence=original['confidence'], dimensions=original['dimensions'], source=original.get('source'),
                    actions=(dict(kind='home-review', resource=resource['id'], label='Comparar e preparar uma decisão'),)
                        if original['category'] == 'difference' else (),
                    consequence='O destino difere da fonte selecionada; pode ser uma escolha local legítima.',
                    proposal='Comparar os campos suportados e decidir entre preservar, adotar ou repor uma referência aprovada.',
                    evidence=dict(comparison=original['category'], dimensions=original['dimensions']))
                if resource.get('guided_write_hold'):
                    row['proposal'] = resource['guided_write_hold']['reason']
                    row['actions'] = (dict(kind='procedure', path=resource['guided_write_hold']['procedure'], label='Consultar preservação'),)
                findings.append(row)
            return findings
        if task.kind == 'system':
            if value == 'OK':
                return []
            group = self.plan.system['groups'][resource['desired']['group']]
            if value == 'CREATE' and not group.get('default'):
                return [self.finding(task, 'excluded', 'Configuração opcional ausente',
                    'O grupo exige seleção explícita; ausência não autoriza instalar ou alterar a máquina.', observed,
                    evidence=dict(group=resource['desired']['group'], comparison=value))]
            unknown = value == 'ROOT?'
            reasons = {'CREATE': 'O destino declarado está ausente.', 'UPDATE': 'O conteúdo difere da fonte selecionada.',
                'MODE': 'Modo ou proprietário difere do manifesto.', 'SYMLINK': 'O destino é uma ligação; o conteúdo não foi seguido.',
                'ROOT?': 'Sem leitura suficiente do conteúdo; atributos visíveis não certificam igualdade.'}
            return [self.finding(task, 'unknown' if unknown else 'difference',
                'Leitura do sistema incompleta' if unknown else 'Configuração do sistema por decidir', reasons.get(value, 'Estado não suportado'),
                observed, confidence='unknown' if unknown else 'confirmed',
                consequence='A comparação não aplica o grupo nem prova a configuração efetiva do serviço.',
                proposal='Consultar fonte, âmbito do gestor e recuperação; alterações críticas exigem revisão específica.',
                actions=(dict(kind='source', resource=resource['id'], label='Localizar a fonte e o gestor'),),
                evidence=dict(comparison=value, group=resource['desired']['group']))]
        if task.kind == 'repository':
            current = value.get('key_target', value)
            expected = dict(type='file', **resource['desired'])
            if current == expected:
                return []
            groups = resource.get('groups', [])
            wanted = any(self.plan.packages['grupos'][g].get('omissao') for g in groups)
            if current['type'] == 'absent' and resource.get('selection') == 'group' and not wanted:
                return []  # Optional repository, never an implicit bootstrap request.
            return [self.finding(task, 'difference', 'Origem ou chave diferente da fonte revista',
                'Comparação de conteúdo/atributos; atualizações do fornecedor podem ser legítimas e precisam de revisão.', observed,
                dimensions=tuple(file_difference(current, expected)), evidence=dict(current=current, desired=expected),
                proposal='Usar o procedimento de bootstrap/revisão; não sobrescrever confiança ou repositórios automaticamente.')]
        if task.kind == 'verification':
            if value['status'] == 'ok':
                return []
            category = {'drift': 'difference', 'excluded': 'excluded'}.get(value['status'], 'unknown')
            runtime = resource.get('comparison_scope') != 'persistent-policy'
            return [self.finding(task, category, 'Valor efetivo diferente' if category == 'difference' else 'Comparação efetiva incompleta',
                ('Estado de execução observado; não é drift persistente por si só.' if runtime else 'Comparação da política persistente declarada.') +
                ' O verificador cobre apenas os campos indicados.', observed,
                confidence='unknown' if category == 'unknown' else 'confirmed',
                consequence='Não demonstra funcionamento da aplicação, segurança fim a fim ou a origem da diferença.',
                proposal='Rever a evidência e as condições do domínio antes de preparar qualquer alteração.',
                evidence=dict(current=value.get('current'), verifier=resource['verifier'],
                              comparison_scope=resource.get('comparison_scope'), runtime=runtime, note=value.get('reason')))]
        if task.kind == 'rpm':
            return self.packages(task, observed)
        if task.kind == 'flatpak':
            installed = {(r['scope'], r['id'], r['branch']) for r in value}
            return [self.finding(self.for_resource(task, row), 'difference', 'Aplicação Flatpak declarada não encontrada',
                'O inventário selecionado não contém o ID/instalação/branch declarado; dados e conta da aplicação não foram lidos.', observed,
                evidence=dict(id=row['name'], scope=row['desired']['instalacao'], branch=row['desired']['branch']),
                proposal='Rever o âmbito user/system e o procedimento de aplicações; sem remover ou instalar por inferência.')
                for row in self.selected('flatpak') if (row['desired']['instalacao'], row['name'], row['desired']['branch']) not in installed]
        if task.kind == 'tools':
            return self.tools(task, observed)
        if task.kind == 'unit':
            return self.unit(task, observed, all_results)
        if task.kind == 'journals':
            return self.journals(task, observed)
        if task.kind == 'events':
            return self.events(task, observed)
        if task.kind == 'probe':
            if self.incomplete(value.get('data')):
                return [self.finding(task, 'unknown', 'Sonda com resultado parcial',
                    'Alguns campos da observação não puderam ser comprovados; consultar a evidência e os limites.', observed,
                    confidence='unknown', evidence=value)]
        return []  # A successful observation is evidence, never a health assertion.

    @classmethod
    def incomplete(cls, value, depth=0):
        if depth > 12:
            return True
        if isinstance(value, dict):
            return (value.get('available') is False or value.get('complete_in_supported_scope') is False
                    or any(cls.incomplete(item, depth + 1) for item in value.values()))
        if isinstance(value, (list, tuple)):
            return any(cls.incomplete(item, depth + 1) for item in value)
        return False

    def selected(self, kind):
        return [self.resources[i] for i in sorted(self.plan.selected)
                if self.resources[i]['kind'] == kind and not self.resources[i].get('scope_exclusion')]

    @staticmethod
    def for_resource(task, resource):
        from dataclasses import replace
        return replace(task, resource=resource['id'], domain=resource['domain'])

    def packages(self, task, observed):
        installed, findings = {}, []
        for row in observed['data']:
            installed.setdefault(row['name'], set()).add(row['evra'])
        for row in self.selected('package'):
            group = row.get('group')
            spec = self.plan.packages['grupos'].get(group, {})
            requirement = row.get('version_requirement')
            required = row.get('declarative') and (spec.get('omissao') or requirement)
            if not required:
                continue
            versions = sorted(installed.get(row['name'], set()))
            missing = not versions
            exact = requirement and requirement['version_policy'] == 'exact'
            if not missing and (not exact or requirement['evra'] in versions):
                continue
            selected = self.for_resource(task, row)
            approved = self.basis(row) == 'approved-reference'
            findings.append(self.finding(selected, 'problem' if missing and approved else 'difference',
                'Pacote declarado não instalado' if missing else 'Versão exata declarada diferente',
                'Presença/versão comparada com intenção explícita; versões capturadas em installed não são requisitos.', observed,
                severity='warning' if missing and approved else 'info',
                consequence='Funcionalidades que dependem deste pacote podem estar indisponíveis.' if missing else
                    'Pode ser uma atualização legítima; a intenção de versão precisa de decisão explícita.',
                proposal='Rever a origem e preparar uma seleção exata, ou rever a declaração; não aplicar o grupo inteiro.',
                actions=(dict(kind='install-rpm' if missing else 'application', package=row['name'], group=group,
                              label='Preparar instalação exata' if missing else 'Rever intenção da aplicação'),),
                evidence=dict(package=row['name'], versions=versions, required_group=group, requirement=requirement)))
        return findings

    def tools(self, task, observed):
        findings = []
        for row in self.selected('tool'):
            if row['tool_kind'] != task.argument or not row.get('declarative'):
                continue
            name = row['name'].lower().replace('_', '-') if task.argument == 'uv' else row['name'].lower() if task.argument == 'vscode' else row['name']
            current = observed['data'].get(name)
            selector = row['desired'].get('python')
            if current and task.argument == 'uv' and current.get('registry') != 'pypi':
                findings.append(self.finding(self.for_resource(task, row), 'unknown', 'Origem da ferramenta requer revisão',
                    'Ferramenta presente, mas a origem não confirma a declaração de registo; nenhum código do ambiente foi executado.',
                    observed, confidence='unknown', evidence=dict(present=True, origin_confirmed=False)))
                continue
            if current and (not selector or current.get('python_version', '').startswith(selector + '.') or current.get('python_version') == selector):
                continue
            category = 'unknown' if current and not current.get('python_version') else 'difference'
            findings.append(self.finding(self.for_resource(task, row), category, 'Ferramenta global requer revisão',
                'Presença e seletor Python explícito; diferenças normais de versão não são defeitos. Ambientes de projetos ficam excluídos.',
                observed, confidence='unknown' if category == 'unknown' else 'confirmed',
                evidence=dict(present=bool(current), python=current.get('python_version') if current else None, requested_python=selector)))
        return findings

    def unit(self, task, observed, results):
        row, value = self.resources[task.resource], observed['data']
        findings = []
        intents = row.get('responsibilities', {}).get('activation', {}).get('declared', [])
        masked = any(item['kind'] == 'mask-link' for item in intents)
        if value.get('load_state') == 'masked' and masked:
            return []
        group = self.plan.system['groups'].get(row.get('group'))
        if value.get('load_state') == 'not-found' and group is not None and not group.get('default'):
            return [self.finding(task, 'excluded', 'Unidade de grupo opcional ausente',
                'O systemd reporta not-found e o grupo exige seleção explícita; não promover a instalação automaticamente.',
                observed, evidence=dict(load_state='not-found', group=row['group']))]
        if not value.get('available'):
            return [self.finding(task, 'unknown', 'Unidade sem metadados suficientes',
                'Template, alias, máscara, unidade ausente ou sem leitura: não presumir serviço avariado.', observed,
                confidence='unknown', evidence=value)]
        if value.get('need_daemon_reload') is True:
            findings.append(self.finding(task, 'difference', 'systemd tem uma recarga por rever',
                'NeedDaemonReload foi reportado; não foi executada qualquer recarga/reinício.', observed,
                consequence='O conjunto carregado pode diferir dos ficheiros atuais; não identifica sozinho uma falha.',
                evidence=dict(need_daemon_reload=True)))
        missing = [identifier for identifier in value.get('configuration', {}).get('declared_not_reported') or []
                   if not self.resources.get(identifier, {}).get('desired', {}).get('link')]
        if missing:
            findings.append(self.finding(task, 'difference', 'Fonte declarada não reportada pelo systemd',
                'Comparação lexical de FragmentPath/DropInPaths; não prova conteúdo, precedência ou recurso removido.', observed,
                evidence=dict(declared_not_reported=missing)))
        if row.get('desired') not in ('enable', 'disable'):
            return findings
        inventory = results.get('inventory:units:' + row['scope'])
        if not inventory or not inventory['available']:
            return findings
        states = {r['unit']: r['state'] for r in inventory['data']}
        current = states.get(row['name'])
        if current in ('alias', 'static', 'generated', 'indirect', 'linked', 'linked-runtime', 'masked', 'masked-runtime'):
            return findings  # Activation routes/masks are not a failed enablement.
        if current is None:
            return findings
        enabled = current in ('enabled', 'enabled-runtime')
        if enabled != (row['desired'] == 'enable'):
            findings.append(self.finding(task, 'difference', 'Ativação declarada diferente',
                'Só o arranque configurado foi comparado; uma desativação manual pode ser intencional.', observed,
                evidence=dict(desired=row['desired'], unit_file_state=current)))
        return findings

    def journals(self, task, observed):
        findings = []
        home, rpm = observed['data']
        for layer, value in (('home', home), ('rpm', rpm)):
            if not value['available']:
                findings.append(self.finding(task, 'unknown', 'Histórico de operações indisponível',
                    'Não foi possível ler o histórico ' + layer + '; não assumir ausência de operações.', observed, confidence='unknown'))
                continue
            if value.get('unavailable') or value.get('truncated'):
                findings.append(self.finding(task, 'unknown', 'Histórico de operações parcial',
                    'Há registos indisponíveis, fora do âmbito ou além do limite; não concluir ausência de pendências.',
                    observed, confidence='unknown', evidence=dict(layer=layer, unavailable=value.get('unavailable'), truncated=value.get('truncated'))))
            if layer == 'rpm':
                active = value.get('active', {})
                if not active.get('available'):
                    findings.append(self.finding(task, 'unknown', 'Marcador RPM indisponível',
                        'O bloqueio de operações não pôde ser verificado; não apagar nem presumir ausência.',
                        observed, confidence='unknown', actions=(dict(kind='rpm-history', label='Consultar operações RPM'),)))
                elif active.get('blocked') and not any(row.get('operation_id') == active['operation_id'] for row in value['operations'] or []):
                    findings.append(self.finding(task, 'problem', 'Marcador RPM exige revisão',
                        'O marcador confirma um bloqueio, mas o registo correspondente não está legível neste âmbito.', observed,
                        severity='warning', actions=(dict(kind='rpm-history', label='Consultar operações RPM'),), evidence=active,
                        consequence='O gestor protege novas escritas; o resultado da instalação permanece por verificar.'))
            for row in value['operations'] or []:
                pending = row.get('incomplete') if layer == 'home' else row.get('requires_review')
                if not pending:
                    continue
                action = dict(kind='home-recovery', backup=row['backup'], label='Rever esta operação HOME') if layer == 'home' else dict(
                    kind='rpm-operation', journal=row['journal'], label='Rever esta operação RPM')
                findings.append(self.finding(task, 'problem', 'Operação interrompida ou por rever',
                    'O registo confirma trabalho de gestão pendente; não prova por si só falha da aplicação.', observed,
                    severity='warning', actions=(action,), evidence=dict(layer=layer, operation=row),
                    consequence='Novas escritas podem ser bloqueadas para preservar recuperação e concorrência.',
                    proposal='Escolher esta operação, rever efeitos/conflitos e usar a recuperação suportada; nunca apagar o lock.'))
        return findings

    def events(self, task, observed):
        value, findings = observed['data'], []
        if value['events']:
            desktop = task.domain == 'desktop'
            row = self.finding(task, 'problem',
                'Crashes recentes do Hyprland registados' if desktop else 'Falhas recentes da VPN registadas',
                'O journal confirma eventos de falha no boot atual, nas últimas 24 horas. '
                'São eventos históricos: a aplicação pode já ter recuperado e estar ativa agora.', observed,
                severity='warning', evidence=value,
                consequence='Uma sessão ou VPN ativa agora não apaga uma falha anterior; esta leitura não testa a ligação atual.',
                proposal='Rever horas e tipos dos eventos com o procedimento; não reiniciar, desligar o kill switch ou atribuir a causa automaticamente.',
                actions=(dict(kind='procedure', path='docs/reviews/2026-10-25-dock-session-vpn.md',
                              label='Rever diagnóstico e ensaio controlado'),))
            row['owner'] = 'Hyprland / Aquamarine' if desktop else 'Proton VPN / NetworkManager'
            row['scope'] = value['scope']
            row['recovery'] = 'Eventos não são uma transação reversível. Preservar trabalho/sessão e rever o procedimento antes de qualquer alteração.'
            findings.append(row)
        if value['truncated']:
            findings.append(self.finding(task, 'unknown', 'Histórico recente atingiu o limite de leitura',
                'A consulta reteve no máximo 32 eventos; pode haver mais falhas na janela selecionada.', observed,
                confidence='unknown', evidence=dict(scope=value['scope'], truncated=True)))
        return findings
