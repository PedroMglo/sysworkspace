"""Docker file reconstruction is opt-in, closed and refuses the workstation."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import Mock, patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_common as vm
import vm_docker_daemon as fixture
import vm_docker_packages as packages
import vm_docker_parser as parser_fixture
import vm_firewall_packages
import vm_guest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import workstation as ws

ROOT = Path(__file__).resolve().parents[1]


class DockerDaemonVMTests(unittest.TestCase):
    def test_preview_never_fetches_opens_artifacts_or_launches(self):
        with patch.object(vm, 'run', side_effect=AssertionError('No commands')), patch.object(
                fedora_vm, 'export_index', side_effect=AssertionError('No export')), patch.object(
                parser_fixture, 'prepare', side_effect=AssertionError('No artifact')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', fixture.GROUP]), 0)
        result = json.loads(output.getvalue())
        self.assertFalse(result['execute'])
        self.assertEqual(result['boots'], 3)
        self.assertIn('no Docker RPM installation', result['scope'])

    def test_all_guest_phases_refuse_the_host_before_paths_packages_or_commands(self):
        with patch.object(vm_guest, 'ROOT', Path('/not-a-disposable-guest')), patch.object(
                vm_guest, 'execute', side_effect=AssertionError('No commands')), patch.object(
                packages, 'install', side_effect=AssertionError('No packages')):
            for phase in fixture.PHASES:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    fixture.check('a' * 32, phase)

    def test_guest_requires_enforcing_before_artifacts_or_payloads(self):
        with patch.object(vm_guest, 'guard'), patch.object(vm_guest, 'execute', return_value='Permissive\n'), \
                patch.object(parser_fixture, 'specification', side_effect=AssertionError('No artifact metadata')):
            for phase in [p for p in fixture.PHASES if p.endswith('-root')]:
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    fixture.check('a' * 32, phase)

    def test_payload_rejects_expanded_writes_ownership_and_daemon_actions(self):
        payload = fixture.policy(system)
        for kind in ('group', 'path', 'owner', 'mode', 'file', 'action'):
            changed = copy.deepcopy(payload)
            if kind == 'group':
                changed['groups'].append('network')
            elif kind == 'file':
                changed['files'].append(dict(changed['files'][0]))
            elif kind == 'action':
                changed['actions'].append(dict(kind='restart', unit='docker.service'))
            else:
                changed['files'][0][kind] = {'path': '/etc/another.conf', 'owner': 'docker:docker', 'mode': '0666'}[kind]
            with self.subTest(kind=kind), patch.object(system, 'transaction', return_value=changed), self.assertRaises(ValueError):
                fixture.policy(system)

    def test_runtime_state_or_unit_prevents_a_false_file_only_proof(self):
        for occupied in ('/var/lib/docker', '/run/docker.sock', '/etc/systemd/system/docker.service', '/usr/lib/systemd/system/docker.service'):
            with patch.object(fixture.os.path, 'lexists', side_effect=lambda p: p == occupied), self.assertRaises(ValueError):
                fixture.no_runtime_state()
        with patch.object(fixture.os.path, 'lexists', return_value=False):
            fixture.no_runtime_state()

    def test_bubblewrap_pin_is_shared_and_the_checkpoint_is_separate(self):
        selected = packages.packages(ROOT)
        self.assertEqual(selected, [r for r in vm_firewall_packages.packages(ROOT) if r['name'] == 'bubblewrap'])
        self.assertEqual(packages.CACHE, vm_firewall_packages.CACHE)
        self.assertNotEqual(packages.JOURNAL, vm_firewall_packages.JOURNAL)
        self.assertIs(fedora_vm.SCENARIO_PACKAGES[fixture.GROUP], packages)

    def test_cli_delegates_only_the_vm_and_keeps_candidate_contracts(self):
        with patch.object(ws.subprocess, 'run') as executed, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', fixture.GROUP, '--json']), 0)
        executed.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', fixture.GROUP])
        for args in (['--environment', 'container'], ['--environment', 'docker-config'],
                     ['--environment', 'vm', '--candidate', '/unopened/private']):
            with patch.object(ws.subprocess, 'run') as executed, self.assertRaises(ValueError):
                ws.main(['test', *args, '--scenario', fixture.GROUP, '--execute'])
            executed.assert_not_called()


class DockerParserInputTests(unittest.TestCase):
    def test_specification_refuses_other_urls_signers_members_and_unbounded_sizes(self):
        original = parser_fixture.specification(ROOT)
        variants = [dict(original, schema=True), dict(original, member=None)]
        for section, field, value in (('package', 'url', 'https://unreviewed.invalid/parser'),
                ('package', 'evra', '3:29.9.2-1.fc43.x86_64'), ('key', 'fingerprint', 'A' * 40),
                ('member', 'path', '/usr/bin/another'), ('member', 'size', 1024**3),
                ('proxy', 'path', '/home/private/proxy'),
                ('package', 'size', True), ('key', 'sha256', None)):
            changed = copy.deepcopy(original)
            changed[section][field] = value
            variants.append(changed)
        for data in variants:
            with self.subTest(data=data), patch.object(parser_fixture.json, 'loads', return_value=data), self.assertRaises(ValueError):
                parser_fixture.specification(ROOT)

    def test_private_trust_and_signed_member_metadata_are_required(self):
        spec = parser_fixture.specification(ROOT)
        member = spec['member']
        header = f"docker-ce\n{spec['package']['evra']}\n8\n{member['path']}\t{member['size']}\t100755\t{member['sha256']}\n"
        proxy = spec['proxy']
        header += f"{proxy['path']}\t{proxy['size']}\t100755\t{proxy['sha256']}\n"
        signature = 'key fingerprint: ' + parser_fixture.FINGERPRINT.lower() + ': OK'
        for signed, metadata in ((signature, header), ('untrusted', header), (signature, header.replace('100755', '120777')),
                                 (signature, header + header.splitlines()[-1] + '\n'), (signature, header.replace('\n8\n', '\n1\n')),
                                 (signature, '\n'.join(header.splitlines()[:-1]) + '\n')):
            with tempfile.TemporaryDirectory() as temporary:
                directory = Path(temporary)
                with patch.object(vm, 'run', side_effect=['', signed, metadata]) as execute:
                    if signed == signature and metadata == header:
                        parser_fixture.signed_member(directory / 'public.rpm', directory / 'public.asc', spec, directory)
                    else:
                        with self.assertRaises(ValueError):
                            parser_fixture.signed_member(directory / 'public.rpm', directory / 'public.asc', spec, directory)
                for call in execute.call_args_list[:2]:
                    command = call.args[0]
                    self.assertIn('--dbpath', command)
                    self.assertEqual(command[command.index('--dbpath') + 1], str(directory / 'rpmdb'))
                    self.assertIn('--noplugins', command)

    def test_bad_cached_rpm_fails_before_commands_or_publication(self):
        spec = parser_fixture.specification(ROOT)
        with tempfile.TemporaryDirectory() as temporary:
            cache = Path(temporary)
            directory = cache / parser_fixture.CACHE
            directory.mkdir()
            (directory / spec['package']['filename']).write_bytes(b'not a reviewed RPM')
            with patch.object(vm, 'run', side_effect=AssertionError('No command')), self.assertRaises(ValueError):
                parser_fixture.prepare(ROOT, cache)
            self.assertFalse((directory / parser_fixture.ARTIFACT).exists())

    def test_failed_extraction_kills_child_and_limits_private_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            child = Mock()
            child.poll.return_value = None
            child.wait.return_value = 1
            with patch.object(parser_fixture.subprocess, 'Popen', return_value=child), patch.object(
                    parser_fixture.subprocess, 'run', return_value=Mock(returncode=1)) as execute, self.assertRaises(ValueError):
                parser_fixture.extract(directory / 'pinned.rpm', directory / 'private', directory, 100, '/usr/bin/dockerd')
            child.kill.assert_called_once_with()
            command = execute.call_args.args[0]
            self.assertEqual(command[:3], ['/usr/bin/prlimit', '--fsize=100:100', '--'])
            self.assertIn('--to-stdout', command)
            self.assertEqual(command[-1], './usr/bin/dockerd')
            self.assertEqual(execute.call_args.kwargs['env'], dict(PATH='/usr/bin', HOME=str(directory), LC_ALL='C'))


if __name__ == '__main__':
    unittest.main()
