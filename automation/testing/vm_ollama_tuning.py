"""Closed tuning/restart proof, delegated to the existing system manager in VM."""
import base64
from pathlib import Path
import re
import shlex

GROUP = 'ollama'
TARGET = Path('/etc/systemd/system/ollama.service.d/override.conf')
KEYS = {'OLLAMA_KEEP_ALIVE', 'OLLAMA_FLASH_ATTENTION', 'OLLAMA_KV_CACHE_TYPE', 'OLLAMA_NUM_PARALLEL'}


def preferences(raw):
    """Only this reviewed literal subset; never parse arbitrary application state."""
    if not isinstance(raw, bytes) or len(raw) > 16384:
        raise ValueError('Unsupported tuning fixture source')
    values = {}
    for line in raw.decode('ascii').splitlines():
        line = line.strip()
        if not line or line.startswith('#') or line == '[Service]':
            continue
        if not line.startswith('Environment='):
            raise ValueError('Unsupported tuning fixture directive')
        entries = shlex.split(line[len('Environment='):])
        if not entries:
            raise ValueError('Tuning fixture cannot reset the service environment')
        for entry in entries:
            key, separator, value = entry.partition('=')
            if (not separator or key not in KEYS or key in values
                    or not re.fullmatch(r'[A-Za-z0-9_.+-]{1,64}', value)):
                raise ValueError('Unsupported or duplicate tuning fixture preference')
            values[key] = value
    if set(values) != KEYS:
        raise ValueError('Tuning fixture requires the complete reviewed preference subset')
    return values


def policy(system):
    payload = system.transaction([GROUP], compile_selinux=False)
    if (payload['groups'] != [GROUP] or len(payload['files']) != 1
            or payload['files'][0]['path'] != str(TARGET)
            or payload['files'][0]['owner'] != 'root:root'
            or int(payload['files'][0]['mode'], 8) != 0o644
            or payload['actions'] != [dict(kind='daemon-reload', group='*', watch=['/etc/systemd/']),
                dict(kind='restart', group=GROUP, unit='ollama.service',
                     watch=['/etc/systemd/system/ollama.service.d/'])]):
        raise ValueError('Tuning VM accepts only its existing drop-in and watched restart')
    expected = preferences(base64.b64decode(payload['files'][0]['content_b64'], validate=True))
    return payload, expected


def selected_environment(text):
    if not isinstance(text, str) or len(text.encode()) > 65536:
        raise ValueError('Unsupported guest service environment metadata')
    values = {}
    for entry in shlex.split(text):
        key, separator, value = entry.partition('=')
        if key in KEYS:
            if not separator or key in values:
                raise ValueError('Ambiguous guest tuning environment')
            values[key] = value
    return values


def environment(service):
    # The fresh guest owns all inputs. Export only the four public source keys;
    # no native workstation unit, proc environ or arbitrary environment capture.
    text = service.guest.execute(['systemctl', 'show', service.UNIT, '--value', '--property=Environment'])
    return selected_environment(text)


def invocation(service):
    value = service.guest.execute(['systemctl', 'show', service.UNIT, '--value', '--property=InvocationID']).strip()
    if not re.fullmatch('[0-9a-f]{32}', value) or value == '0' * 32:
        raise ValueError('Expected an active native guest service invocation')
    return value


def exercise(service, run_id, version, operation, before, after):
    """Keep isolation across the manager's real try-restart and its recovery."""
    service.guest.guard(run_id, root_phase=True)  # Before any service action/read.
    pid = service.start_private()
    try:
        service.wait_api(run_id, version, pid)
        if environment(service) != before:
            raise ValueError('Guest tuning environment differs before the native transaction')
        original = invocation(service)
        result = operation()
        if result != 0:
            raise ValueError('Guest tuning native transaction/recovery failed')
        pid = service.private_pid()
        service.wait_api(run_id, version, pid)
        if invocation(service) == original:
            raise ValueError('Native watched restart did not create a new service invocation')
        if environment(service) != after:
            raise ValueError('Guest tuning environment differs after the native transaction')
        return dict(native_restart=True, invocation_changed=True, selected_environment_matches=True,
                    empty_private_api=True)
    finally:
        service.stop_private()


def exercise_inactive(service, run_id, root, env, payload):
    """A real try-restart must also preserve an inactive unit, in either direction."""
    service.guest.guard(run_id, root_phase=True)
    service.prepare_private()  # Isolation is loaded even if the control unexpectedly starts it.
    try:
        service.guest.execute(['systemctl', 'daemon-reload'])
        def inactive():
            value = service.guest.execute(['systemctl', 'is-active', service.UNIT], expected=3).strip()
            if value != 'inactive':
                raise ValueError('Expected an inactive guest service')
        inactive()
        if root.apply(env, payload) != 0:
            raise ValueError('Inactive guest tuning apply failed')
        backup = root.last(env)['dir']
        inactive()
        if root.rollback(env, backup) != 0:
            raise ValueError('Inactive guest tuning rollback failed')
        inactive()
        return True
    finally:
        service.stop_private()
