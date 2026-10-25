"""Task-oriented, versioned queries, independent of the optional terminal UI."""
import json
from pathlib import Path
import sys

from .model import ACTION_LABELS, CONFIDENCE, RESULTS, SOURCE_STATES, Context, safe_text
from .read_service import ReadService


COMMANDS = ('ui', 'summary', 'search', 'component', 'changes', 'analyze', 'review', 'recover-operation', 'edit-source', 'version-review',
            'application', 'application-repositories', 'application-candidates', 'application-plan',
            'installation-review', 'installation-apply', 'package-history', 'package-operation', 'package-review')


def add_parsers(subs):
    for command, help_text in (
            ('ui', 'Abrir interface navegável de terminal'),
            ('summary', 'Resumo do checkout e âmbito da observação'),
            ('search', 'Pesquisar por nome, finalidade, comando ou caminho'),
            ('component', 'Compreender um recurso e localizar fontes/relações'),
            ('changes', 'Rever diferenças HOME declaradas, sem aplicar'),
            ('analyze', 'Analisar declarações/observações por domínio, sem autenticar ou corrigir'),
            ('review', 'Avaliar um plano HOME exato; execução exige token e opção explícita'),
            ('recover-operation', 'Rever/desfazer uma operação HOME explicitamente escolhida'),
            ('edit-source', 'Localizar ou abrir uma fonte HOME no editor, sem aplicar'),
            ('version-review', 'Rever fonte/prova; preparação e commit exigem opções explícitas'),
            ('application', 'Rever/adotar um requisito RPM global; sem instalar ou remover'),
            ('application-repositories', 'Consultar origens RPM configuradas, sem rede ou credenciais'),
            ('application-candidates', 'Consultar versões RPM numa origem exata; downloads só se pedidos'),
            ('application-plan', 'Preparar seleção/dependências DNF em área isolada; sem instalar'),
            ('installation-review', 'Revalidar uma preparação DNF exata; sem sudo ou instalação'),
            ('installation-apply', 'Executar só a revisão DNF confirmada, com autenticação nativa'),
            ('package-history', 'Consultar registos RPM por data e resultado, sem autenticar'),
            ('package-operation', 'Consultar um registo RPM exato e os limites de recuperação'),
            ('package-review', 'Rever/encerrar o registo RPM escolhido, sem instalar ou reverter pacotes')):
        parser = subs.add_parser(command, help=help_text)
        parser.add_argument('--profile', choices=('original', 'portable'), default='original')
        parser.add_argument('--target-home', type=Path, default=Path.home())
        if command == 'ui':
            parser.add_argument('--setup', action='store_true', help='Instalar UI e scanners fixados apenas neste projeto')
            parser.add_argument('--no-color', action='store_true')
        else:
            parser.add_argument('--json', action='store_true', help='Contrato de consulta schema=1')
        if command in ('search', 'component'):
            parser.add_argument('query', nargs='?' if command == 'search' else None, default='')
        if command in ('package-operation', 'package-review'):
            parser.add_argument('journal', type=Path, help='Journal RPM escolhido explicitamente no histórico')
        if command == 'package-review':
            parser.add_argument('--execute', action='store_true')
            parser.add_argument('--expected', help='Token exato da revisão atual')
            parser.add_argument('--ack-review', action='store_true', help='Confirma revisão manual dos efeitos e aceitação do estado atual')
            parser.add_argument('--ack-critical', action='store_true', help='Confirmação específica dos efeitos críticos listados')
        if command == 'changes':
            parser.add_argument('--component', help='Recurso exato/alias; não faz seleção aproximada')
        if command == 'analyze':
            from .model import DOMAINS
            parser.add_argument('--domain', choices=('quick', *DOMAINS), default='quick')
            parser.add_argument('--component', help='Recurso ou alias exato para limitar o âmbito')
            parser.add_argument('--refresh', action='store_true', help='Repetir a leitura em vez de consultar cache da sessão')
        if command == 'review':
            from .operations import ACTIONS
            parser.add_argument('resource', help='ID HOME exato, obtido na consulta de alterações/fontes')
            parser.add_argument('--action', choices=ACTIONS, required=True)
            parser.add_argument('--reference', default='HEAD', help='Commit/tag para restore-approved; sempre resolvido para SHA')
            parser.add_argument('--execute', action='store_true', help='Executar só se --expected ainda corresponde')
            parser.add_argument('--expected', help='Token do plano avaliado e revisto')
            parser.add_argument('--ack-critical', action='store_true', help='Confirmação específica de risco deste alvo')
        if command == 'recover-operation':
            parser.add_argument('backup', help='Caminho exato da operação escolhida no histórico')
            parser.add_argument('--action', choices=('rollback', 'recover'), required=True)
            parser.add_argument('--execute', action='store_true')
            parser.add_argument('--expected', help='Token do plano de recuperação revisto')
            parser.add_argument('--ack-critical', action='store_true')
        if command == 'edit-source':
            parser.add_argument('resource', help='ID HOME exato')
            parser.add_argument('--execute', action='store_true', help='Abrir editor no terminal; nunca aplicar automaticamente')
        if command == 'version-review':
            parser.add_argument('resource', help='ID HOME exato; a revisão seleciona apenas a sua fonte')
            action = parser.add_mutually_exclusive_group()
            action.add_argument('--prepare-metadata', action='store_true', help='Preparar só a prova revista no checkout, sem staging')
            action.add_argument('--commit', action='store_true', help='Criar commit focado pelos hooks e assinatura nativos')
            parser.add_argument('--expected', help='Token da revisão de fonte, índice e prova')
            parser.add_argument('--message', help='Descrição do commit; exige --commit')
            parser.add_argument('--ack-index-replacement', action='store_true', help='Após rever ambos os patches desta fonte')
            parser.add_argument('--after-backup', type=Path, help='Journal HOME aplicado desta intervenção; sem escolher o último')
        if command == 'application':
            from .applications import INTENTS, POLICIES
            parser.add_argument('package', help='Nome RPM exato; não aceita pesquisa aproximada')
            parser.add_argument('--intent', choices=INTENTS, required=True)
            parser.add_argument('--group', default='apps', help='Grupo declarativo existente')
            parser.add_argument('--version-policy', choices=POLICIES, default='follow-repositories')
            parser.add_argument('--purpose', default='', help='Finalidade do requisito permanente')
            action = parser.add_mutually_exclusive_group()
            action.add_argument('--adopt', action='store_true', help='Publicar só o patch revisto no checkout')
            action.add_argument('--version-review', action='store_true', help='Rever só o delta desta aplicação para Git')
            action.add_argument('--commit', action='store_true', help='Versionar o delta exato com hooks e assinatura')
            parser.add_argument('--expected', help='Token da operação correspondente')
            parser.add_argument('--message', help='Descrição curta; apenas com --commit')
            parser.add_argument('--ack-index-replacement', action='store_true')
            installation_context = parser.add_mutually_exclusive_group()
            installation_context.add_argument('--after-installation', type=Path, help='Retomar intenção privada da instalação exata; sem escolher a última')
            installation_context.add_argument('--related-operation', type=Path,
                help='Nova decisão explícita ligada a um journal aplicado; não recupera a intenção privada original')
        if command == 'application-repositories':
            from .applications import INTENTS
            parser.add_argument('--intent', choices=INTENTS, required=True)
        if command in ('installation-review', 'installation-apply'):
            parser.add_argument('preparation', type=Path, help='Diretório exato apresentado por application-plan')
            if command == 'installation-apply':
                parser.add_argument('--expected', required=True, help='Token da revisão de execução correspondente')
                parser.add_argument('--ack-critical', action='store_true', help='Após rever os pacotes/ações críticos e preparar backup/teste/recuperação aplicáveis')
        if command in ('application-candidates', 'application-plan'):
            from .applications import INTENTS, POLICIES
            parser.add_argument('package', help='Nome RPM exato; sem provides, caminhos ou padrões')
            parser.add_argument('--repository', required=True, help='ID exato de repositório já configurado')
            parser.add_argument('--intent', choices=INTENTS, required=True)
            if command == 'application-candidates':
                parser.add_argument('--download-metadata', action='store_true', help='Autorizar descarga de metadados para a cache privada')
            else:
                parser.add_argument('--candidate', required=True, help='NEVRA exata explicitamente escolhida na consulta')
                parser.add_argument('--group', default='apps')
                parser.add_argument('--version-policy', choices=POLICIES, default='follow-repositories')
                parser.add_argument('--purpose', default='')
                parser.add_argument('--download', action='store_true', help='Autorizar descargas de metadados/RPM para preparar o plano; nunca instala')


def summary_text(data):
    git = data['git']
    return '\n'.join((
        'sysworkspace · ' + data['machine'] + ' · perfil ' + data['profile'],
        'Checkout: ' + data['checkout'],
        'Referência Git: ' + (git['branch'] + ' · ' + git['revision'][:12] if git['available'] else 'indisponível'),
        'Propostas no checkout: ' + (str(data['proposals']) if data['proposals'] is not None else 'desconhecido'),
        ('Máquina: análise ainda não iniciada; problemas e verificações indisponíveis não contabilizados.'
            if not data.get('analysis') else machine_summary(data['analysis'])),
        'Leitura do catálogo/Git: ' + data['captured_at'],
        'Abrir terminal: sysworkspace ui · Pesquisar: sysworkspace search VPN',
    ))


def machine_summary(data):
    from .analysis_text import summary_text as analysis_summary
    return analysis_summary(data)


def component_text(data):
    lines = [data['name'] + ' · ' + data['domain'], data['purpose'], data['machine_state'],
             'Responsável: ' + data['manager'] + ' · ' + data['classification'], 'Onde alterar:']
    lines.extend('  ' + str(row.get('source') or 'Link declarado') + ' → ' + str(row.get('native_target'))
                 for row in data['sources'])
    lines.append('Relações documentadas (não equivalem a impacto completo):')
    lines.extend('  ' + ('← ' if row['direction'] == 'incoming' else '→ ') + row['relation'] + ': ' +
                 row['name'] + ' (' + CONFIDENCE.get(row['confidence'], row['confidence']) + ')' for row in data['relations'])
    lines.append('Recuperar: ' + data['procedures']['recover'])
    return '\n'.join(lines)


def handle(args, root):
    context = Context(root, args.target_home.absolute(), args.profile)
    if args.command == 'ui':
        from . import runtime
        return runtime.setup(root) if args.setup else runtime.launch(context, args.no_color)
    service = ReadService(context)
    if args.command not in ('package-history', 'package-operation', 'package-review', 'analyze'):
        service.initialize()
    if args.command == 'analyze':
        from .analysis_text import analysis_text
        data = service.analysis.run(args.domain, args.component, refresh=args.refresh)
        human = analysis_text(data)
    elif args.command == 'package-review':
        from .package_reviews import PackageReviews, review_text
        operations = PackageReviews(service)
        if args.execute:
            if not args.expected:
                raise ValueError('Encerramento exige --expected da revisão escolhida')
            data = operations.execute(args.journal, args.expected, args.ack_review, args.ack_critical)
            human = data['message'] + '\n' + data.get('recovery', '')
        else:
            if args.expected or args.ack_review or args.ack_critical:
                raise ValueError('Confirmações só se aplicam a --execute; consultar a revisão primeiro')
            data = operations.evaluate(args.journal)
            human = review_text(data)
    elif args.command in ('package-history', 'package-operation'):
        from .package_operation_text import history_text, operation_text
        if args.command == 'package-history':
            data = service.package_operations()
            human = history_text(data)
        else:
            data = service.package_operation(args.journal)
            human = operation_text(data)
    elif args.command in ('installation-review', 'installation-apply'):
        from .installation import Installation, execution_text
        operations = Installation(service)
        if args.command == 'installation-review':
            data = operations.review_execution(args.preparation)
            human = execution_text(data)
        else:
            data = operations.execute(args.preparation, args.expected, args.ack_critical)
            human = data['message'] + '\n' + data.get('recovery', 'Consultar o journal da operação antes de repetir.')
    elif args.command in ('application-repositories', 'application-candidates', 'application-plan'):
        from .installation import Installation, plan_text as installation_text
        operations = Installation(service)
        if args.command == 'application-repositories':
            data = operations.repositories(args.intent)
            human = '\n'.join(row['name'] + ' · ' + row['id'] for row in data.get('repositories', []))
            human = human or data.get('reason') or 'Nenhuma origem disponível neste âmbito; não foi acrescentado nenhum repositório.'
        elif args.command == 'application-candidates':
            data = operations.candidates(args.package, args.repository, args.intent, args.download_metadata)
            human = '\n'.join(row['candidate'] + ' · ' + row['repository'] for row in data.get('candidates', []))
            human = human or data.get('reason') or 'Sem candidatos nos metadados consultados; nenhuma instalação foi preparada.'
        else:
            data = operations.prepare(args.package, args.repository, args.candidate, args.intent,
                group=args.group, policy=args.version_policy, purpose=args.purpose, download=args.download)
            human = installation_text(data)
    elif args.command == 'application':
        from .applications import Applications, application_text
        context_options = dict(after_installation=args.after_installation) if args.after_installation else (
            dict(related_operation=args.related_operation) if args.related_operation else {})
        operations = Applications(service, **context_options)
        if (args.message is not None or args.ack_index_replacement) and not args.commit:
            raise ValueError('Mensagem/confirmação de índice exige --commit')
        if (args.adopt or args.commit) and not args.expected:
            raise ValueError('Execução exige --expected com o token da revisão correspondente')
        if args.commit or args.version_review:
            if args.intent != 'permanent':
                raise ValueError('Uma experiência ou dependência de projeto não será versionada como requisito global')
            if args.commit:
                data = operations.commit(args.package, args.expected, args.message, args.ack_index_replacement)
            else:
                data = operations.version_review(args.package)
        elif args.adopt:
            data = operations.adopt(args.package, args.intent, args.group, args.version_policy, args.purpose, args.expected)
        else:
            data = operations.evaluate(args.package, args.intent, args.group, args.version_policy, args.purpose)
        human = application_text(data)
    elif args.command == 'version-review':
        from .versioning import prepare, prepare_metadata
        from .native_versioning import commit, readiness
        if args.message is not None and not args.commit:
            raise ValueError('--message exige --commit')
        if (args.ack_index_replacement or args.after_backup) and not args.commit:
            raise ValueError('Confirmações/contexto de commit exigem --commit')
        if args.prepare_metadata or args.commit:
            if not args.expected:
                raise ValueError('Preparação/commit exige --expected da revisão correspondente')
        if args.prepare_metadata:
            data = prepare_metadata(service, args.resource, args.expected)
            human = data.get('message', 'A prova já corresponde.')
        elif args.commit:
            machine_changed = None
            if args.after_backup:
                from .. import home_transactions
                known = home_transactions.history(context.home)
                backup = str(args.after_backup)
                if not any(row['backup'] == backup for row in known):
                    raise ValueError('Escolher um backup exato do histórico HOME; não há seleção automática')
                journal = home_transactions.load(context.home, args.after_backup)
                if (journal['status'] != 'applied' or journal.get('profile') != context.profile
                        or not any('home:' + row['target'] == args.resource for row in journal['records'])):
                    raise ValueError('O journal não comprova uma intervenção aplicada neste alvo')
                machine_changed = True
            data = commit(service, args.resource, args.expected, args.message, acknowledge_index=args.ack_index_replacement,
                          machine_changed=machine_changed)
            human = data['message']
        else:
            data = prepare(service, args.resource)
            try:
                data['execution_controls'] = readiness(root)
            except (OSError, ValueError) as error:
                data['execution_controls'] = dict(ready=False, reason=safe_text(error))
            human = '\n'.join(('Referência aprovada: ' + data['approved_revision'][:12],
                'Ficheiros previstos: ' + ', '.join(data['paths']), data['scope'], data['diff'],
                data['metadata'].get('diff') or data['metadata'].get('reason', ''), 'Token de revisão: ' + data['token']))
    elif args.command == 'edit-source':
        from .editing import editor_request, execute_editor
        data = execute_editor(service, args.resource) if args.execute else editor_request(service, args.resource)
        human = 'Fonte: ' + data['source'] + '\n' + data['scope']
    elif args.command == 'recover-operation':
        from .recovery import HomeRecovery
        operations = HomeRecovery(service)
        if args.execute:
            if not args.expected:
                raise ValueError('Execução exige --expected com o token da recuperação revista')
            data = operations.execute(args.backup, args.action, args.expected, args.ack_critical)
            human = data['message'] + '\n' + data['recovery']
        else:
            data = operations.evaluate(args.backup, args.action)
            human = plan_text(data)
    elif args.command == 'review':
        from .operations import HomeOperations
        operations = HomeOperations(service)
        if args.execute:
            if not args.expected:
                raise ValueError('Execução exige --expected com o token do plano revisto')
            data = operations.execute(args.resource, args.action, args.expected, args.reference, args.ack_critical)
            human = RESULTS.get(data['status'], data['status']) + ' · ' + data['resource'] + '\n' + data['recovery']
            if data['backup']:
                human += '\nBackup: ' + data['backup']
        else:
            data = operations.evaluate(args.resource, args.action, args.reference).public
            human = plan_text(data)
    elif args.command == 'summary':
        data = service.overview()
        human = summary_text(data)
    elif args.command == 'search':
        data = dict(schema=1, captured_at=service.loaded_at, query=args.query, results=service.search(args.query),
                    scope='Catálogo; resultados aproximados só para consulta')
        human = '\n'.join(row['name'] + ' · ' + row['domain'] + ' · ' + row['id'] +
                          (' · aproximado' if row['approximate'] else '') for row in data['results'])
        if not human:
            human = 'Nenhum resultado. Tentar uma finalidade, comando ou caminho.'
    elif args.command == 'component':
        data = service.component(args.query)
        human = component_text(data)
    else:
        data = service.changes(args.component)
        categories = dict(difference='Por decidir', unknown='Indisponível', excluded='Preservado', problem='Problema confirmado')
        human = '\n'.join([data['scope'], 'Leitura: ' + data['captured_at']] +
                          [categories.get(row['category'], row['category']) + ' · ' + str(row.get('target') or row['resource']) + ' · ' + row['reason']
                           for row in data['findings']])
        if not data['findings']:
            human += '\nSem diferenças no âmbito comparado; não prova saúde global.'
    print(json.dumps(data, indent=2, ensure_ascii=True) if args.json else safe_text(human, limit=200000))
    if args.command == 'analyze':
        return 1 if data['counts']['problem'] else 2 if data['status'] != 'complete-in-selected-scope' else 0
    if args.command == 'installation-apply':
        return 0 if data['status'] in ('applied', 'already-applied') and data.get('verified') else 2
    if args.command == 'package-review' and args.execute:
        return 0 if data['status'] in ('reviewed', 'already-reviewed') and data.get('record_verified') else 2
    if args.command == 'package-review':
        return 0 if data.get('evaluated') else 2
    return 0


def default(root):
    context = Context(root, Path.home())
    if sys.stdin.isatty() and sys.stdout.isatty():
        from .runtime import launch
        return launch(context)
    print(safe_text(summary_text(ReadService(context).overview())))
    return 0


def plan_text(plan):
    lines = ['Plano avaliado · ' + ACTION_LABELS.get(plan['operation'], plan['operation']),
        'Alvo exato: ' + plan['target'], 'Fonte: ' + plan['source'],
        'Estado da fonte: ' + SOURCE_STATES.get(plan['source_state'], plan['source_state']) + (' · referência ' + plan['approved_revision'][:12]
                                                     if plan['approved_revision'] else ' · journal selecionado'),
        'Gestor: ' + plan['manager'] + ' · ' + plan['privileges'],
        'Efeitos: ' + '; '.join(plan['effects']), 'Exclusões: ' + '; '.join(plan['exclusions']),
        'Pré-requisitos: ' + '; '.join(plan['prerequisites']), 'Recuperação: ' + plan['recovery'],
        'Limites: ' + '; '.join(plan['limitations']), 'Token de revisão: ' + plan['token']]
    for key, label in (('before', 'Antes'), ('after', 'Depois')):
        if key in plan:
            state = plan[key]
            value = state['type']
            if state['type'] == 'file':
                value += ' · modo ' + oct(state['mode']) + ' · SHA-256 ' + state['sha256'][:12]
            lines.append(label + ': ' + value)
    lines.append(plan['diff'] or 'Sem diferenças de conteúdo nos campos suportados.')
    return '\n'.join(lines)
