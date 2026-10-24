"""External ownership contracts stay separate from installed provenance and writers."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import application_services, catalog, coverage, service_authorities as authorities

UNIT = 'service:user:external.service'
OWNER = 'component:external-project'


def reference(**changes):
    value = dict(repository='Example/project', revision='1' * 40, path='scripts/host.py', sha256='2' * 64)
    value.update(changes)
    return value


def fixture(role='unit-fragment-authority', **changes):
    resources = {UNIT: dict(id=UNIT, kind='service', responsibilities=dict(
        configuration=dict(resources=[], remaining_configuration='unknown'),
        activation=dict(declared=[], runtime_state='unknown'),
        runtime=dict(manager='systemd', observed='unknown'), installation_origin=dict(status='unknown'))),
        OWNER: dict(id=OWNER, kind='component', manager='external', classification='EXTERNAL',
                    external_repository='Example/project', procedure='domains/containers/AI-LOCAL.md')}
    edge = dict(source=UNIT, target=OWNER, relation=role, confidence='confirmed', scope=authorities.SCOPE,
                effective=False, evidence=dict(path='review.md', external_references=[reference()]))
    edge.update(changes)
    return resources, [edge]


class ServiceAuthorityTests(unittest.TestCase):
    def test_source_reference_validation_is_pinned_public_and_does_not_read_external_files(self):
        with patch.object(Path, 'read_bytes', side_effect=AssertionError('No external reads')), \
                patch.object(Path, 'read_text', side_effect=AssertionError('No external reads')):
            self.assertEqual(authorities.reference(reference()), reference())
            self.assertEqual(authorities.references([reference()]), [reference()])
        for field, value in [('repository', 'https://user:secret@example.org/repo'), ('repository', '../project'),
                             ('revision', 'HEAD'), ('sha256', 'unverified'), ('path', '/private/config'),
                             ('path', '../private'), ('path', 'config//file'), ('path', '.local/secrets/token'),
                             ('path', 'docs/private/report.md'), ('path', '.env'), ('path', 'config/.env.local')]:
            value_ref = reference()
            value_ref[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                authorities.reference(value_ref)
        for values in ([], None, [reference()] * 2, [reference()] * 9):
            with self.assertRaises(ValueError):
                authorities.references(values)

    def test_fragment_activation_and_implementation_are_distinct_administrative_scopes(self):
        resources, edges = fixture()
        edges += [dict(edges[0], relation='unit-activation-authority'),
                  dict(edges[0], relation='unit-implementation-authority')]
        authorities.project(resources, edges)
        unit = resources[UNIT]
        contract = unit['responsibilities']
        for section, field in authorities.ROLES.values():
            self.assertEqual(contract[section][field]['resource'], OWNER)
            self.assertFalse(contract[section][field]['effective'])
        self.assertEqual(contract['activation']['declared'], [])
        self.assertEqual(contract['configuration']['remaining_configuration'], 'unknown')
        self.assertEqual(contract['installation_origin']['status'], 'unknown')
        self.assertEqual(contract['runtime']['observed'], 'unknown')
        self.assertNotIn('desired', unit)

    def test_local_unit_mask_and_activation_writers_cannot_overlap_external_authority(self):
        for role in ('fragment', 'mask'):
            resources, edges = fixture()
            resources[UNIT]['responsibilities']['configuration']['resources'] = [dict(role=role, manager='manage')]
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, 'conflicts'):
                authorities.project(resources, edges)
        resources, edges = fixture(role='unit-activation-authority')
        resources[UNIT]['responsibilities']['activation']['declared'] = [dict(kind='wants-link', manager='manage')]
        with self.assertRaisesRegex(ValueError, 'conflicts'):
            authorities.project(resources, edges)
        resources, edges = fixture()
        resources[UNIT]['responsibilities']['configuration']['resources'] = [dict(role='drop-in', manager='system')]
        authorities.project(resources, edges)
        self.assertEqual(resources[UNIT]['responsibilities']['configuration']['resources'][0]['manager'], 'system')

    def test_inferred_relationship_is_not_projected_as_authority_and_duplicate_owner_is_rejected(self):
        resources, edges = fixture(confidence='inferred')
        before = copy.deepcopy(resources)
        authorities.project(resources, edges)
        self.assertEqual(resources, before)
        resources, edges = fixture()
        with self.assertRaisesRegex(ValueError, 'Multiple authorities'):
            authorities.project(resources, edges * 2)

    def test_external_identity_and_scope_are_required(self):
        for field, value in [('manager', 'manage'), ('classification', 'MANAGED'),
                             ('external_repository', 'Different/project')]:
            resources, edges = fixture()
            resources[OWNER][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                authorities.project(resources, edges)
        for changes in (dict(effective=True), dict(scope='live'), dict(scope=None)):
            resources, edges = fixture(**changes)
            with self.assertRaises(ValueError):
                authorities.project(resources, edges)

    def test_ssh_roles_are_explicit_and_implementation_alone_stays_insufficient(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline contract only')):
            current = catalog.build()
            pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        for name in ('sshd-unix-local.socket', 'sshd-unix-local@.service'):
            item = catalog.resolve(current, 'service:system:' + name)
            contract = item['responsibilities']
            for authority in (contract['configuration']['base_fragment'], contract['activation']['policy_authority']):
                self.assertEqual(authority['resource'], 'component:ssh-local')
                self.assertEqual(authority['scope'], 'reviewed-project-contract')
                self.assertFalse(authority['effective'])
            self.assertEqual(contract['activation']['declared'], [])
            self.assertNotIn('origin_owner', item)
            self.assertFalse(item['declarative'])
        self.assertNotIn('service:system:sshd-unix-local@.service', pending)
        self.assertNotIn('service:system:sshd-unix-local.socket', pending)
        self.assertTrue(catalog.resolve(current, 'service:system:sshd-unix-local.socket')
                        ['generated_input_preservation_review']['complete_in_published_scope'])
        edge, = [r for r in current['relations'] if r['relation'] == 'may-instantiate']
        self.assertFalse(edge['effective'])
        self.assertEqual(edge['scope'], 'reviewed-socket-contract')
        self.assertNotIn(edge['target'], catalog.members(current, edge['source']))
        original = catalog.read
        def without_roles(root, name):
            data = original(root, name)
            if name == 'catalog':
                data['relations'] = [e for e in data['relations'] if not (
                    e['target'] == 'component:ssh-local' and
                    e['relation'] in ('unit-fragment-authority', 'unit-activation-authority'))]
            return data
        with patch.object(catalog, 'read', side_effect=without_roles), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline contract only')):
            data = catalog.build()
        for name in ('sshd-unix-local.socket', 'sshd-unix-local@.service'):
            item = catalog.resolve(data, 'service:system:' + name)
            contract = item['responsibilities']
            authority = contract['implementation']['authority']
            self.assertEqual(authority['resource'], 'component:ssh-local')
            self.assertFalse(authority['effective'])
            self.assertTrue(all(r['repository'] == 'systemd/systemd' for r in authority['references']))
            self.assertNotIn('base_fragment', contract['configuration'])
            self.assertNotIn('policy_authority', contract['activation'])
            self.assertEqual(contract['activation']['declared'], [])
            self.assertFalse(contract['declaration_review']['complete_in_scope'])
            self.assertIn('fragment-authority', contract['declaration_review']['missing'])
            self.assertIn('activation-authority', contract['declaration_review']['missing'])
            self.assertFalse(item['declarative'])
        generation = catalog.resolve(data, 'service:system:sshd-unix-local.socket')['published_generation']
        self.assertEqual(generation['input']['kind'], 'not-reported')
        self.assertIsNone(generation['input']['path'])
        self.assertNotIn('generated_input_preservation_review',
                         catalog.resolve(data, 'service:system:sshd-unix-local.socket'))

    def test_application_preference_writer_cannot_override_an_external_project_contract(self):
        data = catalog.build()
        unit = copy.deepcopy(catalog.resolve(data, 'service:user:openlogi-agent.service'))
        unit['responsibilities']['activation']['declared'] = []
        unit['responsibilities']['configuration']['base_fragment'] = dict(manager='external', resource=OWNER)
        with self.assertRaisesRegex(ValueError, 'writer conflicts'):
            application_services.project({unit['id']: unit}, [], {unit['id']: {}})

    def test_real_external_authorities_are_queryable_without_importing_workloads_or_expanding_deployment(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline projection only')):
            data = catalog.build()
        aggregate = catalog.members(data, 'component:ai-local')
        self.assertNotIn('component:ai-local-stack', aggregate)
        self.assertNotIn('component:ai-local-resource-governor', aggregate)
        self.assertEqual(catalog.members(data, 'component:ai-local-stack'), {'component:ai-local-stack'})
        for name in ('ai-local-ollama-unix-bridge.service', 'ai-local-telemetry-authority.service'):
            unit = catalog.resolve(data, 'service:user:' + name)
            contract = unit['responsibilities']
            self.assertEqual(contract['configuration']['base_fragment']['resource'], 'component:ai-local-stack')
            self.assertEqual(contract['activation']['policy_authority']['resource'], 'component:ai-local-stack')
            self.assertEqual(contract['activation']['declared'], [])
            self.assertEqual(contract['installation_origin']['status'], 'unknown')
            self.assertEqual(unit['manager'], 'none')
            self.assertEqual(unit['classification'], 'OBSERVED')
            self.assertEqual(unit['procedure'], 'domains/containers/AI-LOCAL.md')
            review = contract['declaration_review']
            self.assertTrue(review['complete_in_scope'])
            self.assertEqual(review['historical_installer'], 'unverified')
            self.assertIn('native-content-and-drop-ins', review['unverified'])
            self.assertFalse(review['effective'])
            self.assertFalse(unit['declarative'])
            self.assertNotIn('desired', unit)
            self.assertNotIn('installation-origin', coverage.review_resource(unit)['review_dimensions'])
        telemetry = catalog.resolve(data, 'service:user:ai-local-telemetry-authority.service')
        self.assertEqual(telemetry['responsibilities']['implementation']['authority']['resource'],
                         'component:ai-local-resource-governor')
        override = catalog.resolve(data, 'system:/etc/systemd/system/ollama.service.d/override.conf')
        self.assertEqual(override['manager'], 'system')

    def test_pinned_reference_validation_is_part_of_the_catalog_gate(self):
        original = catalog.read
        def changed(root, name):
            result = original(root, name)
            if name == 'catalog':
                edge = next(e for e in result['relations'] if e['relation'] == 'unit-fragment-authority')
                edge['evidence']['external_references'][0]['revision'] = 'floating-HEAD'
            return result
        with patch.object(catalog, 'read', side_effect=changed), self.assertRaisesRegex(ValueError, 'pinned'):
            catalog.build()
