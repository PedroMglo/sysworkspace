#!/usr/bin/env python3
"""Inventariar, comparar e gerir a estação Fedora através dos manifestos existentes."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import platform
import re
import shlex
import subprocess
import sys

import manage
import packages
from workstation_core import audit, household, maintenance, network, queries, recovery_readiness, service_health
from workstation_core.experience import cli as experience
from workstation_core.security_center import cli as security

ROOT = Path(__file__).resolve().parents[1]
LAYERS = ('packages', 'flatpak', 'home', 'system', 'tooling')
SNAPSHOTS = ROOT / 'local/snapshots'


def read_json(path):
    return json.loads(path.read_text())


def write_json(path, value):
    """Snapshots are private and cannot overwrite a symlink or escape via one."""
    path = path.absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('Destino com symlink: ' + str(path))
    manage.atomic_file(path, (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode(), 0o600)


def query(command, timeout=60):
    env = dict(os.environ, LC_ALL='C', LANG='C')
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout,
                                stdin=subprocess.DEVNULL, env=env)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError(f'{command[0]} indisponível: {type(error).__name__}') from error
    if result.returncode:
        # Do not turn a failed collector into an apparently empty installation.
        raise ValueError(f'{shlex.join(command[:3])}: código {result.returncode}')
    return result.stdout


def collect_rpm():
    text = query(['rpm', '-qa', '--qf', '%{NAME}\t%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\t%{ARCH}\n'])
    return sorted([dict(zip(('name', 'evra', 'arch'), line.split('\t')))
                   for line in text.splitlines() if line.count('\t') == 2],
                  key=lambda row: (row['name'], row['arch'], row['evra']))


def collect_requested():
    # DNF5 --userinstalled already selects installed packages; --installed conflicts.
    # --cacheonly prevents repository refreshes during a read-only inventory.
    text = query(['dnf', '--cacheonly', 'repoquery', '--userinstalled', '--qf',
                  '%{name}\t%{arch}\t%{reason}\n'], timeout=180)
    return sorted([dict(zip(('name', 'arch', 'reason'), line.split('\t')))
                   for line in text.splitlines() if line.count('\t') == 2],
                  key=lambda row: (row['name'], row['arch']))


def flatpak_scopes():
    data_home = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    user_dir = Path(os.environ.get('FLATPAK_USER_DIR') or data_home / 'flatpak')
    try:
        (user_dir / 'repo/config').stat()
    except FileNotFoundError:
        try:
            (user_dir / 'app').lstat()
        except FileNotFoundError:
            # Flatpak initializes a user repository even for "list".
            return ('system',)
        raise ValueError('Aplicações Flatpak presentes sem metadados do repositório') from None
    return ('user', 'system')


def collect_flatpak():
    result = []
    for scope in flatpak_scopes():
        text = query(['flatpak', 'list', '--app', '--' + scope,
                      '--columns=application,origin,branch,arch'])
        for line in text.splitlines():
            fields = line.split('\t')
            if len(fields) == 4:
                result.append(dict(zip(('id', 'remote', 'branch', 'arch', 'scope'), [*fields, scope])))
    return sorted(result, key=lambda row: (row['scope'], row['id'], row['branch'], row['arch']))


def collect_units(user, *, reader=None):
    command = ['systemctl', *(['--user'] if user else []), 'list-unit-files',
               '--no-legend', '--no-pager', '--output=json']
    rows = json.loads((reader or query)(command))
    if not isinstance(rows, list):
        raise ValueError('systemctl não devolveu uma lista de unidades')
    return sorted([{'unit': row['unit_file'], 'state': row['state']}
                   for row in rows], key=lambda row: row['unit'])


def collect_paths(home):
    """Names only: never read arbitrary application config or executables."""
    result = {}
    for relative in ('.config', '.local/bin', 'bin', '.local/share/applications'):
        entries = audit.names(home / relative)['entries']
        if entries is None:
            raise ValueError('Inventário de caminhos externo; não seguido: ' + relative)
        result[relative] = entries
    return result


def collect_managed(home, profile, targets=None):
    records = manage.items(home, profile, targets) if targets else manage.items(home, profile)
    return [{'target': relative, 'current': current, 'desired': desired,
             'status': 'external' if current['type'] == 'external' else
                       'ok' if manage.matches(current, desired) else 'missing' if current['type'] == 'absent' else 'changed'}
            for relative, _, current, desired, _ in records]


def section(function, *args):
    try:
        return {'available': True, 'data': function(*args)}
    except (OSError, ValueError, KeyError, TypeError) as error:
        return {'available': False, 'error': str(error), 'data': None}


def observe_managed(home, profile, targets=None):
    observed = section(collect_managed, home, profile, targets) if targets else section(collect_managed, home, profile)
    if observed['available']:
        return dict(observed, complete=True)
    selected = section(lambda: manage.selected_entries(read_json(manage.MANIFEST), targets))
    if not selected['available']:
        return dict(observed, complete=False)
    rows = []
    for entry in selected['data']:
        target = entry['target']
        single = section(collect_managed, home, profile, [target])
        matching = [row for row in single['data'] or [] if row['target'] == target]
        if len(matching) != 1:
            rows.append(dict(target=target, status='unknown', current=None, desired=None,
                             error=single.get('error') or 'Incomplete HOME comparison for selected target'))
        elif targets or not entry.get('opt_in') or matching[0]['current']['type'] != 'absent':
            rows.append(matching[0])
    return dict(available=True, complete=all(row['status'] != 'unknown' for row in rows), data=rows)


def inventory(home, profile):
    try:
        release = platform.freedesktop_os_release()
    except OSError:
        release = {}
    return {'schema': 1, 'captured_at': dt.datetime.now(dt.timezone.utc).isoformat(),
            'platform': {'id': release.get('ID'), 'version': release.get('VERSION_ID'),
                         'architecture': platform.machine()},
            'profile': profile,
            'rpm': section(collect_rpm), 'requested': section(collect_requested),
            'flatpak': section(collect_flatpak),
            'user_units': section(collect_units, True),
            'system_units': section(collect_units, False),
            'paths': section(collect_paths, home),
            'managed': section(collect_managed, home, profile)}


def applications():
    return read_json(ROOT / 'manifests/applications.json')['applications']


def discoveries(data):
    manifest = packages.load()
    declared = set(packages.owners(manifest)) | set(manifest['sistema'])
    requested = data['requested']
    paths = data['paths']
    targets = [entry['target'] for entry in read_json(manage.MANIFEST)['files']]
    known_config = {Path(p).parts[1] for p in targets if p.startswith('.config/')}
    known_bin = {Path(p).name for p in targets if p.startswith('.local/bin/')}
    return {
        'packages': sorted({row['name'] for row in (requested['data'] or [])
                            if row['reason'].lower() not in packages.DEPENDENCY_REASONS and row['name'] not in declared})
                    if requested['available'] else None,
        'configurations': sorted(set(paths['data']['.config']) - known_config) if paths['available'] else None,
        'scripts': sorted(set(paths['data']['.local/bin']) - known_bin) if paths['available'] else None,
    }


def summarize(data):
    print('sysworkspace — inventário ' + data['captured_at'])
    for key in ('rpm', 'requested', 'flatpak', 'user_units', 'system_units', 'managed'):
        value = data[key]
        print(f'{key:14} {len(value["data"]):5}' if value['available'] else
              f'{key:14} INDISPONÍVEL: {value["error"]}')
    gaps = discoveries(data)
    for key, label in [('packages', 'pacotes explícitos sem declaração'),
                       ('configurations', 'entradas .config ainda sem gestão'),
                       ('scripts', 'comandos locais ainda sem gestão')]:
        print(f'{label}: {len(gaps[key]) if gaps[key] is not None else "indisponível"}')
    print('O inventário observa o sistema; só os manifestos definem o que instalar/restaurar.')


def status(home, profile):
    manifest = packages.load()
    rpm = section(collect_rpm)
    rows = rpm['data'] or []
    versions = {}
    for row in rows:
        versions.setdefault(row['name'], set()).add(row['evra'])
    captured = {row['name']: row['evra'] for row in manifest['installed']}
    declared = packages.owners(manifest)
    managed = observe_managed(home, profile)
    flatpak = section(collect_flatpak)
    expected_flatpak = read_json(packages.FLATPAK).get('apps', []) if packages.FLATPAK.exists() else []
    installed_flatpak = {(row['scope'], row['id'], row['branch']) for row in flatpak['data'] or []}
    missing_flatpak = [row for row in expected_flatpak
                       if (row['instalacao'], row['id'], row['branch']) not in installed_flatpak]
    result = {'schema': 1, 'captured_at': dt.datetime.now(dt.timezone.utc).isoformat(),
              'profile': profile, 'packages': {'available': rpm['available'], 'error': rpm.get('error'),
              'declared': len(declared),
              'missing': sorted(name for name in declared if name not in versions) if rpm['available'] else None,
              'version_changed': sorted(name for name in declared if name in versions and name in captured
                                        and captured[name] not in versions[name]) if rpm['available'] else None},
              'home': managed,
              'flatpak': {'available': flatpak['available'], 'error': flatpak.get('error'),
                          'missing': missing_flatpak if flatpak['available'] else None}}
    # Read only system files already reviewed by the existing system manager.
    import system
    groups = [name for name, spec in system.MANIFEST['groups'].items() if spec.get('default')]
    def system_rows():
        return [{'path': entry['path'], 'group': entry['group'], 'status': state}
                for state, entry, _ in system.diff(groups)]
    result['system'] = section(system_rows)
    result['applications'] = [{'id': app['id'], 'name': app['name'],
        'missing_packages': sorted(set(app['packages']) - set(versions)) if rpm['available'] else None,
        'manual': app.get('manual', [])} for app in applications()]
    return result


def print_status(data):
    pk = data['packages']
    if pk['available']:
        print(f'Pacotes: {pk["declared"]} declarados; {len(pk["missing"])} em falta; '
              f'{len(pk["version_changed"])} com versão diferente da capturada')
        for name in pk['missing']:
            print('  FALTA', name)
    else:
        print('Pacotes: INDISPONÍVEL:', pk['error'])
    for layer, key in [('HOME', 'home'), ('Sistema', 'system')]:
        value = data[key]
        if not value['available']:
            print(layer + ': INDISPONÍVEL: ' + value['error'])
            continue
        changed = [row for row in value['data'] if row['status'] not in ('ok', 'OK')]
        print(f'{layer}: {len(value["data"])} caminhos; {len(changed)} a rever')
        for row in changed:
            print(' ', row['status'], row.get('target', row.get('path')))
        if any(row['status'] == 'ROOT?' for row in changed):
            print('  ROOT? = sem permissão para ler; rever com sysworkspace audit-privileged ou plan --layer system')
    fp = data['flatpak']
    print(f'Flatpak: {len(fp["missing"])} em falta' if fp['available'] else
          'Flatpak: INDISPONÍVEL: ' + fp['error'])
    print('Uma diferença de versão é informativa; configurações diferentes pedem captura ou restauro.')


def diff_snapshots(before, after):
    for value in (before, after):
        if value.get('schema') != 1:
            raise ValueError('Schema de inventário desconhecido')
    if before.get('profile') != after.get('profile'):
        raise ValueError('Os inventários devem usar o mesmo perfil')
    result = {}
    for category, keys in [('rpm', ('name', 'arch')), ('flatpak', ('scope', 'id', 'branch', 'arch')),
                           ('requested', ('name', 'arch')), ('user_units', ('unit',)),
                           ('system_units', ('unit',)), ('managed', ('target',))]:
        old, new = before[category], after[category]
        if not old['available'] or not new['available']:
            result[category] = {'available': False, 'error': 'Coleta indisponível num dos inventários'}
            continue
        def index(rows):
            # Installonly packages can have several versions on the same architecture.
            grouped = {}
            for row in rows:
                grouped.setdefault(tuple(row[key] for key in keys), []).append(row)
            return {key: sorted(value, key=lambda row: json.dumps(row, sort_keys=True))
                    for key, value in grouped.items()}
        a, b = index(old['data']), index(new['data'])
        result[category] = {'available': True,
            'added': [b[k] for k in sorted(b.keys() - a.keys())],
            'removed': [a[k] for k in sorted(a.keys() - b.keys())],
            'changed': [{'key': list(k), 'before': a[k], 'after': b[k]}
                        for k in sorted(a.keys() & b.keys()) if a[k] != b[k]]}
    return result


def commands(action, layers, args):
    result = []
    for layer in layers:
        if layer == 'packages':
            command = [sys.executable, str(ROOT / 'scripts/packages.py'), action]
            if action != 'capture':
                command += (['--todos'] if args.todos else [])
                command += [arg for group in args.grupo for arg in ('--grupo', group)]
        elif layer == 'flatpak':
            command = [sys.executable, str(ROOT / 'scripts/packages.py'), 'flatpak', action]
        elif layer == 'home':
            command = [sys.executable, str(ROOT / 'scripts/manage.py'), action,
                       '--profile', args.profile, '--target-home', str(args.target_home)]
            command += [arg for target in getattr(args, 'home_target', []) for arg in ('--target', target)]
            if action == 'capture' and args.write:
                command += ['--write']
        elif layer == 'tooling':
            command = [sys.executable, str(ROOT / 'scripts/tooling.py'), action]
            if action == 'apply':
                if not args.tool_kind:
                    raise ValueError('A camada tooling exige --tool-kind vscode, uv ou npm')
                command += [arg for kind in args.tool_kind for arg in ('--kind', kind)]
            elif action == 'plan':
                command += [arg for kind in args.tool_kind for arg in ('--kind', kind)]
            command += [arg for name in getattr(args, 'tool', []) for arg in ('--tool', name)]
            if action == 'capture' and args.write:
                command += ['--write']
        else:
            command = [sys.executable, str(ROOT / 'scripts/system.py'), action]
            command += [arg for group in args.system_group for arg in ('--group', group)]
            if action == 'capture' and args.write:
                command += ['--write']
        if layer in ('packages', 'tooling') and action != 'capture' and getattr(args, 'locked', False):
            command += ['--locked']
        result.append(command)
    return result


def track_package(name, group, description, write):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9+_.-]*', name):
        raise ValueError('Nome de pacote inválido')
    if not re.fullmatch(r'[a-z][a-z0-9-]*', group):
        raise ValueError('Nome de grupo inválido')
    manifest = packages.load()
    current = packages.owners(manifest)
    if name in current:
        print(f'{name} já pertence ao grupo {current[name]}')
        return
    if group not in manifest['grupos']:
        if not description:
            raise ValueError('Um grupo novo precisa de --description')
        manifest['grupos'][group] = {'descricao': description, 'omissao': False, 'pacotes': []}
    manifest['grupos'][group]['pacotes'].append(name)
    print(f'ADOPT {name} → {group}')
    if write:
        packages.MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n')
        print('Manifesto atualizado; rever repositório de origem e executar packages.py capture.')
    else:
        print('Pré-visualização; acrescentar --write para guardar no manifesto.')


LAYER_HELP = {
    'inventory': 'Inventário completo do anfitrião (JSON)',
    'snapshot': 'Guardar o inventário num ficheiro para comparar com diff',
    'status': 'Resumo do que difere do declarado: pacotes, HOME, sistema e Flatpak',
    'discover': 'Pacotes, Flatpaks e unidades presentes mas não declarados',
    'plan': 'Pré-visualizar a aplicação de uma camada; não altera nada',
    'apply': 'Aplicar uma camada declarada (--layer), com backup e journal',
    'capture': 'Trazer para o repositório o estado ativo de uma camada',
}
DAILY = '''Uso diário:
  sysworkspace                       resumo do checkout e da máquina
  sysworkspace ui                    interface de terminal
  sysworkspace status                o que difere do declarado
  sysworkspace status --maintenance  preflight de leitura antes de atualizar (não qualifica)
  sysworkspace health                serviços em falha ou em reinício
  sysworkspace search TEXTO          encontrar o componente certo
  sysworkspace component NOME        onde alterar, relações e recuperação
  sysworkspace drift                 diferenças por recurso
  sysworkspace plan --layer home --home-target CAMINHO   pré-visualizar
  sysworkspace apply --layer home --home-target CAMINHO  aplicar com backup
  sysworkspace recovery-readiness    o que se perderia com o disco
  desktop-doctor                     saúde do desktop Hyprland/DMS

Os comandos aceitam --json para scripts; o output normal é para pessoas.'''


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__, epilog=DAILY, formatter_class=argparse.RawDescriptionHelpFormatter)
    subs = parser.add_subparsers(dest='command', required=True, metavar='COMANDO')
    household.add_parser(subs)
    network.add_parser(subs)
    service_health.add_parser(subs)
    recovery_readiness.add_parser(subs)
    queries.add_parsers(subs)
    experience.add_parsers(subs)
    security.add_parsers(subs)
    for command in ('inventory', 'snapshot', 'status', 'discover', 'plan', 'apply', 'capture'):
        p = subs.add_parser(command, help=LAYER_HELP[command])
        p.add_argument('--profile', choices=('original', 'portable'), default='original',
                       help='Perfil HOME; não seleciona hardware ou grupos do sistema')
        p.add_argument('--target-home', type=Path, default=Path.home(),
                       help='HOME observado/gerido; não isola pacotes ou sistema da máquina ativa')
        p.add_argument('--json', action='store_true', help=(
            'Commands-only preview; executes nothing' if command in ('plan', 'apply', 'capture') else 'Output JSON'))
        if command == 'status':
            p.add_argument('--maintenance', action='store_true', help='Read-only pre-update observations; no authorization, candidate or backup proof')
        if command in ('plan', 'apply', 'capture'):
            p.add_argument('--layer', action='append', choices=LAYERS)
            p.add_argument('--grupo', action='append', default=[], help='Grupo de pacotes, além dos grupos por omissão')
            p.add_argument('--todos', action='store_true', help='Todos os grupos de pacotes não manuais; --grupo pode incluir um manual explícito')
            p.add_argument('--system-group', action='append', default=[], help='Grupo do gestor system; não seleciona pacotes')
            p.add_argument('--tool-kind', action='append', choices=['vscode', 'uv', 'npm'], default=[])
            p.add_argument('--tool', action='append', default=[], help='Exact declared tool name; only tooling and one --tool-kind')
            p.add_argument('--locked', action='store_true', help='Captured package/tool versions; availability is not guaranteed')
            p.add_argument('--home-target', action='append', default=[], help='Only this HOME target; requires --layer home')
            p.add_argument('--write', action='store_true')
        if command == 'plan':
            p.add_argument('--component', help='Catalog resource/component; requires only --layer home')
        if command == 'snapshot':
            p.add_argument('--output', type=Path)
    p = subs.add_parser('diff', help='Comparar dois snapshots JSON do inventário')
    p.add_argument('before', type=Path)
    p.add_argument('after', type=Path)
    p.add_argument('--json', action='store_true')
    p = subs.add_parser('apps', help='Aplicações declaradas e passos manuais')
    p.add_argument('id', nargs='?')
    p = subs.add_parser('track-package', help='Declarar um pacote RPM num grupo do manifesto')
    p.add_argument('name')
    p.add_argument('--group', required=True)
    p.add_argument('--description')
    p.add_argument('--write', action='store_true')
    return parser


def main(argv=None):
    if not (sys.argv[1:] if argv is None else argv):
        return experience.default(ROOT)
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == 'home':
        return household.handle(args, ROOT)
    if args.command == 'health':
        return service_health.handle(args)
    if args.command == 'recovery-readiness':
        return recovery_readiness.handle(args, args.checkout or ROOT)
    if args.command == 'network':
        return network.handle(args, ROOT)
    if args.command == 'security':
        return security.handle(args, ROOT)
    if args.command in experience.COMMANDS:
        return experience.handle(args, ROOT)
    if args.command in queries.COMMANDS:
        return queries.handle(args, sys.modules[__name__])
    if args.command == 'track-package':
        track_package(args.name, args.group, args.description, args.write)
    elif args.command == 'apps':
        apps = applications()
        if args.id:
            app = next((a for a in apps if a['id'] == args.id), None)
            if app is None:
                parser.error('Aplicação desconhecida: ' + args.id)
            print(json.dumps(app, indent=2, ensure_ascii=False))
        else:
            for app in apps:
                print(f'{app["id"]:18} {app["name"]}: ' + ', '.join(app['packages']))
    elif args.command == 'diff':
        data = diff_snapshots(read_json(args.before), read_json(args.after))
        if args.json:
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            for key, value in data.items():
                if not value['available']:
                    print(key + ': INDISPONÍVEL')
                    continue
                print(f'{key}: +{len(value["added"])} -{len(value["removed"])} ~{len(value["changed"])}')
                for kind in ('added', 'removed', 'changed'):
                    for row in value[kind]:
                        print(' ', kind, json.dumps(row, ensure_ascii=False))
    elif args.command in ('plan', 'apply', 'capture'):
        if args.command == 'apply' and not args.layer:
            parser.error('apply exige --layer explícito (packages, flatpak, home ou system)')
        layers = list(dict.fromkeys(args.layer or LAYERS))
        for flag, values, layer in (('--grupo', args.grupo, 'packages'), ('--todos', args.todos, 'packages'),
                                    ('--system-group', args.system_group, 'system'),
                                    ('--tool-kind', args.tool_kind, 'tooling')):
            if values and layer not in layers:
                parser.error(f'{flag} requires --layer {layer}; selectors for other layers are not forwarded')
        if args.command == 'capture' and (args.grupo or args.todos or args.tool_kind):
            parser.error('capture does not support --grupo/--todos/--tool-kind selection; no partial capture is promised')
        if args.target_home.absolute() != Path.home().absolute() and layers != ['home']:
            parser.error('--target-home for another HOME requires only --layer home; it does not isolate other layers')
        if args.profile != 'original' and 'home' not in layers:
            parser.error('--profile selects HOME configuration and requires the home layer')
        if args.write and args.command != 'capture':
            parser.error('--write requires capture; apply already executes its explicitly selected layers')
        if args.tool and (args.command == 'capture' or layers != ['tooling'] or len(args.tool_kind) != 1):
            parser.error('--tool requires plan/apply, only --layer tooling and exactly one --tool-kind')
        if args.locked and (args.command == 'capture' or not set(layers) & {'packages', 'tooling'}):
            parser.error('--locked requires plan/apply with packages or tooling; other layers have no version selection')
        selection = None
        if getattr(args, 'component', None) is not None:
            if layers != ['home']:
                parser.error('--component requires only --layer home for plan')
            selection = queries.home_plan_selection(ROOT, args.component, args.home_target)
            args.home_target = selection['home_targets']
        if args.home_target and layers != ['home']:
            parser.error('--home-target requires only --layer home')
        if args.json:
            if args.write:
                parser.error('--json is a commands-only preview; omit it to execute --write')
            preview = dict(commands=commands(args.command, layers, args), execute=False,
                scope='Commands only; no manager runs, target validation, live comparison or effect simulation')
            if selection:
                preview['catalog_selection'] = selection
            print(json.dumps(preview, indent=2, ensure_ascii=False))
            return 0
        if args.command == 'capture' and not args.write:
            print('Pré-visualização dos comandos; --write captura as camadas selecionadas.')
        for command in commands(args.command, layers, args):
            print(shlex.join(command), flush=True)
            if args.command != 'capture' or args.write:
                subprocess.run(command, check=True)
    elif args.command == 'status':
        if args.maintenance and (args.target_home.absolute() != Path.home().absolute() or args.profile != 'original'):
            parser.error('--maintenance observes the current host and HOME only')
        data = status(args.target_home.absolute(), args.profile)
        if args.maintenance:
            report = maintenance.collect(sys.modules[__name__], data, args.target_home.absolute(), args.profile)
            if args.json:
                print(json.dumps(report, indent=2, ensure_ascii=False))
            else:
                maintenance.render(report)
            return maintenance.exit_code(report)
        if args.json:
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            print_status(data)
    else:
        data = inventory(args.target_home.absolute(), args.profile)
        if args.command == 'discover':
            gaps = discoveries(data)
            print(json.dumps(gaps, indent=2, ensure_ascii=False))
        elif args.command == 'snapshot':
            output = args.output or SNAPSHOTS / (dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '.json')
            write_json(output, data)
            print(output)
        elif args.json:
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            summarize(data)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
