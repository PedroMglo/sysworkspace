"""Known diagnostic calls are evidence, not installation or execution claims."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, coverage, service_contracts


class NetworkDiagnosticCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline only')):
            cls.data = catalog.build()

    def test_component_locates_both_managers_and_reviewed_recovery_procedure(self):
        item = catalog.inspect(self.data, 'netmap')
        self.assertEqual(item['procedures']['change'], 'domains/networking/DIAGNOSTICS.md')
        members = {r['id']: r for r in item['resources']}
        self.assertEqual(members['home:.local/bin/rede']['manager'], 'manage')
        self.assertEqual(members['system:/usr/local/sbin/netmap-dump']['manager'], 'system')
        for name in ('netmap-dump.service',):
            unit = members['service:system:' + name]
            self.assertFalse(unit['declarative'])
            self.assertNotIn('desired', unit)
        self.assertIn('service:user:rede-vigiar.timer', members)
        self.assertNotIn('service:user:protonvpn-app.service', members)

    def test_invocations_are_literal_conditional_source_evidence_and_never_effective(self):
        edges = [e for e in self.data['relations'] if e['relation'] in ('invokes', 'may-request-start')]
        self.assertEqual(len(edges), 5)
        for edge in edges:
            self.assertFalse(edge['effective'])
            self.assertEqual(edge['scope'], 'declared-command')
            proof = edge['evidence']
            self.assertIn(proof['text'], (ws.ROOT / proof['path']).read_text())
        request = next(e for e in edges if e['relation'] == 'may-request-start')
        self.assertIn('refresh=True', request['condition'])
        self.assertIn('runtime conditions', request['condition'])

    def test_command_relationships_do_not_transfer_membership_or_writing_authority(self):
        unit = 'service:user:rede-vigiar.service'
        members = catalog.members(self.data, unit)
        self.assertNotIn('home:.local/bin/rede', members)
        self.assertNotIn('system:/usr/local/sbin/netmap-dump', members)
        graph = catalog.dependencies(self.data, unit)
        self.assertIn('service:system:netmap-dump.service', {e['target'] for e in graph['relations']})
        self.assertEqual(catalog.resolve(self.data, 'home:.local/bin/rede')['manager'], 'manage')

    def test_requests_are_consultable_without_inventing_enablement_or_authorization(self):
        root = catalog.resolve(self.data, 'service:system:netmap-dump.service')
        contract = root['responsibilities']['activation']
        self.assertEqual(contract['declared'], [])
        self.assertEqual(root['activation_intent'], 'not-declared')
        self.assertEqual(contract['authorization'], 'unverified')
        self.assertEqual(contract['remaining_request_routes'], 'unknown')
        request, = contract['request_routes']
        self.assertEqual(request['source'], 'home:.local/bin/rede')
        self.assertEqual(request['relation'], 'may-request-start')
        self.assertIn('refresh=True', request['condition'])
        self.assertFalse(request['effective'])
        self.assertNotIn('activation-intent', coverage.review_resource(root)['review_dimensions'])
        self.assertEqual(root['request_activation_review']['independent_enablement'], 'not-managed')
        # A request without its explicit administrative decision still leaves intent open.
        unreviewed = copy.deepcopy(root)
        unreviewed.pop('request_activation_review')
        unreviewed['responsibilities']['activation'].pop('policy_authority')
        unreviewed['responsibilities']['declaration_review'] = service_contracts.declaration_review(unreviewed)
        self.assertIn('activation-intent', coverage.review_resource(unreviewed)['review_dimensions'])
        self.assertEqual(coverage.review_resource(root)['known_activation_requests'], [request])
        service = catalog.resolve(self.data, 'service:user:rede-vigiar.service')
        timer, = service['responsibilities']['activation']['request_routes']
        self.assertEqual(timer['source'], 'service:user:rede-vigiar.timer')
        self.assertEqual(timer['derivation'], 'systemd-timer-name-default')
        self.assertFalse(timer['effective'])
        timer_unit = catalog.resolve(self.data, 'service:user:rede-vigiar.timer')
        self.assertEqual(timer_unit['responsibilities']['activation']['declared'][0]['manager'], 'manage')
        self.assertEqual(timer_unit['responsibilities']['activation']['request_routes'][0]['relation'], 'wants')

    def test_only_confirmed_request_semantics_are_projected_not_ordering_install_or_live_state(self):
        service = 'service:system:fixture.service'
        caller = 'home:caller'
        resources = {service: dict(kind='service'), caller: dict(kind='home')}
        edge = dict(source=caller, target=service, relation='may-request-start', confidence='confirmed',
                    scope='declared-command', effective=False, evidence=dict(path='reviewed', text='literal'))
        for changes in (dict(confidence='inferred'), dict(confidence='unknown'), dict(effective=True),
                        dict(scope='effective-systemd'), dict(relation='after'), dict(relation='before'),
                        dict(relation='wanted-by'), dict(relation='configured-by'), dict(relation='invokes')):
            with self.subTest(changes=changes):
                self.assertEqual(dict(service_contracts.request_routes(resources, [dict(edge, **changes)])), {})
        # An absent effective flag is not a reviewed non-effective source claim.
        missing = dict(edge)
        del missing['effective']
        self.assertEqual(dict(service_contracts.request_routes(resources, [missing])), {})
        self.assertEqual(len(service_contracts.request_routes(resources, [edge, edge])[service]), 1)

    def test_request_projection_does_not_expand_selection_or_hide_a_missing_origin(self):
        root = catalog.resolve(self.data, 'service:system:netmap-dump.service')
        self.assertEqual(root['responsibilities']['installation_origin']['status'], 'unknown')
        members = catalog.members(self.data, root['id'])
        self.assertNotIn('home:.local/bin/rede', members)
        self.assertNotIn('service:user:rede-vigiar.timer', members)
        self.assertNotIn('desired', root)
        self.assertEqual(root['responsibilities']['runtime']['observed'], 'unknown')

    def test_direct_unit_inspection_links_component_guides_without_choosing_an_owner(self):
        unit = 'service:system:netmap-dump.service'
        result = catalog.inspect(self.data, unit)
        self.assertEqual(result['related_procedures'], [dict(component='component:netmap',
                                                           path='domains/networking/DIAGNOSTICS.md')])
        self.assertEqual(result['procedures']['recover'], 'docs/RECOVERY.md')
        # Multiple declared guides remain separate; an inferred parent adds none.
        data = dict(resources=[*self.data['resources'],
                               dict(id='component:second', kind='component', procedure='second.md'),
                               dict(id='component:hypothesis', kind='component', procedure='hypothesis.md')],
                    relations=[*self.data['relations'],
                               dict(source='component:second', target=unit, relation='includes', confidence='confirmed'),
                               dict(source='component:hypothesis', target=unit, relation='includes', confidence='inferred')])
        result = catalog.inspect(data, unit)
        self.assertEqual([r['component'] for r in result['related_procedures']],
                         ['component:netmap', 'component:second'])
        self.assertNotIn('component:second', {r['id'] for r in result['resources']})
        self.assertEqual(result['resource']['manager'], 'none')
