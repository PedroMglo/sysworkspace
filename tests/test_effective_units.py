"""Read effective systemd relations through mocks; never load or change real units."""
import contextlib
import copy
import io
import json
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, effective_units as live, unit_relations

OWN = 'service:system:owned.service'
PEER = 'service:system:peer.service'


def fixture(names=('owned.service',)):
    return dict(resources=[{'id': 'component:example', 'kind': 'component'},
                           *[{'id': 'service:system:' + n, 'kind': 'service'} for n in names],
                           {'id': PEER, 'kind': 'service'}],
        relations=[*[{'source': 'component:example', 'target': 'service:system:' + n, 'relation': 'includes'} for n in names],
                   {'source': OWN, 'target': PEER, 'relation': 'after', 'scope': 'declared-source',
                    'evidence': {'path': 'reviewed.service', 'text': 'After=peer.service'}},
                   {'source': OWN, 'target': PEER, 'relation': 'wanted-by', 'scope': 'declared-source',
                    'evidence': {'path': 'reviewed.service', 'text': 'WantedBy=peer.service'}}])


def response(name='owned.service', **changes):
    fields = dict(Id=name, Names=name, LoadState='loaded', Transient='no', NeedDaemonReload='no',
                  FragmentPath='/etc/systemd/system/' + name,
                  DropInPaths='/usr/lib/systemd/system/service.d/10-vendor.conf',
                  **{key: '' for key in live.FORWARD.keys() | live.REVERSE.keys()})
    fields['After'] = 'peer.service'
    fields.update(changes)
    return '\n'.join(key + '=' + value for key, value in fields.items() if value is not None)


class EffectiveUnitsTests(unittest.TestCase):
    def test_unit_target_contract_is_shared_and_does_not_infer_wants_directory(self):
        self.assertEqual(unit_relations.unit_for_target('.config/systemd/user/example.service.d/20-custom.conf'),
                         ('user', 'example.service'))
        self.assertEqual(unit_relations.unit_for_target('/etc/systemd/system/data.mount'), ('system', 'data.mount'))
        self.assertIsNone(unit_relations.unit_for_target('.config/systemd/user/session.target.wants/peer.service'))
        self.assertIsNone(unit_relations.unit_for_target('/private/peer.service'))

    def test_observation_is_one_hop_membership_only_and_does_not_adopt_or_mutate(self):
        data = fixture()
        before = copy.deepcopy(data)
        seen = []
        def command(argv):
            seen.append(argv)
            return response()
        snapshot = live.collect(data, 'example', command=command)
        self.assertTrue(snapshot['complete'])
        self.assertTrue(snapshot['fresh'])
        self.assertEqual(snapshot['selection']['units'], [OWN])
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0][-2:], ['--', 'owned.service'])
        self.assertIn('--no-ask-password', seen[0])
        self.assertFalse(any(x in seen[0] for x in ('start', 'reload', 'sudo', '--all')))
        self.assertTrue(all(not r['declarative'] and 'desired' not in r for r in snapshot['resources']))
        self.assertEqual(snapshot['comparison'][0]['status'], 'present')
        self.assertEqual(snapshot['comparison'][1]['status'], 'excluded')
        self.assertEqual(data, before)

    def test_user_scope_and_configured_file_are_resolved_without_dependency_expansion(self):
        data = dict(resources=[{'id': 'home:unit', 'kind': 'home',
                                'target': '.config/systemd/user/example.service.d/20-policy.conf'}], relations=[])
        seen = []
        def command(argv):
            seen.append(argv)
            return response('example.service')
        result = live.collect(data, 'home:unit', command=command)
        self.assertEqual(result['selection']['units'], ['service:user:example.service'])
        self.assertIn('--user', seen[0])
        self.assertTrue(all(e['source'].startswith('service:user:') for e in result['relations']))

    def test_empty_property_is_known_but_missing_property_is_unknown(self):
        for value, status, complete in [('', 'not-reported', True), (None, 'unknown', False)]:
            with self.subTest(value=value):
                snapshot = live.collect(fixture(), 'example', command=lambda argv: response(After=value))
                self.assertEqual(snapshot['complete'], complete)
                self.assertEqual(snapshot['comparison'][0]['status'], status)
        snapshot = live.collect(fixture(), 'example', command=lambda argv: response(After=None, Wants='peer.service'))
        self.assertIn('wants', {e['relation'] for e in snapshot['relations']})

    def test_known_selected_aliases_are_canonicalized_without_querying_endpoints(self):
        data = fixture(('alias.service',))
        data['relations'].append({'source': 'service:system:alias.service', 'target': PEER,
                                  'relation': 'after', 'scope': 'declared-source', 'evidence': 'reviewed'})
        snapshot = live.collect(data, 'example', command=lambda argv: response(Names='owned.service alias.service'))
        self.assertEqual(snapshot['units'][0]['id'], OWN)
        self.assertEqual(snapshot['comparison'][-1]['status'], 'present')
        self.assertEqual(snapshot['relations'][0]['source'], OWN)

    def test_reverse_relations_preserve_direction_and_ordering_type(self):
        snapshot = live.collect(fixture(), 'example', reverse=True,
            command=lambda argv: response(WantedBy='consumer.service', Before='later.service', After='earlier.service',
                                          TriggeredBy='activation.socket'))
        edges = {(e['source'], e['relation'], e['target']) for e in snapshot['relations']}
        self.assertIn(('service:system:consumer.service', 'wants', OWN), edges)
        self.assertIn(('service:system:later.service', 'after', OWN), edges)
        self.assertIn(('service:system:earlier.service', 'before', OWN), edges)
        self.assertIn(('service:system:activation.socket', 'triggers', OWN), edges)
        self.assertTrue(all(e['effective'] and e['scope'] == 'effective-systemd' for e in snapshot['relations']))
        forward = live.collect(fixture(), 'example', command=lambda argv: response(Triggers='worker.service'))
        self.assertIn('triggers', {e['relation'] for e in forward['relations']})

    def test_masked_missing_or_malformed_units_never_prove_absent_dependencies(self):
        for text in [response(LoadState='masked'), response(LoadState='not-found'), response(LoadState='error'),
                     response(Id=None), response(Names='different.service'), response() + '\nAfter=duplicate.service']:
            with self.subTest(text=text[:70]):
                snapshot = live.collect(fixture(), 'example', command=lambda argv: text)
                self.assertFalse(snapshot['complete'])
                self.assertEqual(snapshot['relations'], [])
                self.assertEqual(snapshot['comparison'][0]['status'], 'unknown')

    def test_private_paths_errors_and_non_allowlisted_fields_are_not_retained(self):
        text = response(FragmentPath='/private/PRIVATE_PATH/file.service', DropInPaths='/private/PRIVATE_PATH/one.conf',
                        Environment='PRIVATE_TOKEN', After='/private/PRIVATE_PATH/invalid.service', Wants='peer.service')
        snapshot = live.collect(fixture(), 'example', command=lambda argv: text)
        self.assertNotIn('PRIVATE', json.dumps(snapshot))
        self.assertEqual(snapshot['units'][0]['fragment_origin'], 'account-or-external')
        self.assertEqual(snapshot['units'][0]['dropin_count'], 1)
        self.assertFalse(snapshot['complete'])
        self.assertIn('wants', {e['relation'] for e in snapshot['relations']})
        def denied(argv):
            raise ValueError('PRIVATE_STDERR')
        snapshot = live.collect(fixture(), 'example', command=denied)
        self.assertNotIn('PRIVATE', json.dumps(snapshot))
        self.assertFalse(snapshot['units'][0]['available'])

    def test_one_failed_unit_does_not_hide_others(self):
        def command(argv):
            if argv[-1] == 'failed.service':
                raise OSError('PRIVATE_ERROR')
            return response()
        snapshot = live.collect(fixture(('failed.service', 'owned.service')), 'example', command=command)
        self.assertFalse(snapshot['complete'])
        self.assertEqual(sum(u['available'] for u in snapshot['units']), 1)
        self.assertTrue(snapshot['relations'])
        self.assertNotIn('PRIVATE', json.dumps(snapshot))

    def test_templates_invalid_units_and_query_budget_are_rejected_before_commands(self):
        with patch.object(live.audit, 'command', side_effect=AssertionError('no commands')) as command:
            row = live.observe('system', 'worker@.service', False, command)
            self.assertFalse(row['available'])
            command.assert_not_called()
            for scope, name in [('remote', 'valid.service'), ('system', '../private.service'), ('system', 'wild*.service')]:
                with self.assertRaises(ValueError):
                    live.observe(scope, name, False, command)
            with self.assertRaisesRegex(ValueError, 'exceeds 64'):
                live.collect(fixture(tuple(f'worker{i}.service' for i in range(65))), 'example', command=command)
            command.assert_not_called()

    def test_no_selected_unit_is_explicitly_incomplete_and_queries_nothing(self):
        data = dict(resources=[{'id': 'component:empty', 'kind': 'component'}], relations=[])
        with patch.object(live.audit, 'command', side_effect=AssertionError('no commands')) as command:
            snapshot = live.collect(data, 'empty', command=command)
        self.assertFalse(snapshot['complete'])
        self.assertFalse(snapshot['fresh'])
        self.assertEqual(snapshot['units'], [])
        command.assert_not_called()

    def test_transient_unit_observation_remains_dynamic_and_reload_is_reported(self):
        snapshot = live.collect(fixture(), 'example', command=lambda argv: response(Transient='yes', NeedDaemonReload='yes'))
        self.assertTrue(snapshot['complete'])
        self.assertFalse(snapshot['fresh'])
        own = next(r for r in snapshot['resources'] if r['id'] == OWN)
        self.assertEqual(own['classification'], 'DYNAMIC')
        self.assertTrue(snapshot['units'][0]['need_daemon_reload'])

    def test_cli_offline_stays_offline_and_check_requires_live(self):
        with patch.object(live, 'collect', side_effect=AssertionError('offline')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['dependencies', 'routing', '--json']), 0)
            self.assertNotIn('effective_systemd', json.loads(output.getvalue()))
            with self.assertRaisesRegex(ValueError, 'requires --live'):
                ws.main(['dependencies', 'routing', '--check'])

    def test_cli_outputs_private_snapshot_and_uses_live_graph_only_for_live_mermaid(self):
        snapshot = live.collect(fixture(), 'example', command=lambda argv: response())
        with tempfile.TemporaryDirectory() as temp:
            output_path = Path(temp) / 'snapshot.json'
            with patch.object(live, 'collect', return_value=snapshot), contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(ws.main(['dependencies', 'routing', '--live', '--check', '--json', '--output', str(output_path)]), 0)
            observed = json.loads(output.getvalue())
            self.assertEqual(observed['effective_systemd'], snapshot)
            self.assertIn('component:routing', {r['id'] for r in observed['resources']})
            self.assertEqual(stat.S_IMODE(output_path.stat().st_mode), 0o600)
            with patch.object(live, 'collect', return_value=snapshot), contextlib.redirect_stdout(io.StringIO()) as graph:
                self.assertEqual(ws.main(['dependencies', 'routing', '--live', '--reverse', '--mermaid']), 0)
            self.assertIn('service:system:owned.service', graph.getvalue())
            self.assertNotIn('component:routing', graph.getvalue())
            with patch.object(live, 'collect', return_value=snapshot), contextlib.redirect_stdout(io.StringIO()) as text:
                self.assertEqual(ws.main(['dependencies', 'routing', '--live']), 0)
            self.assertIn('Outgoing, one hop', text.getvalue())
            self.assertIn('OK service:system:owned.service', text.getvalue())
            self.assertNotIn('effective_systemd', text.getvalue())

    def test_cli_check_fails_on_incomplete_metadata_or_pending_reload(self):
        for snapshot in [dict(complete=False, fresh=True), dict(complete=True, fresh=False)]:
            with patch.object(live, 'collect', return_value=snapshot), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ws.main(['dependencies', 'routing', '--live', '--check', '--json']), 2)

    def test_malformed_dropin_metadata_keeps_relationships_but_not_full_completeness(self):
        snapshot = live.collect(fixture(), 'example', command=lambda argv: response(DropInPaths='"PRIVATE'))
        self.assertFalse(snapshot['complete'])
        self.assertTrue(snapshot['relations'])
        self.assertEqual(snapshot['comparison'][0]['status'], 'present')
        self.assertIsNone(snapshot['units'][0]['configuration']['dropins'])
        self.assertNotIn('PRIVATE', json.dumps(snapshot))

    def test_inspect_is_offline_by_default_and_requires_live_for_check(self):
        with patch.object(live, 'collect', side_effect=AssertionError('offline')), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['inspect', 'routing', '--json']), 0)
            self.assertNotIn('effective_systemd', json.loads(output.getvalue()))
            with self.assertRaisesRegex(ValueError, 'requires --live'):
                ws.main(['inspect', 'routing', '--check'])

    def test_inspect_live_reuses_snapshot_and_writes_private_output(self):
        snapshot = live.collect(fixture(), 'example', command=lambda argv: response())
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'inspect.json'
            with patch.object(live, 'collect', return_value=snapshot) as observed, contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(ws.main(['inspect', 'routing', '--live', '--json', '--check', '--output', str(path)]), 0)
            value = json.loads(output.getvalue())
            self.assertEqual(value['resource']['id'], 'component:routing')
            self.assertEqual(value['effective_systemd'], snapshot)
            self.assertEqual(json.loads(path.read_text()), value)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(observed.call_count, 1)
            self.assertEqual(observed.call_args.args[1], 'routing')
            with patch.object(live, 'collect', return_value=snapshot), contextlib.redirect_stdout(io.StringIO()) as text:
                self.assertEqual(ws.main(['inspect', 'routing', '--live']), 0)
            self.assertIn('Loaded configuration references', text.getvalue())
            self.assertIn('system-local=1', text.getvalue())
            self.assertNotIn('effective_systemd', text.getvalue())
            for partial in [dict(complete=False, fresh=True), dict(complete=True, fresh=False)]:
                with patch.object(live, 'collect', return_value=partial), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(ws.main(['inspect', 'routing', '--live', '--json', '--check']), 2)

    def test_named_components_resolve_evidenced_services_without_declaring_activation(self):
        data = catalog.build()
        self.assertIn(('user', 'protonvpn-app.service'), live.selection(data, 'protonvpn'))
        self.assertNotIn(('system', 'NetworkManager.service'), live.selection(data, 'routing'))
        for component, name in [('tailscale', 'tailscaled'), ('networkmanager', 'NetworkManager'),
                                ('firewall', 'firewalld'), ('dns', 'systemd-resolved')]:
            unit = name + '.service'
            self.assertIn(('system', unit), live.selection(data, component))
            row = catalog.resolve(data, 'service:system:' + unit)
            self.assertEqual(row['classification'], 'OBSERVED')
            self.assertTrue(row['origin_owner'])
            self.assertNotIn('desired', row)
