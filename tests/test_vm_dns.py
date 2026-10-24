"""DNS experiments require a marked guest and never use the workstation resolver."""
import contextlib
import copy
import io
import ipaddress
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_dns as dns
import vm_dns_packages as packages
import vm_guest as guest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws

RUN = 'a' * 32


def record(kind='A', address='192.0.2.101'):
    return {'key': {'name': dns.NAMES[0], 'class': 1, 'type': 1 if kind == 'A' else 28},
            'address': list(ipaddress.ip_address(address).packed)}


class DNSVMTests(unittest.TestCase):
    def test_all_entrypoints_refuse_host_before_any_source_read_child_or_command(self):
        with patch.object(guest, 'ROOT', Path('/not-the-disposable-guest')), patch.object(
                guest, 'execute', side_effect=AssertionError('No native command')), patch.object(
                packages, 'install', side_effect=AssertionError('No prerequisites')), patch.object(
                dns.subprocess, 'Popen', side_effect=AssertionError('No server')):
            for phase in ('verify', 'verify-root', 'poweroff'):
                with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, 'only runs'):
                    dns.check(RUN, phase)
            with self.assertRaisesRegex(ValueError, 'only runs'):
                dns.exercise(RUN)
            for operation in (packages.bundle.install, packages.bundle.rollback):
                with self.assertRaisesRegex(ValueError, 'only runs'):
                    operation(packages, RUN)

    def test_preview_has_one_boot_pinned_dnsmasq_and_no_export_or_process(self):
        with patch.object(fedora_vm, 'export_index', side_effect=AssertionError('No export')), patch.object(
                fedora_vm.vm, 'run', side_effect=AssertionError('No command')), patch.object(
                dns.subprocess, 'Popen', side_effect=AssertionError('No VM')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'network-dns']), 0)
        value = json.loads(output.getvalue())
        self.assertFalse(value['execute'])
        self.assertEqual((value['boots'], value['power_cuts']), (1, 0))
        self.assertEqual([v['name'] for v in value['scenario_package_artifacts']], ['dnsmasq'])
        with patch.object(ws.subprocess, 'run') as execute, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'network-dns', '--json']), 0)
        execute.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'network-dns'])
        for environment in ('container', 'docker-config', 'dms-outputs'):
            with self.subTest(environment=environment), patch.object(ws.subprocess, 'run') as execute, self.assertRaises(ValueError):
                ws.main(['test', '--environment', environment, '--scenario', 'network-dns', '--execute'])
            execute.assert_not_called()

    def test_rpm_manifest_rejects_extra_scope_untrusted_origin_bad_types_or_unpinned_data(self):
        values = packages.packages()
        for field, bad in (('name', 'another-server'), ('evra', '0:2-1.fc44.i686'),
                ('url', 'https://example.com/unchecked.rpm'), ('filename', '../outside.rpm'),
                ('size', True), ('size', 0), ('sha256', 'unchecked')):
            value = copy.deepcopy(values)
            value[0][field] = bad
            with self.subTest(field=field, bad=bad), patch.object(packages.json, 'loads',
                    return_value={'schema': 1, 'packages': value}), self.assertRaises(ValueError):
                packages.packages()
        for value in ([], [*values, *values]):
            with patch.object(packages.json, 'loads', return_value={'schema': 1, 'packages': value}), self.assertRaises(ValueError):
                packages.packages()

    def test_records_require_exact_name_type_class_bytes_and_expected_synthetic_address(self):
        for kind, address in (('A', dns.ANSWERS[0][0]), ('AAAA', dns.ANSWERS[1][1])):
            value = record(kind, address)
            self.assertEqual(dns.answer(json.dumps(value), dns.NAMES[0], kind), address)
            value['address'] = address
            self.assertEqual(dns.answer(json.dumps(value), dns.NAMES[0], kind), address)
        for field, bad in (('name', 'other.test'), ('class', True), ('type', True), ('type', 28)):
            value = record()
            value['key'][field] = bad
            with self.subTest(field=field), self.assertRaises(ValueError):
                dns.answer(json.dumps(value), dns.NAMES[0], 'A')
        for address in ([192, 0, 2, True], [192, 0, 2], [192, 0, 2, 256], [8, 8, 8, 8], {}, '::1'):
            value = record()
            value['address'] = address
            with self.subTest(address=address), self.assertRaises(ValueError):
                dns.answer(json.dumps(value), dns.NAMES[0], 'A')
        for value in ({'error': 'NoNameServers'}, {'key': None, 'address': []}, [record()],
                      dict(record(), ignored='extra')):
            with self.subTest(value=value), self.assertRaises(ValueError):
                dns.answer(json.dumps(value), dns.NAMES[0], 'A')

    def test_query_only_uses_fixed_synthetic_names_and_disables_cache_synthesis_and_validation(self):
        with patch.object(guest, 'execute', return_value=json.dumps(record())) as execute:
            self.assertEqual(dns.query(dns.NAMES[0]), dns.ANSWERS[0][0])
        command = execute.call_args.args[0]
        self.assertIn('--protocol=dns', command)
        for flag in ('--cache=no', '--stale-data=no', '--synthesize=no', '--validate=no', '--search=no'):
            self.assertIn(flag, command)
        self.assertEqual(command[-2:], ['query', dns.NAMES[0]])
        for name, kind in (('example.com', 'A'), (dns.NAMES[0], 'TXT')):
            with patch.object(guest, 'execute', side_effect=AssertionError('No DNS query')), self.assertRaises(ValueError):
                dns.query(name, kind)

    def test_dnsmasq_is_namespace_only_and_cannot_read_hosts_resolvers_or_include_configs(self):
        command = dns.server_command('sw-dns-' + RUN[:12] + '-0', 0)
        self.assertEqual(command[:5], ['ip', 'netns', 'exec', 'sw-dns-' + RUN[:12] + '-0', '/usr/sbin/dnsmasq'])
        for flag in ('--conf-file=/dev/null', '--no-hosts', '--no-resolv', '--bind-interfaces', '--pid-file'):
            self.assertIn(flag, command)
        self.assertEqual([x for x in command if x.startswith('--address=')],
                         ['--address=/sysworkspace.test/' + value for value in dns.ANSWERS[0]])
        for namespace, index in (('other', 0), ('sw-dns-../../other', 0),
                                  ('sw-dns-' + RUN[:12] + '-1', 0), ('sw-dns-' + RUN[:12] + '-0', True)):
            with self.subTest(namespace=namespace, index=index), self.assertRaises(ValueError):
                dns.server_command(namespace, index)

    def test_cleanup_attempts_all_private_resources_even_after_stop_and_revert_failures(self):
        server = Mock()
        with patch.object(dns.processes, 'stop', side_effect=ValueError('fixture failure')), patch.object(
                guest, 'execute', side_effect=[ValueError('fixture failure'), '', '']) as execute:
            with self.assertRaisesRegex(ValueError, 'cleanup incomplete'):
                dns.cleanup([server], ['own-link'], ['own-link'], ['own-namespace'])
        self.assertEqual([c.args[0] for c in execute.call_args_list],
            [['resolvectl', '--no-ask-password', 'revert', 'own-link'],
             ['ip', 'link', 'del', 'own-link'], ['ip', 'netns', 'del', 'own-namespace']])

    def test_existing_root_domain_or_link_refuses_network_and_server_mutations(self):
        from workstation_core import network_checks
        for roots, link_rows, diagnostic in (([{'root_domain': True}], [], 'pre-existing root'),
                                            ([], [{'ifname': dns.LINKS[0]}], 'Fresh DNS fixture')):
            module = Mock()
            module.dns_links.return_value = roots
            with patch.object(guest, 'guard'), patch.object(network_checks, 'rede', return_value=module), \
                    patch.object(guest, 'execute', side_effect=['active', json.dumps(link_rows)]) as execute, \
                    patch.object(dns.subprocess, 'Popen', side_effect=AssertionError('No listener')):
                with self.subTest(roots=roots), self.assertRaisesRegex(ValueError, diagnostic):
                    dns.exercise(RUN)
            self.assertTrue(all(call.args[0][0] in ('systemctl', 'ip') for call in execute.call_args_list))
            self.assertFalse(any('add' in call.args[0] for call in execute.call_args_list))

    def test_failed_dns_exercise_recovers_only_its_existing_prerequisite_checkpoint(self):
        with patch.object(guest, 'guard'), patch.object(packages, 'install', return_value={'changed': False}), \
                patch.object(dns, 'exercise', side_effect=ValueError('fixture failure')), \
                patch.object(Path, 'exists', return_value=True), patch.object(packages, 'rollback') as rollback:
            with self.assertRaisesRegex(ValueError, 'fixture failure'):
                dns.check(RUN, 'verify-root')
        rollback.assert_called_once_with(RUN)


if __name__ == '__main__':
    unittest.main()
