"""Whole declared network deployment in the guarded VM; synthetic traffic only."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_common as vm
import vm_guest as guest
import vm_network_packages as packages
import vm_network_routing as routing
import vm_firewall as zones
import vm_firewall_traffic as traffic

GROUP = 'network'
ROUTING = 'proton-tailscale-routing.service'
COCKPIT = 'cockpit.socket'
RESOLVED = '/etc/systemd/resolved.conf.d/10-no-llmnr.conf'
STATE = Path('/var/lib/sysworkspace-rebuild/network-fixture.json')
NETMAP = Path('/run/netmap')
MAP_SOURCES = ('nft.txt', 'nft-tables.txt', 'wg.txt', 'ss.txt', 'firewalld.txt')
MAP_FILES = {*MAP_SOURCES, *(n + '.err' for n in MAP_SOURCES), 'timestamp', 'status.json'}
TARGETS = {
    '/usr/local/sbin/proton-tailscale-routing': 0o755,
    '/etc/systemd/system/proton-tailscale-routing.service': 0o644,
    '/etc/NetworkManager/dispatcher.d/90-proton-tailscale-routing': 0o755,
    '/etc/dnf/repos.override.d/99-config_manager.repo': 0o644,
    '/etc/firewalld/zones/FedoraWorkstation.xml': 0o644,
    '/etc/firewalld/zones/tailscale.xml': 0o644,
    RESOLVED: 0o644,
    '/etc/systemd/system/cockpit.socket.d/10-localhost.conf': 0o644,
    '/usr/local/sbin/netmap-dump': 0o755,
    '/etc/systemd/system/netmap-dump.service': 0o644,
    '/etc/polkit-1/rules.d/50-netmap-dump.rules': 0o644,
}
OLD_RESOLVED = b'[Resolve]\nLLMNR=yes\n'
PHASES = ('apply', 'rollback', 'verify', 'reboot', 'poweroff',
          'apply-root', 'rollback-root', 'verify-root', 'interrupt-root')


def policy(system):
    payload = system.transaction([GROUP], compile_selinux=False)
    actions = [dict(kind='daemon-reload', group='*', watch=['/etc/systemd/']),
               dict(kind='enable', group=GROUP, unit=ROUTING),
               dict(kind='enable', group=GROUP, unit=COCKPIT),
               dict(kind='firewall-reload', group=GROUP, watch=['/etc/firewalld/']),
               dict(kind='restart', group=GROUP, unit='systemd-resolved.service', watch=['/etc/systemd/resolved.conf.d/'])]
    if (payload['groups'] != [GROUP] or len(payload['files']) != len(TARGETS)
            or {f['path'] for f in payload['files']} != set(TARGETS) or payload['actions'] != actions
            or any(f['owner'] != 'root:root' or int(f['mode'], 8) != TARGETS[f['path']] for f in payload['files'])):
        raise ValueError('Network VM accepts only its eleven declared files and exact actions')
    return payload


def prop(unit, name):
    return guest.execute(['systemctl', 'show', '--property=' + name, '--value', unit]).strip()


def inactive(unit):
    assert guest.execute(['systemctl', 'is-active', unit], expected=3).strip() == 'inactive'


def llmnr():
    return guest.execute(['busctl', 'get-property', 'org.freedesktop.resolve1', '/org/freedesktop/resolve1',
                          'org.freedesktop.resolve1.Manager', 'LLMNR']).strip()


def rules(family):
    return routing.canonical(guest.execute(['ip', family, '-j', 'rule', 'show']))


def files_check(system, env):
    for path, mode in TARGETS.items():
        target = env.target(path)  # Includes the manager's trusted Fedora local-sbin alias contract.
        info = target.lstat()
        assert stat.S_ISREG(info.st_mode) and (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) == (0, 0, mode)
        assert target.read_bytes() == system.wanted(path)
        guest.execute(['matchpathcon', '-V', str(target)])


def absent(env):
    assert not any(os.path.lexists(env.target(path)) for path in TARGETS)


def check_effective(definitions, checks):
    rows = [checks.observe(row, guest.ROOT, guest.execute) for row in definitions]
    assert len(rows) == 7 and all(row['status'] == 'ok' for row in rows), rows
    return [row['id'] for row in definitions]


def stop_new_consumers():
    # enable requests only boot policy. Before removing a NEW active service and
    # its ExecStop helper, the reviewed procedure stops those consumers explicitly.
    guest.execute(['systemctl', 'stop', COCKPIT, ROUTING])
    inactive(COCKPIT)
    inactive(ROUTING)


def netmap_check():
    guest.execute(['systemctl', 'start', 'netmap-dump.service'])
    assert prop('netmap-dump.service', 'Result') == 'success'
    vm.safe(NETMAP)
    info = NETMAP.lstat()
    assert stat.S_ISDIR(info.st_mode) and (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) == (0, 0, 0o755)
    assert {p.name for p in NETMAP.iterdir()} == MAP_FILES
    for name in MAP_FILES:
        p = vm.safe(NETMAP / name)
        info = p.lstat()
        assert stat.S_ISREG(info.st_mode) and (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) == (0, 0, 0o644)
    data = json.loads((NETMAP / 'status.json').read_text())
    assert set(data['sources']) == set(MAP_SOURCES) and all(v['rc'] == 0 for v in data['sources'].values())
    # Do not return/capture rules, process listeners or WireGuard output.
    return dict(native_service_succeeded=True, five_sources_succeeded=True, public_output_attributes=True,
                payloads_copied_to_report=False, polkit_local_active_authorization_proven=False)


def remove_netmap_outputs():
    assert {p.name for p in vm.safe(NETMAP).iterdir()} == MAP_FILES
    for name in MAP_FILES:
        vm.safe(NETMAP / name).unlink()  # Exact synthetic outputs only, no recursive cleanup.
    NETMAP.rmdir()


def baseline_check(state, env):
    absent(env)
    assert zones.zone_state() == state['zones'] and llmnr() == state['llmnr']
    assert rules('-4') == state['rules4'] and rules('-6') == state['rules6']
    assert guest.execute(['systemctl', 'is-enabled', COCKPIT], expected=1).strip() == 'disabled'
    inactive(COCKPIT)
    assert prop(ROUTING, 'LoadState') == 'not-found'


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if not phase.endswith('-root'):
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, phase + '-root']))
    if guest.execute(['getenforce']).strip() != 'Enforcing':
        raise ValueError('Whole network proof requires SELinux Enforcing')
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import system
    import system_root as root
    from workstation_core import network_checks as checks
    payload, env = policy(system), root.Env(out=io.StringIO())
    definitions = checks.definitions(guest.ROOT, dict(files=[f for f in system.MANIFEST['files'] if f['group'] == GROUP]))
    if phase == 'apply-root':
        if any(os.path.lexists(p) for p in (STATE, NETMAP, Path('/run/netmap.old'))):
            raise ValueError('Fresh network fixture state and outputs required')
        absent(env)
        prerequisites = packages.install(run_id)
        guest.execute(['systemctl', 'disable', '--now', COCKPIT])
        guest.execute(['systemctl', 'enable', '--now', 'firewalld.service'])
        guest.execute(['systemctl', 'start', 'systemd-resolved.service'])
        state = dict(run_id=run_id, phase='applied', boot=guest.boot_id(), zones=zones.zone_state(), llmnr=llmnr(),
                     rules4=rules('-4'), rules6=rules('-6'))
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.plan([GROUP]) == 0
        assert root.apply(env, payload) == 0
        summary = root.last(env)
        assert summary['status'] == 'done' and summary['files_changed'] == 11
        files_check(system, env)
        inactive(COCKPIT)
        inactive(ROUTING)  # Native enable changes boot policy, not immediate runtime.
        guest.execute(['systemctl', 'start', ROUTING, COCKPIT])
        verified = check_effective(definitions, checks)
        listeners = guest.execute(['ss', '-H', '-lnt', 'sport = :9090'])
        assert {line.split()[3] for line in listeners.splitlines()} == {'127.0.0.1:9090', '[::1]:9090'}
        before_dispatch = rules('-4')
        for event in ('up', 'dhcp4-change'):
            guest.execute(['/etc/NetworkManager/dispatcher.d/90-proton-tailscale-routing', 'synthetic', event])
        assert rules('-4') == before_dispatch
        export = netmap_check()
        workstation, = [r for r in definitions if r.get('zone') == 'FedoraWorkstation' and r.get('policy_scope') == 'permanent']
        packets = traffic.exercise(run_id, workstation['desired'])
        routes = routing.exercise(run_id)
        check_effective(definitions, checks)
        with contextlib.redirect_stdout(io.StringIO()):
            assert system.apply([GROUP]) == 0
        assert root.last(env)['dir'] == summary['dir']
        state['backup'] = summary['dir']
        vm.write_private(STATE, json.dumps(state))
        return dict(phase='apply', files_applied=11, root_attributes_labels=True, idempotent=True,
            enable_does_not_start=True, effective_checks=verified, kernel_loopback_listeners=True,
            explicit_dispatcher_invocation_idempotent=True, synthetic_firewall_traffic=packets,
            synthetic_routing=routes, netmap=export, prerequisites=prerequisites, selinux_enforcing=True)
    state = json.loads(vm.safe(STATE).read_text())
    assert state['run_id'] == run_id
    if phase == 'interrupt-root':
        absent(env)
        with root.locked(env):
            errors, desired = root.preflight(env, payload)
            assert not errors
            transaction = root.begin(env, payload, desired)
            transaction.apply_files(desired)
            original = transaction.do
            def crash(action, restoring=False):
                original(action, restoring)
                if action['kind'] == 'enable' and action['unit'] == ROUTING:
                    os._exit(99)  # Enable reached disk; record running, other actions pending.
            transaction.do = crash
            transaction.apply_actions()
        raise ValueError('Expected controlled network interruption')
    assert state['boot'] != guest.boot_id()
    files_check(system, env)
    if phase == 'rollback-root':
        assert state['phase'] == 'applied'
        check_effective(definitions, checks)
        assert prop(ROUTING, 'ActiveState') == 'active' and prop(COCKPIT, 'ActiveState') == 'active'
        assert not os.path.lexists(NETMAP)  # /run output is dynamic and must not survive reboot.
        netmap_check()
        remove_netmap_outputs()
        stop_new_consumers()  # Explicit safe removal procedure; not automatic runtime rollback.
        assert root.rollback(env, state['backup']) == 0
        baseline_check(state, env)
        path = env.target(RESOLVED)
        root.make_parents(env, path.parent)
        root.put_file(env, RESOLVED, OLD_RESOLVED, 0o600, 0, 0)
        assert root.apply(env, payload) == 0
        inactive(COCKPIT)
        inactive(ROUTING)
        assert root.rollback(env) == 0
        assert path.read_bytes() == OLD_RESOLVED and stat.S_IMODE(path.stat().st_mode) == 0o600
        path.unlink()  # The exact synthetic original just checked.
        guest.execute(['systemctl', 'try-restart', 'systemd-resolved.service'])
        baseline_check(state, env)
        guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'interrupt-root'], expected=99)
        assert root.last(env)['status'] == 'actions'
        state.update(phase='interrupted', boot=guest.boot_id())
        vm.write_private(STATE, json.dumps(state))
        return dict(phase='rollback', reboot_consumers_and_checks=True, explicit_consumer_stop_before_removal=True,
            baseline_restored=True, original_file_mode_restored=True, inactive_consumers_preserved=True,
            interrupted_after_enable_before_remaining_actions=True, selinux_enforcing=True)
    assert phase == 'verify-root' and state['phase'] == 'interrupted'
    assert prop(ROUTING, 'ActiveState') == 'active'
    inactive(COCKPIT)  # Its enable action was still pending at the interruption.
    for row in definitions:
        if row['verifier'] != 'socket':
            assert checks.observe(row, guest.ROOT, guest.execute)['status'] == 'ok'
    with contextlib.redirect_stdout(io.StringIO()):
        assert system.apply([GROUP]) == 2
    stop_new_consumers()
    assert root.recover(env) == 0
    assert root.last(env)['status'] == 'recovered'
    baseline_check(state, env)
    transaction = root.Transaction.load(env, env.p(root.last(env)['dir']))
    assert all(a.get('reapplied_after_boot') for a in transaction.j['actions'] if a['kind'] in ('firewall-reload', 'restart'))
    assert not os.path.lexists(NETMAP)
    guest.execute(['systemctl', 'disable', '--now', 'firewalld.service'])
    guest.execute(['systemctl', 'stop', 'polkit.service'])
    recovered = packages.rollback(run_id)
    return dict(phase='verify', new_apply_blocked=True, recovery_after_reboot=True,
        boot_consumed_pending_firewall_and_resolver_refreshed=True, explicit_consumer_stop_before_removal=True,
        baseline_restored=True, synthetic_netmap_outputs_removed=True, prerequisite_recovery=recovered,
        selinux_enforcing=True, host_configuration_changed=False, real_vpn_kill_switch_or_polkit_session_proven=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=PHASES)
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
