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
import vm_dns_packages
import vm_firmware
import vm_ollama
import vm_ollama_packages
import vm_docker_packages
import vm_docker_parser
import vm_power_packages
import vm_network_packages
import vm_session_packages
import vm_zram_packages
import vm_ssh_generator_packages

ROOT = vm.ROOT
SCENARIOS = {
    'ollama-startup': ('vm_ollama_startup.py', 'Three guarded guest boots; only the declared opt-in Ollama enable action, owned sleep consumer, native persistence/idempotence/rollback and interrupted enable recovery; no real Ollama runtime, models, project or host change'),
    'chatgpt-repository': ('vm_repositories.py', 'Three guarded guest boots; only two opt-in ChatGPT repository/public-key seed files, native owner/mode/SELinux/idempotence, rollback and interrupted generic bootstrap recovery; no app installation, key import or host change'),
    'ssh-generator': ('vm_ssh_generator.py', 'One guarded Fedora guest boot; four synthetic generator cases and one ordinary guest AF_UNIX pre-auth identification/template-instance probe; no fixture activation or host authentication/listener changes'),
    'zram': ('vm_zram.py', 'Five guarded guest boots; signed offline Zram prerequisites, one public input, deferred file-only apply, native swap sizing after reboot, private backup/rollback, interrupted recovery and original package/file baseline; no host memory/swap changes'),
    'session': ('vm_login.py', 'Six declared session files; three guarded graphical guest boots, signed offline native prerequisites, active GDM preservation, explicit switch to native greetd/DMS/Hyprland/Quickshell, native IPC/surface checks, restore-gdm, rollback and interrupted alias recovery; no host authentication or visual/password/YubiKey login proof'),
    'session-bootstrap': ('vm_session.py', 'Two guarded graphical guest boots; real signed desktop RPMs, native offline DNF store/replay, exact C++ baseline pair, temporary verification keyring, guest key checkpoint/recovery and interruption after native removal; no host change or frontend/authentication proof yet'),
    'graphics-probe': ('vm_graphics.py', 'One guarded guest boot; emulated 2D virtio VGA, virtual terminal and synthetic keyboard/mouse, no GL/host renderer/input sharing, frontend, authentication or host policy changes'),
    'network': ('vm_network.py', 'Whole eleven-file network group; three guest boots, signed offline native prerequisites, real routing/NetworkManager dispatcher/firewalld/resolved/Cockpit socket and netmap, synthetic traffic, idempotence, explicit consumer-stop procedure before rollback/recover and interrupted enable recovery; no actual VPN, workstation kill switch, Cockpit login or Polkit local-active authorization proof'),
    'nvidia-cdi': ('vm_nvidia_cdi.py', 'Two declared files; three guest boots, native systemd ExecCondition with empty/synthetic read-only PCI metadata and synthetic consumers, watched active/inactive try-restart, labels, idempotence, rollback and interrupted recovery; no vendor toolkit, driver, GPU, CDI generation or workloads'),
    'unit-states': ('vm_unit_states.py', 'Owned synthetic service only; three boots, native persistent/runtime enablement roundtrips, mixed-scope refusal/rollback, legacy interrupted recovery and runtime expiry at next reboot; no host service or workload change'),
    'power': ('vm_power.py', 'Four guest boots; actual Fedora tuned service, native SELinux module install/extract/restore and NVIDIA option file, labels, idempotence, rollback and recovery after module/tuned action interruptions; no NVIDIA driver, host power, suspension or native policy changes'),
    'docker-daemon': ('vm_docker_daemon.py', 'One declared JSON only; signed public parser fixture, native isolated dockerd validation, root attributes/SELinux, three boots, idempotence, private backup, rollback, later edit preservation and interrupted recovery; no Docker RPM installation, daemon, sockets, GPU or workloads'),
    'libvirt-usb-access': ('vm_libvirt_usb.py', 'One declared udev rule only; disposable NSS group, native parser and root attributes/SELinux, three boots, idempotence, rollback, later policy preservation and interrupted recovery; no udev trigger/control, USB devices, libvirt daemon or guests'),
    'ollama-service': ('vm_ollama.py', 'Four guest boots; explicit pinned public bundle, root ownership/SELinux, locked synthetic ollama account, file-only base unit plus tuning drop-in with real watched try-restarts, InvocationID and selected environment checks, private empty-model APIs, idempotence, rollback and interrupted unit/tuning recovery; no host service, GPU, models, native adoption, durable bundle installer or different-release upgrade proof'),
    'network-dns': ('vm_dns.py', 'One disposable guest boot; native resolved, one signed offline dnsmasq prerequisite, two synthetic namespace peers, root/split domain routing, A/AAAA and IPv6 DNS transport, native diagnostic selection, runtime cleanup and package inventory recovery; no workstation DNS/VPN policy, DNSSEC/TLS or leak-freedom proof'),
    'bootloader-recovery': ('vm_bootloader.py', 'Four UEFI guest boots; five missing inputs repaired with three signed, pinned, already-installed shim/GRUB RPMs, native syntax checks, content/attribute rollback and recovery after native transaction completion; no host boot, native NVRAM, physical enrollment or offline rescue-media proof'),
    'uefi-boot': ('vm_uefi.py', 'Two guest boots with pinned public OVMF vendor inputs, private pflash copies, SMM protection, SecureBoot/SetupMode and kernel lockdown checks; no native EFI variables, keys, firmware, bootloader installation or host boot changes'),
    'initramfs': ('vm_initramfs.py', 'Four guest boots; native dracut rebuilds only the current conventional initramfs, lsinitrd verifies a synthetic hook, runtime consumption is confirmed after reboot, original inode/attributes and later edits are protected, interrupted publication is recovered; no host boot, firmware, Secure Boot, driver or production boot manager changes'),
    'firewall-zones': ('vm_firewall.py', 'Two declared zones only; signed offline prerequisites, native firewalld/nftables and synthetic IPv4/IPv6 veth traffic in the disposable guest, three boots, rollback and recovery of a partial write consumed by reboot; no workstation network, actual VPN, kill switch, DNS or workloads'),
    'package-repositories': ('vm_repositories.py', 'Declared repository/key bootstrap only; three guest boots, root ownership and SELinux, idempotence, rollback and interrupted exclusive-publication recovery with an identical independent file; no DNF, key import or service actions'),
    'accounts': ('vm_accounts.py', 'Three guest boots; synthetic locked account only, native identity reconstruction, numeric ownership/ACL/subid retention, collision refusal and recovery after process interruption; no workstation accounts, credentials, login or workload migration'),
    'authentication': ('vm_authentication.py', 'Three guest boots; signed offline PAM prerequisites, pamtester, isolated native SSH/PAM command sessions with password accept/reject and correct UID before/after reboot, missing-enrollment refusal, native authselect selection/backup restoration, four opt-in files, SELinux enforcing, idempotence, interrupted file recovery and account/package baseline restoration; no token enrollment, console/graphical login or host authentication/network change'),
    'boot-arguments': ('vm_boot.py', 'Four guest boots; grubby changes one synthetic argument in the current default BLS entry, preserves other inputs, tests rollback/foreign argument preservation and recovery after interruption; no host boot, firmware, drivers or Secure Boot changes'),
    'storage-mounts': ('vm_storage.py', 'Synthetic Btrfs image inside the guest only; fstab parser, persistent loop mount, three boots, data retention, rollback conflict and interrupted recovery; no host disks, native fstab adoption or full storage recovery proof'),
    'home-metadata': ('vm_home_metadata.py', 'Selected disposable guest HOME in SELinux enforcing; default/custom contexts, ACLs, user xattrs, metadata conflicts and two forced power cuts; no workstation apply'),
    'network-routing': ('vm_network_routing.py', 'Real routing helper in isolated guest namespaces; IPv4/IPv6 route decisions, marked TCP over synthetic veth peers, concurrent idempotence, conflict detection/removal and explicit external kill-switch dependency; no actual VPN, DNS, firewall or workstation traffic proof'),
    'home-recovery': ('vm_home_recovery.py', 'Synthetic HOME only; two verified forced guest power cuts, durable apply/rollback recovery, preservation of an identical independent pending file and reviewed legacy recovery'),
    'journald': ('vm_guest.py', 'Portable HOME and journald only; three boots, two reboots, real journal/rollback'),
    'performance': ('vm_performance.py', 'Declared performance group only; numeric sysctl values, three boots, rollback and interrupted recovery'),
    'peripheral-rules': ('vm_peripherals.py', 'Three declared udev files only; parser/labels, three boots, partial-write recovery and preservation of an independent pending file; no device trigger'),
}
CUT_SCENARIOS = ('home-recovery', 'home-metadata')
UEFI_SCENARIOS = ('uefi-boot', 'bootloader-recovery')
SCENARIO_PACKAGES = {'ssh-generator': vm_ssh_generator_packages, 'zram': vm_zram_packages, 'authentication': vm_auth_packages, 'firewall-zones': vm_firewall_packages,
                     'session': vm_session_packages,
                     'session-bootstrap': vm_session_packages,
                     'network': vm_network_packages,
                     'power': vm_power_packages,
                     'docker-daemon': vm_docker_packages,
                     'bootloader-recovery': vm_bootloader_packages, 'network-dns': vm_dns_packages,
                     'ollama-service': vm_ollama_packages}
SCENARIO_PHASES = {'ssh-generator': ('verify',), 'zram': ('apply', 'rollback', 'recover', 'cleanup', 'verify'), 'session-bootstrap': ('apply', 'verify'), 'graphics-probe': ('verify',), 'ollama-service': ('apply', 'rollback', 'recover', 'verify'),
                   'power': ('apply', 'rollback', 'recover', 'verify'),
                   'network-routing': ('verify',),
                   'network-dns': ('verify',),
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
    parser.add_argument('--fetch', action='store_true', help='With --run, fetch pinned public image and test prerequisites if absent')
    parser.add_argument('--accel', choices=('kvm', 'tcg'), default='kvm')
    parser.add_argument('--scenario', choices=SCENARIOS, default='journald')
    parser.add_argument('--candidate', type=Path, help='Only ollama-service: explicit pinned public archive; never installed on host')
    parser.add_argument('--cleanup', metavar='RUN_ID', help='Plan cleanup; --run stops only the verified QEMU of this run')
    args = parser.parse_args(argv)
    if args.candidate is not None and (args.scenario != 'ollama-service' or args.cleanup):
        parser.error('--candidate requires ollama-service without --cleanup')
    if args.run and args.scenario == 'ollama-service' and not args.cleanup and args.candidate is None:
        parser.error('Ollama service VM requires an explicit pinned --candidate')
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
            scenario_public_bundle=vm_ollama.candidate(ROOT) if args.scenario == 'ollama-service' else None,
            docker_parser_artifact=vm_docker_parser.specification(ROOT) if args.scenario == 'docker-daemon' else None,
            expanded_overlay_bytes=20 * 1024**3 if args.scenario == 'ollama-service' else None,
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
            public_bundle = None
            if args.scenario == 'ollama-service':
                pinned = vm_ollama.candidate(ROOT)
                public_bundle = directory / vm_ollama.ARTIFACT
                vm_ollama.bundle.snapshot(args.candidate, public_bundle,
                    size=pinned['artifact_size'], sha256=pinned['artifact_sha256'])
                report['scenario_public_bundle'] = pinned
            public_parsers = {}
            if args.scenario == 'docker-daemon':
                parser_spec = vm_docker_parser.specification(ROOT)
                prepared = vm_docker_parser.prepare(ROOT, ROOT / 'local/vm-rebuild/cache', args.fetch)
                for role, filename in vm_docker_parser.ARTIFACTS.items():
                    public_parsers[role] = directory / filename
                    vm_ollama.bundle.snapshot(prepared[role], public_parsers[role],
                        size=parser_spec[role]['size'], sha256=parser_spec[role]['sha256'])
                report['docker_parser_artifact'] = parser_spec
            port = free_port()
            credentials_and_seed(directory, run_id, port)
            vm.run(['qemu-img', 'create', '-f', 'qcow2', '-F', 'qcow2', '-b', str(base), str(directory / 'overlay.qcow2')])
            if public_bundle is not None:
                vm.run(['qemu-img', 'resize', str(directory / 'overlay.qcow2'), '20G'])
                report['expanded_overlay_bytes'] = 20 * 1024**3
            archive = directory / 'sources.tar'
            archive_sources(Path(temporary), archive)
            options = dict(graphics=True) if args.scenario in ('graphics-probe', 'session-bootstrap', 'session') else {}
            command = vm.qemu_command(spec, run_id, directory, base, port, args.accel, **options)
            firmware = vm_firmware.prepare(ROOT, ROOT / 'local/vm-rebuild/cache', directory) if args.scenario in UEFI_SCENARIOS else None
            if firmware:
                command = vm_firmware.configure(command, firmware)
                report['firmware_inputs'] = firmware
            guest_program = ['python3', '-I', spec['guest_repository'] + '/automation/testing/' + SCENARIOS[args.scenario][0], run_id]
            if args.scenario == 'chatgpt-repository':
                guest_program += ['--variant', 'chatgpt']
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
                    if public_bundle is not None:
                        with public_bundle.open('rb') as stream:
                            remote(directory, port, ['dd', 'of=' + spec['guest_repository'] + '/local/'
                                                    + vm_ollama.ARTIFACT, 'status=none'], stdin=stream)
                    for role, parser_path in public_parsers.items():
                        with parser_path.open('rb') as stream:
                            remote(directory, port, ['dd', 'of=' + spec['guest_repository'] + '/local/'
                                                    + vm_docker_parser.ARTIFACTS[role], 'status=none'], stdin=stream)
                result = json.loads(remote(directory, port, [*guest_program, phase], timeout=1500 if args.scenario in ('session-bootstrap', 'session') else 300))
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
