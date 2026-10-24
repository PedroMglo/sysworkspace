"""Guest-only public EFI mode switches; no keys, BootOrder or host NVRAM access."""
import argparse
import json
import os
from pathlib import Path
import platform
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_common as vm
import vm_guest as guest

EFI = Path('/sys/firmware/efi/efivars')
LOCKDOWN = Path('/sys/kernel/security/lockdown')
GUID = '8be4df61-93ca-11d2-aa0d-00e098032b8c'
PHASES = ('apply', 'verify', 'apply-root', 'verify-root', 'reboot', 'poweroff')


def decode_switch(value):
    if len(value) != 5 or int.from_bytes(value[:4], 'little') not in (6, 7) or value[4] not in (0, 1):
        raise ValueError('Unsupported public EFI boolean or variable attributes')
    return bool(value[4])


def read_switch(name):
    if name not in ('SecureBoot', 'SetupMode'):
        raise ValueError('Only two public EFI mode switches are allowed')
    path = vm.safe(EFI / (name + '-' + GUID))
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_size > 16:
            raise ValueError('Unexpected EFI mode file type or size')
        return decode_switch(os.read(descriptor, 16))
    finally:
        os.close(descriptor)


def observe():
    secure, setup = read_switch('SecureBoot'), read_switch('SetupMode')
    path = vm.safe(LOCKDOWN)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        raw = os.read(descriptor, 129)
    finally:
        os.close(descriptor)
    tokens = raw.decode('ascii').strip().split()
    options = [t[1:-1] if t.startswith('[') and t.endswith(']') else t for t in tokens]
    selected = [t[1:-1] for t in tokens if t.startswith('[') and t.endswith(']')]
    if (len(raw) > 128 or options != ['none', 'integrity', 'confidentiality'] or len(selected) != 1
            or not secure or setup or selected[0] not in ('integrity', 'confidentiality')):
        raise ValueError('Guest Secure Boot/SetupMode/kernel lockdown do not confirm the expected mode')
    if guest.execute(['getenforce']).strip() != 'Enforcing':
        raise ValueError('Guest must retain SELinux Enforcing')
    return dict(uefi=True, secure_boot=True, setup_mode=False, lockdown=selected[0], selinux='Enforcing')


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if phase in ('apply', 'verify'):
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, phase + '-root']))
    result = observe()
    if phase == 'apply-root':
        if guest.STATE.exists():
            raise ValueError('A fresh UEFI overlay is required')
        guest.save(dict(scenario='uefi-boot', run_id=run_id, boot=guest.boot_id(),
                        kernel=platform.release(), observed=result))
        guest.execute(['sync', '-f', str(guest.STATE)])
    else:
        state = json.loads(guest.STATE.read_text())
        assert state['scenario'] == 'uefi-boot' and state['run_id'] == run_id
        assert state['boot'] != guest.boot_id() and state['kernel'] == platform.release()
        assert state['observed'] == result
    return dict(phase=phase.removesuffix('-root'), **result,
                only_public_mode_switches_read=True, keys_or_boot_order_read=False,
                boot_configuration_mutated=False, kernel=platform.release())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=PHASES)
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
