"""Privileged runtime/service proofs cannot act on the workstation or real models."""
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_common as vm
import vm_guest as guest
import vm_ollama as ollama
import vm_ollama_packages as packages
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import workstation as ws

ROOT = Path(__file__).resolve().parents[1]
RUN = 'a' * 32


class OllamaVMTests(unittest.TestCase):
    def test_every_guest_phase_refuses_host_before_paths_accounts_packages_or_requests(self):
        with patch.object(guest, 'ROOT', Path('/native-worktree')), \
                patch.object(guest, 'execute', side_effect=AssertionError('No command')), \
                patch.object(ollama, 'candidate', side_effect=AssertionError('No recipe')), \
                patch.object(ollama, 'account_preflight', side_effect=AssertionError('No accounts')), \
                patch.object(packages, 'install', side_effect=AssertionError('No packages')):
            for phase in ollama.PHASES:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    ollama.check(RUN, phase)

    def test_preview_never_opens_candidate_exports_launches_or_generates_credentials(self):
        with patch.object(vm, 'run', side_effect=AssertionError('No process')), \
                patch.object(fedora_vm, 'export_index', side_effect=AssertionError('No export')), \
                patch.object(ollama.bundle, 'snapshot', side_effect=AssertionError('No artifact')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'ollama-service', '--candidate', '/missing/public.tar.zst']), 0)
        plan = json.loads(output.getvalue())
        self.assertFalse(plan['execute'])
        self.assertEqual(plan['boots'], 4)
        self.assertEqual(plan['expanded_overlay_bytes'], 20 * 1024**3)
        self.assertEqual(plan['scenario_public_bundle']['artifact_sha256'], ollama.candidate(ROOT)['artifact_sha256'])
        self.assertEqual([r['name'] for r in plan['scenario_package_artifacts']], ['bubblewrap'])

    def test_root_phases_require_enforcing_before_recipe_or_identity_reads(self):
        for phase in ('apply-root', 'rollback-root', 'recover-root', 'verify-root', 'interrupt-root', 'tuning-interrupt-root'):
            for mode in ('Permissive', 'Disabled', ''):
                with self.subTest(phase=phase, mode=mode), patch.object(guest, 'guard'), \
                        patch.object(guest, 'execute', return_value=mode) as execute, \
                        patch.object(ollama, 'candidate', side_effect=AssertionError('No recipe')), self.assertRaises(ValueError):
                    ollama.check(RUN, phase)
                execute.assert_called_once_with(['getenforce'])

    def test_cli_preview_delegates_explicit_candidate_and_execution_cannot_omit_it(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Preview only')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'ollama-service',
                                     '--candidate', '/explicit/public.tar.zst', '--json']), 0)
        command = json.loads(output.getvalue())['command']
        self.assertEqual(command[-4:], ['--candidate', '/explicit/public.tar.zst', '--scenario', 'ollama-service'])
        for options in (['--environment', 'vm', '--scenario', 'ollama-service', '--execute'],
                        ['--environment', 'vm', '--scenario', 'journald', '--candidate', '/public'],
                        ['--environment', 'container', '--scenario', 'ollama-service'],
                        ['--environment', 'vm', '--scenario', 'ollama-service', '--candidate', '/public', '--cleanup', RUN]):
            with self.subTest(options=options), patch.object(ws.subprocess, 'run', side_effect=AssertionError('No process')), \
                    self.assertRaises(ValueError):
                ws.main(['test', *options, '--json'])
        with patch.object(fedora_vm, 'export_index', side_effect=AssertionError('No export')), \
                contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            fedora_vm.main(['--run', '--scenario', 'ollama-service'])

    def test_service_payload_reuses_single_manager_and_rejects_scope_or_activation_changes(self):
        payload = ollama.policy(system)
        self.assertEqual(payload['groups'], ['ollama-service'])
        for kind in ('target', 'additional-file', 'owner', 'mode', 'parser', 'activation'):
            changed = copy.deepcopy(payload)
            if kind == 'target':
                changed['files'][0]['path'] = '/etc/other-project.service'
            elif kind == 'additional-file':
                changed['files'].append(dict(changed['files'][0], path='/etc/other-project'))
            elif kind == 'owner':
                changed['files'][0]['owner'] = 'ollama:ollama'
            elif kind == 'mode':
                changed['files'][0]['mode'] = '0666'
            elif kind == 'parser':
                changed['files'][0].pop('validation')
            else:
                changed['actions'].append(dict(kind='enable', unit='ollama.service'))
            with self.subTest(kind=kind), patch.object(system, 'transaction', return_value=changed), self.assertRaises(ValueError):
                ollama.policy(system)

    def test_account_name_or_numeric_collision_is_refused_before_mutations(self):
        with patch.object(ollama, 'account_identity', return_value=(1, 1, '/native', '/bin/sh')), \
                patch.object(guest, 'execute', side_effect=AssertionError('No mutation')), self.assertRaises(ValueError):
            ollama.account_preflight()
        for position in range(3):
            queries = [Mock(side_effect=KeyError), Mock(side_effect=KeyError), Mock(side_effect=KeyError)]
            queries[position].side_effect = None
            with patch.object(ollama, 'account_identity', return_value=None), \
                    patch.object(ollama.pwd, 'getpwuid', queries[0]), patch.object(ollama.grp, 'getgrgid', queries[1]), \
                    patch.object(ollama.grp, 'getgrnam', queries[2]), self.assertRaises(ValueError):
                ollama.account_preflight()

    def test_api_phase_refuses_nonprivate_network_before_requests(self):
        for interfaces in ([], [(1, 'lo'), (2, 'eth0')]):
            with patch.object(guest, 'guard'), patch.object(ollama, 'candidate', return_value={'version': '0.24.0'}), \
                    patch.object(ollama.socket, 'if_nameindex', return_value=interfaces), \
                    patch.object(ollama.bundle, 'daemon_response', side_effect=AssertionError('No API')), self.assertRaises(ValueError):
                ollama.check(RUN, 'api-root')

    def test_account_cleanup_handles_native_usergroup_removal_and_refuses_changed_groups(self):
        for remaining in (None, Mock(gr_gid=ollama.UID, gr_mem=[]), Mock(gr_gid=ollama.UID + 1, gr_mem=[]),
                          Mock(gr_gid=ollama.UID, gr_mem=['other-synthetic-user'])):
            query = Mock(side_effect=KeyError) if remaining is None else Mock(return_value=remaining)
            with patch.object(ollama, 'owned_account'), patch.object(ollama, 'account_identity', return_value=None), \
                    patch.object(ollama.grp, 'getgrnam', query), patch.object(guest, 'execute') as execute:
                valid = remaining is None or (remaining.gr_gid == ollama.UID and not remaining.gr_mem)
                if valid:
                    ollama.remove_account()
                else:
                    with self.assertRaises(ValueError):
                        ollama.remove_account()
                commands = [c.args[0] for c in execute.call_args_list]
                self.assertEqual(commands[0], ['userdel', 'ollama'])
                self.assertEqual(['groupdel', 'ollama'] in commands, remaining is not None and valid)

    def test_api_control_failure_and_success_both_stop_the_owned_private_service(self):
        good = json.dumps(dict(ready=True, version='0.24.0', empty_models=True))
        for reply, success in ((good, True), ('{"ready":true,"version":"wrong","empty_models":true}', False)):
            with patch.object(ollama, 'start_private', return_value=12345), \
                    patch.object(guest, 'execute', return_value=reply) as execute, \
                    patch.object(ollama, 'stop_private') as stop:
                if success:
                    ollama.api(RUN, '0.24.0')
                else:
                    with self.assertRaises(ValueError):
                        ollama.api(RUN, '0.24.0')
                stop.assert_called_once_with()
                command = execute.call_args.args[0]
                self.assertEqual(command[:5], ['nsenter', '--target', '12345', '--net', '--'])
                self.assertEqual(command[-2:], [RUN, 'api-root'])

    def test_start_failure_cleans_only_new_runtime_isolation_override(self):
        with tempfile.TemporaryDirectory() as temporary:
            dropin = Path(temporary) / 'ollama.service.d/99-sysworkspace-fixture.conf'
            with patch.object(ollama, 'DROPIN', dropin), patch.object(ollama, 'owned_account'), \
                    patch.object(ollama, 'activate_private', side_effect=ValueError('Start control failed')), \
                    patch.object(guest, 'execute') as execute, self.assertRaises(ValueError):
                ollama.start_private()
            self.assertFalse(dropin.exists())
            self.assertIn(['systemctl', 'stop', 'ollama.service'], [c.args[0] for c in execute.call_args_list])

    def test_process_credentials_use_all_kernel_status_ids_and_exact_executable(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            process = root / 'proc/12345'
            process.mkdir(parents=True)
            executable = root / 'ollama'
            executable.write_bytes(b'public fixture')
            (process / 'exe').symlink_to(executable)
            correct = '\t'.join([str(ollama.UID)] * 4)
            with patch.object(ollama, 'PROC', root / 'proc'), patch.object(ollama, 'BIN', executable):
                for ids, groups, matches in ((correct, correct, True), ('0\t0\t0\t0', correct, False),
                                             (str(ollama.UID), correct, False), (correct, '0\t0\t0\t0', False),
                                             (correct, correct + '\t0', False)):
                    (process / 'status').write_text('Uid:\t' + ids + '\nGid:\t' + groups + '\n')
                    self.assertEqual(ollama.process_matches(12345), matches)
                self.assertFalse(ollama.process_matches(True))
                self.assertFalse(ollama.process_matches(99999))
                (process / 'status').write_text('Uid:\t' + correct + '\nGid:\t' + correct + '\n')
                other = root / 'other'
                other.write_bytes(b'other fixture')
                with patch.object(ollama, 'BIN', other):
                    self.assertFalse(ollama.process_matches(12345))

    def test_simple_service_waits_for_verified_exec_instead_of_accepting_initial_fork(self):
        fields = dict(MainPID='12345', User='ollama', Group='ollama', PrivateNetwork='yes',
                      PrivateDevices='yes', NoNewPrivileges='yes', ActiveState='active')
        text = '\n'.join(k + '=' + v for k, v in fields.items())
        with patch.object(guest, 'execute', return_value=text), \
                patch.object(ollama, 'process_matches', side_effect=[False, False, True]) as matches, \
                patch.object(ollama.time, 'monotonic', return_value=0), patch.object(ollama.time, 'sleep') as sleep:
            self.assertEqual(ollama.activate_private(), 12345)
        self.assertEqual(matches.call_count, 3)
        self.assertEqual(sleep.call_count, 2)
        with patch.object(guest, 'execute', return_value=text), patch.object(ollama, 'process_matches', return_value=False), \
                patch.object(ollama.time, 'monotonic', side_effect=[0, 6]), self.assertRaises(ValueError):
            ollama.activate_private()

    def test_changed_bundle_refuses_removal_before_unlinking_anything(self):
        binary = Mock()
        with patch.object(ollama, 'installed', return_value={'different': True}), patch.object(ollama, 'BIN', binary), \
                self.assertRaises(ValueError):
            ollama.remove_bundle({}, {})
        binary.unlink.assert_not_called()

    def test_prerequisite_reuses_the_exact_existing_public_bubblewrap_pin(self):
        rows = packages.packages(ROOT)
        original = packages.vm_firewall_packages.packages(ROOT)
        self.assertEqual(rows, [r for r in original if r['name'] == 'bubblewrap'])
        self.assertEqual(len(rows), 1)

    def test_publication_prepares_binary_on_its_filesystem_and_library_beside_destination(self):
        shared_memory = Path('/dev/shm')
        if not shared_memory.is_dir():
            self.skipTest('Second disposable filesystem unavailable')
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory(dir=shared_memory) as second:
            root, other = Path(first), Path(second)
            if root.stat().st_dev == other.stat().st_dev:
                self.skipTest('Two distinct disposable filesystems are required')
            stage, library, binary = root / '.stage', root / 'ollama', other / 'ollama'
            (stage / 'bin').mkdir(parents=True)
            (stage / 'lib/ollama').mkdir(parents=True)
            (stage / 'bin/ollama').write_bytes(b'app')
            (stage / 'lib/ollama/public-fixture.so').write_bytes(b'library')
            expected = {'bin/ollama': dict(sha256=hashlib.sha256(b'app').hexdigest(), size=3, mode=0o755)}
            with patch.object(ollama, 'STAGE', stage), patch.object(ollama, 'LIB', library), patch.object(ollama, 'BIN', binary):
                ollama.publish_stage(expected)
            self.assertEqual(binary.read_bytes(), b'app')
            self.assertEqual(binary.stat().st_mode & 0o777, 0o755)
            self.assertEqual((library / 'public-fixture.so').read_bytes(), b'library')
            self.assertFalse(stage.exists())
            self.assertEqual(list(other.iterdir()), [binary])


if __name__ == '__main__':
    unittest.main()
