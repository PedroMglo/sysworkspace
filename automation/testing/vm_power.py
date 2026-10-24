"""Native SELinux module and tuned recovery in a disposable guest, without GPU."""
import argparse
import base64
import contextlib
import io
import json
import os
from pathlib import Path
import re
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_common as vm
import vm_guest as guest
import vm_power_packages as packages

GROUP = 'power'
TARGET = Path('/etc/modprobe.d/nvidia-s0ix.conf')
TE = 'domains/hardware/selinux/local-powerprofiles.te'
NAME = 'local-powerprofiles'
UNIT = 'tuned.service'
MARK = Path('/var/lib/fedora-hyprland/selinux') / (NAME + '.sha256')
STATE = Path('/var/lib/sysworkspace-rebuild/power-fixture.json')
OLD = STATE.parent / 'power-fixture-old'
PHASES = ('apply', 'rollback', 'recover', 'verify', 'reboot', 'poweroff',
          'apply-root', 'rollback-root', 'recover-root', 'verify-root',
          'module-interrupt-root', 'actions-interrupt-root')


def policy(system, compile_selinux=False):
    payload = system.transaction([GROUP], compile_selinux=False)
    actions = [dict(kind='daemon-reload', group='*', watch=['/etc/systemd/']),
               dict(kind='selinux', group=GROUP, name=NAME, te=TE, te_sha256=system.te_sha(TE)),
               dict(kind='disable', group=GROUP, unit=UNIT, now=True)]
    if (payload['groups'] != [GROUP] or len(payload['files']) != 1
            or payload['files'][0]['path'] != str(TARGET)
            or payload['files'][0]['owner'] != 'root:root' or int(payload['files'][0]['mode'], 8) != 0o644
            or payload['actions'] != actions):
        raise ValueError('Power VM accepts only its declared file, SELinux policy and tuned disable')
    if compile_selinux:
        payload['actions'][1]['pp_b64'] = system.compile_te(TE)
    return payload


def module_state(env):
    text = env.check(['semodule', '--list-modules=full', '--checksum']).stdout
    lines = [line for line in text.splitlines() if len(line.split()) >= 2 and line.split()[1] == NAME]
    if not lines:
        return None
    if len(lines) != 1 or lines[0].split()[0] != '300':
        raise ValueError('Unexpected power fixture module priority or duplicate name')
    hashes = re.findall(r'\b[0-9a-f]{64}\b', lines[0])
    if len(hashes) != 1:
        raise ValueError('Native module checksum is unavailable or ambiguous')
    return hashes[0]


def service_state(enabled, active):
    state = guest.execute(['systemctl', 'is-enabled', UNIT], expected=0 if enabled else 1).strip()
    if state != ('enabled' if enabled else 'disabled'):
        raise ValueError('Guest tuned enablement differs')
    state = guest.execute(['systemctl', 'is-active', UNIT], expected=0 if active else 3).strip()
    if state != ('active' if active else 'inactive'):
        raise ValueError('Guest tuned runtime state differs')


def verify_file(system):
    vm.safe(TARGET)
    info = TARGET.lstat()
    if (not stat.S_ISREG(info.st_mode) or (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) != (0, 0, 0o644)
            or TARGET.read_bytes() != system.wanted(str(TARGET))):
        raise ValueError('Guest NVIDIA option file differs')
    guest.execute(['matchpathcon', '-V', str(TARGET)])


def baseline(env):
    if module_state(env) is not None or os.path.lexists(MARK) or os.path.lexists(TARGET):
        raise ValueError('Expected the power group initial absence')
    service_state(True, True)


def older_module(system, env):
    raw = vm.safe(guest.ROOT / TE).read_bytes()
    version = b'module local-powerprofiles 1.0;'
    rule = b'allow powerprofiles_t passwd_file_t:file { read open getattr };'
    if raw.count(version) != 1 or raw.count(rule) != 1:
        raise ValueError('Older module fixture requires the reviewed literal policy subset')
    raw = raw.replace(version, b'module local-powerprofiles 0.9;').replace(
        rule, b'allow powerprofiles_t passwd_file_t:file { getattr };')
    OLD.mkdir(mode=0o700)
    vm.write_private(OLD / (NAME + '.te'), raw.decode('utf-8'))
    pp = base64.b64decode(system.compile_te(str(OLD / (NAME + '.te'))), validate=True)
    path = OLD / (NAME + '.pp')
    path.write_bytes(pp)
    path.chmod(0o600)
    env.check(['semodule', '-X', '300', '-i', str(path)])
    return module_state(env)


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))  # Before paths, packages or policy compilation.
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if not phase.endswith('-root'):
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, phase + '-root']))
    if guest.execute(['getenforce']).strip() != 'Enforcing':
        raise ValueError('Power proof requires SELinux Enforcing')
    if os.path.lexists('/sys/module/nvidia') or os.path.lexists('/dev/nvidiactl'):
        raise ValueError('Power fixture requires a guest without an NVIDIA driver/device')
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import system
    import system_root as root
    env = root.Env(out=io.StringIO())
    payload = policy(system, compile_selinux=True)
    if phase == 'apply-root':
        if any(os.path.lexists(p) for p in (STATE, TARGET, MARK, OLD)) or module_state(env) is not None:
            raise ValueError('Fresh power fixture paths and module state required')
        prerequisites = packages.install(run_id)
        guest.execute(['systemctl', 'enable', '--now', UNIT])
        baseline(env)
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.plan([GROUP]) == 0
        assert root.apply(env, payload) == 0
        summary = root.last(env)
        assert summary['status'] == 'done' and summary['actions_done'] == ['selinux ' + NAME, 'disable ' + UNIT]
        verify_file(system)
        service_state(False, False)
        installed = module_state(env)
        assert installed and MARK.read_text().strip() == system.te_sha(TE)
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.apply([GROUP]) == 0
        assert root.last(env)['dir'] == summary['dir']
        vm.write_private(STATE, json.dumps(dict(run_id=run_id, phase='applied', boot=guest.boot_id(),
            backup=summary['dir'], installed_checksum=installed)))
        return dict(phase='apply', native_module_installed=True, real_tuned_stopped_and_disabled=True,
            native_file_attributes_and_labels=True, idempotent=True, selinux_enforcing=True, prerequisites=prerequisites)
    state = json.loads(vm.safe(STATE).read_text())
    assert state['run_id'] == run_id
    if phase in ('module-interrupt-root', 'actions-interrupt-root'):
        baseline(env)
        with root.locked(env):
            errors, desired = root.preflight(env, payload)
            assert not errors
            transaction = root.begin(env, payload, desired)
            transaction.apply_files(desired)
            if phase == 'module-interrupt-root':
                original = transaction.do
                def interrupt_after_module(action, restoring=False):
                    original(action, restoring)
                    if action['kind'] == 'selinux':
                        assert module_state(env) is not None and MARK.exists()
                        os._exit(99)  # The saved action remains running with its original before state.
                transaction.do = interrupt_after_module
            transaction.apply_actions()
            assert phase == 'actions-interrupt-root' and transaction.j['status'] == 'actions'
            service_state(False, False)
            os._exit(99)
    assert state['boot'] != guest.boot_id()
    if phase == 'rollback-root':
        assert state['phase'] == 'applied' and module_state(env) == state['installed_checksum']
        verify_file(system)
        service_state(False, False)
        assert root.rollback(env, state['backup']) == 0
        baseline(env)
        previous = older_module(system, env)
        assert previous and previous != state['installed_checksum'] and not MARK.exists()
        assert root.apply(env, payload) == 0
        summary = root.last(env)
        journal = json.loads((env.p(summary['dir']) / 'journal.json').read_text())
        saved = next(a for a in journal['actions'] if a['kind'] == 'selinux')['before']
        assert saved['installed'] is True and saved['extract'] and saved['sha256'] is None
        assert module_state(env) == state['installed_checksum']
        assert root.rollback(env, summary['dir']) == 0
        assert module_state(env) == previous and not MARK.exists() and not TARGET.exists()
        service_state(True, True)
        env.check(['semodule', '-X', '300', '-r', NAME])  # Only the checksum-confirmed older fixture.
        baseline(env)
        guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'module-interrupt-root'], expected=99)
        assert root.last(env)['status'] == 'actions' and module_state(env) == state['installed_checksum']
        service_state(True, True)
        state.update(phase='module-interrupted', boot=guest.boot_id())
        vm.write_private(STATE, json.dumps(state))
        return dict(phase='rollback', reboot_persistence=True, creation_rollback=True,
            previous_native_module_extracted_and_restored=True, checksum_restored=True,
            real_tuned_reenabled_and_started=True, interrupted_after_module=True, selinux_enforcing=True)
    if phase == 'recover-root':
        assert state['phase'] == 'module-interrupted'
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.apply([GROUP]) == 2
        assert root.recover(env) == 0
        baseline(env)
        guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'actions-interrupt-root'], expected=99)
        assert root.last(env)['status'] == 'actions' and module_state(env) == state['installed_checksum']
        service_state(False, False)
        state.update(phase='actions-interrupted', boot=guest.boot_id())
        vm.write_private(STATE, json.dumps(state))
        return dict(phase='recover', running_module_action_recovered_after_reboot=True,
            pending_tuned_action_not_applied=True, interrupted_after_tuned_disable=True, selinux_enforcing=True)
    assert phase == 'verify-root' and state['phase'] == 'actions-interrupted'
    service_state(False, False)
    with contextlib.redirect_stdout(io.StringIO()):
        assert system.apply([GROUP]) == 2
    assert root.recover(env) == 0
    baseline(env)
    guest.execute(['systemctl', 'disable', '--now', UNIT])
    for suffix in ('.te', '.pp'):
        vm.safe(OLD / (NAME + suffix)).unlink()
    OLD.rmdir()
    recovery = packages.rollback(run_id)
    return dict(phase='verify', done_stateful_actions_recovered_after_reboot=True,
        real_tuned_restored_after_disabled_boot=True, prerequisite_recovery=recovery,
        native_module_and_file_removed=True, selinux_enforcing=True, native_host_changed=False,
        actual_nvidia_suspend_or_host_power_effects_proven=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=PHASES)
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
