#!/usr/bin/env python3
"""Rebuild the one-line local fix; never replace system libraries or restart Hyprland."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--apply', action='store_true')
    p.add_argument('--jobs', type=int, default=2)
    p.add_argument('--output-dir', type=Path, help='Build elsewhere for validation; the session launcher will not use it')
    a = p.parse_args()
    manifest = json.loads((ROOT / 'manifests/aquamarine.json').read_text())
    for name, checksum in manifest['original_sha256'].items():
        if not Path(name).is_file() or sha(name) != checksum:
            raise SystemExit('System differs from tested ABI; do not apply this patch blindly: ' + name)
    asset = next(v for v in json.loads((ROOT / 'manifests/assets.json').read_text()) if v['path'] == manifest['source'])
    archive = ROOT / manifest['source']
    if sha(archive) != asset['sha256']:
        raise SystemExit('Source archive checksum mismatch')
    print('Exact system hashes match. Source archive verified.')
    default_target = Path.home() / '.local/lib/hyprland-aquamarine-0.15.1'
    target = a.output_dir.absolute() if a.output_dir else default_target
    if not a.apply:
        print('Would build the patched source, patch a COPY of /usr/bin/Hyprland and install into', target)
        print('First install build dependencies: python3 scripts/packages.py --build-deps --locked --apply')
        return
    if a.jobs < 1:
        p.error('--jobs must be positive')
    missing = [tool for tool in ('cmake', 'ninja', 'patch', 'patchelf') if not shutil.which(tool)]
    if missing:
        p.error('Missing build tools: ' + ', '.join(missing) + '; install --build-deps first')
    if target.exists():
        raise SystemExit('Target already exists; preserve/remove that local build deliberately before rebuilding: ' + str(target))
    cache = Path.home() / '.cache/fedora-hyprland'
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='aquamarine-', dir=cache) as temp:
        work = Path(temp)
        with tarfile.open(archive) as tar:
            tar.extractall(work, filter='data')
        scanner_asset = next(v for v in json.loads((ROOT / 'manifests/assets.json').read_text())
                             if v['path'].endswith('hyprwayland-scanner-0.4.6.tar.gz'))
        scanner_archive = ROOT / scanner_asset['path']
        if sha(scanner_archive) != scanner_asset['sha256']:
            raise SystemExit('Scanner source checksum mismatch')
        with tarfile.open(scanner_archive) as tar:
            tar.extractall(work, filter='data')
        prefix = work / 'scanner-prefix'
        scanner_build = work / 'scanner-build'
        sp.run(['cmake', '-S', str(work / 'hyprwayland-scanner-0.4.6'), '-B', str(scanner_build),
                '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release', '-DCMAKE_INSTALL_PREFIX=' + str(prefix)], check=True)
        sp.run(['cmake', '--build', str(scanner_build), '--parallel', str(a.jobs)], check=True)
        sp.run(['cmake', '--install', str(scanner_build)], check=True)
        env = dict(os.environ, PATH=str(prefix / 'bin') + ':' + os.environ['PATH'])
        source = work / 'aquamarine-0.15.1'
        sp.run(['patch', '-p1', '--batch', '-i', str(ROOT / 'patches/aquamarine-null-connector.patch')], cwd=source, check=True)
        build = work / 'build'
        sp.run(['cmake', '-S', str(source), '-B', str(build), '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release',
                '-DBUILD_TESTING=OFF', '-DCMAKE_PREFIX_PATH=' + str(prefix)], env=env, check=True)
        sp.run(['cmake', '--build', str(build), '--target', 'aquamarine', '--parallel', str(a.jobs)], env=env, check=True)
        stage = work / 'install'
        stage.mkdir()
        shutil.copy2(build / 'libaquamarine.so.0.15.1', stage / 'libaquamarine.so.14')
        shutil.copy2('/usr/bin/Hyprland', stage / 'Hyprland')
        sp.run(['patchelf', '--remove-rpath', str(stage / 'libaquamarine.so.14')], check=True)
        # Absolute NEEDED points at the private library; no global LD_* variables.
        sp.run(['patchelf', '--replace-needed', 'libaquamarine.so.14', str(target / 'libaquamarine.so.14'), str(stage / 'Hyprland')], check=True)
        output = dict(manifest)
        output.update(binary=str(target / 'Hyprland'), library=str(target / 'libaquamarine.so.14'))
        (stage / 'manifest.json').write_text(json.dumps(output, indent=2) + '\n')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(stage, target)
    print('Installed local guarded build:', target)
    if target == default_target:
        print('No running compositor changed. The existing launcher selects this build on the next login.')
    else:
        print('Validation output only; the session launcher is unchanged and does not use this directory.')


if __name__ == '__main__':
    main()
