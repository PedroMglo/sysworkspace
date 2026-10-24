"""Probe emulated graphics/VT prerequisites in the disposable guest, no desktop yet."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_guest as guest

PHASES = ('verify', 'verify-root', 'reboot', 'poweroff')


def verify_card(card):
    device = (card / 'device').resolve(strict=True)
    driver = (device / 'driver').resolve().name
    pci = device if (device / 'vendor').is_file() else device.parent
    bound = driver == 'virtio_gpu' or (driver == 'virtio-pci' and any(
        (child / 'driver').resolve().name == 'virtio_gpu' for child in device.glob('virtio[0-9]*')))
    if (not bound or (pci / 'vendor').read_text().strip() != '0x1af4'
            or (pci / 'device').read_text().strip() != '0x1050'
            or not (pci / 'class').read_text().strip().startswith('0x03')):
        raise ValueError('Expected a bound emulated virtio display device: ' + card.name + '/' + driver)


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if phase == 'verify':
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, 'verify-root']))
    if guest.execute(['getenforce']).strip() != 'Enforcing':
        raise ValueError('Emulated graphics proof requires SELinux Enforcing')
    guest.execute(['modprobe', 'virtio_gpu'])  # Guest only, after DMI/identity/root/release guards.
    guest.execute(['udevadm', 'settle', '--timeout=10'])
    cards = list(Path('/sys/class/drm').glob('card[0-9]*'))
    cards = [p for p in cards if p.name[4:].isdigit()]
    if not cards:
        raise ValueError('No guest DRM cards found')
    for card in cards:
        verify_card(card)
        if not (Path('/dev/dri') / card.name).is_char_device():
            raise ValueError('Guest graphics device node is unavailable')
    if not Path('/dev/tty1').is_char_device():
        raise ValueError('Guest has no virtual terminal for the native greeter')
    names = [(p / 'name').read_text().strip() for p in Path('/sys/class/input').glob('input[0-9]*')]
    if not all(any(wanted in name for name in names) for wanted in ('Virtio Keyboard', 'Virtio Mouse')):
        raise ValueError('Expected emulated keyboard and mouse devices')
    return dict(phase='verify', emulated_virtio_gpu=True, virtual_terminal=True,
        emulated_keyboard_and_mouse=True, selinux_enforcing=True, physical_passthrough=False,
        host_graphics_or_input_shared=False, desktop_frontend_or_authentication_proven=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=PHASES)
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
