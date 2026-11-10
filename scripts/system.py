#!/usr/bin/env python3
"""Ficheiros de sistema (/etc, /usr/local): ver, instalar e desfazer com sudo.

plan              compara repositório e sistema: conteúdo, modo e dono de cada
                  ficheiro, e que ações (enable/disable, SELinux, reloads) correm
apply             instala só o que mudou, numa transação com journal; se algo
                  falha, desfaz ficheiros e ações e repõe o estado anterior
recover           desfaz uma transação interrompida (energia, kill, terminal)
rollback [DIR]    desfaz a última transação concluída (ou DIR); ficheiros
                  alterados depois dela ficam, salvo --force
history           transações em /var/backups/fedora-hyprland (sem sudo)
capture           copia o sistema para a origem declarada (rever git diff a seguir)

O trabalho root corre num único sudo (scripts/system_root.py, só stdlib).
Grupos com "default": false (yubikey) só correm com --group.
"""
import argparse
import base64
import getpass
import hashlib
import json
import os
from pathlib import Path
import pwd
import grp
import stat
import subprocess
import sys
import tempfile

import system_root as root_helper
from workstation_core.sources import system_source
from workstation_core.system_activation import deferred_selection

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / 'manifests/system.json').read_text())
USER = os.environ.get('SUDO_USER') or getpass.getuser()
HELPER = ROOT / 'scripts/system_root.py'
BACKUPS = Path('/var/backups/fedora-hyprland')
STATE = Path('/var/lib/fedora-hyprland')
SYMLINK = object()


def repo_file(path):
    entry = next((f for f in MANIFEST['files'] if f['path'] == path), None)
    if entry is None:
        raise ValueError('Undeclared system target: ' + path)
    return system_source(ROOT, entry)


def wanted(path):
    data = repo_file(path).read_bytes().replace(b'@USER@', USER.encode())
    if path in (root_helper.AUTH_PROFILE + 'system-auth', root_helper.AUTH_PROFILE + 'password-auth'):
        root_helper.authentication_template(data)
    if path == root_helper.U2F_CONFIG:
        root_helper.u2f_origin(data)
    if path == root_helper.ZRAM_TARGET:
        try:
            root_helper.zram_input(data)
        except root_helper.StepError as exc:
            raise ValueError(str(exc)) from None
    return data


def unit_exists(unit):
    out = subprocess.run(['systemctl', 'list-unit-files', unit, '--no-legend'], capture_output=True, text=True)
    return bool(out.stdout.strip())


def selected(groups):
    names = groups or [g for g, spec in MANIFEST['groups'].items() if spec.get('default')]
    for name in names:
        if name not in MANIFEST['groups']:
            sys.exit(f'Grupo desconhecido: {name}')
    deferred_selection(MANIFEST['groups'], names)
    result = []
    for name in names:
        spec = MANIFEST['groups'][name]
        if spec.get('requires_unit') and not unit_exists(spec['requires_unit']):
            print(f'-- {name}: ignorado ({spec["requires_unit"]} não existe)')
            continue
        result.append(name)
    return result


def live(path, sudo_cache, *, limit=None):
    try:
        target = root_helper.managed_target(path)
        info = os.lstat(target)
        if stat.S_ISLNK(info.st_mode):
            return SYMLINK
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('Declared system target is not a regular file: ' + str(target))
        if limit is not None and info.st_size > limit:
            raise ValueError('Declared system target exceeds selected read limit')
        if path in sudo_cache:
            return sudo_cache[path]
        fd = os.open(target, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError('Declared system target changed type: ' + str(target))
            data = stream.read() if limit is None else stream.read(limit + 1)
            if limit is not None and len(data) > limit:
                raise ValueError('Declared system target exceeds selected read limit')
            return data
    except root_helper.StepError as exc:
        raise ValueError(str(exc)) from None
    except FileNotFoundError:
        return None
    except PermissionError:
        return sudo_cache.get(path, PermissionError)


def read_privileged(paths):
    """One sudo call for files that the user cannot read (polkit, firewalld).
    pam_u2f prints "Please touch..." on stdout, so only the JSON line is parsed."""
    if not paths:
        return {}
    paths = [str(path) for path in paths]
    if not set(paths) <= {entry['path'] for entry in MANIFEST['files']}:
        raise ValueError('Privileged read requires declared system targets')
    for path in paths:
        try:
            root_helper.managed_target(path)
        except root_helper.StepError as exc:
            raise ValueError(str(exc)) from None
        except PermissionError:
            pass  # The independent root reader checks inaccessible ancestry.
    script = '''
import base64, json, os, runpy, stat, sys
helper = runpy.run_path(sys.argv[1], run_name='_sysworkspace_read_system')
def read(path):
    path = helper['managed_target'](path)
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("Declared target is not a regular file")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("Declared target changed type")
        return base64.b64encode(stream.read()).decode()
print(json.dumps({path: read(path) for path in sys.argv[2:]}))
'''
    out = subprocess.run(['sudo', sys.executable, '-I', '-c', script, str(HELPER), *paths], capture_output=True, text=True, check=True)
    return {p: (base64.b64decode(v) if v is not None else None) for p, v in json.loads(next(line for line in out.stdout.splitlines() if line.startswith('{'))).items()}


def files_for(groups):
    deferred = deferred_selection(MANIFEST['groups'], groups)
    entries = [f for f in MANIFEST['files'] if f['group'] in groups]
    if deferred and not entries:
        raise ValueError('A deferred system group must contain an explicit file')
    for entry in entries:
        if 'validation' in entry and not root_helper.validation_target(entry['validation'], entry['path']):
            raise ValueError('Unsupported system file validation contract')
        if Path(entry['path']) == Path(root_helper.ZRAM_TARGET) and (entry['path'] != root_helper.ZRAM_TARGET
                or not deferred or groups != ['zram'] or len(entries) != 1
                or entry.get('validation') != 'zram-input' or entry.get('mode') != '0o644'
                or entry.get('owner') != 'root:root' or entry.get('capture') is not False):
            raise ValueError('Zram requires an isolated, deferred, non-capturable root:root 0644 input')
    return entries


def owner_ids(entry):
    user, _, group = entry.get('owner', 'root:root').partition(':')
    return pwd.getpwnam(user).pw_uid, grp.getgrnam(group or user).gr_gid


def meta_ok(path, entry):
    """Modo e dono veem-se com stat mesmo quando o conteúdo só é legível pelo root;
    None se nem a pasta é atravessável (firewalld/zones)."""
    try:
        st = os.lstat(root_helper.managed_target(path))
    except PermissionError:
        return None
    return (st.st_mode & 0o7777, st.st_uid, st.st_gid) == (int(entry['mode'], 8), *owner_ids(entry))


def compare_file(entry, cache=None, *, read_limit=None):
    """Read one selected entry using the same strict path/type protections."""
    selected = {} if cache is None else cache
    current = live(entry['path'], selected) if read_limit is None else live(entry['path'], selected, limit=read_limit)
    if current is SYMLINK:
        state = 'SYMLINK'
    elif current is None:
        state = 'CREATE'
    elif current is not PermissionError and current != wanted(entry['path']):
        state = 'UPDATE'
    elif meta_ok(entry['path'], entry) is False:
        state = 'MODE'
    elif current is PermissionError:
        state = 'ROOT?'
    else:
        state = 'OK'
    return state, entry, current


def capture_allowed(entry):
    allowed = entry.get('capture', True)
    if type(allowed) is not bool:
        raise ValueError('System capture policy must be boolean: ' + entry['path'])
    return allowed


def diff(groups, privileged=False, *, for_capture=False):
    """(estado, entrada, conteúdo atual); a strict plan still fails on unsafe paths."""
    entries = files_for(groups)
    if for_capture:
        entries = [entry for entry in entries if capture_allowed(entry)]
    cache = {}
    if privileged:
        blocked = [f['path'] for f in entries if live(f['path'], {}) is PermissionError]
        cache = read_privileged(blocked)
    return [compare_file(entry, cache) for entry in entries]


def te_sha(te):
    return hashlib.sha256((ROOT / te).read_bytes()).hexdigest()


def compile_te(te):
    with tempfile.TemporaryDirectory() as tmp:
        name = Path(te).stem
        subprocess.run(['checkmodule', '-M', '-m', '-o', f'{tmp}/{name}.mod', str(ROOT / te)], check=True, capture_output=True)
        subprocess.run(['semodule_package', '-o', f'{tmp}/{name}.pp', '-m', f'{tmp}/{name}.mod'], check=True, capture_output=True)
        return base64.b64encode(Path(tmp, f'{name}.pp').read_bytes()).decode()


def actions_for(groups, compile_selinux=True):
    """Ordem: daemon-reload, depois por grupo SELinux, disable, enable, firewall, restart.
    watch: a ação só corre se mudar um ficheiro com um destes prefixos (sem watch: sempre;
    enable/disable/SELinux comparam o estado atual e não repetem o que já está)."""
    if deferred_selection(MANIFEST['groups'], groups):
        return []
    actions = [{'kind': 'daemon-reload', 'group': '*', 'watch': ['/etc/systemd/']}]
    for g in groups:
        spec = MANIFEST['groups'][g]
        for te in spec.get('selinux', []):
            a = {'kind': 'selinux', 'group': g, 'name': Path(te).stem, 'te': te, 'te_sha256': te_sha(te)}
            if compile_selinux:
                a['pp_b64'] = compile_te(te)
            actions.append(a)
        actions += [{'kind': 'disable', 'group': g, 'unit': u, 'now': u != 'gdm.service'} for u in spec.get('disable', [])]
        actions += [{'kind': 'enable', 'group': g, 'unit': u} for u in spec.get('enable', [])]
        if spec.get('reload_firewall'):
            actions.append({'kind': 'firewall-reload', 'group': g, 'watch': ['/etc/firewalld/']})
        actions += [{'kind': 'restart', 'group': g, 'unit': r['unit'], 'watch': r['watch']} for r in spec.get('restart', [])]
    return actions


def transaction(groups, compile_selinux=True):
    files = []
    for f in files_for(groups):
        data = wanted(f['path'])
        files.append({'path': f['path'], 'group': f['group'], 'mode': f['mode'], 'owner': f.get('owner', 'root:root'),
                      'sha256': hashlib.sha256(data).hexdigest(), 'content_b64': base64.b64encode(data).decode()})
        if 'validation' in f:
            files[-1]['validation'] = f['validation']
    return {'version': 2, 'user': USER, 'groups': groups, 'files': files,
            'actions': actions_for(groups, compile_selinux)}


def unit_state(unit):
    return subprocess.run(['systemctl', 'is-enabled', unit], capture_output=True, text=True).stdout.strip() or 'not-found'


def unit_active(unit):
    return subprocess.run(['systemctl', 'is-active', '-q', unit]).returncode == 0


def predict(groups, changes=None):
    """Para cada ação: (estado, descrição, motivo). Estados: RUN, MAYBE (depende de ficheiros ROOT?), ok."""
    changes = changes if changes is not None else diff(groups)
    out = []
    for a in actions_for(groups, compile_selinux=False):
        kind, g = a['kind'], a['group']
        label = f'{kind} {a.get("unit") or a.get("name") or ""}'.strip()
        if 'watch' in a:
            hits = {s for s, f, _ in changes if f['path'].startswith(tuple(a['watch']))}
            state = 'RUN' if hits & {'CREATE', 'UPDATE', 'MODE'} else 'MAYBE' if 'ROOT?' in hits else 'ok'
            where = ', '.join(a['watch'])
            why = {'RUN': f'muda {where}', 'MAYBE': f'só se ficheiros ROOT? em {where} mudarem',
                   'ok': f'nada muda em {where}'}[state]
            if kind == 'restart' and a.get('unit') == 'systemd-sysctl.service':
                why += '; guarda escalares sysctl próprios antes dos ficheiros; rollback protege alterações posteriores'
        elif kind == 'enable':
            now = unit_state(a['unit'])
            state = 'ok' if now in ('enabled', 'enabled-runtime', 'static', 'alias') else 'RUN'
            why = now
        elif kind == 'disable':
            now = unit_state(a['unit'])
            active = a['now'] and unit_active(a['unit'])
            state = 'RUN' if now in ('enabled', 'enabled-runtime') or active else 'ok'
            why = now + (', ativa' if active else '')
        else:
            mark = STATE / 'selinux' / f'{a["name"]}.sha256'
            try:
                state, why = ('ok', 'módulo igual ao instalado') if mark.read_text().strip() == a['te_sha256'] \
                    else ('RUN', '.te mudou desde a última instalação')
            except OSError:
                state, why = 'RUN', 'sem registo; instala e passa a registar'
        out.append((state, g, label, why))
    return out


def last_transaction():
    try:
        return json.loads((STATE / 'last.json').read_text())
    except (OSError, ValueError):
        return None


INTERRUPTED = ('preparing', 'files', 'actions', 'rolling_back', 'rollback_incomplete')


def plan(groups):
    changes = diff(groups)
    if deferred_selection(MANIFEST['groups'], groups):
        print('Ativação diferida: só ficheiros; sem reload/restart/swapoff/reboot solicitado pelo gestor.')
        print('Outros consumidores podem ler o input; não prova a política carregada nem o próximo boot.')
    print('Ficheiros')
    for state, f, _ in changes:
        extra = f' (quer {f["mode"][2:]} {f.get("owner", "root:root")})' if state == 'MODE' else ''
        print(f'  {state:7} [{f["group"]}] {f["path"]}{extra}')
        physical = root_helper.managed_target(f['path'])
        if physical != Path(f['path']):
            print(f'           alvo físico: {physical} (alias Fedora validado)')
    print('Ações')
    for state, g, label, why in predict(groups, changes):
        print(f'  {state:7} [{g}] {label} — {why}')
    print('ROOT? = só o root lê (modo e dono verificados se a pasta deixar); o apply compara e só troca se diferir.')
    t = last_transaction()
    if t:
        print(f'Última transação: {t.get("dir")} — {t.get("status")} ({t.get("updated")})')
        for warning in t.get('recovery_warnings', []):
            print('  ATENÇÃO: ' + warning)
        if t.get('status') in INTERRUPTED:
            print('  ATENÇÃO: ficou a meio; correr "python3 scripts/system.py recover" antes do apply.')
    valid = True
    rules = [f for f in files_for(groups) if root_helper.is_udev_rule(f['path'])]
    if rules:
        print('Validação estática udev (fontes desejadas; sem reload/trigger)')
        for entry in rules:
            ok = root_helper.verify_udev_rule(root_helper.Env(), entry['path'], wanted(entry['path']))
            valid = valid and ok
            print(f'  {"OK" if ok else "FAIL":7} {entry["path"]}')
        print('Falha inclui parser/nomes/estilo inválidos, verificador indisponível ou timeout; requer udevadm verify (systemd 254+).')
    if any(f['path'] == '/etc/fstab' for f in files_for(groups)):
        ok = root_helper.verify_fstab(root_helper.Env(), wanted('/etc/fstab'))
        valid = valid and ok
        print(f'  {"OK" if ok else "FAIL":7} /etc/fstab — findmnt --verify do candidato; sem montagem/reload')
        print('Valida sintaxe/usabilidade visíveis agora; não prova arranque, montagem futura ou recuperação de dados.')
    zones = {f['path']: wanted(f['path']) for f in files_for(groups) if root_helper.firewalld_zone_target(f['path'])}
    if zones:
        ok = root_helper.verify_firewalld_zones(root_helper.Env(), zones)
        valid = valid and ok
        print(f'  {"OK" if ok else "FAIL":7} {len(zones)} zonas — firewall-offline-cmd --check-config em Bubblewrap; sem reload')
        print('Só candidatos e definições vendor; sem overrides privados, daemon, regras carregadas ou prova de tráfego/VPN.')
    if any(f['path'] == '/etc/docker/daemon.json' for f in files_for(groups)):
        ok = root_helper.verify_docker_config(root_helper.Env(), wanted('/etc/docker/daemon.json'))
        valid = valid and ok
        print(f'  {"OK" if ok else "FAIL":7} /etc/docker/daemon.json — dockerd --validate em Bubblewrap; sem daemon/API')
        print('Não verifica flags do serviço, configuração carregada, runtime/GPU ou workloads. Sem reload/restart automático.')
    for entry in files_for(groups):
        if 'validation' not in entry:
            continue
        if entry['validation'] == 'zram-input':
            root_helper.zram_input(wanted(entry['path']))
            print(f'  OK      {entry["path"]} — subconjunto estático zram; sem executar o generator')
            continue
        if entry['validation'] == 'pam-alternative':
            root_helper.authentication_template(wanted(entry['path']))
            print(f'  OK      {entry["path"]} — política PAM alternativa; sem autenticar ou ativar')
            continue
        ok = root_helper.verify_systemd_unit(root_helper.Env(), entry['path'], wanted(entry['path']))
        valid = valid and ok
        print(f'  {"OK" if ok else "FAIL":7} {entry["path"]} — systemd-analyze verify em Bubblewrap; sem ativação')
        print('Só a unidade candidata: sem drop-ins/contas do anfitrião, daemon, enable/restart ou prova de runtime/GPU.')
    return 0 if valid else 1


def nothing_to_do(groups):
    changes = diff(groups)
    return all(s == 'OK' for s, _, _ in changes) and all(p[0] == 'ok' for p in predict(groups, changes))


def sudo_helper(*args):
    return subprocess.run(['sudo', sys.executable, str(HELPER), *args]).returncode


def apply(groups, dry=False):
    if dry:
        tx = transaction(groups, compile_selinux=False)
        tx['preflight_performed'] = False
        for f in tx['files']:
            f.pop('content_b64')
        print(json.dumps(tx, indent=1, ensure_ascii=False))
        return 0
    t = last_transaction()
    if t and t.get('status') in INTERRUPTED:
        print(f'Transação {t["dir"]} ficou em "{t["status"]}". Correr primeiro: python3 scripts/system.py recover')
        return 2
    if nothing_to_do(groups):
        print('Sem alterações (nada a pedir ao sudo).')
        return 0
    fd, name = tempfile.mkstemp(prefix='fh-system-', suffix='.json')
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(transaction(groups), stream)
        return sudo_helper('apply', name)
    finally:
        os.unlink(name)


def history():
    try:
        dirs = sorted(d for d in BACKUPS.iterdir() if d.is_dir())
    except OSError:
        dirs = []
    if not dirs:
        print('Sem transações.')
    for d in dirs:
        try:
            j = json.loads((d / 'journal.json').read_text())
        except FileNotFoundError:
            print(f'{d.name:28} legado (antes do journal; cópias em {d})')
            continue
        except (OSError, ValueError) as exc:
            print(f'{d.name:28} ilegível ({exc})')
            continue
        changed = sum(1 for f in j['files'] if f.get('change'))
        acts = sum(1 for a in j['actions'] if a['status'] in ('done', 'undone', 'reapplied'))
        print(f'{d.name:28} {j["status"]:20} {changed} ficheiro(s), {acts} ação(ões)  [{", ".join(j.get("groups", []))}]')


def capture(groups, write):
    n = 0
    for entry in files_for(groups):
        if not capture_allowed(entry):
            print('PRESERVADO', entry['path'], '(capture=false; conteúdo não lido nem capturado)')
    for state, f, current in diff(groups, privileged=True, for_capture=True):
        if state in ('UPDATE', 'ROOT?') and isinstance(current, bytes):
            n += 1
            print('CAPTURE', f['path'])
            if write:
                repo_file(f['path']).write_bytes(current.replace(USER.encode(), b'@USER@') if b'subject.user' in current else current)
        elif state == 'CREATE':
            print('AUSENTE', f['path'], '(não existe no sistema)')
        elif state == 'SYMLINK':
            print('PRESERVADO', f['path'], '(symlink; destino não lido nem capturado)')
    print(n, 'alterações' + (' escritas; rever git diff.' if write else '; usar --write para guardar.'))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('action', choices=['plan', 'apply', 'recover', 'rollback', 'history', 'capture'])
    p.add_argument('dir', nargs='?', help='rollback: transação (nome ou caminho); omissão = última')
    p.add_argument('--group', action='append', help='grupo(s) a usar; omissão = grupos default')
    p.add_argument('--write', action='store_true', help='capture: escrever no repositório')
    p.add_argument('--dry-run', action='store_true', help='apply: mostrar a transação (sem conteúdos) sem executar')
    p.add_argument('--force', action='store_true', help='rollback/recover: repor também ficheiros alterados depois')
    a = p.parse_args()
    if a.action == 'history':
        return history()
    if a.action == 'recover':
        return sudo_helper('recover', *(['--force'] if a.force else []))
    if a.action == 'rollback':
        target = a.dir if not a.dir or '/' in a.dir else str(BACKUPS / a.dir)
        return sudo_helper('rollback', *([target] if target else []), *(['--force'] if a.force else []))
    groups = selected(a.group)
    if a.action == 'plan':
        return plan(groups)
    if a.action == 'apply':
        return apply(groups, a.dry_run)
    return capture(groups, a.write)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as exc:
        sys.exit(f'Comando falhou (código {exc.returncode}); operação não concluída.')
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
