"""Manual native sources are preserved without becoming mounts, values or RPM payloads."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import capture_inventory
import workstation as ws
from workstation_core import autostart_policy, catalog, coverage, generated_input_policy as policy, service_contracts


class GeneratedInputPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline only')):
            cls.data = catalog.build()
            cls.decisions = policy.policies(capture_inventory.policy())
        cls.units = [r for r in cls.data['resources']
                     if r.get('published_generation', {}).get('input', {}).get('kind') == 'fstab']

    def test_fstab_is_manual_local_input_not_owned_by_the_generator_or_desired_mounts(self):
        pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        self.assertTrue(self.units)
        for item in self.units:
            with self.subTest(unit=item['id']):
                review = item['generated_input_preservation_review']
                self.assertEqual(review['manager'], 'manual-native')
                self.assertEqual(review['configuration_owner'], 'local-system-administration')
                self.assertEqual(review['desired_mounts'], 'not-declared')
                self.assertEqual(review['parameters'], 'private-local; not captured')
                self.assertFalse(review['effective'])
                self.assertEqual(item['classification'], 'DYNAMIC')
                self.assertFalse(item['declarative'])
                self.assertEqual(item['manager'], 'none')
                self.assertNotIn('desired', item)
                self.assertNotIn(item['id'], pending)
        source = catalog.resolve(self.data, 'generator-input:/etc/fstab')
        self.assertEqual(source['classification'], 'MANUAL')
        self.assertFalse(source['declarative'])
        self.assertIsNone(source['provider_metadata']['package'])
        self.assertEqual(source['input_preservation_policy']['manager'], 'manual-native')
        self.assertNotIn('source', source)

    def test_source_policy_is_explicit_and_removing_only_fstab_reopens_its_units(self):
        decisions = copy.deepcopy(capture_inventory.policy())
        decisions['generated_inputs'] = [p for p in decisions['generated_inputs'] if p['kind'] != 'fstab']
        real = catalog.read

        def read(root, name):
            return decisions if name == 'capture-policy' else real(root, name)

        with patch.object(catalog, 'read', side_effect=read), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline only')):
            data = catalog.build()
            pending = {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']}
        self.assertEqual({r['id'] for r in self.data['resources']}, {r['id'] for r in data['resources']})
        self.assertEqual(self.data['relations'], data['relations'])
        for unit in self.units:
            self.assertIn(unit['id'], pending)
        self.assertNotIn('input_preservation_policy', catalog.resolve(data, 'generator-input:/etc/fstab'))
        for unit in data['resources']:
            if unit.get('published_generation', {}).get('input', {}).get('kind') == 'system-autostart':
                self.assertTrue(unit['generated_input_preservation_review']['complete_in_published_scope'])

    def test_fstab_cannot_borrow_rpm_ownership_private_inputs_or_incomplete_generator_evidence(self):
        g = self.units[0]['responsibilities']['generation']
        decision = self.decisions['fstab']
        for change in (dict(scope='user'), dict(available=False), dict(confirmed_generated=False),
                       dict(metadata_complete=False), dict(fresh=False), dict(documented_generators=[])):
            with self.subTest(change=change):
                self.assertIsNone(policy.fstab_preservation(dict(g, **change), decision))
        for change in (dict(kind='not-reported'), dict(path='/PRIVATE/fstab'),
                       dict(package='systemd'), dict(provider_status='metadata-confirmed'),
                       dict(resource='system:/etc/fstab')):
            with self.subTest(change=change):
                self.assertIsNone(policy.fstab_preservation(dict(g, input=dict(g['input'], **change)), decision))
        for change in (dict(name='zram-generator'), dict(provider_status='unconfirmed'), dict(package=None)):
            changed = dict(g, documented_generators=[dict(g['documented_generators'][0], **change)])
            with self.subTest(change=change):
                self.assertIsNone(policy.fstab_preservation(changed, decision))
        self.assertIsNone(policy.fstab_preservation(g, decision, {'/etc/fstab'}))
        self.assertIsNone(policy.fstab_preservation(g, self.decisions['system-autostart']))
        vendor = next(r['responsibilities']['generation'] for r in self.data['resources']
                      if r.get('published_generation', {}).get('input', {}).get('kind') == 'system-autostart')
        self.assertIsNone(autostart_policy.vendor_preservation(vendor, decision))

    def test_reprojection_discards_stale_preservation_when_a_system_writer_is_added(self):
        resources = {r['id']: copy.deepcopy(r) for r in self.data['resources']}
        resources['system:/etc/fstab'] = dict(id='system:/etc/fstab', kind='system',
                                             target='/etc/fstab', declarative=True)
        service_contracts.annotate(ws.ROOT, resources, self.data['relations'],
            input_preservation=self.decisions['system-autostart'], manual_input_preservation=self.decisions['fstab'])
        for unit in self.units:
            self.assertNotIn('generated_input_preservation_review', resources[unit['id']])
        self.assertNotIn('input_preservation_policy', resources['generator-input:/etc/fstab'])

    def test_policy_kinds_are_unique_and_have_their_own_administrative_managers(self):
        self.assertEqual(autostart_policy.preservation_policy(capture_inventory.policy()), self.decisions['system-autostart'])
        self.assertEqual(policy.policies({}), {})
        for change in (dict(manager='rpm-dnf'), dict(disposition='enable'), dict(kind=[]),
                       dict(references=['file:///etc/shadow']), dict(reviewed_at='2026-02-30')):
            decision = dict(self.decisions['fstab'], **change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                policy.policies(dict(generated_inputs=[decision]))
        with self.assertRaises(ValueError):
            policy.policies(dict(generated_inputs=[self.decisions['fstab'], self.decisions['fstab']]))

    def test_invalid_second_policy_is_rejected_by_both_entrypoints_before_native_inventory(self):
        decisions = copy.deepcopy(capture_inventory.policy())
        next(p for p in decisions['generated_inputs'] if p['kind'] == 'fstab')['manager'] = 'rpm-dnf'
        real = catalog.read

        def read(root, name):
            return decisions if name == 'capture-policy' else real(root, name)

        with patch.object(catalog, 'read', side_effect=read), self.assertRaises(ValueError):
            catalog.build()
        with patch.object(capture_inventory.json, 'loads', return_value=decisions), \
                patch.object(ws, 'inventory', side_effect=AssertionError('No native inventory')), \
                self.assertRaises(ValueError):
            capture_inventory.build()


if __name__ == '__main__':
    unittest.main()
