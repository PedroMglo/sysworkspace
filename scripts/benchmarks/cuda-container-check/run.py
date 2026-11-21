#!/usr/bin/env python3
"""Check CUDA on this SM89 Fedora host and in disposable rootless Podman storage."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

SOURCES = Path(__file__).resolve().parent
GPU = 'nvidia.com/gpu=0'
BOOLS = {'container_use_devices': 0, 'container_use_xserver_devices': 0,
         'container_use_dri_devices': 1}


def selinux_state():
    files = Path('/sys/fs/selinux')
    return {'enforcing': int((files / 'enforce').read_text()),
            'booleans': {b: int((files / 'booleans' / b).read_text().split()[0]) for b in BOOLS}}


def run(argv, env=None):
    result = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                            env=env, timeout=35, check=False)
    return {'exit': result.returncode, 'output': (result.stdout + result.stderr).strip()[-2400:]}


def make_image(work, toolkit):
    root = work / 'rootfs'
    for name in ('usr/lib64', 'usr/sbin', 'etc/ld.so.conf.d', 'dev', 'proc', 'sys', 'run', 'tmp'):
        (root / name).mkdir(parents=True, exist_ok=True)
    (root / 'lib64').symlink_to('usr/lib64')
    (root / 'sbin').symlink_to('usr/sbin')
    (root / 'tmp').chmod(0o1777)
    for name in ('ld-linux-x86-64.so.2', 'libc.so.6', 'libm.so.6', 'libpthread.so.0', 'librt.so.1', 'libdl.so.2'):
        shutil.copy2(Path('/usr/lib64') / name, root / 'usr/lib64' / name)
    shutil.copy2('/usr/sbin/ldconfig', root / 'usr/sbin/ldconfig')
    (root / 'etc/ld.so.conf').write_text('include /etc/ld.so.conf.d/*.conf\n')
    (root / 'etc/os-release').write_text('ID=fedora\nVERSION_ID=44\n')
    common = ['gcc', '-Wall', '-Wextra', '-Werror', '-O2']
    subprocess.run(common + ['-std=c11', '-I' + str(toolkit / 'include'), SOURCES / 'check.c',
                             '-lcuda', '-o', root / 'check'], check=True)
    subprocess.run(common + ['-std=gnu11', SOURCES / 'nodes.c', '-o', root / 'nodes'], check=True)
    subprocess.run([toolkit / 'bin/ptxas', '-arch=sm_89', SOURCES / 'increment.ptx',
                    '-o', root / 'increment.cubin'], check=True)
    image_tar = work / 'image.tar'
    def owned_by_container_root(info):
        info.uid = info.gid = 0
        info.uname = info.gname = 'root'
        return info

    with tarfile.open(image_tar, 'w') as archive:
        archive.add(root, arcname='.', filter=owned_by_container_root)
    return root, image_tar


def check(work, runbase, toolkit, candidate):
    root, archive = make_image(work, toolkit)
    results = {'host': run([root / 'check', root / 'increment.cubin']),
               'host_nodes': run([root / 'nodes'])}
    if results['host']['exit']:
        return results
    env = dict(os.environ, XDG_RUNTIME_DIR=str(runbase), TMPDIR=str(work))
    store = work / 'store'
    base = ['podman', '--root', str(store), '--runroot', str(runbase / 'runroot'),
            '--tmpdir', str(runbase / 'libpod'), '--storage-driver', 'vfs',
            '--cgroup-manager', 'cgroupfs', '--events-backend', 'none']
    image_id = None
    try:
        imp = run(base + ['import', '-q', str(archive)], env)
        if imp['exit'] or not re.fullmatch(r'(?:sha256:)?[a-f0-9]{64}', imp['output']):
            raise RuntimeError('Scratch import failed: ' + imp['output'])
        image_id = imp['output']
        opts = ['run', '--rm', '--timeout', '10', '--pull', 'never', '--network', 'none',
                '--cgroups', 'disabled', '--cap-drop', 'all', '--security-opt', 'no-new-privileges',
                '--pids-limit', '48', '--log-driver', 'none', '--env', 'CUDA_CACHE_DISABLE=1']

        def container(name, directories, devices, argv):
            cid = runbase / (name + '.cid')
            results[name] = run(base + directories + opts + ['--cidfile', str(cid)] + devices + [image_id] + argv, env)

        container('control', [], [], ['/usr/sbin/ldconfig', '--version'])
        if results['control']['exit']:
            return results
        gpu = ['--device', GPU]
        for name, directory in [('default', []), ('runtime', ['--cdi-spec-dir', '/run/cdi']),
                                ('static', ['--cdi-spec-dir', '/etc/cdi'])]:
            if name != 'static':
                container(name + '_nodes', directory, gpu, ['/nodes'])
            container(name, directory, gpu, ['/check', '/increment.cubin'])
        if candidate:
            label = ['--security-opt', 'label=type:px13_cuda.process']
            chosen = gpu + label
            container('candidate_without_device', [], label, ['/nodes'])
            container('candidate_nodes', ['--cdi-spec-dir', '/run/cdi'], chosen, ['/nodes'])
            container('candidate', ['--cdi-spec-dir', '/run/cdi'], chosen, ['/check', '/increment.cubin'])
        return results
    finally:
        for cid in runbase.glob('*.cid'):
            identifier = cid.read_text().strip()
            if re.fullmatch(r'[a-f0-9]{64}', identifier):
                run(base + ['rm', '--force', '--ignore', identifier], env)
        if image_id:
            run(base + ['rmi', image_id], env)
        if store.exists():
            # Files owned by subordinate user IDs must be removed in the owner's user namespace.
            result = run(base + ['unshare', '/usr/bin/rm', '-rf', '--', str(store)], env)
            if result['exit']:
                raise RuntimeError('Temporary store cleanup failed: ' + result['output'])


def domain_and_mcs(nodes, domain):
    return ('process_type=' + domain in nodes.splitlines() and
            bool(re.search(r'^process_range=s0:c\d+(?:[,.]c\d+)*$', nodes, re.MULTILINE)))


def check_opt_in(results):
    if not {'candidate', 'candidate_nodes', 'candidate_without_device', 'default_nodes',
            'runtime_nodes', 'runtime', 'default'} <= results.keys():
        return False
    cases = {}
    for name in ('default', 'runtime', 'candidate'):
        nodes = results[name + '_nodes']['output']
        success = name == 'candidate'
        domain = 'px13_cuda.process' if success else 'container_t'
        errno = 0 if success else 13
        cases[name] = (domain_and_mcs(nodes, domain) and
                       all(re.search(rf'^node=/dev/{device} stat_errno={errno} .* open_rdwr_errno={errno}$',
                                     nodes, re.MULTILINE)
                           for device in ('nvidiactl', 'nvidia0', 'nvidia-uvm', 'nvidia-modeset')))
        if success:
            cases[name] &= results[name]['exit'] == 0 and 'checked=1024 errors=0' in results[name]['output']
        else:
            cases[name] &= results[name]['exit'] == 1 and 'CUDA_ERROR_NO_DEVICE (100)' in results[name]['output']
    omitted = results['candidate_without_device']['output']
    cases['opt_in_without_device'] = (domain_and_mcs(omitted, 'px13_cuda.process') and
                                      'node=/dev/nvidia0 stat_errno=2' in omitted)
    return all(cases.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--toolkit', type=Path, default=Path('/usr/local/cuda'))
    parser.add_argument('--opt-in', action='store_true',
                        help='also test the separately reviewed and installed px13_cuda.process policy')
    args = parser.parse_args()
    if os.geteuid() == 0 or 'XDG_RUNTIME_DIR' not in os.environ:
        parser.error('Run from an unprivileged local Fedora session')
    if Path('/sys/class/power_supply/AC0/online').read_text().strip() != '1':
        parser.error('This PX13 check requires AC power')
    before = selinux_state()
    if before != {'enforcing': 1, 'booleans': BOOLS}:
        parser.error('Expected Enforcing and the reviewed device booleans')
    with tempfile.TemporaryDirectory(prefix='px13-cuda-') as work, tempfile.TemporaryDirectory(
            prefix='px13-cuda-', dir=os.environ['XDG_RUNTIME_DIR']) as runbase:
        results = check(Path(work), Path(runbase), args.toolkit, args.opt_in)
    results['selinux_before'] = before
    results['selinux_after'] = selinux_state()
    cleaned = not Path(work).exists() and not Path(runbase).exists()
    results['scratch_removed'] = cleaned
    if args.opt_in:
        success = check_opt_in(results)
    else:
        success = ('default' in results and results['default']['exit'] == 0 and
                   'checked=1024 errors=0' in results['default']['output'])
    results['passed'] = success and cleaned and results['selinux_after'] == before
    print(json.dumps(results, indent=2).replace(work, '<tmp>').replace(runbase, '<run>'))
    return 0 if results['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
