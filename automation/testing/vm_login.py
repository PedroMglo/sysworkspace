"""Six session files and native display managers in the guarded disposable VM."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import pwd
import re
import stat
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_common as vm
import vm_guest as guest
import vm_graphics as graphics
import vm_session_bootstrap as bootstrap

STATE = Path('/var/lib/sysworkspace-rebuild/login-fixture.json')
DEFAULT = Path('/etc/systemd/system/default.target')
TARGETS = {'/etc/greetd/config.toml': 0o644, '/etc/greetd/dms-hypr.lua': 0o644,
           '/etc/pam.d/greetd': 0o644, '/etc/systemd/system/greetd.service.d/10-dms-hypr.conf': 0o644,
           '/usr/local/sbin/dms-greeter-ensure-config': 0o755, '/usr/local/sbin/restore-gdm': 0o755}
PHASES = ('apply', 'rollback', 'verify', 'reboot', 'poweroff',
          'apply-root', 'rollback-root', 'verify-root', 'interrupt-root')


def policy(system):
    payload = system.transaction(['session'], compile_selinux=False)
    actions = [dict(kind='daemon-reload', group='*', watch=['/etc/systemd/']),
               dict(kind='disable', group='session', unit='gdm.service', now=False),
               dict(kind='enable', group='session', unit='greetd.service')]
    if (payload['groups'] != ['session'] or len(payload['files']) != 6
            or {f['path'] for f in payload['files']} != set(TARGETS) or payload['actions'] != actions
            or any(f['owner'] != 'root:root' or int(f['mode'], 8) != TARGETS[f['path']] for f in payload['files'])):
        raise ValueError('Login VM accepts only the six declared files and exact session actions')
    return payload


def delegate(run_id, phase, expected=0):
    guest.guard(run_id, root_phase=os.geteuid() == 0)
    argv = [sys.executable, '-I', str(Path(__file__)), run_id, phase]
    result = subprocess.run(argv if os.geteuid() == 0 else ['sudo', '-n', *argv],
                            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=1200)
    if result.returncode != expected:
        # Keep the failure reason as well as the bounded native journal tail.
        raise ValueError('Guest login phase failed\n' + result.stdout[-4000:] + result.stderr[-10000:])
    return result.stdout


def prop(unit, name):
    return guest.execute(['systemctl', 'show', '--property=' + name, '--value', unit]).strip()


def daemon(unit):
    if prop(unit, 'ActiveState') != 'active' or prop(unit, 'SubState') != 'running':
        raise ValueError('Expected native display-manager daemon running: ' + unit)
    pid = int(prop(unit, 'MainPID'))
    if pid < 2:
        raise ValueError('Native display-manager PID unavailable')
    return pid


def enabled(unit, wanted):
    state = guest.execute(['systemctl', 'is-enabled', unit], expected=0 if wanted else 1).strip()
    assert state == ('enabled' if wanted else 'disabled'), (unit, state)


def files_check(system, env):
    for path, mode in TARGETS.items():
        target = env.target(path)
        info = target.lstat()
        assert stat.S_ISREG(info.st_mode) and (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) == (0, 0, mode)
        assert target.read_bytes() == system.wanted(path)
        guest.execute(['matchpathcon', '-V', str(target)])


def baseline_check(state, root, env):
    assert {p: root.file_state(env, p) for p in TARGETS} == state['files']
    enabled('gdm.service', True)
    enabled('greetd.service', False)
    assert prop('greetd.service', 'ActiveState') == 'inactive'
    daemon('gdm.service')


def surface_count(monitors, layers, pids):
    """Native Hyprctl schema: positive visible geometry owned by a real qs PID."""
    if not isinstance(monitors, list) or not monitors or not isinstance(layers, dict) or not pids:
        raise ValueError('Native greeter monitor/surface metadata unavailable')
    active = {m['name'] for m in monitors if isinstance(m, dict) and isinstance(m.get('name'), str)
              and type(m.get('width')) is int and m['width'] > 0 and type(m.get('height')) is int and m['height'] > 0
              and m.get('disabled', False) is False}
    surfaces = [v for name, monitor in layers.items() if name in active and isinstance(monitor, dict)
                for level in monitor.get('levels', {}).values() if isinstance(level, list) for v in level
                if isinstance(v, dict) and type(v.get('pid')) is int and v['pid'] in pids
                and all(type(v.get(k)) in (int, float) and v[k] > 0 for k in ('w', 'h', 'alpha'))]
    if not surfaces:
        raise ValueError('No visible native Quickshell greeter surface')
    return len(surfaces)


def config_errors(value):
    # Hyprland 0.56.2 serializes its empty error string as [""]. Do not strip
    # whitespace or discard any actual message; malformed metadata also fails.
    if not isinstance(value, list) or any(not isinstance(v, str) for v in value):
        raise ValueError('Unexpected native compositor error metadata')
    return [v for v in value if v != '']


def frontend(run_id):
    guest.guard(run_id, root_phase=True)  # Before NSS, proc metadata, IPC or processes.
    account = pwd.getpwnam('greeter')
    directory = vm.safe(Path('/run/user') / str(account.pw_uid))
    base = ['/usr/sbin/runuser', '-u', 'greeter', '--', '/usr/bin/env', '-i', 'HOME=' + account.pw_dir,
            'PATH=/usr/bin:/bin', 'LC_ALL=C', 'XDG_RUNTIME_DIR=' + str(directory), '/usr/bin/hyprctl']
    deadline = time.monotonic() + 60
    error = None
    while time.monotonic() < deadline:
        try:
            daemon('greetd.service')
            info = directory.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != account.pw_uid or stat.S_IMODE(info.st_mode) != 0o700:
                raise ValueError('Expected greeter-owned private runtime directory')
            processes = {}
            rows = guest.execute(['ps', '-u', str(account.pw_uid), '-o', 'pid=']).splitlines()
            for row in rows:
                pid = int(row.strip())
                try:
                    processes[pid] = os.readlink(Path('/proc') / str(pid) / 'exe')
                except FileNotFoundError:
                    continue
            # DMS uses exec to become start-hyprland: its Go executable is not
            # expected to remain resident. Verify the compositor and real UI.
            quickshell = {p for p, exe in processes.items() if exe in ('/usr/bin/quickshell', '/usr/bin/qs')}
            instances = json.loads(guest.execute([*base, '-j', 'instances']))
            if (not isinstance(instances, list) or len(instances) != 1
                    or processes.get(instances[0].get('pid')) != '/usr/bin/Hyprland'
                    or not re.fullmatch(r'[A-Za-z0-9_-]{1,200}', instances[0].get('instance', ''))):
                raise ValueError('Expected exactly one live native greeter compositor')
            command = [*base, '-i', instances[0]['instance'], '-j']
            errors = config_errors(json.loads(guest.execute([*command, 'configerrors'])))
            if errors:
                raise ValueError('Native compositor rejected the declared configuration: ' + repr(errors)[:700])
            monitors = json.loads(guest.execute([*command, 'monitors']))
            layers = json.loads(guest.execute([*command, 'layers']))
            count = surface_count(monitors, layers, quickshell)
            return dict(native_greetd_daemon=True, native_hyprland_ipc=True,
                        declared_config_errors=0, native_quickshell_visible_surfaces=count,
                        visual_appearance_or_authentication_tested=False)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            error = str(exc)
            time.sleep(0.5)
    journal = guest.execute(['journalctl', '-b', '-u', 'greetd.service', '--no-pager', '-n', '25'])
    # The PAM session can move children out of the service's cgroup; DMS opens
    # its own native journal stream with this public identifier before exec.
    journal += guest.execute(['journalctl', '-b', '-t', 'dms-greeter/hyprland', '--no-pager', '-n', '50'])
    raise ValueError('Native greeter did not become ready: ' + str(error) + '\n' + journal[-6000:])


def restore_gdm(run_id):
    guest.guard(run_id, root_phase=True)
    guest.execute(['/usr/local/sbin/restore-gdm'])  # Only after the six installed sources were checked.
    enabled('gdm.service', True)
    enabled('greetd.service', False)
    assert prop('greetd.service', 'ActiveState') == 'inactive'
    return daemon('gdm.service')


def restore_default(run_id, state, root, env):
    guest.guard(run_id, root_phase=True)
    guest.execute(['systemctl', 'set-default', state['default_target']])
    if state['default_file']['type'] == 'absent':
        assert DEFAULT.is_symlink() and DEFAULT.readlink().name == state['default_target']
        DEFAULT.unlink()  # Exact test-created selector only; restore original absence.
    assert root.file_state(env, str(DEFAULT)) == state['default_file']
    assert guest.execute(['systemctl', 'get-default']).strip() == state['default_target']


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if not phase.endswith('-root'):
        return json.loads(delegate(run_id, phase + '-root'))
    if guest.execute(['getenforce']).strip() != 'Enforcing':
        raise ValueError('Login proof requires Enforcing')
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import system
    import system_root as root
    payload, env = policy(system), root.Env(out=io.StringIO())
    if phase == 'apply-root':
        if os.path.lexists(STATE):
            raise ValueError('Fresh login fixture required')
        graphics.check(run_id, 'verify-root')
        prerequisites = bootstrap.install(run_id)
        assert not bootstrap.install(run_id)['changed']
        original = root.file_state(env, str(DEFAULT))
        if original['type'] not in ('absent', 'symlink'):
            raise ValueError('Unsupported disposable default.target baseline')
        state = dict(run_id=run_id, phase='applied', boot=guest.boot_id(), default_file=original,
                     default_target=guest.execute(['systemctl', 'get-default']).strip(),
                     files={p: root.file_state(env, p) for p in TARGETS})
        guest.execute(['systemctl', 'disable', '--now', 'greetd.service'])
        guest.execute(['systemctl', 'enable', '--force', '--now', 'gdm.service'])
        before = daemon('gdm.service')
        guest.execute(['systemctl', 'set-default', 'graphical.target'])  # Test-only Cloud precondition, later restored.
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.plan(['session']) == 0
        assert root.apply(env, payload) == 0
        summary = root.last(env)
        assert summary['status'] == 'done' and summary['files_changed'] == 6
        files_check(system, env)
        assert daemon('gdm.service') == before  # Production disable intentionally omits --now.
        assert prop('greetd.service', 'ActiveState') == 'inactive'
        enabled('greetd.service', True)
        enabled('gdm.service', False)
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.apply(['session']) == 0
        assert root.last(env)['dir'] == summary['dir']
        guest.execute(['systemctl', 'stop', 'gdm.service'])
        guest.execute(['systemctl', 'start', 'greetd.service'])
        ready = frontend(run_id)
        state['backup'] = summary['dir']
        vm.write_private(STATE, json.dumps(state))
        return dict(phase='apply', files_applied=6, root_attributes_labels=True, idempotent=True,
                    active_gdm_preserved_during_deployment=True, explicit_consumer_switch=True,
                    frontend=ready, prerequisites=prerequisites, host_configuration_changed=False)
    state = json.loads(vm.safe(STATE).read_text())
    assert state['run_id'] == run_id
    if phase == 'interrupt-root':
        baseline_check(state, root, env)
        with root.locked(env):
            errors, desired = root.preflight(env, payload)
            assert not errors
            transaction = root.begin(env, payload, desired)
            transaction.apply_files(desired)
            original = transaction.do
            def crash(action, restoring=False):
                original(action, restoring)
                if action['kind'] == 'enable' and action['unit'] == 'greetd.service':
                    os._exit(99)  # Alias changed, action running; active GDM deliberately preserved.
            transaction.do = crash
            transaction.apply_actions()
        raise ValueError('Expected controlled session interruption')
    assert state['boot'] != guest.boot_id()
    files_check(system, env)
    ready = frontend(run_id)
    if phase == 'rollback-root':
        assert state['phase'] == 'applied'
        gdm = restore_gdm(run_id)  # While its source still exists, before transaction rollback.
        assert root.rollback(env, state['backup']) == 0
        baseline_check(state, root, env)
        assert daemon('gdm.service') == gdm
        state.update(phase='interrupted', boot=guest.boot_id())
        vm.write_private(STATE, json.dumps(state))
        delegate(run_id, 'interrupt-root', expected=99)
        assert root.last(env)['status'] == 'actions'
        assert daemon('gdm.service') == gdm and prop('greetd.service', 'ActiveState') == 'inactive'
        return dict(phase='rollback', frontend_after_reboot=ready, declared_restore_gdm_helper=True,
                    files_and_activation_restored=True, gdm_preserved_during_rollback=True,
                    interrupted_after_alias_change=True, host_configuration_changed=False)
    assert state['phase'] == 'interrupted'
    with contextlib.redirect_stdout(io.StringIO()):
        assert system.apply(['session']) == 2
    gdm = restore_gdm(run_id)
    assert root.recover(env) == 0
    assert root.last(env)['status'] == 'recovered'
    baseline_check(state, root, env)
    assert daemon('gdm.service') == gdm
    assert root.recover(env) == 0
    restore_default(run_id, state, root, env)
    guest.execute(['systemctl', 'stop', 'gdm.service'])
    recovered = bootstrap.rollback(run_id)
    return dict(phase='verify', frontend_after_interrupted_boot=ready, new_apply_blocked=True,
                declared_restore_gdm_before_recovery=True, files_and_activation_recovered=True,
                recovery_idempotent=True, test_default_target_restored=True, package_recovery=recovered,
                password_yubikey_or_visual_login_proven=False, host_configuration_changed=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=PHASES)
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
