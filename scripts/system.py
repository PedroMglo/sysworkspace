#!/usr/bin/env python3
"""System files (/etc, /usr/local): preview, capture and install with sudo.

plan     compare the repository with the live system (default groups)
apply    install changed files with a backup in /var/backups/fedora-hyprland,
         then enable/disable units, load SELinux modules and reload services
capture  copy live files back into system/root (review git diff afterwards)

All root work runs as one generated script under a single `sudo` call.
Groups with "default": false (yubikey) only run when named with --group.
"""
import argparse
import getpass
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / 'manifests/system.json').read_text())
USER = os.environ.get('SUDO_USER') or getpass.getuser()


def repo_file(path):
    return ROOT / 'system/root' / path.lstrip('/')


def wanted(path):
    return repo_file(path).read_bytes().replace(b'@USER@', USER.encode())


def unit_exists(unit):
    out = subprocess.run(['systemctl', 'list-unit-files', unit, '--no-legend'], capture_output=True, text=True)
    return bool(out.stdout.strip())


def selected(groups):
    names = groups or [g for g, spec in MANIFEST['groups'].items() if spec.get('default')]
    for name in names:
        if name not in MANIFEST['groups']:
            sys.exit(f'Grupo desconhecido: {name}')
    result = []
    for name in names:
        spec = MANIFEST['groups'][name]
        if spec.get('requires_unit') and not unit_exists(spec['requires_unit']):
            print(f'-- {name}: ignorado ({spec["requires_unit"]} não existe)')
            continue
        result.append(name)
    return result


def live(path, sudo_cache):
    if path in sudo_cache:
        return sudo_cache[path]
    try:
        with open(path, 'rb') as stream:
            return stream.read()
    except FileNotFoundError:
        return None
    except PermissionError:
        return PermissionError


def read_privileged(paths):
    """One sudo call for files that the user cannot read (polkit, firewalld).
    pam_u2f prints "Please touch..." on stdout, so only the JSON line is parsed."""
    if not paths:
        return {}
    script = 'import base64,json,sys,os\nprint(json.dumps({p: base64.b64encode(open(p,"rb").read()).decode() if os.path.exists(p) else None for p in sys.argv[1:]}))'
    out = subprocess.run(['sudo', sys.executable, '-c', script, *paths], capture_output=True, text=True, check=True)
    import base64
    return {p: (base64.b64decode(v) if v is not None else None) for p, v in json.loads(next(l for l in out.stdout.splitlines() if l.startswith('{'))).items()}


def files_for(groups):
    return [f for f in MANIFEST['files'] if f['group'] in groups]


def diff(groups, privileged=False):
    entries = files_for(groups)
    cache = {}
    if privileged:
        blocked = [f['path'] for f in entries if live(f['path'], {}) is PermissionError]
        cache = read_privileged(blocked)
    changes = []
    for f in entries:
        current = live(f['path'], cache)
        if current is PermissionError:
            state = 'ROOT?'
        elif current is None:
            state = 'CREATE'
        elif current != wanted(f['path']):
            state = 'UPDATE'
        else:
            state = 'OK'
        changes.append((state, f, current))
    return changes


def plan(groups):
    for state, f, _ in diff(groups):
        print(f'{state:7} [{f["group"]}] {f["path"]}')
    for g in groups:
        spec = MANIFEST['groups'][g]
        for key in ('disable', 'enable', 'restart', 'selinux'):
            if spec.get(key):
                print(f'{key.upper():7} [{g}] {" ".join(spec[key])}')
        if spec.get('reload_firewall'):
            print(f'RELOAD  [{g}] firewalld')
    print('ROOT? = só legível como root; "apply" compara e só substitui se for diferente.')


def apply(groups, dry=False):
    q = shlex.quote
    lines = ['#!/bin/bash', 'set -euo pipefail', 'B=/var/backups/fedora-hyprland/$(date +%Y%m%d-%H%M%S)', 'mkdir -p "$B"']
    for f in files_for(groups):
        src = repo_file(f['path'])
        tmp = '"$B/.new"'
        lines += [
            f'sed "s/@USER@/{USER}/g" {q(str(src))} > {tmp}',
            *([f'visudo -cqf {tmp}'] if f['path'].startswith('/etc/sudoers') else []),
            f'if ! cmp -s {tmp} {q(f["path"])}; then',
            f'  [ -e {q(f["path"])} ] && install -D -m 0600 {q(f["path"])} "$B"{q(f["path"])}',
            f'  install -D -m {f["mode"][2:]} {tmp} {q(f["path"])}',
            f'  restorecon -F {q(f["path"])} 2>/dev/null || true',
            f'  echo "instalado {f["path"]}"',
            'fi', f'rm -f {tmp}']
    lines.append('systemctl daemon-reload')
    for g in groups:
        spec = MANIFEST['groups'][g]
        for te in spec.get('selinux', []):
            name = Path(te).stem
            lines += ['T=$(mktemp -d)',
                      f'checkmodule -M -m -o "$T/{name}.mod" {q(str(ROOT / te))}',
                      f'semodule_package -o "$T/{name}.pp" -m "$T/{name}.mod"',
                      f'semodule -X 300 -i "$T/{name}.pp"', 'rm -rf "$T"']
        for unit in spec.get('disable', []):
            lines.append(f'systemctl disable --now {q(unit)} 2>/dev/null || true' if unit != 'gdm.service'
                         else f'systemctl disable {q(unit)} 2>/dev/null || true')
        for unit in spec.get('enable', []):
            lines.append(f'systemctl enable {q(unit)}')
        if spec.get('reload_firewall'):
            lines.append('systemctl is-active -q firewalld && firewall-cmd --reload')
        for unit in spec.get('restart', []):
            lines.append(f'systemctl try-restart {q(unit)}')
    lines.append('echo "Cópia dos ficheiros substituídos: $B"')
    script = '\n'.join(lines) + '\n'
    if dry:
        print(script)
        return
    with tempfile.NamedTemporaryFile('w', suffix='.sh', delete=False) as t:
        t.write(script)
    try:
        subprocess.run(['sudo', 'bash', t.name], check=True)
    finally:
        os.unlink(t.name)


def capture(groups, write):
    n = 0
    for state, f, current in diff(groups, privileged=True):
        if state in ('UPDATE', 'ROOT?') and isinstance(current, bytes):
            n += 1
            print('CAPTURE', f['path'])
            if write:
                repo_file(f['path']).write_bytes(current.replace(USER.encode(), b'@USER@') if b'subject.user' in current else current)
        elif state == 'CREATE':
            print('AUSENTE', f['path'], '(não existe no sistema)')
    print(n, 'alterações' + (' escritas; rever git diff.' if write else '; usar --write para guardar.'))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('action', choices=['plan', 'apply', 'capture'])
    p.add_argument('--group', action='append', help='grupo(s) a usar; omissão = grupos default')
    p.add_argument('--write', action='store_true', help='capture: escrever no repositório')
    p.add_argument('--dry-run', action='store_true', help='apply: mostrar o script root sem executar')
    a = p.parse_args()
    groups = selected(a.group)
    if a.action == 'plan':
        plan(groups)
    elif a.action == 'apply':
        apply(groups, a.dry_run)
    else:
        capture(groups, a.write)


if __name__ == '__main__':
    main()
