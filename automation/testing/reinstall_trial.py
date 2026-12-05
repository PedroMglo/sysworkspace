#!/usr/bin/env python3
"""Disposable clean-install trial: pinned Fedora 44 Cloud guest with open network.

Unlike fedora_vm.py scenarios, the guest keeps running so the operator can follow
docs/RESTORE.md step by step over SSH. Nothing is installed or changed on the host;
the run directory under local/vm-rebuild/runs holds the overlay, keys and logs.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'automation/testing'))
import fedora_vm as fv  # noqa: E402
import vm_common as vm  # noqa: E402

STATE = ROOT / 'local/reinstall-trial/current.json'


def command(spec, run_id, directory, base, port, graphics):
    argv = vm.qemu_command(spec, run_id, directory, base, port, 'kvm', graphics=graphics)
    # Open user networking (DNF, Flathub) and normal reboots; display only via local VNC.
    argv = [arg.replace('restrict=on,', '') for arg in argv if arg != '-no-reboot']
    if graphics:
        argv = [('vnc=127.0.0.1:41' if arg == 'none' and argv[i - 1] == '-display' else arg)
                for i, arg in enumerate(argv)]
    return argv


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resume', action='store_true', help='boot the current trial overlay again')
    parser.add_argument('--graphics', action='store_true', help='emulated 2D VGA for the greeter/session')
    parser.add_argument('--fetch', action='store_true', help='download the pinned image if missing')
    args = parser.parse_args(argv)
    if os.geteuid() == 0:
        parser.error('Run QEMU as the account without sudo')
    os.umask(0o077)
    spec = dict(vm.environment(), memory_mib=6144, vcpus=4)
    base = vm.verified_base(spec, ROOT / 'local/vm-rebuild/cache', args.fetch)
    if args.resume:
        state = json.loads(STATE.read_text())
        run_id, port, directory = state['run_id'], state['port'], Path(state['directory'])
    else:
        run_id = uuid.uuid4().hex
        directory = vm.safe(ROOT / 'local/vm-rebuild/runs' / run_id)
        directory.mkdir(parents=True, mode=0o700)
        port = fv.free_port()
        fv.credentials_and_seed(directory, run_id, port)
        vm.run(['qemu-img', 'create', '-q', '-f', 'qcow2', '-F', 'qcow2', '-b', str(base),
                str(directory / 'overlay.qcow2'), '80G'])
        STATE.parent.mkdir(mode=0o700, exist_ok=True)
        vm.write_private(STATE, json.dumps({'run_id': run_id, 'port': port, 'directory': str(directory)}))
    serial = (directory / ('serial-graphics.log' if args.graphics else 'serial.log')).open('ab')
    child = subprocess.Popen(command(spec, run_id, directory, base, port, args.graphics),
                             stdin=subprocess.DEVNULL, stdout=serial, stderr=subprocess.STDOUT, cwd=ROOT)
    print(f'run {run_id}; ssh port {port}; pid {child.pid}' + ('; VNC 127.0.0.1:5941' if args.graphics else ''), flush=True)
    fv.wait_ssh(child, directory, port, deadline=300)
    print('SSH ready; guest user fedora; key and known_hosts in ' + str(directory), flush=True)
    child.wait()
    return child.returncode


if __name__ == '__main__':
    raise SystemExit(main())
