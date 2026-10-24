#!/usr/bin/env python3
"""Plan or exercise reboot/application/rollback in a disposable, isolated Fedora VM."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import select
import signal
import socket
import subprocess
import tarfile
import tempfile
import time
import uuid

from fedora_rebuild import export_index
import vm_common as vm
import vm_runtime
import vm_auth_packages
import vm_bootloader_packages
import vm_firewall_packages
import vm_firmware

ROOT = vm.ROOT
SCENARIOS = {
    'bootloader-recovery': ('vm_bootloader.py', 'Four UEFI guest boots; five missing inputs repaired with three signed, pinned, already-installed shim/GRUB RPMs, native syntax checks, content/attribute rollback and recovery after native transaction completion; no host boot, native NVRAM, physical enrollment or offline rescue-media proof'),
    'uefi-boot': ('vm_uefi.py', 'Two guest boots with pinned public OVMF vendor inputs, private pflash copies, SMM protection, SecureBoot/SetupMode and kernel lockdown checks; no native EFI variables, keys, firmware, bootloader installation or host boot changes'),
    'initramfs': ('vm_initramfs.py', 'Four guest boots; native dracut rebuilds only the current conventional initramfs, lsinitrd verifies a synthetic hook, runtime consumption is confirmed after reboot, original inode/attributes and later edits are protected, interrupted publication is recovered; no host boot, firmware, Secure Boot, driver or production boot manager changes'),
    'firewall-zones': ('vm_firewall.py', 'Two declared zones only; signed offline prerequisites, native firewalld/nftables and synthetic IPv4/IPv6 veth traffic in the disposable guest, three boots, rollback and recovery of a partial write consumed by reboot; no workstation network, actual VPN, kill switch, DNS or workloads'),
    'package-repositories': ('vm_repositories.py', 'Declared repository/key bootstrap only; three guest boots, root ownership and SELinux, idempotence, rollback and interrupted exclusive-publication recovery with an identical independent file; no DNF, key import or service actions'),
    'accounts': ('vm_accounts.py', 'Three guest boots; synthetic locked account only, native identity reconstruction, numeric ownership/ACL/subid retention, collision refusal and recovery after process interruption; no workstation accounts, credentials, login or workload migration'),
    'authentication': ('vm_authentication.py', 'Three guest boots; signed offline PAM prerequisites and pamtester, synthetic PAM password accept/reject and missing-enrollment refusal before/after reboot, native authselect selection/backup restoration, four opt-in files, SELinux enforcing, idempotence, interrupted file recovery and account/package baseline restoration; no token enrollment, full login or host authentication change'),
    'boot-arguments': ('vm_boot.py', 'Four guest boots; grubby changes one synthetic argument in the current default BLS entry, preserves other inputs, tests rollback/foreign argument preservation and recovery after interruption; no host boot, firmware, drivers or Secure Boot changes'),
    'storage-mounts': ('vm_storage.py', 'Synthetic Btrfs image inside the guest only; fstab parser, persistent loop mount, three boots, data retention, rollback conflict and interrupted recovery; no host disks, native fstab adoption or full storage recovery proof'),
    'home-metadata': ('vm_home_metadata.py', 'Selected disposable guest HOME in SELinux enforcing; default/custom contexts, ACLs, user xattrs, metadata conflicts and two forced power cuts; no workstation apply'),
    'network-routing': ('vm_network_routing.py', 'Real routing helper in a dummy-only network namespace of the disposable guest; IPv4 route decisions, concurrent idempotence, conflict detection/removal and explicit external kill-switch dependency; no actual VPN, DNS or firewall proof'),
    'home-recovery': ('vm_home_recovery.py', 'Synthetic HOME only; two verified forced guest power cuts, durable apply/rollback recovery, preservation of an identical independent pending file and reviewed legacy recovery'),
    'journald': ('vm_guest.py', 'Portable HOME and journald only; three boots, two reboots, real journal/rollback'),
    'performance': ('vm_performance.py', 'Declared performance group only; numeric sysctl values, three boots, rollback and interrupted recovery'),
    'peripheral-rules': ('vm_peripherals.py', 'Three declared udev files only; parser/labels, three boots, partial-write recovery and preservation of an independent pending file; no device trigger'),
}
CUT_SCENARIOS = ('home-recovery', 'home-metadata')
UEFI_SCENARIOS = ('uefi-boot', 'bootloader-recovery')
SCENARIO_PACKAGES = {'authentication': vm_auth_packages, 'firewall-zones': vm_firewall_packages,
                     'bootloader-recovery': vm_bootloader_packages}
SCENARIO_PHASES = {'network-routing': ('verify',),
                   'uefi-boot': ('apply', 'verify'),
                   'bootloader-recovery': ('apply', 'rollback', 'recover', 'verify'),
                   'initramfs': ('apply', 'rollback', 'recover', 'verify'),
                   'boot-arguments': ('apply', 'rollback', 'recover', 'verify')}


def hard_power_cut(child, run_id, start):
    if child.poll() is not None or vm.process_stamp(child.pid, run_id, start) is None:
        raise ValueError('Forced guest power cut requires the live verified child identity')
    child.kill()
    child.wait(timeout=20)
    if child.returncode != -signal.SIGKILL:
        raise ValueError('Expected forced QEMU termination was not confirmed')


def stop(child):
    if child is not None and child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=20)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=5)


def free_port():
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        return listener.getsockname()[1]


def launch_stamp(child, run_id):
    """Require complete /proc identity after launch; cleanup keeps its strict check."""
    deadline = time.monotonic() + 2
    problem = 'QEMU process identity unavailable after launch'
    while time.monotonic() < deadline:
        if child.poll() is not None:
            raise ValueError('QEMU exited before its launch identity was verified')
        try:
            stamp = vm.process_stamp(child.pid, run_id)
            if stamp is not None:
                return stamp
        except (OSError, ValueError) as error:
            problem = str(error)
        time.sleep(0.02)
    raise ValueError(problem)


def archive_sources(destination, archive):
    def regular(info):
        if not info.isdir() and not info.isfile():
            raise ValueError('VM export accepts only regular Git sources')
        info.uid = info.gid = 0
        info.uname = info.gname = ''
        return info
    with tarfile.open(archive, 'w') as stream:
        stream.add(destination, arcname='.', filter=regular)


def credentials_and_seed(directory, run_id, port):
    for name in ('client-key', 'host-key'):
        vm.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', 'sysworkspace-disposable',
                '-f', str(directory / name)])
    public = (directory / 'client-key.pub').read_text().strip()
    host_public = (directory / 'host-key.pub').read_text().strip()
    config = vm.seed_config(run_id, public, (directory / 'host-key').read_text(), host_public)
    seed = directory / 'seed'
    seed.mkdir(mode=0o700)
    vm.write_private(seed / 'user-data', '#cloud-config\n' + json.dumps(config))
    vm.write_private(seed / 'meta-data', json.dumps({'instance-id': run_id}))
    vm.write_private(directory / 'known-hosts', '[127.0.0.1]:' + str(port) + ' ' + host_public + '\n')
    vm.run(['genisoimage', '-quiet', '-output', str(directory / 'seed.iso'), '-volid', 'CIDATA',
            '-joliet', '-rock', str(seed / 'user-data'), str(seed / 'meta-data')])


def wait_ssh(child, directory, port, deadline=240):
    started = time.monotonic()
    while time.monotonic() - started < deadline:
        if (directory / 'cancelled').exists():
            raise KeyboardInterrupt()
        if child.poll() is not None:
            raise ValueError('QEMU exited before SSH; inspect the private serial log')
        result = subprocess.run(vm.ssh_command(directory, port, ['true']), stdin=subprocess.DEVNULL,
            capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            return
        time.sleep(2)
    raise ValueError('Guest boot/SSH deadline exceeded; inspect the private serial log')


def remote(directory, port, argv, stdin=None, timeout=300):
    result = subprocess.run(vm.ssh_command(directory, port, argv),
        stdin=stdin if stdin is not None else subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        vm.write_private(directory / 'last-ssh-error.log', result.stdout + result.stderr)
        raise ValueError('Guest command failed; inspect last-ssh-error.log in the private run directory')
    return result.stdout


def cleanup_run(run_id):
    if not re.fullmatch('[a-f0-9]{32}', run_id):
        raise ValueError('Invalid VM cleanup identity')
    directory = vm.safe(ROOT / 'local/vm-rebuild/runs' / run_id)
    source = vm.safe(directory / 'report.json')
    info = source.stat()
    if info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('Cleanup requires this account\'s private VM report')
    report = json.loads(source.read_text())
    if report.get('run_id') != run_id:
        raise ValueError('VM report identity differs from its directory')
    vm.write_private(directory / 'cancelled', dt.datetime.now(dt.timezone.utc).isoformat())
    pid, start = report.get('qemu_pid'), report.get('qemu_start')
    active = vm.process_stamp(pid, run_id, start) if pid else None
    if active:
        descriptor = None
        try:
            descriptor = os.pidfd_open(pid)
            # Revalidate after opening; pidfd signals cannot hit a recycled PID.
            if vm.process_stamp(pid, run_id, start):
                poller = select.poll()
                poller.register(descriptor, select.POLLIN)
                signal.pidfd_send_signal(descriptor, signal.SIGTERM)
                if not poller.poll(5000):
                    signal.pidfd_send_signal(descriptor, signal.SIGKILL)
                    if not poller.poll(5000):
                        raise ValueError('VM termination not confirmed; preserve the run for inspection')
        except ProcessLookupError:
            pass
        finally:
            if descriptor is not None:
                os.close(descriptor)
    result = dict(run_id=run_id, status='stopped' if active else 'already-stopped',
                  completed_at=dt.datetime.now(dt.timezone.utc).isoformat())
    vm.write_private(directory / 'cleanup.json', json.dumps(result, indent=2))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--fetch', action='store_true', help='With --run, fetch pinned public image/checksum if absent')
    parser.add_argument('--accel', choices=('kvm', 'tcg'), default='kvm')
    parser.add_argument('--scenario', choices=SCENARIOS, default='journald')
    parser.add_argument('--cleanup', metavar='RUN_ID', help='Plan cleanup; --run stops only the verified QEMU of this run')
    args = parser.parse_args(argv)
    phases = SCENARIO_PHASES.get(args.scenario, ('apply', 'rollback', 'verify'))
    spec = vm.environment()
    if not args.run:
        print(json.dumps(dict(execute=False, image=spec['name'], sha256=spec['sha256'], accelerator=args.accel,
            memory_mib=spec['memory_mib'], vcpus=spec['vcpus'], fetch=args.fetch,
            cleanup=args.cleanup,
            scenario=args.scenario, scope=SCENARIOS[args.scenario][1],
            runtime_packages=vm_runtime.packages(ROOT),
            firmware_inputs=vm_firmware.specification(ROOT) if args.scenario in UEFI_SCENARIOS else None,
            scenario_package_artifacts=SCENARIO_PACKAGES[args.scenario].packages(ROOT) if args.scenario in SCENARIO_PACKAGES else [],
            power_cuts=2 if args.scenario in CUT_SCENARIOS else 0,
            boots=len(phases),
            isolation='New overlay; restricted user networking; loopback SSH with fresh, pinned keys; no host shares or physical disks'), indent=2))
        return 0
    if os.geteuid() == 0:
        parser.error('Run QEMU as the account without sudo')
    if args.cleanup:
        print(json.dumps(cleanup_run(args.cleanup), indent=2))
        return 0
    if args.accel == 'kvm' and not os.access('/dev/kvm', os.R_OK | os.W_OK):
        parser.error('KVM unavailable to this account; use --accel tcg or review access separately')
    run_id = uuid.uuid4().hex
    directory = vm.safe(ROOT / 'local/vm-rebuild/runs' / run_id)
    directory.mkdir(parents=True, mode=0o700)
    report = dict(schema=1, run_id=run_id, passed=False, host_configuration_changed=False,
                  scenario=args.scenario,
                  started_at=dt.datetime.now(dt.timezone.utc).isoformat(), controller_pid=os.getpid(),
                  phases=[], directory=str(directory))
    child = None
    serial = None
    previous_umask = os.umask(0o077)
    handlers = {sig: signal.getsignal(sig) for sig in (signal.SIGINT, signal.SIGTERM)}
    def interrupted(signum, frame):
        raise KeyboardInterrupt()
    def save():
        vm.write_private(directory / 'report.json', json.dumps(report, indent=2))
    try:
        for sig in handlers:
            signal.signal(sig, interrupted)
        with tempfile.TemporaryDirectory(prefix='sysworkspace-vm-export-') as temporary:
            report['source_tree'] = export_index(ROOT, Path(temporary))
            report['head'] = vm.run(['git', 'rev-parse', 'HEAD']).strip()
            base = vm.verified_base(spec, ROOT / 'local/vm-rebuild/cache', args.fetch)
            report['base_sha256'] = spec['sha256']
            runtime = vm_runtime.prepare(ROOT, ROOT / 'local/vm-rebuild/cache', args.fetch)
            report['runtime_package_artifacts'] = [value for value, _ in runtime]
            package_scope = SCENARIO_PACKAGES.get(args.scenario)
            prerequisites = (package_scope.prepare(ROOT, ROOT / 'local/vm-rebuild/cache', args.fetch)
                             if package_scope else [])
            if prerequisites:
                report['scenario_package_artifacts'] = [value for value, _ in prerequisites]
            port = free_port()
            credentials_and_seed(directory, run_id, port)
            vm.run(['qemu-img', 'create', '-f', 'qcow2', '-F', 'qcow2', '-b', str(base), str(directory / 'overlay.qcow2')])
            archive = directory / 'sources.tar'
            archive_sources(Path(temporary), archive)
            command = vm.qemu_command(spec, run_id, directory, base, port, args.accel)
            firmware = vm_firmware.prepare(ROOT, ROOT / 'local/vm-rebuild/cache', directory) if args.scenario in UEFI_SCENARIOS else None
            if firmware:
                command = vm_firmware.configure(command, firmware)
                report['firmware_inputs'] = firmware
            guest_program = ['python3', '-I', spec['guest_repository'] + '/automation/testing/' + SCENARIOS[args.scenario][0], run_id]
            for boot, phase in enumerate(phases, 1):
                report.update(stage=phase, boot=boot)
                if (directory / 'cancelled').exists():
                    raise KeyboardInterrupt()
                serial = (directory / ('serial-' + str(boot) + '.log')).open('wb')
                child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=serial,
                                         stderr=subprocess.STDOUT, start_new_session=True, cwd=ROOT)
                report['qemu_pid'] = child.pid
                report['qemu_start'] = launch_stamp(child, run_id)
                save()
                print(f'VM boot {boot}/{len(phases)}: {phase}; run {run_id}', flush=True)
                wait_ssh(child, directory, port, deadline=240 if args.accel == 'kvm' else 600)
                if boot == 1:
                    remote(directory, port, ['sudo', '-n', 'cloud-init', 'status', '--wait', '--long', '--format=json'])
                    remote(directory, port, ['mkdir', '-p', spec['guest_repository']])
                    with archive.open('rb') as stream:
                        remote(directory, port, ['tar', '-xf', '-', '-C', spec['guest_repository']], stdin=stream)
                    destination = spec['guest_repository'] + '/local/runtime'
                    remote(directory, port, ['mkdir', '-p', destination])
                    for value, path in runtime:
                        with path.open('rb') as stream:
                            remote(directory, port, ['dd', 'of=' + destination + '/' + value['filename'], 'status=none'], stdin=stream)
                    report['runtime_bootstrap'] = json.loads(remote(directory, port, ['sudo', '-n',
                        'python3', '-I', spec['guest_repository'] + '/automation/testing/vm_guest.py', run_id, 'bootstrap-runtime']))
                    if prerequisites:
                        destination = spec['guest_repository'] + '/local/' + package_scope.STAGING
                        remote(directory, port, ['mkdir', '-p', destination])
                        for value, path in prerequisites:
                            with path.open('rb') as stream:
                                remote(directory, port, ['dd', 'of=' + destination + '/' + value['filename'],
                                                        'status=none'], stdin=stream)
                result = json.loads(remote(directory, port, [*guest_program, phase]))
                report['phases'].append(result)
                save()
                if args.scenario in CUT_SCENARIOS and boot < 3:
                    hard_power_cut(child, run_id, report['qemu_start'])
                    report.setdefault('power_cut_after', []).append(phase)
                    save()
                else:
                    action = 'poweroff' if boot == len(phases) else 'reboot'
                    try:
                        remote(directory, port, [*guest_program, action], timeout=30)
                    except ValueError:
                        # SSH can close while the already-requested reboot proceeds;
                        # the process exit and next identity-checked phase prove it.
                        pass
                    child.wait(timeout=90)
                    if child.returncode:
                        raise ValueError('QEMU ended with an error; test result is incomplete')
                serial.close()
                serial = None
                child = None
            if vm.image_digest(base) != spec['sha256']:
                raise ValueError('Base image changed during test; preserve all state for inspection')
            if firmware:
                vm_firmware.verify_unchanged(ROOT, ROOT / 'local/vm-rebuild/cache', firmware)
                report.update(public_firmware_sources_unchanged=True, firmware_code_unchanged=True,
                              private_varstore_retained=True, native_nvram_accessed=False)
            for relative in ('client-key', 'host-key', 'seed/user-data', 'seed.iso'):
                (directory / relative).unlink()
            cuts = len(report.get('power_cut_after', []))
            report.update(passed=True, stage='complete', boots=len(phases), reboots=len(phases) - 1 - cuts, power_cuts=cuts,
                          original_image_untouched=True, workstation_critical_policies_not_applied=True,
                          temporary_local_credentials_removed=True)
    except (OSError, ValueError, subprocess.SubprocessError, KeyboardInterrupt) as error:
        report.update(passed=False, stage='failed', error=str(error) or type(error).__name__)
    finally:
        try:
            stop(child)
        except (OSError, subprocess.SubprocessError) as error:
            report.update(passed=False, cleanup_error=type(error).__name__)
        if serial is not None:
            serial.close()
        report['completed_at'] = dt.datetime.now(dt.timezone.utc).isoformat()
        save()
        vm.write_private(ROOT / 'local/fedora-vm-report.json', json.dumps(report, indent=2))
        for sig, handler in handlers.items():
            signal.signal(sig, handler)
        os.umask(previous_umask)
        print('Passed:' if report['passed'] else 'Failed:', directory / 'report.json')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
