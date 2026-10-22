"""Reconstruct only two declared zones, with real firewalld in the disposable VM."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_common as vm
import vm_firewall_packages as packages
import vm_firewall_traffic as traffic
import vm_guest as guest

TARGETS = ('/etc/firewalld/zones/FedoraWorkstation.xml', '/etc/firewalld/zones/tailscale.xml')
STATE = Path('/var/lib/sysworkspace-rebuild/firewall-state.json')


def policy(system):
    original = system.transaction(['network'], compile_selinux=False)
    files = [row for row in original['files'] if row['path'] in TARGETS]
    action = dict(kind='firewall-reload', group='network', watch=['/etc/firewalld/'])
    if (tuple(row['path'] for row in files) != TARGETS or original['actions'].count(action) != 1
            or any(row['group'] != 'network' or row['owner'] != 'root:root'
                   or int(row['mode'], 8) != 0o644 for row in files)):
        raise ValueError('Firewall VM accepts only the two reviewed zones and their reload')
    return dict(original, files=files, actions=[action])


def save(state):
    vm.write_private(STATE, json.dumps(state, indent=2) + '\n')


def zone_state():
    """Public defaults of this fresh guest, never host configuration or workloads."""
    result = {}
    for scope in ('runtime', 'permanent'):
        args = ['firewall-cmd', *(['--permanent'] if scope == 'permanent' else [])]
        result[scope] = dict(zones=sorted(guest.execute([*args, '--get-zones']).split()),
            workstation=guest.execute([*args, '--zone=FedoraWorkstation', '--list-all']))
    return result


def roots(run_id, phase):
    guest.guard(run_id, root_phase=True)
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import system
    import system_root as sr
    from workstation_core import network_checks
    payload = policy(system)
    entries = [row for row in system.MANIFEST['files'] if row['path'] in TARGETS]
    definitions = network_checks.definitions(guest.ROOT, dict(files=entries))
    env = sr.Env(out=io.StringIO())
    def consistent():
        rows = [network_checks.observe(row, guest.ROOT, guest.execute) for row in definitions]
        assert len(rows) == 4 and all(row['status'] == 'ok' for row in rows), rows
    def files_match():
        return all(Path(path).read_bytes() == system.wanted(path) for path in TARGETS)
    if phase == 'interrupt-root':
        assert all(not os.path.lexists(path) for path in TARGETS)
        with sr.locked(env):
            previous = sr.last(env)
            assert previous is None or previous['status'] in sr.FINAL
            errors, wanted = sr.preflight(env, payload)
            assert not errors
            transaction = sr.begin(env, payload, wanted)
            checkpoint = transaction.save
            def interrupt(status=None):
                checkpoint(status)
                done = [row['path'] for row in transaction.j['files'] if row['status'] == 'done']
                if done:
                    assert done == [TARGETS[0]]
                    print(json.dumps(dict(written=1, pending=1, reload_executed=False)), flush=True)
                    os._exit(99)
            transaction.save = interrupt
            transaction.apply_files(wanted)
        raise ValueError('Expected partial zone publication interruption')
    if phase == 'apply-root':
        if STATE.exists() or any(os.path.lexists(path) for path in TARGETS):
            raise ValueError('Fresh firewall overlay and absent zone overrides required')
        before_tables = json.loads(guest.execute(['nft', '-j', 'list', 'tables']))['nftables']
        if any('table' in row for row in before_tables):
            raise ValueError('Firewall fixture requires an initially empty guest nftables table set')
        bundle = packages.install(run_id)
        assert not packages.install(run_id)['changed']
        guest.execute(['systemctl', 'enable', '--now', 'firewalld.service'])
        original = zone_state()
        assert 'tailscale' not in original['permanent']['zones']
        assert sr.apply(env, payload) == 0
        first = sr.last(env)
        assert first['status'] == 'done' and first['files_changed'] == 2
        assert files_match()
        for path in TARGETS:
            guest.execute(['matchpathcon', '-V', path])
        consistent()
        assert json.loads(guest.execute(['nft', '-j', 'list', 'table', 'inet', 'firewalld']))['nftables']
        workstation, = [row for row in definitions if row['zone'] == 'FedoraWorkstation'
                         and row['policy_scope'] == 'permanent']
        packets = traffic.exercise(run_id, workstation['desired'])
        consistent()
        assert sr.apply(env, payload) == 0
        second = sr.last(env)
        assert second['files_changed'] == 0 and second['actions_done'] == []
        save(dict(run_id=run_id, phase='applied', boot=guest.boot_id(), backup=first['dir'], original=original))
        return dict(phase='apply', files_applied=2, native_zone_preflight=True,
            permanent_and_runtime_checks=True, nftables_compiled=True, idempotent=True,
            selinux_labels_valid=True, prerequisite_packages=bundle,
            firewalld_version=guest.execute(['firewall-cmd', '--version']).strip(), synthetic_traffic=packets)
    vm.safe(STATE)
    state = json.loads(STATE.read_text())
    assert state['run_id'] == run_id and state['boot'] != guest.boot_id()
    if phase == 'rollback-root':
        assert state['phase'] == 'applied' and files_match()
        consistent()
        assert sr.rollback(env, state['backup']) == 0
        assert all(not os.path.lexists(path) for path in TARGETS)
        assert zone_state() == state['original']
        partial = json.loads(guest.execute(['/usr/bin/python3', '-I', str(Path(__file__)),
                            run_id, 'interrupt-root'], expected=99))
        assert partial == dict(written=1, pending=1, reload_executed=False)
        assert sr.last(env)['status'] == 'files'
        state.update(phase='interrupted', boot=guest.boot_id())
        save(state)
        return dict(phase='rollback', declared_zones_survived_reboot=True,
                    original_files_and_loaded_zones_restored=True,
                    interrupted_after_first_zone_before_reload=True)
    assert phase == 'verify-root' and state['phase'] == 'interrupted'
    assert Path(TARGETS[0]).read_bytes() == system.wanted(TARGETS[0])
    assert not os.path.lexists(TARGETS[1])
    # A boot has consumed a file whose reload action was still pending.
    first_zone, = [row for row in definitions if row['zone'] == 'FedoraWorkstation'
                   and row['policy_scope'] == 'runtime']
    assert network_checks.observe(first_zone, guest.ROOT, guest.execute)['status'] == 'ok'
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            sr.apply(env, payload)
        except sr.StepError as error:
            assert 'interrompida' in str(error)
        else:
            raise ValueError('Pending firewall transaction did not block new application')
    assert sr.recover(env) == 0
    final = sr.last(env)
    assert final['status'] == 'recovered' and all(not os.path.lexists(path) for path in TARGETS)
    transaction = sr.Transaction.load(env, env.p(final['dir']))
    assert transaction.j['actions'][0]['reapplied_after_boot']
    assert zone_state() == state['original']
    guest.execute(['systemctl', 'disable', '--now', 'firewalld.service'])
    assert not any('table' in row for row in json.loads(guest.execute(['nft', '-j', 'list', 'tables']))['nftables'])
    recovered = packages.rollback(run_id)
    assert packages.rollback(run_id)['original_package_inventory_restored']
    state.update(phase='verified', boot=guest.boot_id())
    save(state)
    return dict(phase='verify', selinux=guest.execute(['getenforce']).strip(),
                incomplete_work_blocked_apply=True, partial_zone_consumed_by_reboot=True,
                pending_reload_reapplied_by_recover=True, original_runtime_and_files_restored=True,
                original_empty_nftables_restored=True, package_recovery=recovered,
                native_host_firewall_vpn_dns_or_workloads_changed=False)


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if phase.endswith('-root'):
        return roots(run_id, phase)
    return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)),
                                    run_id, phase + '-root']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=('apply', 'rollback', 'verify', 'apply-root', 'rollback-root',
                                        'verify-root', 'interrupt-root', 'reboot', 'poweroff'))
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
