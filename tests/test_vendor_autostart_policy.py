"""Explicit native input preservation is neither desired activation nor unit adoption."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import capture_inventory
import workstation as ws
from workstation_core import autostart_policy, catalog, coverage, generated_units, service_contracts


class VendorAutostartPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline only')):
            cls.data = catalog.build()
            cls.policy = autostart_policy.preservation_policy(capture_inventory.policy())
        cls.units = [r for r in cls.data['resources']
                     if r.get('published_generation', {}).get('input', {}).get('kind') == 'system-autostart']

    def test_vendor_inputs_retain_native_management_without_desired_activation_or_generated_unit_copies(self):
        pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        self.assertTrue(self.units)
        for item in self.units:
            with self.subTest(unit=item['id']):
                review = item['generated_input_preservation_review']
                self.assertTrue(review['complete_in_published_scope'])
                self.assertEqual(review['manager'], 'rpm-dnf')
                self.assertEqual(review['desired_activation'], 'not-declared')
                self.assertEqual(review['desired_installation'], 'not-declared')
                self.assertEqual(review['captured_at'], item['published_generation']['captured_at'])
                self.assertIn('current-content-and-overrides', review['unverified'])
                self.assertIn('generator-execution', review['unverified'])
                self.assertFalse(review['effective'])
                self.assertEqual(item['manager'], 'none')
                self.assertEqual(item['classification'], 'DYNAMIC')
                self.assertFalse(item['declarative'])
                self.assertNotIn('desired', item)
                self.assertNotIn('source', item)
                self.assertEqual(item['responsibilities']['activation']['declared'], [])
                self.assertNotIn(item['id'], pending)

    def test_metadata_alone_without_preservation_decision_reopens_review_without_resource_or_graph_adoption(self):
        policy = copy.deepcopy(capture_inventory.policy())
        policy['generated_inputs'] = [entry for entry in policy['generated_inputs']
                                      if entry['kind'] != 'system-autostart']
        real = catalog.read

        def read(root, name):
            return policy if name == 'capture-policy' else real(root, name)

        with patch.object(catalog, 'read', side_effect=read), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline only')):
            data = catalog.build()
            pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        self.assertEqual({r['id'] for r in data['resources']}, {r['id'] for r in self.data['resources']})
        self.assertEqual(data['relations'], self.data['relations'])
        before_pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        self.assertEqual(pending - before_pending, {item['id'] for item in self.units})
        for item in self.units:
            self.assertIn(item['id'], pending)
            self.assertNotIn('generated_input_preservation_review', catalog.resolve(data, item['id']))

    def test_incomplete_unknown_private_and_conflicting_input_scopes_do_not_receive_preservation(self):
        generation = self.units[0]['responsibilities']['generation']
        changes = [dict(scope='system'), dict(confirmed_generated=False), dict(metadata_complete=False),
                   dict(fresh=False), dict(fresh=None), dict(documented_generators=[])]
        for change in changes:
            with self.subTest(change=change):
                self.assertIsNone(autostart_policy.vendor_preservation(dict(generation, **change), self.policy))
        for change in [dict(kind='account-autostart'), dict(path='/PRIVATE/example.desktop'),
                       dict(path='/etc/xdg/autostart/../example.desktop'),
                       dict(provider_status='unconfirmed'), dict(package=None),
                       dict(resource='system:managed-input')]:
            changed = dict(generation, input=dict(generation['input'], **change))
            with self.subTest(change=change):
                self.assertIsNone(autostart_policy.vendor_preservation(changed, self.policy))
        for change in [dict(name='zram-generator'), dict(provider_status='unconfirmed'), dict(package=None)]:
            changed = dict(generation, documented_generators=[dict(generation['documented_generators'][0], **change)])
            with self.subTest(change=change):
                self.assertIsNone(autostart_policy.vendor_preservation(changed, self.policy))
        self.assertIsNone(autostart_policy.vendor_preservation(generation, self.policy, {generation['input']['path']}))
        self.assertIsNone(autostart_policy.vendor_preservation(generation, None))

    def test_a_declared_system_input_blocks_native_preservation_in_the_catalog_contract(self):
        data = copy.deepcopy(self.data)
        item = next(r for r in data['resources'] if r['id'] == self.units[0]['id'])
        path = item['published_generation']['input']['path']
        data['resources'].append(dict(id='system:' + path, kind='system', declarative=True, target=path))
        resources = {r['id']: r for r in data['resources']}
        for r in resources.values():
            r.pop('generated_input_preservation_review', None)
        # No source is read for the unconnected fixture; its declared target
        # alone must prevent treating the same input as delegated to RPM.
        service_contracts.annotate(ws.ROOT, resources, data['relations'], input_preservation=self.policy)
        self.assertNotIn('generated_input_preservation_review', resources[item['id']])

    def test_other_generated_input_policies_and_shared_public_path_constants_keep_their_contracts(self):
        for item in self.data['resources']:
            if item.get('published_generation', {}).get('input', {}).get('kind') == 'system-autostart':
                continue
            review = item.get('generated_input_preservation_review', {})
            self.assertNotEqual(review.get('kind'), 'system-autostart')
            self.assertNotEqual(review.get('manager'), 'rpm-dnf')
        self.assertIs(generated_units.AUTOSTART, autostart_policy.SYSTEM_ROOTS)
        self.assertIs(generated_units.DESKTOP, autostart_policy.DESKTOP)

    def test_invalid_policy_fails_catalog_and_capture_before_native_inventory(self):
        for change in [dict(kind='fstab'), dict(manager='system'), dict(disposition='enable'),
                       dict(reason=''), dict(reviewed_at='2026-02-30'),
                       dict(references=['file:///etc/shadow']), dict(extra=True)]:
            policy = copy.deepcopy(capture_inventory.policy())
            policy['generated_inputs'][0].update(change)
            real = catalog.read

            def read(root, name):
                return policy if name == 'capture-policy' else real(root, name)

            with self.subTest(change=change), patch.object(catalog, 'read', side_effect=read):
                with self.assertRaises(ValueError):
                    catalog.build()
                with patch.object(capture_inventory.json, 'loads', return_value=policy), \
                        patch.object(ws, 'inventory', side_effect=AssertionError('No native inventory')):
                    with self.assertRaises(ValueError):
                        capture_inventory.build()
        for values in (None, {}, [self.policy, self.policy]):
            with self.subTest(values=type(values).__name__), self.assertRaises(ValueError):
                autostart_policy.preservation_policy(dict(generated_inputs=values))


if __name__ == '__main__':
    unittest.main()
