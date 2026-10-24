"""VM tests validate the isolation contract without launching QEMU or changing the host."""
import contextlib
import io
import json
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import tempfile
import unittest
import uuid
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_common as vm
import vm_guest
import vm_performance
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
import system
from workstation_core import sysctl_checks


class FedoraVMTests(unittest.TestCase):
    def test_performance_scenario_is_explicit_preview_and_uses_a_separate_guarded_guest(self):
        with patch.object(vm, 'run', side_effect=AssertionError('preview only')), \
                patch.object(fedora_vm, 'export_index', side_effect=AssertionError('no export')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'performance']), 0)
        data = json.loads(output.getvalue())
        self.assertEqual(data['scenario'], 'performance')
        self.assertIn('sysctl', data['scope'])
        self.assertFalse(data['execute'])
        self.assertEqual(fedora_vm.SCENARIOS['journald'][0], 'vm_guest.py')
        self.assertEqual(fedora_vm.SCENARIOS['performance'][0], 'vm_performance.py')

    def test_performance_guest_refuses_the_workstation_before_root_commands_or_state(self):
        with patch.object(vm_guest, 'ROOT', Path('/never-a-test-guest')), \
                patch.object(vm_guest, 'execute', side_effect=AssertionError('no command')), \
                patch.object(vm_guest, 'save', side_effect=AssertionError('no state')):
            for phase in ('apply', 'rollback', 'verify', 'interrupt-root', 'existing-root', 'reboot', 'poweroff'):
                with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, 'only runs'):
                    vm_performance.check('a' * 32, phase)

    def test_performance_payload_is_derived_and_rejects_scope_expansion(self):
        with patch.object(vm_guest, 'ROOT', ws.ROOT):
            definitions, payload = vm_performance.policy(system, sysctl_checks)
            self.assertEqual({row['key'] for row in definitions}, vm_performance.KEYS)
            self.assertEqual({row['path'] for row in payload['files']}, vm_performance.TARGETS)
            for category in ('files', 'actions', 'definitions'):
                extra = dict(payload, files=[*payload['files']], actions=[*payload['actions']])
                checks = definitions
                if category == 'files':
                    extra['files'].append(dict(path='/etc/sudoers'))
                elif category == 'actions':
                    extra['actions'].append(dict(kind='restart', unit='sshd.service'))
                else:
                    checks = [*definitions, dict(group='performance', key='net.ipv4.ip_forward')]
                with self.subTest(category=category), patch.object(system, 'transaction', return_value=extra), \
                        patch.object(sysctl_checks, 'definitions', return_value=checks), self.assertRaises(ValueError):
                    vm_performance.policy(system, sysctl_checks)

    def test_performance_runtime_read_keeps_differences_and_rejects_unavailable_values(self):
        definitions = [dict(key='vm.swappiness')]
        with patch.object(sysctl_checks, 'observe', return_value=dict(status='drift', current=37)):
            self.assertEqual(vm_performance.values(definitions, sysctl_checks), {'vm.swappiness': 37})
        with patch.object(sysctl_checks, 'observe', return_value=dict(status='unknown', current=None)), self.assertRaises(ValueError):
            vm_performance.values(definitions, sysctl_checks)

    def test_central_cli_delegates_scenario_only_to_vm(self):
        with patch.object(ws.subprocess, 'run') as invoked, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'performance', '--json']), 0)
            invoked.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'performance'])
        with patch.object(ws.subprocess, 'run') as invoked, contextlib.redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
            ws.main(['test', '--scenario', 'performance', '--execute'])
        invoked.assert_not_called()

    def test_default_plan_runs_no_tools_exports_nothing_and_creates_no_guest_credentials(self):
        with patch.object(vm, 'run', side_effect=AssertionError('plan only')), \
                patch.object(fedora_vm, 'export_index', side_effect=AssertionError('no export')), \
                patch.object(fedora_vm.subprocess, 'Popen', side_effect=AssertionError('no VM')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--fetch']), 0)
        data = json.loads(output.getvalue())
        self.assertFalse(data['execute'])
        self.assertEqual(data['memory_mib'], 2048)
        with patch.object(fedora_vm, 'cleanup_run', side_effect=AssertionError('plan only')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--cleanup', 'a' * 32]), 0)
        self.assertFalse(json.loads(output.getvalue())['execute'])

    def test_launch_uses_only_new_overlay_readonly_base_seed_and_restricted_loopback_network(self):
        spec = vm.environment()
        argv = vm.qemu_command(spec, 'a' * 32, Path('/test,with spaces/run'), Path('/verified/base.qcow2'), 43022, 'kvm')
        self.assertIn('-nodefaults', argv)
        self.assertIn('-no-reboot', argv)
        net = argv[argv.index('-netdev') + 1]
        self.assertIn('restrict=on', net)
        self.assertIn('hostfwd=tcp:127.0.0.1:43022-:22', net)
        disks = [json.loads(argv[i + 1]) for i, value in enumerate(argv) if value == '-blockdev']
        self.assertEqual(disks[0]['file']['filename'], '/test,with spaces/run/overlay.qcow2')
        self.assertTrue(disks[0]['backing']['read-only'])
        self.assertTrue(disks[1]['read-only'])
        self.assertFalse(any(v.startswith(('-virtfs', '-fsdev', 'vfio', '/dev/sd', '/dev/nvme')) for v in argv))

    def test_ssh_uses_only_fresh_identity_pinned_hostkey_and_no_user_configuration_or_agents(self):
        argv = vm.ssh_command(Path('/private/test with spaces'), 43022, ['printf', 'value; $(not-executed)'])
        self.assertEqual(argv[1:3], ['-F', '/dev/null'])
        for value in ('-oStrictHostKeyChecking=yes', '-oIdentityAgent=none', '-oIdentitiesOnly=yes',
                      '-oForwardAgent=no', '-oBatchMode=yes', '-oPasswordAuthentication=no'):
            self.assertIn(value, argv)
        self.assertEqual(argv[-2], 'fedora@127.0.0.1')
        self.assertEqual(shlex.split(argv[-1]), ['printf', 'value; $(not-executed)'])
        self.assertIn('"/private/test with spaces/known-hosts"', argv[argv.index('-oStrictHostKeyChecking=yes') + 1])

    def test_guest_refuses_workstation_before_creating_files_or_executing_any_command(self):
        with patch.object(vm_guest, 'execute', side_effect=AssertionError('no command')), \
                patch.object(vm_guest, 'save', side_effect=AssertionError('no state')), \
                patch.object(vm_guest, 'ROOT', Path('/never-a-test-guest')):
            for phase in ('apply', 'interrupt-root', 'resolver-root'):
                with self.assertRaisesRegex(ValueError, 'only runs'):
                    vm_guest.check('a' * 32, phase)
        with self.assertRaisesRegex(ValueError, 'identity'):
            vm_guest.guard('not-a-run-id')

    def test_resolver_fixture_refuses_the_host_before_any_command_or_file(self):
        with patch.object(vm_guest, 'ROOT', Path('/never-a-test-guest')), \
                patch.object(vm_guest, 'execute', side_effect=AssertionError('no command')), \
                self.assertRaisesRegex(ValueError, 'only runs'):
            vm_guest.resolver_property_check('a' * 32)

    def test_resolver_stop_guard_precedes_any_command(self):
        with patch.object(vm_guest, 'ROOT', Path('/never-a-test-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No command')), self.assertRaises(ValueError):
            vm_guest.stop_resolver_fixture('a' * 32)

    def test_resolver_stop_settles_before_observation_without_relaxing_inactive(self):
        with patch.object(vm_guest, 'guard'), patch.object(vm_guest, 'execute') as stop, patch.object(
                vm_guest.subprocess, 'run', side_effect=[Mock(returncode=3, stdout='deactivating\n'),
                    Mock(returncode=3, stdout='inactive\n')]), patch.object(vm_guest.time, 'sleep'):
            result = vm_guest.stop_resolver_fixture('a' * 32)
        self.assertEqual(result, dict(stop_attempts=2, observed_states=['deactivating', 'inactive']))
        self.assertEqual(stop.call_count, 2)

    def test_resolver_stop_rejects_failed_and_bounded_unsettled_states(self):
        for state, times in [('failed', [0]), ('active', [0, 6])]:
            with patch.object(vm_guest, 'guard'), patch.object(vm_guest, 'execute') as stop, patch.object(
                    vm_guest.subprocess, 'run', return_value=Mock(returncode=3, stdout=state)), patch.object(
                    vm_guest.time, 'monotonic', side_effect=times), self.assertRaises(ValueError):
                vm_guest.stop_resolver_fixture('a' * 32)
            self.assertEqual(stop.call_count, 1)

    def test_manual_prefix_fixture_refuses_the_host_before_any_file_write(self):
        with patch.object(vm_guest, 'ROOT', Path('/never-a-test-guest')), \
                patch.object(vm_guest, 'execute', side_effect=AssertionError('no command')), \
                self.assertRaisesRegex(ValueError, 'only runs'):
            vm_guest.manual_prefix_check('a' * 32, Path('/not-a-test-account'))

    def test_timer_fixture_refuses_the_host_before_commands_or_file_writes(self):
        with patch.object(vm_guest, 'ROOT', Path('/never-a-test-guest')), \
                patch.object(vm_guest, 'execute', side_effect=AssertionError('no command')):
            with self.assertRaisesRegex(ValueError, 'only runs'):
                vm_guest.timer_trigger_check('a' * 32)

    def test_system_alias_fixture_refuses_the_host_before_commands_or_file_writes(self):
        with patch.object(vm_guest, 'ROOT', Path('/never-a-test-guest')), \
                patch.object(vm_guest, 'execute', side_effect=AssertionError('no command')):
            with self.assertRaisesRegex(ValueError, 'only runs'):
                vm_guest.system_alias_check('a' * 32)

    def test_manual_prefix_fixture_prepares_and_recovers_only_temporary_literal_files(self):
        import manage
        from workstation_core.sources import source_for
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp) / 'account'
            launcher = home / '.local/bin/coucou'
            launcher.parent.mkdir(parents=True)
            original = source_for(ws.ROOT, '.local/bin/coucou').read_bytes()
            launcher.write_bytes(original)
            launcher.chmod(0o755)
            with patch.object(vm_guest, 'guard'), patch.object(vm_guest, 'ROOT', ws.ROOT), \
                    patch.object(vm_guest, 'execute', side_effect=AssertionError('No native command')):
                result = vm_guest.manual_prefix_check('a' * 32, home)
            self.assertEqual(launcher.read_bytes(), original)
            self.assertEqual(result['application_and_hook_executions'], 0)
            self.assertTrue(result['exact_target_home_activation_and_rollback'])
            self.assertFalse(any(row['incomplete'] for row in manage.history(home)))

    def test_seed_contains_only_generated_test_keys_locked_guest_and_identity_marker(self):
        data = vm.seed_config('a' * 32, 'TEST_PUBLIC_CLIENT', 'TEST_PRIVATE_HOST', 'TEST_PUBLIC_HOST')
        self.assertTrue(data['disable_root'])
        self.assertTrue(data['preserve_hostname'])
        self.assertFalse(data['ssh_pwauth'])
        self.assertTrue(data['users'][0]['lock_passwd'])
        self.assertEqual(data['users'][0]['ssh_authorized_keys'], ['TEST_PUBLIC_CLIENT'])
        self.assertEqual(data['write_files'][0]['path'], '/var/lib/sysworkspace-rebuild/identity.json')
        self.assertEqual(json.loads(data['write_files'][0]['content']), {'run_id': 'a' * 32})
        self.assertFalse(data['package_update'])

    def test_seed_metadata_does_not_request_an_early_hostname_change(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            def command(argv):
                if argv[0] == 'ssh-keygen':
                    target = Path(argv[-1])
                    target.write_text('TEST_GENERATED_KEY')
                    target.with_suffix('.pub').write_text('TEST_GENERATED_PUBLIC')
                elif argv[0] != 'genisoimage':
                    self.fail('Unexpected seed command')
                return ''
            with patch.object(vm, 'run', side_effect=command):
                fedora_vm.credentials_and_seed(directory, 'a' * 32, 43022)
            metadata = json.loads((directory / 'seed/meta-data').read_text())
            self.assertEqual(metadata, {'instance-id': 'a' * 32})

    def test_bad_source_hash_is_rejected_before_inspecting_or_starting_image(self):
        spec = vm.environment()
        with tempfile.TemporaryDirectory() as temporary:
            cache = Path(temporary)
            (cache / spec['name']).write_bytes(b'incorrect test image')
            (cache / spec['checksum_url'].rsplit('/', 1)[-1]).write_text('mock signed metadata')
            def command(argv):
                if argv[0] == 'gpgv':
                    verified = Path(argv[argv.index('--output') + 1])
                    verified.write_text('SHA256 (' + spec['name'] + ') = ' + spec['sha256'] + '\n')
                    return '[GNUPG:] VALIDSIG ' + spec['signer_fingerprint'] + ' verified\n'
                if argv[0] != 'gpg':
                    self.fail('No disk inspection/launch before the checksum passes')
                return ''
            with patch.object(vm, 'run', side_effect=command), self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                vm.verified_base(spec, cache)

    def test_source_archive_rejects_symlinks_without_following_private_data(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            exported = root / 'export'
            exported.mkdir()
            private = root / 'private'
            private.write_text('PRIVATE_NOT_EXPORTED')
            (exported / 'link').symlink_to(private)
            with self.assertRaisesRegex(ValueError, 'regular Git sources'):
                fedora_vm.archive_sources(exported, root / 'sources.tar')

    def test_cleanup_targets_only_its_process_handle_and_escalates_only_after_timeout(self):
        child = Mock()
        child.poll.return_value = None
        child.wait.side_effect = [subprocess.TimeoutExpired('test QEMU', 20), 0]
        fedora_vm.stop(child)
        child.terminate.assert_called_once()
        child.kill.assert_called_once()
        self.assertEqual(child.wait.call_count, 2)
        child.reset_mock()
        child.poll.return_value = 0
        fedora_vm.stop(child)
        child.terminate.assert_not_called()

    def test_unsafe_paths_and_launch_parameters_are_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'external'
            path.symlink_to('/etc', target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'symlink'):
                vm.safe(path / 'file')
        for identity, port, accel in [('invalid', 43022, 'kvm'), ('a' * 32, 22, 'kvm'), ('a' * 32, 43022, 'host')]:
            with self.assertRaises(ValueError):
                vm.qemu_command(vm.environment(), identity, Path('/test'), Path('/base'), port, accel)

    def test_process_identity_checks_executable_uuid_and_start_time_before_signals(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            process = root / '98765'
            process.mkdir()
            binary = root / 'qemu-system-x86_64'
            binary.touch()
            (process / 'exe').symlink_to(binary)
            (process / 'stat').write_text('98765 (qemu) ' + ' '.join(['S', *(['0'] * 18), '123456']))
            (process / 'cmdline').write_bytes(('qemu-system-x86_64\0-uuid\0' + str(uuid.UUID(hex='a' * 32)) + '\0').encode())
            with patch.object(vm, 'PROC', root), patch.object(vm.shutil, 'which', return_value=str(binary)):
                self.assertEqual(vm.process_stamp(98765, 'a' * 32, '123456'), '123456')
                with self.assertRaisesRegex(ValueError, 'UUID'):
                    vm.process_stamp(98765, 'b' * 32, '123456')
                with self.assertRaisesRegex(ValueError, 'reused'):
                    vm.process_stamp(98765, 'a' * 32, 'different')

    def test_cleanup_verifies_identity_and_uses_pidfd_without_signalling_numeric_pid(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            directory = root / 'local/vm-rebuild/runs' / ('a' * 32)
            vm.write_private(directory / 'report.json', json.dumps({'run_id': 'a' * 32, 'qemu_pid': 98765, 'qemu_start': '123456'}))
            poller = Mock()
            poller.poll.return_value = [(123, 1)]
            with patch.object(fedora_vm, 'ROOT', root), \
                    patch.object(vm, 'process_stamp', return_value='123456'), \
                    patch.object(fedora_vm.os, 'pidfd_open', return_value=123) as opened, \
                    patch.object(fedora_vm.os, 'close') as closed, \
                    patch.object(fedora_vm.os, 'kill', side_effect=AssertionError('No numeric PID signalling')), \
                    patch.object(fedora_vm.signal, 'pidfd_send_signal') as send, \
                    patch.object(fedora_vm.select, 'poll', return_value=poller):
                result = fedora_vm.cleanup_run('a' * 32)
            self.assertEqual(result['status'], 'stopped')
            opened.assert_called_once_with(98765)
            send.assert_called_once_with(123, signal.SIGTERM)
            closed.assert_called_once_with(123)
            self.assertTrue((directory / 'cancelled').exists())

    def test_cleanup_refuses_foreign_pid_and_is_idempotent_for_a_stopped_run(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            directory = root / 'local/vm-rebuild/runs' / ('a' * 32)
            vm.write_private(directory / 'report.json', json.dumps({'run_id': 'a' * 32, 'qemu_pid': 98765, 'qemu_start': '123456'}))
            with patch.object(fedora_vm, 'ROOT', root), \
                    patch.object(vm, 'process_stamp', side_effect=ValueError('different UUID')), \
                    patch.object(fedora_vm.os, 'pidfd_open') as opened:
                with self.assertRaisesRegex(ValueError, 'UUID'):
                    fedora_vm.cleanup_run('a' * 32)
                opened.assert_not_called()
            with patch.object(fedora_vm, 'ROOT', root), patch.object(vm, 'process_stamp', return_value=None), \
                    patch.object(fedora_vm.os, 'pidfd_open') as opened:
                self.assertEqual(fedora_vm.cleanup_run('a' * 32)['status'], 'already-stopped')
                opened.assert_not_called()

    def test_launch_waits_for_verified_identity_and_refuses_persistent_mismatch_or_exit(self):
        child = Mock(pid=98765)
        child.poll.return_value = None
        with patch.object(vm, 'process_stamp', side_effect=[None, ValueError('UUID unavailable'), '123456']), \
                patch.object(fedora_vm.time, 'sleep'):
            self.assertEqual(fedora_vm.launch_stamp(child, 'a' * 32), '123456')
        with patch.object(vm, 'process_stamp', side_effect=ValueError('UUID mismatch')), \
                patch.object(fedora_vm.time, 'monotonic', side_effect=[0, 0, 3]), \
                patch.object(fedora_vm.time, 'sleep'), self.assertRaisesRegex(ValueError, 'UUID mismatch'):
            fedora_vm.launch_stamp(child, 'a' * 32)
        child.poll.return_value = 1
        with patch.object(vm, 'process_stamp') as read, self.assertRaisesRegex(ValueError, 'exited'):
            fedora_vm.launch_stamp(child, 'a' * 32)
        read.assert_not_called()

    def test_central_cli_only_previews_by_default_and_delegates_explicit_execution(self):
        with patch.object(ws.subprocess, 'run') as invoked, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--json']), 0)
            invoked.assert_not_called()
        command = json.loads(output.getvalue())['command']
        self.assertEqual(command[1:], [str(ws.ROOT / 'automation/testing/fedora_vm.py'), '--run'])
        with patch.object(ws.subprocess, 'run') as invoked, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--execute', '--accel', 'tcg']), 0)
        self.assertEqual(invoked.call_args.args[0][1:], [command[1], '--run', '--accel', 'tcg'])
        self.assertTrue(invoked.call_args.kwargs['check'])
        self.assertEqual(invoked.call_args.kwargs['cwd'], ws.ROOT)

    def test_central_cli_refuses_mixed_environment_options_and_json_execution(self):
        for argv in (['test', '--environment', 'vm', '--build'], ['test', '--fetch'],
                     ['test', '--environment', 'vm', '--execute', '--json']):
            with patch.object(ws.subprocess, 'run') as invoked, contextlib.redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
                ws.main(argv)
            invoked.assert_not_called()
