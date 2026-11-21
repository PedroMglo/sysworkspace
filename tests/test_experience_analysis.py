"""Guided evidence from disposable HOME/Git and injected host observations."""
from copy import deepcopy
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import subprocess
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import test_experience_operations as fixtures
from test_experience import synthetic_repository
from workstation_core.experience.analysis import Analysis
from workstation_core.experience.model import Context, DOMAINS
from workstation_core.package_transactions import identity


class ObservedFixture:
    def __init__(self, service):
        self.service, self.calls = service, Counter()
        self.installed = ['example-0:1-1.noarch']
        self.unit_state = 'enabled'
        self.unit_load = 'loaded'
        self.reload = False
        self.sysstate = 'OK'
        self.verification = dict(status='ok', current=10, reason='Selected fixture scalar')
        self.started, self.release = threading.Event(), threading.Event()
        self.slow = False

    def home(self, resource):
        self.calls['home'] += 1
        value = self.service.changes(resource['id'])
        return {key: value[key] for key in ('captured_at', 'findings', 'scope')}

    def system(self, resource):
        self.calls['system'] += 1
        return self.sysstate

    def rpm(self, names):
        self.calls['rpm'] += 1
        return [identity(value) for value in self.installed if identity(value)['name'] in names]

    def units(self, user):
        self.calls['units'] += 1
        return [] if user else [dict(unit='example.service', state=self.unit_state)]

    def unit(self, resource, data):
        self.calls['unit'] += 1
        return dict(available=self.unit_load == 'loaded', load_state=self.unit_load,
            need_daemon_reload=self.reload, complete=True, configuration=dict(declared_not_reported=[]))

    def verify(self, resource):
        self.calls['verify'] += 1
        return deepcopy(self.verification)

    def probe(self, name):
        self.calls['probe'] += 1
        if self.slow:
            self.started.set()
            self.release.wait(3)
        return dict(classification='OBSERVED', data=dict(selected_probe=name))

    def journals(self):
        self.calls['journals'] += 1
        return (self.service.operations(), dict(available=True, operations=[], active=dict(available=True, present=False),
                                              scope='Fixture native history'))

    def events(self, domain):
        self.calls['events'] += 1
        return dict(events=[], truncated=False, scope='Selected fixture journal window')


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.case = fixtures.HomeExperienceTests('test_apply_checkout_is_explicitly_a_proposal_and_requires_fresh_state')
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.root, self.home, self.service = self.case.root, self.case.home, self.case.service
        home = self.case.data['resources'][0]
        home.update(origin='manifests/files.json', declarative=True)
        source = 'domains/system/files/etc/example.conf'
        path = self.root / source
        path.parent.mkdir(parents=True)
        path.write_text('fixture-policy\n')
        entry = dict(path='/etc/example.conf', source=source, group='base', mode='0o644', owner='root:root')
        self.package = dict(id='package:example', name='example', kind='package', domain='desktop', manager='packages',
            classification='MANAGED', declarative=True, group='apps', origin='manifests/packages.json', purpose='Fixture application')
        optional = dict(self.package, id='package:optional', name='optional', group='optional')
        self.unit = dict(id='service:system:example.service', name='example.service', kind='service', scope='system',
            domain='services', manager='system', classification='MANAGED', declarative=True, desired='enable', group='base',
            origin='manifests/system.json', responsibilities=dict(configuration=dict(resources=[dict(resource='system:/etc/example.conf')]),
                                                                 activation=dict(declared=[])))
        rows = [self.package, optional, self.unit,
            dict(id='system:/etc/example.conf', kind='system', name='/etc/example.conf', domain='system',
                manager='system', classification='MANAGED', declarative=True, origin='manifests/system.json',
                source=source, target=entry['path'], desired=entry),
            dict(id='check:fixture', kind='verification', name='Selected scalar', domain='hardware',
                manager='system', classification='MANAGED', declarative=True, origin='manifests/system.json',
                desired=10, group='base', verifier='sysctl-scalar', comparison_scope='effective-kernel-parameter'),
            dict(id='component:example', kind='component', name='Example', domain='desktop', manager='manage',
                classification='MANAGED', purpose='Fixture component')]
        self.case.data['resources'].extend(rows)
        self.case.data['relations'] = [dict(source='component:example', target=row['id'], relation='contains',
                                           confidence='confirmed', evidence='Selected fixture declaration')
                                      for row in [home, *rows[:-1]]]
        self.manifests = dict(catalog=dict(schema=1, domain_observations={domain: ['kernel'] for domain in DOMAINS}),
            packages=dict(grupos={'apps': dict(omissao=True, pacotes=['example']),
                                  'optional': dict(omissao=False, pacotes=['optional'])}, requirements={}),
            system=dict(groups={'base': dict(default=True)}, files=[entry]))
        for name, data in self.manifests.items():
            (self.root / 'manifests' / (name + '.json')).write_text(json.dumps(data))
        synthetic_repository(self.root, [source, self.case.source_name, 'manifests/files.json',
            *['manifests/' + name + '.json' for name in self.manifests]])
        self.observations = ObservedFixture(self.service)
        self.analysis = Analysis(self.service, self.observations)
        self.service._analysis = self.analysis

    def run_analysis(self, domain='quick', **kwargs):
        return self.analysis.run(domain, **kwargs)

    def test_home_difference_has_decision_evidence_owner_and_exact_correction(self):
        result = self.run_analysis()
        row = next(item for item in result['findings'] if item['resource'] == self.case.identifier)
        self.assertEqual(row['category'], 'difference')
        self.assertEqual(row['component'], 'component:example')
        self.assertEqual(row['owner'], 'manage')
        self.assertTrue(all(row[key] for key in ('evidence', 'consequence', 'proposal', 'risk', 'recovery', 'decision')))
        self.assertEqual(row['actions'][0]['resource'], self.case.identifier)
        self.assertNotIn('private-fixture', json.dumps(result))
        self.assertEqual(result['counts']['problem'], 0)
        self.assertEqual(result['coverage']['tasks_finished'], result['coverage']['tasks_total'])

    def test_optional_absence_and_normal_updates_are_not_problems_but_missing_approved_requirement_is(self):
        self.observations.installed = ['example-0:9-1.noarch']
        result = self.run_analysis('packages')
        self.assertFalse(result['findings'])
        self.observations.installed = []  # Injected, authoritative fixture inventory; production rejects an empty RPM DB response.
        result = self.run_analysis('packages', refresh=True)
        self.assertEqual(result['counts']['problem'], 1)
        self.assertEqual(result['findings'][0]['resource'], 'package:example')
        self.assertEqual(result['findings'][0]['actions'][0]['package'], 'example')
        path = self.root / 'manifests/packages.json'
        path.write_text(path.read_text() + '\n')
        result = self.run_analysis('packages', refresh=True)
        self.assertEqual(result['counts']['problem'], 0)
        self.assertEqual(result['counts']['difference'], 1)

    def test_runtime_difference_is_not_reported_as_persistent_defect(self):
        self.observations.verification = dict(status='drift', current=20, reason='Selected current scalar')
        result = self.run_analysis('hardware')
        self.assertEqual(result['counts']['problem'], 0)
        self.assertEqual(result['findings'][0]['category'], 'difference')
        self.assertTrue(result['findings'][0]['evidence'][0]['data']['runtime'])

    def test_intentional_mask_alias_and_static_service_do_not_create_failed_enablement(self):
        for state in ('alias', 'static', 'generated', 'masked'):
            self.observations.unit_state = state
            result = self.run_analysis('services', refresh=True)
            self.assertFalse(result['findings'])
        self.unit['responsibilities']['activation']['declared'] = [dict(kind='mask-link')]
        self.observations.unit_load = 'masked'
        result = self.run_analysis('services', refresh=True)
        self.assertFalse(result['findings'])

    def test_optional_group_prerequisite_is_not_inferred_from_absence_or_unavailable_inventory(self):
        self.manifests['system']['groups']['base']['requires_unit'] = 'absent.service'
        (self.root / 'manifests/system.json').write_text(json.dumps(self.manifests['system']))
        self.observations.sysstate = 'CREATE'
        result = self.run_analysis('system')
        self.assertEqual(self.observations.calls['system'], 0)
        self.assertTrue(all(row['category'] == 'excluded' for row in result['findings']))

    def test_cache_is_explicit_stale_after_write_and_not_used_to_authorize_correction(self):
        fresh = self.run_analysis()
        calls = self.observations.calls.copy()
        cached = self.run_analysis()
        self.assertTrue(cached['cached'])
        self.assertFalse(cached['stale'])
        self.assertEqual(self.observations.calls, calls)
        self.service.invalidate_observations()
        self.assertTrue(self.run_analysis()['stale'])
        self.case.execute(self.case.evaluate('restore-approved'))
        refreshed = self.run_analysis(refresh=True)
        self.assertFalse(any(row['resource'] == self.case.identifier for row in refreshed['findings']))
        self.assertEqual(self.case.personal.read_text(), 'personal\n')
        self.assertEqual(self.analysis.summary()['counts'], refreshed['counts'])
        self.assertEqual(fresh['captured_at'], cached['captured_at'])

    def test_slow_probe_budget_is_bounded_and_never_creates_a_health_score(self):
        self.observations.slow = True
        started = time.monotonic()
        try:
            result = self.run_analysis('storage', budget=.05)
        finally:
            self.observations.release.set()
        self.assertLess(time.monotonic() - started, 1)
        self.assertTrue(result['budget_exhausted'])
        self.assertEqual(result['status'], 'partial')
        self.assertGreater(result['counts']['unknown'], 0)
        self.assertNotIn('health_score', result)

    def test_excluded_component_does_not_probe_targets_or_native_metadata(self):
        component = self.case.data['resources'][-1]
        component['scope_exclusion'] = dict(reason='Preserved external project')
        result = self.run_analysis('desktop', component=component['id'])
        self.assertEqual(result['counts']['excluded'], 1)
        self.assertFalse(self.observations.calls)

    def test_native_command_timeout_and_partial_metadata_remain_unknown(self):
        with patch.object(self.observations, 'probe', side_effect=subprocess.TimeoutExpired(['fixture'], 1)):
            result = self.run_analysis('storage')
        self.assertEqual(result['counts']['unknown'], 1)
        self.assertEqual(result['status'], 'partial')
        with patch.object(self.observations, 'probe', return_value=dict(data=dict(nested=[dict(available=False)]))):
            result = self.run_analysis('storage', refresh=True)
        self.assertEqual(result['counts']['unknown'], 1)
        self.assertEqual(result['counts']['problem'], 0)

    def test_optional_unit_not_found_is_preserved_but_unknown_metadata_is_not_absence(self):
        self.manifests['system']['groups']['base']['default'] = False
        (self.root / 'manifests/system.json').write_text(json.dumps(self.manifests['system']))
        self.observations.unit_load = 'not-found'
        result = self.run_analysis('services')
        self.assertEqual(result['counts']['excluded'], 1)
        self.assertEqual(result['counts']['unknown'], 0)
        self.observations.unit_load = 'unavailable'
        result = self.run_analysis('services', refresh=True)
        self.assertEqual(result['counts']['unknown'], 1)
        self.assertEqual(result['counts']['problem'], 0)

    def test_portable_finding_and_source_basis_follow_selected_override_not_dirty_original(self):
        relative = 'domains/desktop/profiles/portable/home/preferences.json'
        override = self.root / relative
        override.parent.mkdir(parents=True)
        override.write_text('{"theme":"portable"}\n')
        self.case.entry['profiles'] = dict(portable=relative)
        path = self.root / 'manifests/files.json'
        manifest = json.loads(path.read_text())
        manifest['files'][0] = self.case.entry
        path.write_text(json.dumps(manifest))
        synthetic_repository(self.root, [relative, 'manifests/files.json'])
        self.case.source.write_text('{"theme":"dirty-original"}\n')
        self.service.context = Context(self.root, self.home, 'portable')
        result = self.run_analysis()
        row = next(r for r in result['findings'] if r['resource'] == self.case.identifier)
        self.assertEqual(row['source'], relative)
        self.assertEqual(row['evidence'][0]['source_basis'], 'approved-reference')
        override.write_text('{"theme":"dirty-portable"}\n')
        result = self.run_analysis(refresh=True)
        row = next(r for r in result['findings'] if r['resource'] == self.case.identifier)
        self.assertEqual(row['evidence'][0]['source_basis'], 'checkout-proposal')

    def test_explicit_refresh_rebuilds_external_declarations_once_and_observes_new_package(self):
        builds = []
        def factory(root):
            builds.append(root)
            return deepcopy(self.case.data)
        self.service.factory = factory
        self.run_analysis()
        self.assertEqual(len(builds), 1)
        added = dict(self.package, id='package:added', name='added')
        self.case.data['resources'].append(added)
        self.manifests['packages']['grupos']['apps']['pacotes'].append('added')
        (self.root / 'manifests/packages.json').write_text(json.dumps(self.manifests['packages']))
        self.assertNotIn('package:added', self.service.resources)
        self.run_analysis()  # Explicit cache, no background rebuild.
        self.assertEqual(len(builds), 1)
        result = self.run_analysis(refresh=True)
        self.assertEqual(len(builds), 2)
        self.assertIn('package:added', self.service.resources)
        self.assertTrue(any(r['resource'] == 'package:added' for r in result['findings']))
        self.assertFalse(result['stale'])

    def test_slow_old_observation_cannot_replace_newer_explicit_refresh_cache(self):
        self.observations.slow = True
        with ThreadPoolExecutor(max_workers=1) as worker:
            pending = worker.submit(self.run_analysis, 'storage', budget=2)
            try:
                self.assertTrue(self.observations.started.wait(1))
                self.observations.slow = False
                current = self.run_analysis('storage', refresh=True)
            finally:
                self.observations.release.set()
            old = pending.result(timeout=2)
        self.assertTrue(old['stale'])
        self.assertFalse(current['stale'])
        cached = self.run_analysis('storage')
        self.assertFalse(cached['stale'])
        self.assertEqual(cached['observation_generation'], current['observation_generation'])
        self.assertEqual(self.observations.calls['probe'], 2)
