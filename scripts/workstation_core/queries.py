"""CLI for catalog, diagnostics and recovery delegation; no deployment logic."""
import datetime as dt
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

from . import audit, binary_observations, binary_provenance, boot_policy, catalog, coverage, drift, effective_units, generated_units, ownership, privileged_audit, unit_configuration
from . import manual_apps
from .scope_exclusions import require_in_scope
from . import repository_policy
from . import ownership_observations

COMMANDS = ('list', 'inspect', 'dependencies', 'docs', 'doctor', 'audit', 'audit-privileged', 'drift', 'rollback', 'recover', 'history', 'paths', 'coverage', 'owners', 'test', 'binary', 'boot', 'generated', 'prepare', 'repositories')
HELP = {
    'list': 'Listar recursos do catálogo por categoria ou domínio',
    'inspect': 'Detalhe de um recurso: membros, relações e procedimentos',
    'dependencies': 'Relações documentadas de um recurso (--reverse, --live)',
    'docs': 'Gerar a tabela Markdown do catálogo',
    'doctor': 'Validar o catálogo e procurar operações interrompidas',
    'audit': 'Recolha de diagnóstico do anfitrião, só leitura',
    'audit-privileged': 'Diagnóstico com sudo fixo e só leitura',
    'drift': 'Comparar o declarado com o anfitrião, recurso a recurso',
    'rollback': 'Reverter a última transação do gestor system',
    'recover': 'Recuperar uma transação system interrompida',
    'history': 'Histórico das transações system',
    'paths': 'Fontes e destinos declarados de um recurso ou domínio',
    'coverage': 'O que está instalado e ainda não é declarado',
    'owners': 'Proveniência RPM das unidades systemd',
    'test': 'Ensaios isolados (container, VM, sandbox DMS)',
    'binary': 'Que pacote fornece um executável global',
    'boot': 'Metadados de arranque (kernel, bootloader), só leitura',
    'generated': 'Unidades systemd geradas e os seus geradores',
    'prepare': 'Preparar ficheiros de uma aplicação a partir de um artefacto local',
    'repositories': 'Opções configuradas dos repositórios DNF',
}
TEST_SCENARIOS = {'vm': ('ollama-startup', 'chatgpt-repository', 'ssh-generator', 'zram', 'journald', 'performance', 'power', 'unit-states', 'nvidia-cdi', 'peripheral-rules', 'libvirt-usb-access', 'docker-daemon', 'home-recovery', 'home-metadata', 'network', 'network-routing', 'network-dns', 'firewall-zones', 'storage-mounts', 'boot-arguments', 'initramfs', 'uefi-boot', 'bootloader-recovery', 'authentication', 'accounts', 'package-repositories', 'ollama-service', 'graphics-probe', 'session-bootstrap', 'session'),
                  'dms-outputs': ('colors', 'bindings', 'rules', 'layout'), 'dms-preferences': (), 'container': ('ollama-bundle',), 'docker-config': (),
                  'ansible-render': ('optional-ssd',)}


def render_drift(data):
    scope, summary = data['scope'], data['summary']
    lines = ['Âmbito: perfil ' + scope['profile'] + '; pacotes ' + ', '.join(scope['package_groups'])
             + '; sistema ' + ', '.join(scope['system_groups']) + ('; componente ' + scope['component'] if scope.get('component') else ''),
             f"Recursos: {summary['ok']} iguais, {summary['drift']} diferentes, {summary['unknown']} por observar, {summary['excluded']} excluídos"]
    for row in data['resources']:
        if row['status'] in ('drift', 'unknown'):
            lines.append(('DIFERENTE ' if row['status'] == 'drift' else 'POR OBSERVAR ') + row['resource']
                         + (' (' + row['comparison_scope'] + ')' if row.get('comparison_scope') else '')
                         + ': ' + str(row['reason'] or row['current']))
    if summary['excluded']:
        lines.append(f"{summary['excluded']} excluídos por decisão de âmbito (origem manual/preservada); lista com --json")
    return '\n'.join(lines)


def doctor_report(adapter, data=None):
    """One authority for catalogue and readable HOME/system transaction findings."""
    if data is None:
        data = catalog.build(adapter.ROOT)
    import system
    transaction = system.last_transaction()
    warnings = transaction.get('recovery_warnings', []) if transaction else []
    home = adapter.section(adapter.manage.history, Path.home())
    home_pending = [row for row in home['data'] or [] if row['incomplete']]
    home_known = home['available'] and all(row['status'] not in ('unknown', 'external-or-missing-uninspected')
                                          for row in home['data'] or [])
    return dict(schema=1, captured_at=dt.datetime.now(dt.timezone.utc).isoformat(),
                catalog='valid', resources=len(data['resources']), relations=len(data['relations']),
                transaction_status=transaction.get('status') if transaction else 'unknown',
                recovery_required=bool(home_pending or (transaction and transaction.get('status') in system.INTERRUPTED)),
                home_recovery=dict(available=home['available'], pending=home_pending if home['available'] else None,
                                   error=home.get('error')),
                recovery_status_complete=bool(home_known and transaction and
                    transaction.get('status') in (*system.INTERRUPTED, 'done', 'rolled_back', 'recovered', 'preflight_failed', 'undone')),
                recovery_warnings=warnings, runtime_review_required=bool(warnings),
                note='Offline catalog validation and readable transaction summary only; run audit for host probes.')


def _doctor(data):
    home = data['home_recovery']
    pending = home['pending'] or []
    lines = [f"Catálogo: válido ({data['resources']} recursos, {data['relations']} relações)",
             'Última transação system: ' + str(data['transaction_status']),
             'HOME: ' + ('histórico indisponível: ' + str(home['error']) if not home['available']
                         else f'{len(pending)} operação(ões) interrompida(s)' if pending else 'sem operações interrompidas'),
             'Recuperação necessária: ' + ('SIM — sysworkspace recover-operation / recover' if data['recovery_required'] else 'não' if data['recovery_status_complete'] else 'POR VERIFICAR')]
    lines += ['Aviso: ' + str(w) for w in data['recovery_warnings']]
    lines.append('Validação offline; para observar o anfitrião usar sysworkspace audit.')
    return '\n'.join(lines)


def _inspect(data):
    item = data['resource']
    lines = [item['id'] + ' — ' + item['name'], item['purpose'],
             f"Domínio {item['domain']}; gestor {item['manager']}; classificação {item['classification']}",
             'Documentação: ' + item['documentation']]
    procedures = data.get('procedures') or {}
    if isinstance(procedures, dict) and procedures:
        lines.append('Procedimentos: ' + '; '.join(f'{k} {v}' for k, v in procedures.items()))
    if item.get('guided_write_hold'):
        lines.append('Escritas guiadas suspensas: ' + item['guided_write_hold']['reason'])
    members = [r for r in data['resources'] if r['id'] != item['id']]
    if members:
        lines.append(f'Membros ({len(members)}):')
        lines += [f"  {r['classification']:9} {r['id']}" for r in members]
    lines.append(f"Relações: {len(data['relations'])} (sysworkspace dependencies {item['id']}); detalhe completo: --json")
    return '\n'.join(lines)


def _paths(data):
    rows = data['resources']
    lines = [f'{len(rows)} destino(s) declarado(s); fonte → destino']
    for row in rows:
        policy = ' [' + row['installation_policy'] + ']' if row.get('installation_policy') else ''
        lines.append(f"  {row['source']} → {row['target']}{policy}")
    lines.append('Caminhos absolutos e fontes de reconstrução: --json')
    return '\n'.join(lines)


def _dependencies(data):
    relations = data['relations']
    direction = 'inversas' if data.get('reverse') else 'diretas'
    lines = [f"{data['resource']}: {len(relations)} relação(ões) {direction} em {len(data['resources'])} recursos"]
    lines += [f"  {r['source']} —{r['relation']}→ {r['target']}" + ('' if r['confidence'] == 'confirmed' else f" ({r['confidence']})")
              for r in relations]
    lines.append('Estado systemd efetivo: --live; diagrama: --mermaid')
    return '\n'.join(lines)


def _coverage(data):
    pending = data['pending']
    lines = ['Cobertura: ' + ('completa' if data['complete'] else 'incompleta') + f" — {data['sources']} fontes em {len(data['domains'])} domínios",
             f"Por rever pelo dono: {pending['owner_review']}; fontes não referenciadas: {pending['unreferenced_sources']};"
             f" relações por resolver: {pending['unresolved_relationships']}"]
    for row in data['review_resources'][:10]:
        lines.append(f"  {row['resource']}: {row['reason']}")
    if len(data['review_resources']) > 10:
        lines.append(f"  … mais {len(data['review_resources']) - 10}")
    lines.append(f"Exclusões de âmbito: {len(data['scope_exclusions'])}; detalhe: --json")
    return '\n'.join(lines)


HUMAN = {'doctor': _doctor, 'inspect': _inspect, 'paths': _paths, 'dependencies': _dependencies, 'coverage': _coverage}


def home_plan_selection(root, resource, requested=()):
    """Resolve catalog membership only; the existing HOME manager owns the plan."""
    data = catalog.build(root)
    item = catalog.resolve(data, resource)
    require_in_scope(item)
    members = catalog.members(data, item['id'])
    targets = [row['target'] for row in data['resources'] if row['id'] in members and row['kind'] == 'home']
    if not targets:
        raise ValueError('Resource has no declared HOME targets; use paths/inspect for other responsibilities')
    if not set(requested) <= set(targets):
        raise ValueError('--home-target is outside the selected catalog resource')
    return dict(resource=item['id'], home_targets=[t for t in targets if not requested or t in requested],
                scope='Declared HOME members only; other layers excluded; no live target inspection')


def add_parsers(subs):
    for command in COMMANDS:
        parser = subs.add_parser(command, help=HELP[command])
        parser.add_argument('--json', action='store_true')
        if command == 'prepare':
            parser.add_argument('application', help='Application with a reviewed preparation or artifact review recipe')
            parser.add_argument('--artifact', '--rpm', dest='rpm', type=Path, required=True, help='Explicit local pinned artifact; never downloaded')
            parser.add_argument('--target-home', type=Path, default=Path.home())
            parser.add_argument('--write', action='store_true', help='Publish only immutable app files; never activate or restart')
        if command == 'list':
            parser.add_argument('category', nargs='?', default='all',
                choices=('all', 'components', 'services', 'packages', 'checks', 'binaries', 'network', *catalog.DOMAINS))
            parser.add_argument('--classification', choices=catalog.CLASSES)
        if command == 'test':
            parser.add_argument('--environment', choices=tuple(TEST_SCENARIOS), default='container')
            parser.add_argument('--candidate', type=Path, help='docker-config JSON or Ollama container/VM pinned archive; never applied on host')
            parser.add_argument('--execute', action='store_true', help='Run the isolated test; default prints its command')
            parser.add_argument('--build', action='store_true', help='Container test image only')
            parser.add_argument('--fetch', action='store_true', help='VM public image and pinned test prerequisites only')
            parser.add_argument('--accel', choices=('kvm', 'tcg'), help='VM accelerator')
            parser.add_argument('--cleanup', metavar='RUN_ID', help='VM run cleanup only')
            parser.add_argument('--scenario', choices=tuple(name for names in TEST_SCENARIOS.values() for name in names), help='VM or DMS sandbox scenario')
        if command in ('inspect', 'dependencies'):
            parser.add_argument('resource')
        if command == 'binary':
            group = parser.add_mutually_exclusive_group(required=True)
            group.add_argument('name', nargs='?')
            group.add_argument('--catalog', action='store_true', help='Read-only snapshot of catalogued names; not filesystem discovery')
            parser.add_argument('--output', type=Path, help='Private JSON report (0600); never desired state')
            parser.add_argument('--write', action='store_true', help='Save sanitized provider observations; never install or adopt')
            parser.add_argument('--uv-python-report', type=Path, help='Import explicit uv python list JSON; never launches uv or interpreters')
        if command == 'paths':
            parser.add_argument('resource', nargs='?')
            parser.add_argument('--domain', choices=catalog.DOMAINS)
            parser.add_argument('--profile', choices=('original', 'portable'), default='original')
        if command == 'boot':
            parser.add_argument('--output', type=Path, help='Private selected boot metadata report (0600)')
            parser.add_argument('--check', action='store_true', help='Exit 2 if supported metadata could not be read completely; recovery findings exit 1')
            parser.add_argument('--recovery', action='store_true', help='Inspect files on explicitly supplied mounted boot/ESP paths; never repairs')
            parser.add_argument('--boot-root', type=Path, help='Actual mounted /boot directory; required for --recovery')
            parser.add_argument('--esp-root', type=Path, help='Actual mounted EFI system partition; optional, unknown if absent')
        if command == 'repositories':
            parser.add_argument('--id', action='append', default=[], help='Exact repository ID; no glob or URL')
            parser.add_argument('--output', type=Path, help='Private selected configured options (0600)')
            parser.add_argument('--check', action='store_true', help='Exit 2 for unavailable configuration or missing requested repositories')
        if command == 'coverage':
            parser.add_argument('--live', action='store_true')
            parser.add_argument('--privileged', action='store_true', help='Also try fixed read-only sudo -n diagnostics')
            parser.add_argument('--pending', action='store_true', help='List exact resources requiring review')
        if command == 'audit-privileged':
            parser.add_argument('--output', type=Path)
            parser.add_argument('--authenticate', action='store_true', help='One local authentication for fixed diagnostics; SUDO_ASKPASS or installed Seahorse')
            parser.add_argument('--write', action='store_true', help='Publish selected policy metadata; never adopts policy')
        if command == 'owners':
            parser.add_argument('--output', type=Path)
            parser.add_argument('--write', action='store_true', help='Write sanitized provenance observations; never adopts enablement')
            selection = parser.add_mutually_exclusive_group()
            selection.add_argument('--verify-shared', metavar='UNIT', help='Explicit one-unit RPM/shared vendor file digest review; no service action')
            selection.add_argument('--instance', metavar='UNIT', help='One loaded service instance and its exact public RPM template; no file reads or actions')
            parser.add_argument('--scope', choices=('system', 'user'), help='Selected shared/instance review only; default system')
        if command == 'generated':
            parser.add_argument('--alias', metavar='UNIT', help='Read one runtime alias to a public vendor unit; no bodies or publication')
            parser.add_argument('--scope', choices=('system', 'user'), help='Runtime alias only; default system')
            parser.add_argument('--output', type=Path, help='Private selected generated-unit metadata report (0600)')
            parser.add_argument('--write', action='store_true', help='Publish closed metadata snapshot; never writes unit/input configuration')
            parser.add_argument('--check', action='store_true', help='Exit 2 on incomplete or stale supported metadata')
        if command in ('inspect', 'dependencies'):
            parser.add_argument('--live', action='store_true', help='Also observe selected systemd paths and relationships without reading unit contents')
            parser.add_argument('--output', type=Path, help='Private JSON snapshot (0600); never desired state')
            parser.add_argument('--check', action='store_true', help='With --live: exit 2 on incomplete metadata, pending reload or unconfirmed requested vendor associations')
        if command == 'inspect':
            parser.add_argument('--origins', action='store_true', help='With --live: query RPM associations of loaded public vendor paths')
        if command == 'dependencies':
            parser.add_argument('--reverse', action='store_true', help='Incoming relations / potential impact')
            parser.add_argument('--mermaid', action='store_true')
        if command in ('audit', 'drift', 'rollback', 'recover', 'history', 'binary'):
            parser.add_argument('--target-home', type=Path, default=Path.home())
        if command == 'audit':
            parser.add_argument('--output', type=Path, help='Private local report (0600)')
            selection = parser.add_mutually_exclusive_group()
            selection.add_argument('--domain', choices=catalog.DOMAINS, help='Only the domain probes declared in catalog.json')
            selection.add_argument('--probe', action='append', help='Only an exact allowlisted probe; repeatable')
        if command == 'drift':
            parser.add_argument('--profile', choices=('original', 'portable'), default='original')
            parser.add_argument('--grupo', action='append', default=[])
            parser.add_argument('--todos', action='store_true')
            parser.add_argument('--system-group', action='append', default=[])
            parser.add_argument('--component')
            parser.add_argument('--check', action='store_true', help='Exit 1 on drift, 2 if incomplete')
        if command == 'rollback':
            parser.add_argument('--layer', choices=('home', 'system'), required=True)
            parser.add_argument('--backup', type=Path)
        if command in ('recover', 'history'):
            parser.add_argument('--layer', choices=('home', 'system'), default='system')
        if command == 'history':
            # Read-only: history always runs; the flag keeps documented commands valid.
            parser.add_argument('--execute', action='store_true', help='Compatibilidade; history é só leitura e executa sempre')
        if command == 'recover':
            parser.add_argument('--backup', type=Path, help='HOME recovery only; default selects its single pending transaction')
            parser.add_argument('--legacy-owned', nargs='*', default=None,
                                help='HOME legacy prepared journal only: explicitly reviewed owned targets')
        if command in ('rollback', 'recover'):
            parser.add_argument('--force', action='store_true')
            parser.add_argument('--dry-run', action='store_true', help='HOME only: delegate read-only recovery preflight')
            parser.add_argument('--execute', action='store_true', help='Execute instead of printing the recovery command')


def recovery(args, root):
    layer = args.layer
    command = [sys.executable, str(root / 'scripts' / ('manage.py' if layer == 'home' else 'system.py')), args.command]
    if layer == 'home':
        command += ['--target-home', str(args.target_home.absolute())]
        if args.command in ('rollback', 'recover'):
            if args.command == 'rollback' and not args.backup:
                raise ValueError('HOME rollback requires --backup')
            if args.backup:
                command += ['--backup', str(args.backup)]
        if args.command == 'recover' and args.legacy_owned is not None:
            if not args.backup:
                raise ValueError('Legacy HOME review requires an explicit --backup')
            command += ['--legacy-owned', *args.legacy_owned]
    else:
        if args.command == 'rollback' and args.backup:
            command.append(str(args.backup))
        if args.command == 'recover' and (args.backup or args.legacy_owned is not None):
            raise ValueError('Recovery backup/legacy review options require --layer home')
    if args.command != 'history' and args.force:
        command.append('--force')
    if getattr(args, 'dry_run', False):
        if layer != 'home':
            raise ValueError('Recovery --dry-run requires --layer home')
        command.append('--dry-run')
    return command


def handle(args, adapter):
    name = args.command
    if name == 'generated' and getattr(args, 'scope', None) and not getattr(args, 'alias', None):
        raise ValueError('--scope requires --alias; ordinary generated collection covers both scopes')
    if name == 'generated' and getattr(args, 'alias', None):
        if args.write:
            raise ValueError('--alias is read-only; it does not replace the generated-units baseline')
        data = generated_units.runtime_alias(args.scope or 'system', args.alias)
        if args.output:
            adapter.write_json(args.output, data)
        if args.json:
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            print(data['unit'], 'runtime alias:', data['vendor_target'] or 'unavailable')
            print(data['observation_scope'])
            if data.get('reason'):
                print(data['reason'])
        return 0 if not args.check or data['complete'] else 2
    if (name == 'owners' and getattr(args, 'scope', None)
            and not (getattr(args, 'verify_shared', None) or getattr(args, 'instance', None))):
        raise ValueError('--scope requires --verify-shared or --instance; ordinary owners collection covers both scopes')
    if name == 'owners' and getattr(args, 'instance', None):
        row = ownership.review_instance(args.scope or 'system', args.instance)
        publication = None
        if args.write:
            previous = ownership_observations.load(adapter.ROOT)
            if previous is None:
                raise ValueError('Instance publication requires an existing ownership baseline')
            publication = ownership_observations.with_instance_review(previous, row)
        data = dict(schema=1, scope='One selected loaded instance/public RPM template; no bodies, environment or service actions',
                    row=row, published=bool(args.write))
        if args.output:
            adapter.write_json(args.output, data)
        if publication is not None:
            adapter.write_json(adapter.ROOT / ownership_observations.RELATIVE, publication)
        if args.json:
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            providers = row.get('providers', [row] if 'package' in row else [])
            print(row['scope'], row['unit'], 'template:', row['loaded_template']['path'])
            print('RPM:', ', '.join(p['package'] for p in providers))
            print('Dated template association only; no installed-byte, activation or historical-installer proof.')
        return 0
    if name == 'owners' and getattr(args, 'verify_shared', None):
        row = ownership.review_shared(args.scope or 'system', args.verify_shared)
        publication = None
        if args.write:
            previous = ownership_observations.load(adapter.ROOT)
            if previous is None:
                raise ValueError('Shared publication requires an existing ownership baseline')
            publication = ownership_observations.with_shared_review(previous, row)
        data = dict(schema=1, scope='One explicitly selected public vendor fragment; no service environment or actions',
                    row=row, published=bool(args.write))
        if args.output:
            adapter.write_json(args.output, data)
        if publication is not None:
            adapter.write_json(adapter.ROOT / ownership_observations.RELATIVE, publication)
        if args.json:
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            print(row['scope'], row['unit'], 'shared fragment:', ', '.join(p['package'] for p in row['providers']))
            print('Dated RPM/file digest evidence; no sole installer, enablement or effective override policy inferred.')
        return 0
    if name == 'prepare':
        if args.json and args.write:
            raise ValueError('prepare --json is a commands-only preview; omit it to execute --write')
        command = manual_apps.command(adapter.ROOT, catalog.read(adapter.ROOT, 'applications')['applications'], args)
        if args.json:
            print(json.dumps(dict(command=command, execute=False,
                scope='Command only; no artifact or target validation. Normal prepare validates using private temporaries. Only reviewed user-prefix recipes support --write; artifact review never installs.')))
        else:
            print(shlex.join(command), flush=True)
            subprocess.run(command, check=True)
        return 0
    if name == 'test':
        if args.environment == 'ansible-render':
            if (args.build or args.fetch or args.accel or args.cleanup or args.candidate is not None
                    or args.scenario not in (None, 'optional-ssd') or args.json and args.execute):
                raise ValueError('Ansible render test uses synthetic parameters in a temporary checkout; no candidate/build/VM options or JSON execution')
            command = [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test_optional_ssd_render.py', '-v']
            if args.json:
                print(json.dumps(dict(command=command, execute=False, environment='ansible-render',
                    environment_delta={'SYSWORKSPACE_REQUIRE_ANSIBLE':'1'}, scope='Synthetic parameters and temporary checkout only; renderer required, no skipped proof')))
            else:
                print(shlex.join(command), flush=True)
                if args.execute:
                    subprocess.run(command, check=True, cwd=adapter.ROOT,
                        env=dict(os.environ, SYSWORKSPACE_REQUIRE_ANSIBLE='1'))
                else:
                    print('Preview; --execute requires the pinned optional renderer and only prepares synthetic temporary candidates.')
            return 0
        ollama_candidate = ((args.environment == 'container' and args.scenario == 'ollama-bundle')
                            or (args.environment == 'vm' and args.scenario == 'ollama-service'))
        if ollama_candidate and args.execute and not args.cleanup and args.candidate is None:
            raise ValueError('Ollama bundle/service execution requires an explicit pinned --candidate')
        if ((args.environment != 'container' and args.build)
                or (getattr(args, 'candidate', None) is not None and args.environment != 'docker-config'
                    and not ollama_candidate)
                or (args.candidate is not None and args.cleanup)
                or (args.environment != 'vm' and (args.fetch or args.accel or args.cleanup))
                or (args.scenario and args.scenario not in TEST_SCENARIOS[args.environment])):
            raise ValueError('Test options do not match the selected environment')
        if args.environment == 'dms-preferences':
            command = [sys.executable, '-I', str(adapter.ROOT / 'scripts/audit_dms_settings.py'),
                       '--roundtrip', '--output', str(adapter.ROOT / 'local/dms-preferences-report.json')]
        else:
            program = {'vm': 'fedora_vm.py', 'container': 'fedora_rebuild.py', 'dms-outputs': 'dms_outputs.py', 'docker-config': 'docker_config.py'}[args.environment]
            command = [sys.executable, str(adapter.ROOT / 'automation/testing' / program), '--run']
            if args.environment in ('dms-outputs', 'docker-config'):
                command.insert(1, '-I')
        if getattr(args, 'candidate', None) is not None:
            command += ['--candidate', str(args.candidate.absolute())]
        command += (['--build'] if args.build else []) + (['--fetch'] if args.fetch else [])
        if args.accel:
            command += ['--accel', args.accel]
        if args.cleanup:
            command += ['--cleanup', args.cleanup]
        if args.scenario:
            command += ['--scenario', args.scenario]
        if args.json:
            if args.execute:
                raise ValueError('test --json is a preview; read the private report after execution')
            print(json.dumps(dict(command=command, execute=False, environment=args.environment)))
        else:
            print(shlex.join(command), flush=True)
            if args.execute:
                subprocess.run(command, check=True, cwd=adapter.ROOT)
            else:
                print('Preview. --execute runs only the isolated test. See automation/testing/README.md and VM.md.')
        return 0
    if name in ('inspect', 'dependencies') and args.check and not args.live:
        raise ValueError(name + ' --check requires --live')
    if name == 'inspect' and getattr(args, 'origins', False) and not args.live:
        raise ValueError('inspect --origins requires --live')
    if name in ('rollback', 'recover', 'history'):
        command = recovery(args, adapter.ROOT)
        if args.json:
            if getattr(args, 'execute', False):
                raise ValueError('--json is a recovery preview; omit it to execute')
            print(json.dumps(dict(command=command, execute=False)))
        else:
            print(shlex.join(command), flush=True)
            if name == 'history' or args.execute:
                subprocess.run(command, check=True)
            else:
                print('Preview; --execute delegates recovery to the existing manager. See docs/RECOVERY.md.')
        return 0
    if name == 'repositories':
        data = repository_policy.collect(args.id)
        if args.output:
            adapter.write_json(args.output, data)
    elif name == 'generated':
        data = generated_units.collect(adapter, catalog.build(adapter.ROOT))
        if args.output:
            adapter.write_json(args.output, data)
        if args.write:
            adapter.write_json(adapter.ROOT / generated_units.RELATIVE, generated_units.publishable(data))
    elif name == 'boot':
        if args.recovery:
            if args.boot_root is None:
                raise ValueError('--recovery requires explicit --boot-root; optional --esp-root')
            data = boot_policy.collect_recovery(args.boot_root, args.esp_root)
        else:
            if args.boot_root is not None or args.esp_root is not None:
                raise ValueError('--boot-root/--esp-root require --recovery')
            data = boot_policy.collect()
        if args.output:
            adapter.write_json(args.output, data)
    elif name == 'binary':
        if args.write and args.target_home.absolute() != Path.home().absolute():
            raise ValueError('Provenance publication requires the current account; alternate HOME reports remain private')
        extra = {}
        if getattr(args, 'uv_python_report', None) is not None:
            from . import uv_python_provenance
            extra['uv_python_index'] = uv_python_provenance.load(
                args.uv_python_report.absolute(), args.target_home.absolute(), binary_provenance.metadata_text)
        declarations = catalog.build(adapter.ROOT)
        data = (binary_provenance.collect_catalog(declarations, args.target_home.absolute(), **extra) if args.catalog else
                binary_provenance.collect(declarations, args.name, args.target_home.absolute(), **extra))
        if args.output:
            adapter.write_json(args.output, data)
        if args.write:
            previous = binary_observations.load(adapter.ROOT)
            published = binary_observations.merge(previous, data)
            adapter.write_json(adapter.ROOT / binary_observations.RELATIVE, published)
    elif name == 'audit':
        only = catalog.read(adapter.ROOT, 'catalog')['domain_observations'][args.domain] if args.domain else args.probe
        data = audit.collect(args.target_home.absolute(), only=only)
        if args.output:
            adapter.write_json(args.output, data)
    elif name == 'coverage':
        data = coverage.report(adapter.ROOT, args.live or args.privileged, privileged=args.privileged)
        if args.pending:
            data = dict(schema=data['schema'], captured_at=data['captured_at'], scope=data['scope'], pending=data['pending'],
                        resources=data['review_resources'],
                        scope_exclusions=data['scope_exclusions'],
                        package_responsibility_reviews=data['package_responsibility_reviews'])
    elif name == 'audit-privileged':
        data = privileged_audit.collect(authenticate=args.authenticate)
        if args.output:
            adapter.write_json(args.output, data)
        if args.write:
            adapter.write_json(adapter.ROOT / 'manifests/observed/security.json', privileged_audit.publishable(data))
    elif name == 'paths':
        data = coverage.paths(adapter.ROOT, catalog.build(adapter.ROOT), args.profile, args.resource, args.domain)
    elif name == 'owners':
        data = ownership.collect(adapter)
        if args.output:
            adapter.write_json(args.output, data)
        if args.write:
            if not all(data['scopes'][s]['units_available'] for s in ('system', 'user')):
                raise ValueError('Incomplete ownership collection; published baseline preserved')
            public = ownership.publishable(data)
            if not public['units'] and not public.get('ambiguous_units'):
                raise ValueError('Incomplete ownership collection; published baseline preserved')
            public = ownership_observations.with_capture(ownership_observations.load(adapter.ROOT), public)
            adapter.write_json(adapter.ROOT / 'manifests/observed/ownership.json', public)
    elif name == 'drift':
        data = drift.collect(adapter, args.target_home.absolute(), args.profile, args.grupo,
                             args.todos, args.system_group, args.component)
    else:
        data = catalog.build(adapter.ROOT)
        if name == 'inspect':
            declared = data
            data = catalog.inspect(data, args.resource)
            if args.live:
                data['effective_systemd'] = (effective_units.collect(declared, args.resource, origins=True)
                    if getattr(args, 'origins', False) else effective_units.collect(declared, args.resource))
            if args.output:
                adapter.write_json(args.output, data)
        elif name == 'dependencies':
            declared = data
            data = catalog.dependencies(declared, args.resource, args.reverse)
            if args.live:
                data['effective_systemd'] = effective_units.collect(declared, args.resource, args.reverse)
            if args.output:
                adapter.write_json(args.output, data)
        elif name == 'list':
            category = {'network': 'networking', 'components': 'component', 'services': 'service', 'checks': 'verification',
                        'binaries': 'executable-name'}.get(args.category, args.category)
            kinds = ('package', 'flatpak', 'tool', 'repository', 'public-key') if args.category == 'packages' else (category,)
            data = dict(schema=1, resources=[r for r in data['resources'] if
                (category == 'all' or r['kind'] in kinds or
                 (args.category not in ('packages', 'components', 'services', 'binaries') and r['domain'] == category)) and
                (args.classification is None or r['classification'] == args.classification)])
        elif name == 'doctor':
            data = doctor_report(adapter, data)
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    elif name == 'repositories':
        print('Configured repository options:', 'available' if data['complete'] else 'unavailable')
        for row in data['repositories'] or []:
            print(row['id'], 'enabled=' + str(row['enabled']), 'excludes_disabled=' + str(row['excludes_disabled']),
                  'excludepkgs=' + ','.join(row['exclude_pkgs']))
        if data['missing']:
            print('Requested repositories not configured:', ', '.join(data['missing']))
        print(data['scope'])
        if data.get('reason'):
            print(data['reason'])
    elif name == 'generated':
        print('Generated units:', len(data['units']), '; supported metadata complete:', data['complete_in_supported_scope'], '; fresh:', data['fresh'])
        for row in data['units']:
            print(row['scope'], row['unit'], row['input']['kind'],
                  ','.join(g['name'] for g in row['documented_generators']) or 'generator not documented')
        for limit in data['limitations']:
            print(limit)
    elif name == 'boot' and args.recovery:
        print('Boot recovery:', data['verdict'], '; bootability:', data['bootability'])
        print('BLS:', data['boot']['state'], '; distinct kernel sets:', data['boot']['distinct_complete_kernels'])
        print('ESP:', data['esp']['state'], '; shim:', data['esp']['shim'], '; grub:', data['esp']['grub'], '; fallback:', data['esp']['fallback'])
        for finding in data['findings']:
            print('ATTENTION:', finding)
        for limit in data['limitations']:
            print(limit)
    elif name == 'boot':
        for label, source in data['sources'].items():
            print(label + ': ' + ('UNAVAILABLE' if not source['available'] else 'not present at this path' if source['exists'] is False else 'available'))
            if source.get('data'):
                print(json.dumps(source['data'], ensure_ascii=False))
        for limit in data['limitations']:
            print(limit)
    elif name == 'dependencies' and args.mermaid:
        graph = data.get('effective_systemd', data)
        if args.live:
            print('%% Effective systemd snapshot; one hop; complete=' + str(graph['complete']) + '; fresh=' + str(graph['fresh']))
        print(catalog.mermaid(graph))
    elif name == 'dependencies' and args.live:
        print(effective_units.render(data['effective_systemd']))
    elif name == 'inspect' and args.live:
        print(data['resource']['id'] + ': ' + data['resource']['purpose'])
        print(unit_configuration.render(data['effective_systemd']['units']))
    elif name == 'list':
        for row in data['resources']:
            print(f'{row["classification"]:10} {row["domain"]:12} {row["manager"]:9} {row["id"]}')
    elif name == 'docs':
        print('# Catalog generated from manifests\n\nSee docs/INDEX.md and docs/OPERATIONS.md.\n')
        print('| Resource | Class | Manager | Source of truth | Guide |\n| --- | --- | --- | --- | --- |')
        for row in data['resources']:
            print(f'| {row["id"]} | {row["classification"]} | {row["manager"]} | {row["origin"]} | {row["documentation"]} |')
    elif name == 'drift':
        print(render_drift(data))
    elif name in HUMAN:
        print(HUMAN[name](data))
    elif name in ('audit', 'audit-privileged'):
        for key, value in data['sections'].items():
            state = 'UNAVAILABLE' if not value['available'] else 'PARTIAL' if value.get('complete_in_supported_scope') is False else 'available'
            print(f'{key:24} {value["classification"]:10} ' + state)
        for limit in data['limitations']:
            print(limit)
        if args.output:
            print(args.output)
    elif name == 'owners':
        print('Units:', len(data['units']))
        print('RPM provider confirmed:', sum(r['provider'] is not None for r in data['units']))
        print('RPM path associations ambiguous:', sum(r.get('provider_status') == 'metadata-ambiguous' for r in data['units']))
        print('Metadata unavailable:', sum(not r['available'] for r in data['units']))
        if args.output:
            print(args.output)
    elif name == 'binary':
        print(data['scope'])
        shown = False
        if args.catalog:
            print('Names:', data['names'], '; names with some provider:', data['names_with_some_provider'])
        for row in data.get('candidates', []):
            if row['entry_type'] != 'absent-in-this-location':
                shown = True
                provider = row['provider']
                print(row['location'], row['entry_type'],
                      provider['kind'] + ':' + provider['package'] if provider else 'provider unconfirmed',
                      row.get('target_scope', ''),
                      'directory-alias->' + row['directory_alias_of'] if row.get('directory_alias_of') else '')
        if not shown and not args.catalog:
            print('No entry observed in these six global directories.')
        print('Declarations and observed providers are separate; see domains/packages/README.md.')
        if args.output:
            print(args.output)
    else:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    if name == 'repositories' and args.check:
        return 0 if data['complete'] and not data['missing'] else 2
    if name == 'generated' and args.check:
        return 0 if data['complete_in_supported_scope'] and data['fresh'] else 2
    if name == 'boot' and args.check:
        if args.recovery and data['findings']:
            return 1
        return 0 if data['complete_in_supported_scope'] else 2
    if name == 'drift' and args.check:
        return 2 if data['summary']['unknown'] else 1 if data['summary']['drift'] else 0
    if name in ('inspect', 'dependencies') and args.check:
        live = data['effective_systemd']
        origins_known = not getattr(args, 'origins', False) or live.get('vendor_origins', {}).get('complete', False)
        return 0 if live['complete'] and live['fresh'] and origins_known else 2
    return 0
