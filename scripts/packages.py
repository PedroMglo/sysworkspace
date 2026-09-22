#!/usr/bin/env python3
"""Print a Fedora package plan; execute only with --apply. No removals requested."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import shlex
import subprocess
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--apply', action='store_true')
    p.add_argument('--locked', action='store_true', help='Require the captured package versions; fail if unavailable')
    p.add_argument('--optional', action='store_true', help='Also install work apps, Proton and OpenLogi (no account data)')
    p.add_argument('--build-deps', action='store_true', help='Include Aquamarine build dependencies')
    a = p.parse_args()
    manifest = json.loads((ROOT / 'manifests/packages.json').read_text())
    if a.apply:
        osinfo = platform.freedesktop_os_release()
        if osinfo.get('ID') != 'fedora' or osinfo.get('VERSION_ID') != '44' or platform.machine() != 'x86_64':
            p.error('This package manifest targets Fedora 44 x86_64; review it for another platform')
    names = manifest['core'] + (manifest['optional'] if a.optional else [])
    versions = {v['name']: v['evra'] for v in manifest['installed'] if v['evra'].endswith(('.x86_64', '.noarch'))}
    specs = [name + '-' + versions[name] if a.locked and name in versions else name
             for name in names if name != 'openlogi']
    if a.build_deps:
        specs += manifest['build']
    repos = sorted((ROOT / 'packages/repos').glob('*.repo'))
    if a.optional:
        repos += sorted((ROOT / 'packages/optional-repos').glob('*.repo'))
    commands = [['sudo', 'install', '-m', '0644', str(f), '/etc/pki/rpm-gpg/' + f.name]
                for f in sorted((ROOT / 'packages/keys').glob('*'))]
    commands += [['sudo', 'install', '-m', '0644', str(f), '/etc/yum.repos.d/' + f.name] for f in repos]
    local_rpms = []
    for asset in json.loads((ROOT / 'manifests/assets.json').read_text()):
        if asset['kind'] == 'public-key':
            if hashlib.sha256((ROOT / asset['path']).read_bytes()).hexdigest() != asset['sha256']:
                raise SystemExit('Public key checksum mismatch: ' + asset['path'])
        if asset['kind'] == 'rpm':
            f = ROOT / asset['path']
            if hashlib.sha256(f.read_bytes()).hexdigest() != asset['sha256']:
                raise SystemExit('Asset checksum mismatch: ' + str(f))
            local_rpms.append(str(f))
        elif asset['kind'] == 'remote-rpm' and a.optional:
            f = Path.home() / '.cache/fedora-hyprland' / asset['path']
            print('FETCH + SHA256', asset['upstream'], asset['sha256'])
            if a.apply:
                f.parent.mkdir(parents=True, exist_ok=True)
                if not f.exists() or hashlib.sha256(f.read_bytes()).hexdigest() != asset['sha256']:
                    temp = f.with_suffix('.download')
                    urllib.request.urlretrieve(asset['upstream'], temp)
                    if hashlib.sha256(temp.read_bytes()).hexdigest() != asset['sha256']:
                        temp.unlink()
                        raise SystemExit('Downloaded asset checksum mismatch')
                    temp.replace(f)
            local_rpms.append(str(f))
    # The original system excludes Terra's Proton packages: mixing providers
    # previously left the VPN client without its native platform library.
    provider_options = ['--setopt=terra.excludepkgs=proton-vpn-*,python3-proton-*'] if a.optional else []
    commands.append(['sudo', 'dnf', 'install', *provider_options, *sorted(set(specs)), *local_rpms])
    for cmd in commands:
        print(shlex.join(cmd), flush=True)
        if a.apply:
            if cmd[1] == 'install':
                existing = Path(cmd[-1])
                source = Path(cmd[-2])
                if existing.exists():
                    if existing.read_bytes() == source.read_bytes():
                        continue
                    raise SystemExit('Existing repository differs; review/preserve it before replacing: ' + str(existing))
            subprocess.run(cmd, check=True)
    if not a.apply:
        print('Preview only. --apply runs these commands; DNF still presents its transaction confirmation.')


if __name__ == '__main__':
    main()
