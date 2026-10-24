"""Routing tests are opt-in and refuse the host before commands or fixtures."""
import contextlib
import copy
import io
import json
from pathlib import Path
import socket
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_guest
import vm_network_routing as routing
import vm_routing_traffic as traffic
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws

ROOT = Path(__file__).resolve().parents[1]


class RoutingVMTests(unittest.TestCase):
    def test_every_entry_phase_refuses_the_host_before_any_command_or_privileged_child(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-a-test-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No host command')), patch.object(
                routing, 'policy', side_effect=AssertionError('No host fixture')), patch.object(
                routing.subprocess, 'Popen', side_effect=AssertionError('No host child')):
            for phase in ('verify', 'verify-root', 'traffic-root', 'poweroff'):
                with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, 'only runs'):
                    routing.check('a' * 32, phase)

    def test_preview_is_one_boot_and_does_not_export_or_start_a_vm(self):
        with patch.object(fedora_vm.vm, 'run', side_effect=AssertionError('Preview only')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), patch.object(
                fedora_vm.subprocess, 'Popen', side_effect=AssertionError('No VM')):
            for scenario, boots in (('network-routing', 1), ('journald', 3), ('home-recovery', 3)):
                with self.subTest(scenario=scenario), contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(fedora_vm.main(['--scenario', scenario]), 0)
                report = json.loads(output.getvalue())
                self.assertFalse(report['execute'])
                self.assertEqual(report['boots'], boots)
                self.assertEqual(report['power_cuts'], 2 if scenario == 'home-recovery' else 0)
        self.assertIn('synthetic veth peers', fedora_vm.SCENARIOS['network-routing'][1])

    def test_tcp_fixture_refuses_host_before_sources_files_commands_or_children(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-a-test-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No host command')), patch.object(
                routing, 'policy', side_effect=AssertionError('No fixture sources')), patch.object(
                traffic.subprocess, 'Popen', side_effect=AssertionError('No listener')):
            with self.assertRaisesRegex(ValueError, 'only runs'):
                traffic.exercise('a' * 32)

    def test_root_dispatch_uses_only_the_guarded_tcp_fixture(self):
        with patch.object(vm_guest, 'guard') as guard, patch.object(
                traffic, 'exercise', return_value={'synthetic': True}) as exercise, patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No second child')):
            self.assertEqual(routing.check('a' * 32, 'traffic-root'), {'synthetic': True})
        guard.assert_called_once_with('a' * 32, root_phase=True)
        exercise.assert_called_once_with('a' * 32)

    def test_existing_namespace_refuses_all_creation_and_listener_startup(self):
        with patch.object(vm_guest, 'guard'), patch.object(routing, 'policy', return_value=(
                Mock(), {}, Path('/synthetic-reviewed-source'))), patch.object(Path, 'exists', return_value=True), \
                patch.object(vm_guest, 'execute', side_effect=AssertionError('No mutation')), patch.object(
                    traffic.subprocess, 'Popen', side_effect=AssertionError('No listener')):
            with self.assertRaisesRegex(ValueError, 'Fresh routing traffic namespaces'):
                traffic.exercise('a' * 32)

    def test_tcp_result_cannot_confuse_generic_failure_with_sink_or_wrong_peer(self):
        self.assertEqual(traffic.response('{"status":"timeout"}'), 'timeout')
        self.assertNotEqual(traffic.response('{"status":"network-error"}'), 'timeout')
        for peer in ('lan', 'wan', 'vpn'):
            self.assertEqual(traffic.response(json.dumps(dict(status='connected', peer=peer))), peer)
        for value in (False, [], {}, {'status': 'connected', 'peer': 'unexpected'},
                      {'status': 'timeout', 'peer': 'vpn'}, {'status': 'connected', 'peer': 'wan', 'extra': 1}):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'Unexpected synthetic TCP'):
                traffic.response(json.dumps(value))

    def test_real_client_program_sets_mark_and_distinguishes_timeout_without_host_socket(self):
        for failure, expected in ((TimeoutError(), 'timeout'), (OSError(), 'network-error'), (None, 'vpn')):
            client = Mock()
            client.connect.side_effect = failure
            client.recv.return_value = b'vpn'
            context = Mock()
            context.__enter__ = Mock(return_value=client)
            context.__exit__ = Mock(return_value=False)
            with patch.object(socket, 'socket', return_value=context) as create, patch.object(
                    sys, 'argv', ['probe', '203.0.113.42', '48726', '0x80000']), \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                exec(compile(traffic.CLIENT, '<synthetic-tcp-client>', 'exec'), {})
            self.assertEqual(traffic.response(output.getvalue()), expected)
            create.assert_called_once_with(socket.AF_INET, socket.SOCK_STREAM)
            client.settimeout.assert_called_once_with(1)
            client.setsockopt.assert_called_once_with(socket.SOL_SOCKET, socket.SO_MARK, 0x80000)
            client.connect.assert_called_once_with(('203.0.113.42', 48726))

    def test_listener_timeout_escalates_only_its_child_and_closes_both_pipes(self):
        server = Mock()
        server.poll.return_value = None
        server.wait.side_effect = [subprocess.TimeoutExpired('synthetic-listener', 5), 0]
        traffic.stop(server)
        server.terminate.assert_called_once_with()
        server.kill.assert_called_once_with()
        self.assertEqual(server.wait.call_count, 2)
        server.stdout.close.assert_called_once_with()
        server.stderr.close.assert_called_once_with()

    def test_cleanup_attempts_all_own_children_and_namespaces_despite_failures(self):
        first, second = Mock(), Mock()
        with patch.object(traffic, 'stop', side_effect=[ValueError('synthetic failure'), None]) as stop, \
                patch.object(vm_guest, 'execute', side_effect=[ValueError('synthetic failure'), '']) as execute:
            with self.assertRaisesRegex(ValueError, 'cleanup incomplete'):
                traffic.cleanup([first, second], ['own-one', 'own-two'])
        self.assertEqual([call.args[0] for call in stop.call_args_list], [second, first])
        self.assertEqual([call.args[0] for call in execute.call_args_list],
                         [['ip', 'netns', 'del', 'own-two'], ['ip', 'netns', 'del', 'own-one']])

    def test_policy_derives_the_existing_helper_and_verifier_without_host_reads(self):
        from workstation_core import audit
        with patch.object(audit, 'command', side_effect=AssertionError('Offline policy')):
            _, resource, source = routing.policy(ROOT)
        self.assertEqual(resource['id'], 'check:routing')
        self.assertEqual(source, ROOT / 'domains/networking/files/usr/local/sbin/proton-tailscale-routing')
        self.assertEqual(resource['configuration'], 'system:/usr/local/sbin/proton-tailscale-routing')

    def test_policy_rejects_missing_duplicate_or_changed_deployment_metadata(self):
        manifest = json.loads((ROOT / 'manifests/system.json').read_text())
        entry = next(row for row in manifest['files'] if row['path'] == '/usr/local/sbin/proton-tailscale-routing')
        cases = [[], [entry, entry], [dict(entry, mode='0o644')],
                 [dict(entry, owner='nobody:nobody')], [dict(entry, group='other')]]
        for files in cases:
            with self.subTest(files=files), patch.object(routing.json, 'loads', return_value=dict(files=copy.deepcopy(files))), \
                    self.assertRaisesRegex(ValueError, 'only the reviewed helper'):
                routing.policy(ROOT)

    def test_central_cli_delegates_only_to_the_disposable_vm(self):
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'network-routing', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'network-routing'])
        for environment in ('container', 'dms-outputs'):
            with patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
                ws.main(['test', '--environment', environment, '--scenario', 'network-routing', '--execute'])
            execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
