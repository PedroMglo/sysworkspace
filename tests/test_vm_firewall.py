"""Firewall integration is opt-in, derived and guarded before host access."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_firewall as firewall
import vm_firewall_packages as packages
import vm_firewall_traffic as traffic
import vm_guest as guest
import vm_runtime as runtime
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import workstation as ws
from workstation_core import network_checks
from test_vm_auth_packages import BASE, RUN_ID, fixture


class FirewallVMTests(unittest.TestCase):
    def test_all_phases_and_traffic_refuse_host_before_reads_commands_or_children(self):
        with patch.object(guest, 'ROOT', Path('/not-a-guest')), \
                patch.object(guest, 'execute', side_effect=AssertionError('No command')), \
                patch.object(firewall, 'policy', side_effect=AssertionError('No manifest')), \
                patch.object(traffic.subprocess, 'Popen', side_effect=AssertionError('No server')):
            for phase in ('apply', 'rollback', 'verify', 'apply-root', 'rollback-root',
                          'verify-root', 'interrupt-root', 'reboot', 'poweroff'):
                with self.subTest(phase=phase), self.assertRaisesRegex(ValueError, 'only runs'):
                    firewall.check(RUN_ID, phase)
            with self.assertRaisesRegex(ValueError, 'only runs'):
                traffic.exercise(RUN_ID, {})
            for operation in (packages.install, packages.rollback):
                with self.assertRaisesRegex(ValueError, 'only runs'):
                    operation(RUN_ID)

    def test_zone_payload_reuses_sources_and_excludes_other_network_files_and_actions(self):
        original = system.transaction(['network'], compile_selinux=False)
        payload = firewall.policy(system)
        self.assertEqual(tuple(row['path'] for row in payload['files']), firewall.TARGETS)
        self.assertEqual(payload['actions'], [dict(kind='firewall-reload', group='network', watch=['/etc/firewalld/'])])
        for row in payload['files']:
            self.assertIn(row, original['files'])
        for change in ('missing', 'duplicate', 'owner', 'mode', 'reload'):
            invalid = copy.deepcopy(original)
            row = next(r for r in invalid['files'] if r['path'] == firewall.TARGETS[0])
            if change == 'missing':
                invalid['files'].remove(row)
            elif change == 'duplicate':
                invalid['files'].append(row)
            elif change in ('owner', 'mode'):
                row[change] = 'nobody:nobody' if change == 'owner' else '0o666'
            else:
                invalid['actions'] = []
            with self.subTest(change=change), patch.object(system, 'transaction', return_value=invalid), self.assertRaises(ValueError):
                firewall.policy(system)

    def test_synthetic_lan_is_derived_and_ambiguous_or_overlapping_scope_is_rejected(self):
        desired = network_checks.zone_contract(system.wanted(firewall.TARGETS[0]).decode())
        self.assertEqual(str(traffic.fixture_network(desired)), '192.168.68.0/22')
        for network in ('10.30.0.0/24', '172.20.0.0/24'):
            candidate = copy.deepcopy(desired)
            candidate['rich rules'] = [['rule', 'family=ipv4', 'source', 'address=' + network, 'name=ssh', 'accept']]
            self.assertEqual(str(traffic.fixture_network(candidate)), network)
        for rules in ([], [['source', 'address=10.0.0.0/8', 'name=ssh', 'family=ipv4', 'accept']],
                      [['source', 'address=198.18.0.0/24', 'name=ssh', 'family=ipv4', 'accept']],
                      [*desired['rich rules'], ['source', 'address=10.0.0.0/24', 'name=ssh', 'family=ipv4', 'accept']]):
            with self.subTest(rules=rules), self.assertRaises(ValueError):
                traffic.fixture_network(dict(desired, **{'rich rules': rules}))

    def test_preview_uses_only_vm_and_exposes_fixed_signed_bundle_without_tools(self):
        with patch.object(fedora_vm.vm, 'run', side_effect=AssertionError('Preview only')), \
                patch.object(fedora_vm, 'export_index', side_effect=AssertionError('No export')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'firewall-zones']), 0)
        result = json.loads(output.getvalue())
        self.assertFalse(result['execute'])
        self.assertEqual((result['boots'], result['power_cuts']), (3, 0))
        self.assertEqual([row['name'] for row in result['scenario_package_artifacts']], list(packages.NAMES))
        with patch.object(ws.subprocess, 'run') as command, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['test', '--environment', 'vm', '--scenario', 'firewall-zones', '--json']), 0)
        command.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['command'][-2:], ['--scenario', 'firewall-zones'])
        for environment in ('container', 'dms-outputs', 'docker-config'):
            with self.subTest(environment=environment), patch.object(ws.subprocess, 'run') as command, self.assertRaises(ValueError):
                ws.main(['test', '--environment', environment, '--scenario', 'firewall-zones', '--execute'])
            command.assert_not_called()

    def test_firewall_manifest_cannot_add_packages_architectures_origins_or_shared_runtime(self):
        with fixture(api=packages) as (root, values, *_):
            path = root / 'automation/testing' / packages.MANIFEST
            for field, bad in [('name', 'iptables'), ('evra', '0:1-1.fc44.i686'), ('url', 'https://example.com/rpm'),
                               ('filename', '../outside.rpm'), ('size', True), ('sha256', 'unchecked')]:
                data = dict(schema=1, packages=copy.deepcopy(values))
                data['packages'][0][field] = bad
                path.write_text(json.dumps(data))
                with self.subTest(field=field), self.assertRaises(ValueError):
                    packages.packages(root)
            for data in (dict(schema=True, packages=values), dict(schema=1, packages=values[::-1]),
                         dict(schema=1, packages=values + values[:1])):
                path.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    packages.packages(root)
            (root / 'automation/testing/runtime-packages.json').write_text(json.dumps(dict(schema=1, packages=values)))
            with self.assertRaises(ValueError):
                runtime.packages(root)

    def test_shared_bundle_preserves_baseline_idempotence_and_partial_recovery_for_firewall(self):
        with fixture(existing=('python3-nftables',), api=packages) as (_, _, current, calls, _, _):
            baseline = set(current)
            self.assertTrue(packages.install(RUN_ID)['changed'])
            self.assertFalse(packages.install(RUN_ID)['changed'])
            recovered = packages.rollback(RUN_ID)
            self.assertEqual(len(recovered['removed_only_added_packages']), 5)
            self.assertEqual(current, baseline)
            self.assertTrue(packages.rollback(RUN_ID)['original_package_inventory_restored'])
            self.assertEqual(sum('install' in argv for argv in calls), 1)
        with fixture(api=packages) as (_, values, current, _, fail, _):
            fail['install'] = True
            with self.assertRaisesRegex(ValueError, 'partial'):
                packages.install(RUN_ID)
            self.assertIn(packages.expected(values[0]), current)
            self.assertEqual(packages.rollback(RUN_ID)['removed_only_added_packages'], ['bubblewrap'])
            self.assertEqual(current, set(BASE))

    def test_firewall_bundle_rejects_bad_artifact_before_any_checkpoint_or_dnf(self):
        for failure in ('hash', 'signature', 'identity'):
            with self.subTest(failure=failure), fixture(api=packages) as (root, values, _, calls, fail, _):
                if failure == 'hash':
                    (root / 'local' / packages.STAGING / values[-1]['filename']).write_bytes(b'bad')
                else:
                    fail[failure] = True
                with self.assertRaises(ValueError):
                    packages.install(RUN_ID)
                self.assertFalse(packages.JOURNAL.exists())
                self.assertFalse(any(argv[0] == '/usr/bin/dnf' for argv in calls))


if __name__ == '__main__':
    unittest.main()
