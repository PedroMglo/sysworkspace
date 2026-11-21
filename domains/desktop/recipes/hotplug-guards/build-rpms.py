"""Build proposed RPMs inside the disposable recipe image; never install on host."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def digest(path, expected):
    if path.is_symlink() or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError('Build input differs from the reviewed digest: ' + path.name)


def prepare(package, data):
    inputs = Path('/inputs')
    row, build = data['sources'][package], data['build']
    srpm = inputs / row['srpm']['filename']
    for path, expected in ((srpm, row['srpm']['sha256']),
                           (inputs / row['patch'], row['patch_sha256']),
                           (inputs / 'copr-hyprland.asc', build['public_certificate_sha256']),
                           (inputs / 'Hyprland.repo', build['repository_sha256'])):
        digest(path, expected)
    run('rpmkeys', '--import', str(inputs / 'copr-hyprland.asc'))
    signature = subprocess.check_output(['rpmkeys', '--checksig', '--verbose', str(srpm)], text=True)
    expected = 'key fingerprint: ' + row['srpm']['signing_fingerprint'] + ': OK'
    if expected not in signature or 'NOT OK' in signature or 'NOKEY' in signature:
        raise ValueError('Source RPM signature does not match the existing COPR trust')
    identity = subprocess.check_output(['rpm', '-qp', '--qf', '%{NAME} %{VERSION}', str(srpm)], text=True)
    if identity != package + ' ' + row['version']:
        raise ValueError('Unexpected source RPM identity')
    text = (inputs / 'Hyprland.repo').read_text()
    text, count = re.subn(r'^gpgkey=.*$', 'gpgkey=file:///inputs/copr-hyprland.asc', text, flags=re.M)
    if count != 1:
        raise ValueError('Repository key mapping is ambiguous')
    # Preserve native package signatures; reject daily -git alternatives for this candidate.
    (Path('/etc/yum.repos.d') / 'sysworkspace-hyprland-build.repo').write_text(text + '\nexcludepkgs=*-git*\n')
    run('rpm', '-ivh', '--define', '_topdir /build', str(srpm))
    specs = list(Path('/build/SPECS').glob('*.spec'))
    if len(specs) != 1:
        raise ValueError('Expected exactly one source specification')
    spec = specs[0]
    text = spec.read_text()
    text, count = re.subn(r'^Release:.*$', 'Release: ' + row['candidate_release'] + '%{?dist}', text, flags=re.M)
    if count != 1 or '\n%description' not in text:
        raise ValueError('Source specification release/description differs')
    text = text.replace('\n%description', '\nPatch9999: ' + row['patch'] + '\n\n%description', 1)
    if package == 'aquamarine':
        text, count = re.subn(r'^%autosetup$', '%autosetup -p1', text, flags=re.M)
        if count != 1:
            raise ValueError('Unexpected Aquamarine preparation')
    elif '%autopatch -p1' not in text:
        raise ValueError('Unexpected Hyprland preparation')
    # No rpmautospec history is inferred outside the original checkout.
    text = text.replace('%autochangelog', '* Sun Oct 25 2026 Sysworkspace local build <noreply@localhost>\n'
                        '- Proposed null guard; original signed SRPM pinned in source.json.\n')
    spec.write_text(text)
    shutil.copy2(inputs / row['patch'], Path('/build/SOURCES') / row['patch'])
    print('Prepared signed source and candidate specification only; no host installation', flush=True)


def compile_package():
    spec, = Path('/build/SPECS').glob('*.spec')
    env = dict(os.environ, CMAKE_BUILD_PARALLEL_LEVEL='2')
    run('rpmbuild', '-ba', '--define', '_topdir /build', '--define', '_smp_mflags -j2',
        '--define', '_smp_build_ncpus 2', str(spec), env=env)
    output = Path('/out')
    output.mkdir()
    for directory in ('RPMS', 'SRPMS'):
        shutil.copytree(Path('/build') / directory, output / directory)
    with (output / 'build-environment.txt').open('w') as stream:
        run('rpm', '-qa', '--qf', '%{NEVRA}\n', stdout=stream)
    for rpm in output.glob('RPMS/*/*.rpm'):
        with (rpm.with_suffix('.metadata.txt')).open('w') as stream:
            for arguments in (('--qf', '%{NEVRA}\n'), ('--requires',), ('--provides',), ('--scripts',)):
                run('rpm', '-qp', *arguments, str(rpm), stdout=stream)
    (output / 'NOT-INSTALLED.txt').write_text(
        'Unsigned local build candidates. Not installed, signed, published or tested in a live session.\n'
        'RPM build success is not compositor/plugin/hardware acceptance.\n')


def main():
    if (os.environ.get('SYSWORKSPACE_RPM_BUILD') != 'isolated-hotplug-guards'
            or not Path('/run/.containerenv').is_file()):
        raise ValueError('Run only in the disposable recipe image, never directly on the host')
    if len(sys.argv) != 3 or sys.argv[1] not in ('prepare', 'compile') or sys.argv[2] not in ('aquamarine', 'hyprland'):
        raise ValueError('Choose prepare/compile and an exact supported package')
    data = json.loads(Path('/inputs/source.json').read_text())
    if sys.argv[1] == 'prepare':
        prepare(sys.argv[2], data)
    else:
        compile_package()


if __name__ == '__main__':
    main()
