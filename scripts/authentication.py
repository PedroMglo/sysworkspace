#!/usr/bin/env python3
"""Read-only guard for the station's alternative U2F/password PAM policy.

authselect check validates generation, not access. This guard checks the selected
features, both rendered stacks, owned inputs and public service delegation. It
never calls pam_authenticate, reads enrollments/shadow or selects a profile.
"""
import argparse
import json
from pathlib import Path
import subprocess

import system_root

PROFILE = 'custom/vfoc-yubikey'
FEATURES = ('with-silent-lastlog', 'with-mdns4', 'with-fingerprint',
            'with-pam-u2f')


def rows(text, kind):
    return [' '.join(line.split()) for line in text.splitlines()
            if line.strip() and not line.lstrip().startswith('#')
            and line.split()[0].lstrip('-') == kind]


def render_contract(password, system):
    """Fail closed on unknown auth controls, ordering, bypass or required U2F."""
    for text in (password, system):
        auth = rows(text, 'auth')
        expected = ['auth required pam_env.so',
                    'auth required pam_faildelay.so delay=2000000',
                    'auth sufficient pam_u2f.so cue',
                    'auth sufficient pam_unix.so nullok',
                    'auth required pam_deny.so']
        # The supported profile has optional features; preserve their ordering.
        if 'auth sufficient pam_unix.so' in auth:
            expected[3] = 'auth sufficient pam_unix.so'
        if 'auth required pam_faillock.so preauth silent' in auth:
            expected.insert(2, 'auth required pam_faillock.so preauth silent')
            expected.insert(-1, 'auth required pam_faillock.so authfail')
        if 'auth sufficient pam_fprintd.so' in auth:
            expected.insert(expected.index('auth sufficient pam_u2f.so cue'), 'auth sufficient pam_fprintd.so')
        if 'auth sufficient pam_systemd_home.so' in auth:
            expected.insert(expected.index('auth required pam_deny.so'), 'auth sufficient pam_systemd_home.so')
            # homed must precede authfail, when both are enabled.
            if 'auth required pam_faillock.so authfail' in expected:
                expected.remove('auth sufficient pam_systemd_home.so')
                expected.insert(expected.index('auth required pam_faillock.so authfail'), 'auth sufficient pam_systemd_home.so')
        if 'auth optional pam_gnome_keyring.so only_if=login auto_start' in auth:
            expected.insert(-1, 'auth optional pam_gnome_keyring.so only_if=login auto_start')
        account = rows(text, 'account')
        allowed_account = ['account required pam_access.so', 'account required pam_faillock.so',
                           'account sufficient pam_systemd_home.so', 'account required pam_unix.so']
        if (auth != expected or not account or account[-1] != allowed_account[-1]
                or account != [line for line in allowed_account if line in account]
                or any('{' in line or '}' in line for line in auth + account)):
            raise ValueError('Generated PAM controls differ from independent U2F/password policy')


def command(argv):
    return subprocess.run(argv, check=True, capture_output=True, text=True, timeout=30).stdout.strip()


def preview(features=FEATURES):
    if 'with-pam-u2f' not in features or 'with-pam-u2f-2fa' in features:
        raise ValueError('Alternative policy requires with-pam-u2f and forbids with-pam-u2f-2fa')
    supported = command(['authselect', 'list-features', PROFILE]).splitlines()
    if set(features) - set(supported):
        raise ValueError('Unsupported authselect features: ' + ', '.join(sorted(set(features) - set(supported))))
    rendered = [command(['authselect', 'test', PROFILE, '--' + name, *features])
                for name in ('password-auth', 'system-auth')]
    render_contract(*rendered)
    return rendered


def service_auth(service, root=Path('/'), seen=()):
    """Follow only public PAM auth includes, with bounded/cycle-checked paths."""
    if not service or '/' in service or service in seen or len(seen) >= 12:
        raise ValueError('Unsupported PAM include graph')
    paths = [root / folder / service for folder in ('etc/pam.d', 'usr/lib/pam.d')]
    path = next((path for path in paths if path.exists()), None)
    if path is None:
        raise ValueError('Missing PAM service: ' + service)
    result = []
    for line in rows(path.read_text(), 'auth'):
        tokens = line.split()
        if len(tokens) == 3 and tokens[1] in ('include', 'substack'):
            result.extend(service_auth(tokens[2], root, (*seen, service)))
        else:
            result.append(line)
    return result


def audit():
    command(['authselect', 'check'])
    selected = command(['authselect', 'current', '--raw']).split()
    if not selected or selected[0] != PROFILE:
        raise ValueError('Unexpected selected authselect profile')
    preview(selected[1:])
    origin = system_root.u2f_origin(Path(system_root.U2F_CONFIG).read_bytes())
    inputs = []
    for name in ('password-auth', 'system-auth'):
        path = Path(system_root.AUTH_PROFILE) / name
        if path.is_symlink() or not path.is_file():
            raise ValueError('PAM input must be an owned regular copy: ' + str(path))
        system_root.authentication_template(path.read_bytes())
        inputs.append(str(path))
    services = {}
    for name in ('greetd', 'login', 'sudo', 'polkit-1'):
        auth = service_auth(name)
        if ('auth sufficient pam_u2f.so cue' not in auth
                or not any(line in auth for line in ('auth sufficient pam_unix.so', 'auth sufficient pam_unix.so nullok'))
                or any('pam_u2f.so' in line and line != 'auth sufficient pam_u2f.so cue' for line in auth)):
            raise ValueError('Service does not delegate to the alternative policy: ' + name)
        services[name] = auth
    return dict(profile=selected[0], features=selected[1:], inputs=inputs, u2f_origin=origin,
                service_auth=services, credential_or_hardware_tested=False,
                sudo_override='sudoers may select sudo-yubikey; audit separately with visudo')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview', action='store_true', help='Check native candidate rendering; do not activate')
    args = parser.parse_args()
    try:
        result = dict(preview_valid=bool(preview()), activated=False) if args.preview else audit()
    except (OSError, ValueError, system_root.StepError, subprocess.SubprocessError) as exc:
        parser.exit(1, 'Authentication guard failed: ' + str(exc) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
