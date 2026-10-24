"""Runtime queries group host metadata without widening into workload management."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, coverage, effective_units, ownership_observations


class ContainerHostTests(unittest.TestCase):
    def test_offline_runtime_paths_preserve_sources_and_workload_boundaries(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline only')):
            data = catalog.build()
            for name, expected_paths in (('docker-host', 4), ('podman-host', 10), ('libvirt-host', 9)):
                view = catalog.inspect(data, name)
                self.assertEqual(view['resource']['classification'], 'EXTERNAL')
                self.assertFalse(view['resource']['declarative'])
                self.assertEqual(view['procedures']['change'], 'domains/containers/HOST.md')
                paths = coverage.paths(ws.ROOT, data, resource=name)
                reviewed_host_files = {
                    'docker-host': ['system:/etc/docker/daemon.json'],
                    'podman-host': [],
                    'libvirt-host': ['system:/etc/udev/rules.d/99-sandisk-extreme-libvirt.rules'],
                }[name]
                self.assertTrue(all((p['manager'] == 'packages' and p['resource'].startswith(('repository:', 'rpm-key:')))
                                    or (p['manager'] == 'system' and p['resource'] in reviewed_host_files)
                                    for p in paths['resources']))
                self.assertEqual(len(paths['external_locations']), expected_paths)
                self.assertTrue(all(p['source'] is None for p in paths['external_locations']))
                self.assertTrue(all(p['target'].startswith(('/etc/', '/usr/share/containers/'))
                                    for p in paths['external_locations']))
                managed_files = [r['id'] for r in view['resources'] if r['kind'] in ('home', 'system')]
                self.assertEqual(managed_files, reviewed_host_files)
                self.assertTrue(all('desired' not in r for r in view['resources'] if r['kind'] == 'service'))

    def test_missing_provider_observations_do_not_break_queries_or_invent_package_installation(self):
        with patch.object(ownership_observations, 'load', return_value=None):
            data = catalog.build()
            view = catalog.inspect(data, 'podman-host')
            selected = effective_units.selection(data, 'podman-host')
        self.assertEqual(len(selected), 13)
        self.assertNotIn('package:podman', {r['id'] for r in view['resources']})
        self.assertTrue(all('origin_owner' not in r for r in view['resources'] if r['kind'] == 'service'))
        self.assertFalse(view['resource']['declarative'])

    def test_component_selection_is_bounded_and_includes_both_podman_scopes(self):
        data = catalog.build()
        counts = {'docker-host': 3, 'podman-host': 13, 'libvirt-host': 31, 'containers': 47}
        for name, count in counts.items():
            selected = effective_units.selection(data, name)
            self.assertEqual(len(selected), count)
            self.assertLessEqual(count, effective_units.MAX_UNITS)
            self.assertTrue(all(not unit.endswith('@.service') for _, unit in selected))
        podman = effective_units.selection(data, 'podman-host')
        self.assertEqual({scope for scope, _ in podman}, {'system', 'user'})
        self.assertEqual(effective_units.selection(data, 'docker-host'),
                         [('system', 'containerd.service'), ('system', 'docker.service'), ('system', 'docker.socket')])
        self.assertNotIn(('system', 'docker.service'), effective_units.selection(data, 'libvirt-host'))

    def test_missing_service_capture_keeps_queries_symbolic_without_claiming_presence_or_enablement(self):
        real = catalog.read

        def read(root, name):
            return dict(schema=1, system=[], user=[]) if name == 'observed/services' else real(root, name)

        with patch.object(catalog, 'read', side_effect=read), \
                patch.object(ownership_observations, 'load', return_value=None):
            data = catalog.build()
            selected = effective_units.selection(data, 'containers')
        self.assertEqual(len(selected), 47)
        unit = catalog.resolve(data, 'service:system:docker.service')
        self.assertTrue(unit['query_reference'])
        self.assertEqual(unit['observed'], 'unknown')
        self.assertFalse(unit['declarative'])
        self.assertNotIn('desired', unit)
        self.assertEqual(unit['responsibilities']['activation']['declared'], [])

    def test_query_contract_rejects_invalid_service_references_and_duplicate_members(self):
        real = catalog.read
        for members in (['service:root:docker.service'], ['service:system:/private/secret.service'],
                        ['service:system'], ['service:system:docker.service'] * 2, None):
            def read(root, name):
                data = real(root, name)
                if name == 'catalog':
                    next(c for c in data['components'] if c['id'] == 'docker-host')['resources'] = members
                return data

            with self.subTest(members=members), patch.object(catalog, 'read', side_effect=read):
                with self.assertRaises(ValueError):
                    catalog.build()
        with patch.object(catalog, 'read') as mocked:
            def excessive(root, name):
                data = real(root, name)
                if name == 'catalog':
                    next(c for c in data['components'] if c['id'] == 'docker-host')['resources'] = [
                        'service:system:x' + str(i) + '.service' for i in range(65)]
                return data
            mocked.side_effect = excessive
            data = catalog.build()
        with self.assertRaises(ValueError):
            effective_units.selection(data, 'docker-host')

    def test_live_adapter_queries_only_selected_units_and_does_not_follow_workload_endpoints(self):
        data = catalog.build()
        original = copy.deepcopy(data)
        calls = []

        def command(argv):
            calls.append(argv)
            name = argv[-1]
            self.assertEqual(argv[0], 'systemctl')
            self.assertIn('show', argv)
            self.assertIn('--no-ask-password', argv)
            self.assertEqual(argv[-2], '--')
            self.assertFalse(set(argv) & {'start', 'restart', 'reload', 'enable', 'sudo', '--all'})
            fields = dict(Id=name, Names=name, LoadState='loaded', Transient='no', NeedDaemonReload='no',
                          FragmentPath='/usr/lib/systemd/system/' + name, DropInPaths='',
                          **{key: '' for key in effective_units.FORWARD})
            fields['Wants'] = 'example-workload.service'
            return '\n'.join(key + '=' + value for key, value in fields.items())

        result = effective_units.collect(data, 'docker-host', command=command)
        self.assertTrue(result['complete'])
        self.assertEqual(len(calls), 3)
        self.assertEqual({argv[-1] for argv in calls}, {'containerd.service', 'docker.service', 'docker.socket'})
        self.assertTrue(any(r['id'].endswith(':example-workload.service') for r in result['resources']))
        self.assertFalse(any(argv[-1] == 'example-workload.service' for argv in calls))
        self.assertEqual(data, original)

    def test_central_cli_preserves_explicit_application_query_and_routes_runtime_live_inspection(self):
        data = catalog.build()
        expected = catalog.inspect(data, 'app:docker')
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline only')):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(ws.main(['inspect', 'app:docker', '--json']), 0)
        self.assertEqual(json.loads(output.getvalue()), expected)
        observed = dict(schema=1, selection=dict(resource='component:docker-host'), complete=True, fresh=True)
        with patch.object(effective_units, 'collect', return_value=observed) as collect:
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(ws.main(['inspect', 'docker-host', '--live', '--origins', '--json']), 0)
        self.assertEqual(json.loads(output.getvalue())['effective_systemd'], observed)
        self.assertEqual(collect.call_args.args[1], 'docker-host')
        self.assertEqual(collect.call_args.kwargs, {'origins': True})


if __name__ == '__main__':
    unittest.main()
