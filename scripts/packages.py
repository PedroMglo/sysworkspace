#!/usr/bin/env python3
"""Pacotes do Fedora por grupos, dependências dos atalhos e inventário Flatpak opcional.

  packages.py [plan|apply] [--grupo G]... [--todos] [--locked]
        repositórios, chaves e DNF. O desktop-base entra sempre; --grupo acrescenta
        rede, perifericos, apps ou dev; --todos todos. Nada é removido e o DNF mostra
        a transação. --locked exige as versões capturadas (os COPR mudam depressa:
        não é garantia de que versões antigas continuem a existir).
  packages.py [plan|apply] --package NOME [--package NOME]...
        apenas os RPM declarados escolhidos; não acrescenta grupos por omissão,
        nem prepara repositórios/chaves. Exige origens já configuradas. O plano
        legado mostra argv; as dependências são resolvidas/confirmadas pelo DNF.
  packages.py grupos                  grupos, descrição e o que está instalado
  packages.py verificar [--sistema]   cada comando dos atalhos, lançadores, unidades e
                                      wrappers tem um pacote declarado; --sistema confirma
                                      com rpm -qf e diz que grupo falta instalar
  packages.py compat [--guardar]      depois de upgrades: versões instaladas vs capturadas
                                      e verificações da sessão (doctor, atalhos, Proton)
  packages.py capture                 grava as versões e origens instaladas nos manifests
  packages.py flatpak capture|plan|apply
                                      inventário Flatpak opt-in: IDs, remotes e instalação
                                      user/system (nunca dados das apps nem de contas)

Compatibilidade: --apply = apply; --optional = --todos.
"""
import argparse
import datetime
import hashlib
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import sys
import urllib.request
from urllib.parse import urlsplit

import manage
from workstation_core.sources import home_sources, package_directories, regular_source, source_for
from workstation_core.package_metadata import DEPENDENCY_REASONS as DEPENDENCY_REASONS
from workstation_core.package_metadata import observed_repository as observed_repository, origin_rows as origin_rows
from workstation_core import package_selection, repository_bootstrap, repository_sources

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'manifests/packages.json'
FLATPAK = ROOT / 'manifests/flatpak.json'
ORIGINS = ROOT / 'manifests/package-origins.tsv'
# Peças que costumam partir umas com as outras num upgrade: aparecem primeiro no compat.
STACK = ('hyprland', 'aquamarine', 'hyprutils', 'hyprlang', 'hyprgraphics', 'hyprcursor', 'hyprwire',
         'hyprtoolkit', 'hyprland-uwsm', 'uwsm', 'xdg-desktop-portal-hyprland', 'quickshell', 'dms', 'dms-cli',
         'danksearch', 'wezterm', 'proton-vpn-gtk-app', 'mesa-va-drivers-freeworld')
EXEC_LINE = re.compile(r'^Exec(?:Start|StartPre|StartPost|Stop|StopPost|Condition)=[-@:+!]*(.+)$', re.M)


def load():
    manifest = json.loads(MANIFEST.read_text())
    package_selection.validate_requirements(manifest)
    return manifest


def apply_prepared(directory, token, acknowledge_critical=False, *, run=None):
    """New evaluated adapter; legacy argv/group apply keeps its own contract."""
    return native_operation('package-apply', directory, token, acknowledge_critical, run=run)


def close_review(journal, token, acknowledge_review=False, acknowledge_critical=False, *, run=None):
    return native_operation('package-review', journal, token, acknowledge_critical,
                            acknowledge_review=acknowledge_review, run=run)


def native_operation(action, path, token, acknowledge_critical=False, *, acknowledge_review=False, run=None):
    if run is None:
        run = subprocess.run
    if not isinstance(token, str) or not re.fullmatch('[0-9a-f]{64}', token):
        raise ValueError('Execução exige o token exato da revisão')
    command = ['/usr/bin/sudo', '/usr/bin/python3', '-I', str(ROOT / 'scripts/system_root.py'),
               action, str(path), '--expected', token]
    if acknowledge_critical:
        command.append('--ack-critical')
    if acknowledge_review:
        command.append('--ack-review')
    try:
        native = run(command, stdout=subprocess.PIPE, stderr=None, text=True, timeout=960)
        data = json.loads(native.stdout)
        if not isinstance(data, dict) or data.get('schema') != 1 or not isinstance(data.get('status'), str):
            raise ValueError('Native outcome schema unavailable')
        if data['status'] in ('applied', 'already-applied') and (native.returncode or data.get('verified') is not True):
            raise ValueError('Native outcome was not verified')
        if action == 'package-review' and data['status'] in ('reviewed', 'already-reviewed') and (
                native.returncode or data.get('record_verified') is not True or data.get('verified') is not False):
            raise ValueError('Native review record was not verified')
        return data
    except (subprocess.TimeoutExpired, OSError, ValueError):
        return dict(schema=1, status='outcome-unknown', machine_changed=None, verified=False,
            message='O processo nativo não devolveu um resultado verificável. Consultar o journal RPM antes de repetir; não presumir rollback.')


def owners(m):
    return {p: g for g, v in m['grupos'].items() for p in v['pacotes']}


def select(m, wanted, todos):
    unknown = [g for g in wanted if g not in m['grupos']]
    if unknown:
        raise SystemExit(f'Grupo desconhecido: {", ".join(unknown)} (existem: {", ".join(m["grupos"])})')
    return [g for g, v in m['grupos'].items()
            if v.get('omissao') or g in wanted or (todos and not v.get('manual'))]


def rpm_name(filename):
    """wf-recorder-0.6.0-2.fc44.x86_64.rpm → wf-recorder; openlogi-v0.8.3-linux-amd64.rpm → openlogi."""
    n = re.sub(r'[.-](x86_64|noarch|linux-amd64|amd64)$', '', Path(filename).name.removesuffix('.rpm'))
    m = re.match(r'^(.+?)-v?\d', n)
    return m[1] if m else n


def run(cmd, timeout=60):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        return subprocess.CompletedProcess(cmd, 127, '', f'{cmd[0]}: não encontrado')
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, '', f'{cmd[0]}: sem resposta')


def installed_versions(names):
    if not names:
        return {}
    r = run(['rpm', '-q', '--qf', '%{NAME}\t%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\n', *names])
    out = {}
    for line in r.stdout.splitlines():
        if '\t' in line:
            name, evra = line.split('\t', 1)
            out.setdefault(name, evra)
    return out


def manual_packages(m, groups):
    """Selected prerequisites owned by a reviewed manual recipe, never by DNF plan."""
    declared = m.get('manual_packages', [])
    if (not isinstance(declared, list) or any(not isinstance(n, str) for n in declared)
            or len(declared) != len(set(declared)) or not set(declared) <= owners(m).keys()):
        raise ValueError('manual_packages must contain unique declared package names')
    selected = {p for group in groups for p in m['grupos'][group]['pacotes']}
    return sorted(selected.intersection(declared))


# ── plan / apply ──

def plan(m, groups, locked, *, selected=None):
    requirements = package_selection.validate_requirements(m)
    if selected is not None:
        selected, groups = package_selection.exact(m, selected)
    directories = package_directories(ROOT, m)
    repository_bootstrap.key_links(ROOT, m)
    component_repositories = repository_sources.declarations(ROOT, m)
    # Installation ownership applies even when another group is selected; DNF
    # must not change a manual package as an indirect dependency either.
    manual = set(manual_packages(m, list(m['grupos'])))
    names = selected if selected is not None else [p for g in groups for p in m['grupos'][g]['pacotes']]
    assets = json.loads((ROOT / 'manifests/assets.json').read_text())
    from_assets = {rpm_name(a['path']) for a in assets if a['kind'] == 'remote-rpm'}
    versions = {v['name']: v['evra'] for v in m['installed'] if v['evra'].endswith(('.x86_64', '.noarch'))}
    specs = [package_selection.specification(n, requirements, versions, locked)
             for n in names if n not in from_assets | manual]
    # Exact package selection does not silently bootstrap all base repositories
    # or keys. Existing configured repositories are an explicit prerequisite.
    repos = sorted(directories['repositories'].glob('*.repo')) if selected is None else []
    selected_repositories = [r for g in groups for r in m['grupos'][g].get('repos', [])] if selected is None else []
    repos += [component_repositories[r]['source'] if r in component_repositories
              else directories['optional_repositories'] / r for r in selected_repositories]
    repos = list(dict.fromkeys(repos))  # Several groups may share the same repository.
    keys = sorted(directories['keys'].glob('*')) if selected is None else []
    keys += [key for name in selected_repositories if name in component_repositories
             for key in component_repositories[name]['keys'].values()]
    keys = list(dict.fromkeys(keys))
    for source in repos + keys:
        regular_source(ROOT, str(source.relative_to(ROOT)))
    commands = [['sudo', 'install', '-m', '0644', str(f), '/etc/pki/rpm-gpg/' + f.name]
                for f in keys]
    commands += [['sudo', 'install', '-m', '0644', str(f), '/etc/yum.repos.d/' + f.name] for f in repos]
    local_rpms, fetches = [], []
    for asset in assets:
        # A manifest cannot escape the repository/cache through absolute paths or '..'.
        manage.safe_path(ROOT, asset['path'])
        if (selected is not None and asset['kind'] in ('rpm', 'remote-rpm')
                and rpm_name(asset['path']) not in selected):
            continue
        if (asset['kind'] in ('rpm', 'remote-rpm') and rpm_name(asset['path']) in requirements
                and requirements[rpm_name(asset['path'])]['version_policy'] == 'exact'):
            raise ValueError('RPM de asset exige versão/checksum da receita; não aplicar um pin DNF ignorado')
        if asset['kind'] in ('rpm', 'remote-rpm') and rpm_name(asset['path']) in manual:
            continue
        if asset['kind'] == 'public-key':
            if hashlib.sha256((ROOT / asset['path']).read_bytes()).hexdigest() != asset['sha256']:
                raise SystemExit('Public key checksum mismatch: ' + asset['path'])
        elif asset['kind'] == 'rpm' and asset.get('group', 'desktop-base') in groups:
            f = ROOT / asset['path']
            if hashlib.sha256(f.read_bytes()).hexdigest() != asset['sha256']:
                raise SystemExit('Asset checksum mismatch: ' + str(f))
            local_rpms.append(str(f))
        elif asset['kind'] == 'remote-rpm' and asset.get('group') in groups:
            f = manage.safe_path(Path.home(), '.cache/sysworkspace/' + asset['path'])
            fetches.append((asset, f))
            local_rpms.append(str(f))
    options = sorted({o for g in groups for o in m['grupos'][g].get('dnf', [])})
    options += ['--exclude=' + name for name in sorted(manual)]
    commands.append(['sudo', 'dnf', 'install', *options, *sorted(set(specs)), *local_rpms])
    return commands, fetches


def fetch(asset, f):
    url = urlsplit(asset['upstream'])
    if (url.scheme != 'https' or url.hostname != 'github.com' or url.username or url.password
            or '/releases/download/' not in url.path):
        raise ValueError('Remote RPMs require a reviewed public HTTPS GitHub release URL')
    f.parent.mkdir(parents=True, exist_ok=True)
    if f.exists() and hashlib.sha256(f.read_bytes()).hexdigest() == asset['sha256']:
        return
    temp = f.with_suffix('.download')
    # URL is constrained above; the complete download must also match the reviewed SHA-256.
    urllib.request.urlretrieve(asset['upstream'], temp)  # nosec B310
    if hashlib.sha256(temp.read_bytes()).hexdigest() != asset['sha256']:
        temp.unlink()
        raise SystemExit('Downloaded asset checksum mismatch')
    temp.replace(f)


def cmd_plan(m, a, apply):
    if apply:
        osinfo = platform.freedesktop_os_release()
        if osinfo.get('ID') != 'fedora' or osinfo.get('VERSION_ID') != str(m['fedora']) \
                or platform.machine() != m['architecture']:
            raise SystemExit(f'Este manifesto é para Fedora {m["fedora"]} {m["architecture"]}; rever antes de usar')
    selected = getattr(a, 'package', []) or None
    if selected is not None and (a.grupo or a.todos):
        raise ValueError('--package não pode ampliar implicitamente grupos ou --todos')
    groups = package_selection.exact(m, selected)[1] if selected is not None else select(m, a.grupo, a.todos)
    commands, fetches = plan(m, groups, a.locked, selected=selected)
    print('# grupos:', ', '.join(groups))
    if selected is not None:
        print('# seleção exata:', ', '.join(selected))
        print('# pré-requisito: repositórios já configurados; este percurso não instala repositórios/chaves')
    manual = manual_packages(m, groups) if selected is None else []
    versions = {v['name']: v['evra'] for v in m['installed']}
    for name in manual:
        print(f'# MANUAL {name}: preservado; origem/receita em `sysworkspace inspect {name}`; '
              + ('exigir ' + versions.get(name, 'versão não capturada') if a.locked else 'pré-requisito instalado'))
    if apply and manual:
        # Check before downloads, repository writes or DNF. DNF always excludes
        # manual packages, so a generic release never replaces a reviewed build.
        have = installed_versions(manual)
        for name in manual:
            if a.locked and (name not in have or name not in versions or have[name] != versions[name]):
                raise SystemExit(f'MANUAL {name}: restaurar/validar a receita antes de aplicar o grupo; '
                                 'nenhum comando de instalação executado')
            if name not in have:
                # A clean reinstall restores the rest first; the recipe is a separate step.
                print(f'MANUAL {name}: pendente; instalar pela receita (`sysworkspace inspect {name}`) '
                      'depois desta transação')
    # Preserve plan()'s Python command API, while routing all privileged file IO
    # through the same lock/journal/recovery engine as system.py.
    repositories = [cmd for cmd in commands if cmd[1] == 'install']
    payload = repository_bootstrap.transaction(ROOT, repositories, key_links=repository_bootstrap.key_links(ROOT, m))
    repository_bootstrap.describe(payload)
    if apply and repositories:
        try:
            repository_bootstrap.apply(ROOT, payload)
        except subprocess.CalledProcessError as error:
            print('Bootstrap de repositórios falhou; downloads e DNF não foram executados. '
                  'Consultar system.py history/recover/rollback antes de repetir.', file=sys.stderr)
            return error.returncode if error.returncode > 0 else 1
    for asset, f in fetches:
        print('FETCH + SHA256', asset['upstream'], asset['sha256'])
        if apply:
            fetch(asset, f)
    for cmd in commands:
        if cmd[1] == 'install':
            continue  # represented by the single shared transaction above
        print(shlex.join(cmd), flush=True)
        if not apply:
            continue
        subprocess.run(cmd, check=True)
    if not apply:
        print('Só o plano. "apply" executa estes comandos; o DNF pede confirmação da transação.')
    return 0


def cmd_grupos(m):
    have = installed_versions([p for v in m['grupos'].values() for p in v['pacotes']])
    for g, v in m['grupos'].items():
        pk = v['pacotes']
        n = sum(p in have for p in pk)
        falta = [p for p in pk if p not in have]
        tag = 'sempre' if v.get('omissao') else '--grupo ' + g
        print(f'{g:13} {n:3}/{len(pk):<3} {tag:20} {v["descricao"]}')
        if falta and n:
            print(f'{"":13} em falta: {", ".join(falta)}')
    return 0


# ── verificar ──

def load_doctor():
    loader = SourceFileLoader('desktop_doctor', str(source_for(ROOT, '.local/bin/desktop-doctor')))
    mod = module_from_spec(spec_from_loader('desktop_doctor', loader))
    loader.exec_module(mod)
    return mod


def commands_used():
    """Programas que o repositório chama → onde (mesma extração que o desktop-doctor)."""
    dd = load_doctor()
    refs = {a['program']: set(a['used_by']) for a in dd.collect_actions(home_sources(ROOT))}
    prefix = '.config/systemd/user/'
    for target, f in sorted(home_sources(ROOT, prefix).items()):
        if f.suffix in ('.service', '.conf', '.timer', '.path') and f.is_file():
            for cmd in EXEC_LINE.findall(f.read_text()):
                for prog in dd.split_commands(cmd):
                    refs.setdefault(prog, set()).add('systemd/' + target.removeprefix(prefix))
    return refs


def managed_scripts():
    files = json.loads((ROOT / 'manifests/files.json').read_text())['files']
    return {Path(e['target']).name for e in files if e['target'].startswith('.local/bin/')}


def classify(prog, m, scripts):
    """(tipo, pacote, grupo, problema) de um programa."""
    external = m.get('external_commands', {}).get(prog)
    if external is not None:
        if (not isinstance(external, dict) or set(external) != {'owner', 'purpose', 'documentation'}
                or not all(isinstance(value, str) and value.strip() for value in external.values())):
            return 'externo', None, None, f'{prog}: declaração externa incompleta'
        return 'externo', None, external['owner'], None
    name = prog.rsplit('/', 1)[-1]
    if prog.startswith(('%h/', '@HOME@/', '~/')) or '/.local/bin/' in prog or '/' not in prog and name in scripts:
        return 'script', None, None, None if name in scripts else f'{prog}: script que o repositório não instala'
    pkg = m['comandos'].get(name)
    if not pkg:
        return 'pacote', None, None, f'{name}: sem pacote em "comandos" (manifests/packages.json)'
    group = owners(m).get(pkg) or ('sistema' if pkg in m['sistema'] else None)
    if not group:
        return 'pacote', pkg, None, f'{name}: o pacote {pkg} não está em nenhum grupo nem em "sistema"'
    return 'pacote', pkg, group, None


def rpm_owner(path):
    r = run(['rpm', '-qf', '--qf', '%{NAME}\n', path])
    return set(r.stdout.split()) if r.returncode == 0 else set()


def cmd_verificar(m, sistema):
    scripts = managed_scripts()
    refs, forms = {}, {}
    problems, warnings, rows = [], [], []
    for prog, where in commands_used().items():
        problem = classify(prog, m, scripts)[3]
        if problem and problem not in problems:
            problems.append(problem)
        name = prog.rsplit('/', 1)[-1]
        refs.setdefault(name, set()).update(where)
        # Um caminho para ~/.local/bin decide; senão fica a primeira forma vista.
        if name not in forms or '/.local/bin/' in prog or prog.startswith(('%h/', '@HOME@/')):
            forms[name] = prog
    for name in sorted(refs):
        prog = forms[name]
        kind, pkg, group, _ = classify(prog, m, scripts)
        state = ''
        if sistema and kind == 'pacote' and pkg:
            path = shutil.which(name) or (prog if prog.startswith('/') and Path(prog).exists() else None)
            if not path:
                msg = f'{name}: não instalado ({pkg}' + (f', grupo {group})' if group != 'sistema' else ')')
                (problems if m['grupos'].get(group, {}).get('omissao', True) else warnings).append(msg)
                state = '✗'
            else:
                own = rpm_owner(os.path.realpath(path)) | rpm_owner(path)
                if pkg not in own:
                    problems.append(f'{name}: {path} pertence a {", ".join(sorted(own)) or "nenhum pacote"}, não a {pkg}')
                    state = '?'
                else:
                    state = '✓'
        where = ', '.join(sorted(refs[name]))
        provider = ('script do repositório' if kind == 'script' else
                    f'externo ({group}; não instalado/verificado aqui)' if kind == 'externo' else f'{pkg} ({group})')
        rows.append(f'{state:1} {name:24} {provider:34} {where}')
    unused = sorted(set(m['comandos']) - set(refs))
    print('\n'.join(rows))
    if unused:
        print(f'\nEm "comandos" sem uso nos atalhos/lançadores: {", ".join(unused)}')
    for w in warnings:
        print('⚠️ ', w, '(opcional)')
    for p in problems:
        print('❌', p)
    print(f'\n{len(refs)} comandos, {len(problems)} problemas' + (f', {len(warnings)} opcionais em falta' if warnings else ''))
    return 1 if problems else 0


# ── compat / capture ──

def state_dir():
    return Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local/state') / 'hyprland-setup/compat'


def compat_rows(m):
    captured = {e['name']: e['evra'] for e in m['installed']}
    names = list(owners(m))
    now = installed_versions(names)
    rows = []
    for name in sorted(names, key=lambda n: (n not in STACK, STACK.index(n) if n in STACK else 0, n)):
        old, new = captured.get(name), now.get(name)
        if old == new and name not in STACK:
            continue
        mark = '=' if old == new else ('novo' if not old else ('em falta' if not new else 'mudou'))
        if not new and not old:
            continue
        rows.append((name, owners(m)[name], old or '—', new or '—', mark))
    return rows


def session_checks():
    """Desktop observations after an update; an unavailable required check is not PASS."""
    out = []
    bin_ = Path.home() / '.local/bin'
    if os.environ.get('HYPRLAND_INSTANCE_SIGNATURE') and shutil.which('hyprctl'):
        r = run(['hyprctl', 'configerrors'])
        errs = [x for x in r.stdout.splitlines() if x.strip()]
        ok = r.returncode == 0 and not errs
        out.append(('Configuração do Hyprland', ok, '; '.join(errs[:3]) or
                    ('sem erros' if ok else 'consulta indisponível')))
        r = run(['hyprctl', 'version', '-j'])
        try:
            running = json.loads(r.stdout).get('tag', '').lstrip('v').split('-')[0] if r.returncode == 0 else ''
        except (ValueError, AttributeError, TypeError):
            running = ''
        rpmv = installed_versions(['hyprland']).get('hyprland', '').split(':')[-1].split('-')[0]
        ok = bool(running and rpmv and running == rpmv)
        out.append(('Hyprland em execução = instalado', ok,
                    f'a correr {running or "?"}, instalado {rpmv or "?"}' +
                    ('' if ok else ' → verificar versão e sessão')))
    else:
        out.append(('Sessão Hyprland', False, 'NOT_RUN: sem sessão/cliente disponível; validar localmente após login'))
    if (bin_ / 'desktop-doctor').exists():
        r = run([str(bin_ / 'desktop-doctor'), '--json'], timeout=120)
        try:
            report = json.loads(r.stdout)
            checks = report.get('checks')
            if (report.get('schema') != 1 or not isinstance(checks, list) or not checks or
                    any(not isinstance(c, dict) or c.get('level') not in ('ok', 'warn', 'bad', 'unknown', 'info') or
                        not isinstance(c.get('title'), str) for c in checks)):
                raise ValueError('incomplete desktop-doctor result')
            attention = [c['title'] for c in checks if c['level'] in ('bad', 'warn', 'unknown')]
            ok = r.returncode == 0 and not attention
            out.append(('desktop-doctor', ok, '; '.join(attention) or ('sem findings' if ok else 'consulta falhou')))
        except (ValueError, AttributeError, TypeError):
            out.append(('desktop-doctor', False, 'NOT_RUN: saída inválida ou incompleta'))
    else:
        out.append(('desktop-doctor', False, 'NOT_RUN: helper não disponível'))
    if (bin_ / 'atalhos').exists():
        r = run([str(bin_ / 'atalhos'), '--verificar'])
        out.append(('Atalhos (atalhos --verificar)', r.returncode == 0, (r.stdout or r.stderr).strip().splitlines()[-1:][0] if (r.stdout or r.stderr).strip() else ''))
    else:
        out.append(('Atalhos', False, 'NOT_RUN: helper não disponível'))
    if installed_versions(['proton-vpn-gtk-app']):
        if (bin_ / 'protonvpn-app-session').exists():
            r = run([str(bin_ / 'protonvpn-app-session'), '--check'], timeout=60)
            out.append(('Correções do Proton VPN (--check)', r.returncode == 0,
                        {0: 'aplicadas e versão testada', 1: 'alguma correção falhou', 2: 'versão não testada'}.get(r.returncode, 'consulta indisponível')))
        else:
            out.append(('Correções do Proton VPN', False, 'NOT_RUN: helper não disponível'))
    return out


def cmd_compat(m, guardar):
    rows = compat_rows(m)
    checks = session_checks()
    lines = [f'# Compatibilidade — {datetime.datetime.now():%Y-%m-%d %H:%M}', '',
             f'Capturado em {m["captured"]}. "mudou" = versão diferente da capturada.', '',
             '| Pacote | Grupo | Capturado | Instalado | |', '|---|---|---|---|---|']
    lines += [f'| {n} | {g} | {o.split(":")[-1]} | {v.split(":")[-1]} | {k} |' for n, g, o, v, k in rows]
    if checks:
        lines += ['', '## Sessão', '']
        lines += [f'- {"✅" if ok else "❌"} **{t}** — {d}' for t, ok, d in checks]
    changed = [r for r in rows if r[4] != '=']
    attention = not checks or any(not ok for _, ok, _ in checks) or any(row[4] == 'em falta' for row in rows)
    lines += ['', '## Próximo passo', '']
    if attention:
        lines.append('Verificar findings, pacotes em falta e checks NOT_RUN antes de considerar a sessão qualificada.')
    elif changed:
        lines.append('Sem findings nos checks executados. Captura RPM é apenas inventário revisto, não promoção de uma geração saudável.')
    else:
        lines.append('Sem diferenças capturadas; isto não certifica a recuperação do sistema.')
    lines.append('Verificar boot, backup independente e recuperação separadamente (docs/STABILITY.md).')
    text = '\n'.join(lines) + '\n'
    print(text, end='')
    if guardar:
        d = state_dir()
        d.mkdir(parents=True, exist_ok=True)
        f = d / f'{datetime.datetime.now():%Y%m%d-%H%M%S}.md'
        f.write_text(text)
        print(f'\nGuardado em {f}')
    return 1 if attention else 0


def cmd_capture(m):
    names = list(owners(m))
    now = installed_versions(names)
    if not now:
        print('Sem versões instaladas confirmadas; baseline preservada.')
        return 1
    r = run(['dnf', '--cacheonly', 'repoquery', '--installed', '--qf',
             '%{name}\t%{evr}.%{arch}\t%{from_repo}\n', *now], timeout=180)
    if r.returncode:
        print('Consulta de origens DNF indisponível; baseline preservada.')
        return 1
    try:
        rows = origin_rows(r.stdout)
        if not {(name, version.removeprefix('0:')) for name, version in now.items()} <= {
                row[:2] for row in rows}:
            raise ValueError('Consulta de origens DNF incompleta; baseline preservada.')
    except ValueError as error:
        print(str(error))
        return 1
    captured = dict(m, installed=[{'name': n, 'evra': now[n], 'group': g}
                                 for n, g in owners(m).items() if n in now],
                    captured=datetime.date.today().isoformat())
    manage.atomic_file(ORIGINS, ('name\tversion_arch\trepository\n' + ''.join('\t'.join(x) + '\n' for x in rows)).encode(), 0o600)
    manage.atomic_file(MANIFEST, (json.dumps(captured, indent=2, ensure_ascii=False) + '\n').encode(), 0o600)
    m.update(captured)
    print(f'{len(m["installed"])} pacotes capturados ({len(names) - len(now)} declarados não instalados)')
    return 0


# ── flatpak ──

def flatpak_capture():
    if not shutil.which('flatpak'):
        raise SystemExit('flatpak não está instalado')
    remotes, apps = [], []
    for inst in ('system', 'user'):
        r = run(['flatpak', 'remotes', f'--{inst}', '--columns=name,url'])
        for line in r.stdout.splitlines():
            name, _, url = line.partition('\t')
            if name and url and not url.startswith('oci+'):
                remotes.append({'nome': name, 'url': url, 'instalacao': inst})
        r = run(['flatpak', 'list', '--app', f'--{inst}', '--columns=application,origin,branch'])
        for line in r.stdout.splitlines():
            parts = line.split('\t')
            if len(parts) == 3:
                apps.append({'id': parts[0], 'remote': parts[1], 'branch': parts[2], 'instalacao': inst})
    data = {'capturado': datetime.date.today().isoformat(),
            'nota': 'Só IDs e remotes; os dados das apps (~/.var/app) e de contas nunca entram.',
            'remotes': remotes, 'apps': sorted(apps, key=lambda a: (a['instalacao'], a['id']))}
    FLATPAK.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    print(f'{len(apps)} apps e {len(remotes)} remotes em {FLATPAK.relative_to(ROOT)}')
    return 0


def flatpak_plan():
    if not FLATPAK.exists():
        print('Sem inventário Flatpak (opt-in): `packages.py flatpak capture` para o criar.')
        return []
    data = json.loads(FLATPAK.read_text())
    cmds = []
    for r in data['remotes']:
        # O remote-add precisa do .flatpakrepo (traz a chave GPG); só o do Flathub é conhecido.
        if r['url'].rstrip('/') == 'https://dl.flathub.org/repo':
            cmds.append(['flatpak', 'remote-add', f'--{r["instalacao"]}', '--if-not-exists', r['nome'],
                         'https://dl.flathub.org/repo/flathub.flatpakrepo'])
        else:
            print(f'# remote {r["nome"]} ({r["url"]}): adicionar à mão com o .flatpakrepo do fornecedor')
    by = {}
    for a in data['apps']:
        by.setdefault((a['instalacao'], a['remote']), []).append(a['id'] + ('' if a['branch'] == 'stable' else '//' + a['branch']))
    cmds += [['flatpak', 'install', f'--{inst}', '--noninteractive', remote, *ids] for (inst, remote), ids in sorted(by.items())]
    return cmds


def cmd_flatpak(action):
    if action == 'capture':
        return flatpak_capture()
    cmds = flatpak_plan()
    for c in cmds:
        print(shlex.join(c), flush=True)
        if action == 'apply':
            subprocess.run(c, check=True)
    if cmds and action == 'plan':
        print('Só o plano. "flatpak apply" executa (a instalação --system pede autenticação).')
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('cmd', nargs='?', default='plan',
                   choices=['plan', 'apply', 'grupos', 'verificar', 'compat', 'capture', 'flatpak'])
    p.add_argument('sub', nargs='?', choices=['capture', 'plan', 'apply'], help='ação do flatpak')
    p.add_argument('--grupo', action='append', default=[], help='grupo a acrescentar ao desktop-base (repetível)')
    p.add_argument('--package', action='append', default=[], help='seleção RPM exata declarada, sem grupos por omissão (repetível)')
    p.add_argument('--todos', action='store_true', help='todos os grupos')
    p.add_argument('--locked', action='store_true', help='exigir as versões capturadas')
    p.add_argument('--sistema', action='store_true', help='verificar: confirmar no sistema com rpm')
    p.add_argument('--guardar', action='store_true', help='compat: guardar o relatório em ~/.local/state')
    p.add_argument('--apply', action='store_true', help=argparse.SUPPRESS)
    p.add_argument('--optional', action='store_true', help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    if a.package and a.cmd not in ('plan', 'apply'):
        raise ValueError('--package só seleciona plan/apply; não limita capture/verificar/Flatpak')
    m = load()
    a.todos = a.todos or a.optional
    if a.cmd in ('plan', 'apply'):
        return cmd_plan(m, a, apply=a.cmd == 'apply' or a.apply)
    if a.cmd == 'grupos':
        return cmd_grupos(m)
    if a.cmd == 'verificar':
        return cmd_verificar(m, a.sistema)
    if a.cmd == 'compat':
        return cmd_compat(m, a.guardar)
    if a.cmd == 'capture':
        return cmd_capture(m)
    if a.cmd == 'flatpak':
        return cmd_flatpak(a.sub or 'plan')
    return 2


if __name__ == '__main__':
    sys.exit(main())
