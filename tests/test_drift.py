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
        self.network = self.stack.enter_context(patch.object(drift.verification, 'observe', return_value={
            'status': 'ok', 'current': None, 'reason': None}))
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

    def test_file_drift_explains_metadata_dimensions_without_echoing_values(self):
        self.home.return_value = [dict(target='.zshrc', status='changed',
            current=dict(type='file', sha256='OLD_PRIVATE_VALUE', mode=0o600),
            desired=dict(type='file', sha256='NEW_PRIVATE_VALUE', mode=0o644))]
        row = self.collect(component='home:.zshrc')['resources'][0]
        self.assertEqual(row['difference_fields'], ['content', 'mode'])
        self.assertIn('content', row['reason'])
        self.assertIn('mode', row['reason'])
        self.assertNotIn('PRIVATE_VALUE', row['reason'])

    def test_file_type_difference_does_not_invent_missing_metadata_comparisons(self):
        self.home.return_value = [dict(target='.zshrc', status='changed',
            current=dict(type='symlink', link='PRIVATE_VALUE'),
            desired=dict(type='file', sha256='hash', mode=0o644))]
        row = self.collect(component='home:.zshrc')['resources'][0]
        self.assertEqual(row['difference_fields'], ['type'])
        self.assertNotIn('PRIVATE_VALUE', row['reason'])

    def test_unreadable_system_target_has_a_read_access_reason_not_an_absence_claim(self):
        data = self.collect(system_groups=['network'], component='system:/etc/firewalld/zones/tailscale.xml')
        row = next(r for r in data['resources'] if r['resource'] == 'system:/etc/firewalld/zones/tailscale.xml')
        self.assertEqual(row['status'], 'unknown')
        self.assertIn('read access', row['reason'])
        self.assertNotIn('absent', row['reason'])

    def test_unsupported_home_fragment_does_not_hide_other_selected_component_files(self):
        bad = '.config/hypr/dms/layout.lua'
        changed = '.config/dms/settings.json'
        def compare(home, profile, targets=None):
            if not targets or len(targets) != 1:
                raise ValueError('One component fragment is unsupported')
            target = targets[0]
            if target == bad:
                raise ValueError('Unsupported fixture geometry')
            state = dict(type='file', sha256='current', mode=0o644)
            return [dict(target=target, status='changed' if target == changed else 'ok',
                         current=state, desired=dict(state, sha256='desired' if target == changed else 'current'))]
        self.home.side_effect = compare
        data = self.collect(component='dms')
        rows = {r['resource']: r for r in data['resources'] if r['resource'].startswith('home:')}
        self.assertEqual(rows['home:' + bad]['status'], 'unknown')
        self.assertIn('fixture geometry', rows['home:' + bad]['reason'])
        self.assertEqual(rows['home:' + changed]['status'], 'drift')
        self.assertEqual(rows['home:.config/dms/monitors.json']['status'], 'ok')
        selected = set(self.home.call_args_list[0].args[2])
        retries = self.home.call_args_list[1:]
        self.assertEqual({call.args[2][0] for call in retries}, selected)
        self.assertTrue(all(len(call.args[2]) == 1 for call in retries))

    def test_incomplete_home_fallback_stays_unknown_without_inventing_absence(self):
        self.home.side_effect = [ValueError('Unavailable batch'), []]
        rows = self.collect(component='home:.zshrc')['resources']
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['status'], 'unknown')
        self.assertIn('Incomplete HOME comparison', rows[0]['reason'])
        self.assertEqual(self.home.call_count, 2)

    def test_refused_group_path_does_not_hide_other_selected_files_or_request_privilege(self):
        self.diff.side_effect = ValueError('group contains an unsafe path')
        def compare(entry, cache=None):
            if entry['path'] == '/usr/local/sbin/netmap-dump':
                raise ValueError('refused symbolic parent')
            return 'OK', entry, None
        with patch.object(system, 'compare_file', side_effect=compare) as single, \
                patch.object(system, 'read_privileged', side_effect=AssertionError('no privilege')):
            data = self.collect(system_groups=['network'], component='netmap')
        rows = {r['resource']: r for r in data['resources']}
        self.assertEqual(rows['system:/usr/local/sbin/netmap-dump']['status'], 'unknown')
        self.assertIn('symbolic parent', rows['system:/usr/local/sbin/netmap-dump']['reason'])
        self.assertEqual(rows['system:/etc/systemd/system/netmap-dump.service']['status'], 'ok')
        self.assertEqual(rows['system:/etc/polkit-1/rules.d/50-netmap-dump.rules']['status'], 'ok')
        self.assertEqual({call.args[0]['path'] for call in single.call_args_list},
                         {'/usr/local/sbin/netmap-dump', '/etc/systemd/system/netmap-dump.service',
                          '/etc/polkit-1/rules.d/50-netmap-dump.rules'})

    def test_single_target_fallback_preserves_unknown_and_real_drift_independently(self):
        self.diff.side_effect = ValueError('group read failed')
        def compare(entry, cache=None):
            return ('ROOT?' if 'polkit-1' in entry['path'] else 'UPDATE'), entry, None
        with patch.object(system, 'compare_file', side_effect=compare):
            rows = {r['resource']: r for r in self.collect(system_groups=['network'], component='netmap')['resources']}
        self.assertEqual(rows['system:/etc/polkit-1/rules.d/50-netmap-dump.rules']['status'], 'unknown')
        self.assertIn('read access', rows['system:/etc/polkit-1/rules.d/50-netmap-dump.rules']['reason'])
        self.assertEqual(rows['system:/etc/systemd/system/netmap-dump.service']['status'], 'drift')

    def test_observed_file_alias_selects_only_the_existing_home_comparison(self):
        target = '.config/projetos.example.toml'
        self.home.return_value = [dict(target=target, status='changed', current={'type': 'absent'},
                                      desired={'type': 'file'})]
        data = self.collect(component='observed-config:projetos.example.toml')
        self.assertEqual([r['resource'] for r in data['resources']], ['home:' + target])
        self.assertEqual(data['summary']['drift'], 1)
        self.assertEqual(self.home.call_args.args[2], [target])
        self.rpm.assert_not_called()
        self.units.assert_not_called()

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

    def test_network_checks_respect_selection_and_report_unknown(self):
        data = self.collect(system_groups=['journald'], component='routing')
        row = next(r for r in data['resources'] if r['resource'] == 'check:routing')
        self.assertEqual(row['status'], 'excluded')
        self.network.assert_not_called()
        self.network.return_value = {'status': 'unknown', 'current': None, 'reason': 'unavailable'}
        with contextlib.redirect_stdout(io.StringIO()) as output:
            code = ws.main(['drift', '--system-group', 'network', '--component', 'routing', '--check', '--json'])
        self.assertEqual(code, 2)
        row = next(r for r in json.loads(output.getvalue())['resources'] if r['resource'] == 'check:routing')
        self.assertEqual(row['status'], 'unknown')

    def test_runtime_differences_are_separate_from_persistent_drift(self):
        self.network.side_effect = lambda resource, root: {
            'status': 'drift' if resource.get('policy_scope') == 'runtime' else 'ok',
            'current': None, 'reason': 'fixture'}
        data = self.collect(system_groups=['network'], component='check:firewalld:tailscale:runtime')
        self.assertEqual(data['summary']['drift'], 1)
        self.assertEqual(data['summary']['runtime_differences'], 1)
        self.assertEqual(data['summary']['persistent_drift'], 0)
        self.assertEqual(data['resources'][0]['comparison_scope'], 'runtime-zone')

    def test_loaded_llmnr_mismatch_is_runtime_difference_with_no_reconciliation(self):
        self.network.return_value = {'status': 'drift', 'current': {'LLMNR': 'yes'}, 'reason': 'fixture'}
        data = self.collect(system_groups=['network'], component='check:resolved:llmnr')
        self.assertEqual(data['summary']['runtime_differences'], 1)
        self.assertEqual(data['summary']['persistent_drift'], 0)
        self.assertEqual(data['resources'][0]['comparison_scope'], 'effective-resolver-global')
        self.rpm.assert_not_called()

    def test_manual_prerequisite_reports_presence_without_claiming_installation_provenance(self):
        for have, status in [([], 'excluded'), ([{'name': 'coucou'}], 'ok')]:
            self.rpm.return_value = have
            data = self.collect(groups=['apps-extra'], component='package:coucou')
            row = data['resources'][0]
            self.assertEqual(row['status'], status)
            self.assertEqual(row['desired'], 'installed manually')
            self.assertIn('does not verify build provenance', row['reason'])

    def test_enablement_compared_but_running_state_is_not(self):
        data = self.collect(system_groups=['network'], component='routing')
        row = next(r for r in data['resources'] if r['resource'] == 'service:system:proton-tailscale-routing.service')
        self.assertEqual(row['status'], 'drift')
        self.units.return_value[0]['state'] = 'enabled'
        data = self.collect(system_groups=['network'], component='routing')
        self.assertEqual(data['summary']['drift'], 0)

    def test_component_activation_links_are_checked_as_files_without_querying_user_runtime(self):
        target = '.config/systemd/user/graphical-session.target.wants/protonvpn-app.service'
        self.home.return_value = [dict(target=target, status='changed', current={'type': 'absent'},
                                      desired={'type': 'symlink'})]
        data = self.collect(component='service:user:protonvpn-app.service')
        row = next(r for r in data['resources'] if r['resource'] == 'home:' + target)
        self.assertEqual(row['status'], 'drift')
        self.assertIn(target, self.home.call_args.args[2])
        self.units.assert_not_called()
        self.assertNotIn('enablement not declared', next(r for r in data['resources']
                         if r['resource'] == 'service:user:protonvpn-app.service')['reason'])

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

    def test_name_only_binary_does_not_silently_look_like_a_clean_desired_installation(self):
        data = self.collect(component='binary:ip')
        self.assertEqual(data['summary']['excluded'], 1)
        self.assertEqual(data['resources'][0]['resource'], 'binary:ip')
        self.assertIn('not a desired installation', data['resources'][0]['reason'])
        self.rpm.assert_not_called()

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
