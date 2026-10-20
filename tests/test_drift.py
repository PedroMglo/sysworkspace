"""Drift compares selected persistent intent; unavailable and runtime are distinct."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import workstation as ws
from workstation_core import drift


class DriftTests(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.rpm = self.stack.enter_context(patch.object(ws, 'collect_rpm', return_value=[]))
        self.tools = self.stack.enter_context(patch.object(drift.tool_state, 'observe', return_value={}))
        self.stack.enter_context(patch.object(drift, 'repository_state', return_value={'type': 'absent'}))
        self.stack.enter_context(patch.object(ws, 'collect_flatpak', return_value=[]))
        self.home = self.stack.enter_context(patch.object(ws, 'collect_managed', return_value=[
            dict(target='.zshrc', status='external', current={'type': 'external'}, desired={'type': 'external'})]))
        self.units = self.stack.enter_context(patch.object(ws, 'collect_units', return_value=[
            {'unit': 'proton-tailscale-routing.service', 'state': 'disabled'},
            {'unit': 'cockpit.socket', 'state': 'enabled'},
            {'unit': 'ollama.service', 'state': 'enabled'}]))
        self.diff = self.stack.enter_context(patch.object(system, 'diff', side_effect=lambda groups: [
            ('ROOT?' if 'firewalld' in f['path'] else 'OK', f, None) for f in system.files_for(groups)]))

    def collect(self, **kwargs):
        return drift.collect(ws, Path('/tmp/unused-home'), 'portable', **kwargs)

    def test_optional_packages_do_not_create_drift_without_selection(self):
        data = self.collect()
        ids = {r['resource'] for r in data['resources']}
        self.assertNotIn('package:tailscale', ids)
        data = self.collect(groups=['rede'], component='tailscale')
        row = next(r for r in data['resources'] if r['resource'] == 'package:tailscale')
        self.assertEqual(row['status'], 'drift')
        self.assertNotIn('home:.zshrc', {r['resource'] for r in data['resources']})

    def test_failed_rpm_probe_is_unknown_not_missing(self):
        self.rpm.side_effect = ValueError('unavailable')
        data = self.collect(groups=['rede'], component='tailscale')
        row = next(r for r in data['resources'] if r['resource'] == 'package:tailscale')
        self.assertEqual(row['status'], 'unknown')

    def test_enablement_compared_but_running_state_is_not(self):
        data = self.collect(system_groups=['network'], component='routing')
        row = next(r for r in data['resources'] if r['resource'] == 'service:system:proton-tailscale-routing.service')
        self.assertEqual(row['status'], 'drift')
        self.units.return_value[0]['state'] = 'enabled'
        data = self.collect(system_groups=['network'], component='routing')
        self.assertEqual(data['summary']['drift'], 0)

    def test_unreadable_system_files_are_unknown_and_external_home_excluded(self):
        data = self.collect(system_groups=['network'])
        rows = {r['resource']: r for r in data['resources']}
        self.assertEqual(rows['system:/etc/firewalld/zones/tailscale.xml']['status'], 'unknown')
        self.assertEqual(rows['home:.zshrc']['status'], 'excluded')

    def test_missing_conditional_unit_is_excluded_but_failed_probe_unknown(self):
        self.units.return_value = []
        data = self.collect(system_groups=['ollama'])
        rows = [r for r in data['resources'] if r['resource'].startswith('system:')]
        self.assertTrue(rows)
        self.assertTrue(all(r['status'] == 'excluded' for r in rows))
        self.units.side_effect = ValueError('no bus')
        data = self.collect(system_groups=['ollama'])
        rows = [r for r in data['resources'] if r['resource'].startswith('system:')]
        self.assertTrue(all(r['status'] == 'unknown' for r in rows))

    def test_check_exit_code_and_json_report_incompleteness(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            code = ws.main(['drift', '--system-group', 'network', '--component', 'firewall', '--json', '--check'])
        self.assertEqual(code, 2)
        self.assertGreater(json.loads(output.getvalue())['summary']['unknown'], 0)

    def test_unknown_component_and_group_are_errors(self):
        with self.assertRaises(ValueError):
            self.collect(component='nonexistent')
        with self.assertRaises(ValueError):
            self.collect(system_groups=['nonexistent'])

    def test_tool_read_failure_is_unknown_instead_of_clean(self):
        self.tools.side_effect = ValueError('metadata unavailable')
        data = self.collect(component='tool:uv:bandit')
        self.assertEqual(data['summary']['unknown'], 1)
        self.assertEqual(data['resources'][0]['status'], 'unknown')

    def test_tool_presence_version_information_and_manual_provenance(self):
        self.tools.return_value = {'bandit': {'version': '999', 'registry': 'pypi'}}
        data = self.collect(component='tool:uv:bandit')
        self.assertEqual(data['resources'][0]['status'], 'ok')
        self.assertIn('informational', data['resources'][0]['reason'])
        self.tools.return_value['bandit']['registry'] = 'manual'
        self.assertEqual(self.collect(component='tool:uv:bandit')['summary']['unknown'], 1)
        self.tools.return_value = {}
        self.assertEqual(self.collect(component='tool:uv:bandit')['summary']['drift'], 1)
