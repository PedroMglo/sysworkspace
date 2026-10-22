"""File ownership, activation declarations and runtime must not be conflated."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, service_contracts, unit_relations


class ServiceContractsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline')):
            cls.data = catalog.build()

    def unit(self, name, scope='user'):
        return catalog.resolve(self.data, 'service:' + scope + ':' + name)

    def test_home_dependency_links_are_declared_without_claiming_enablement_or_execution(self):
        item = self.unit('protonvpn-app.service')
        self.assertFalse(item['declarative'])
        self.assertEqual(item['classification'], 'OBSERVED')
        self.assertNotIn('desired', item)
        contract = item['responsibilities']
        self.assertEqual(contract['runtime'], dict(manager='systemd', scope='user', observed='unknown'))
        intent = contract['activation']['declared']
        self.assertEqual(len(intent), 1)
        self.assertEqual(intent[0]['kind'], 'wants-link')
        self.assertEqual(intent[0]['manager'], 'manage')
        self.assertEqual(intent[0]['parent'], 'graphical-session.target')
        self.assertIn(intent[0]['resource'], catalog.members(self.data, item['id']))
        edges = [e for e in self.data['relations'] if e.get('scope') == 'declared-link' and e['target'] == item['id']]
        self.assertEqual(edges[0]['relation'], 'wants')
        self.assertFalse(edges[0]['effective'])
        self.assertIn(edges[0]['evidence']['text'], (ws.ROOT / edges[0]['evidence']['path']).read_text())

    def test_mask_link_is_file_intent_and_never_a_claim_that_vendor_or_runtime_is_absent(self):
        item = self.unit('hyprpolkitagent.service')
        roles = {r['role'] for r in item['responsibilities']['configuration']['resources']}
        self.assertIn('mask', roles)
        self.assertIn('drop-in', roles)
        self.assertEqual(item['responsibilities']['activation']['declared'][0]['kind'], 'mask-link')
        self.assertEqual(item['responsibilities']['activation']['runtime_state'], 'unknown')
        self.assertEqual(item['responsibilities']['configuration']['remaining_configuration'], 'unknown')

    def test_description_is_literal_source_evidence_without_exporting_commands_or_environments(self):
        item = self.unit('perfil-sessao.service')
        self.assertIn('energia', item['purpose'])
        self.assertIn('not effective', item['purpose_source'])
        self.assertEqual(item['declared_descriptions'][0]['role'], 'fragment')
        self.assertFalse(item['declared_descriptions'][0]['effective'])
        self.assertNotIn('ExecStart', json.dumps(item))
        self.assertNotIn('ConditionEnvironment', json.dumps(item))

    def test_rpm_origin_dropin_and_link_managers_remain_independent(self):
        item = self.unit('dms.service')
        contract = item['responsibilities']
        self.assertEqual(contract['installation_origin']['provider'], item['origin_owner'])
        self.assertEqual(contract['installation_origin']['status'], 'published-rpm-observation')
        self.assertEqual(item['purpose_source'], 'RPM Summary at observation time')
        self.assertTrue(all(r['role'] == 'drop-in' for r in contract['configuration']['resources']))
        self.assertEqual(contract['activation']['declared'][0]['manager'], 'manage')
        tailscale = self.unit('tailscaled.service', 'system')
        self.assertEqual(tailscale['activation_intent'], 'not-declared')
        self.assertEqual(tailscale['responsibilities']['activation']['declared'], [])

    def test_system_enable_actions_and_file_only_units_preserve_their_scopes(self):
        cockpit = self.unit('cockpit.socket', 'system')
        action = cockpit['responsibilities']['activation']['declared'][0]
        self.assertEqual((action['kind'], action['manager'], action['group']), ('enable', 'system', 'network'))
        netmap = self.unit('netmap-dump.service', 'system')
        self.assertIn('Exportar estado de rede', netmap['purpose'])
        self.assertEqual(netmap['responsibilities']['activation']['declared'], [])
        self.assertEqual(netmap['responsibilities']['installation_origin']['status'], 'unknown')
        self.assertEqual(netmap['responsibilities']['configuration']['resources'][0]['manager'], 'system')

    def test_activation_link_recognition_does_not_follow_links_or_guess_aliases(self):
        prefix = '.config/systemd/user/'
        with patch.object(Path, 'read_text', side_effect=AssertionError('no reads')):
            result = unit_relations.activation_link(prefix + 'timers.target.requires/example.timer', '../example.timer')
            self.assertEqual(result, dict(scope='user', parent='timers.target', unit='example.timer', relation='requires'))
            for target, link in [(prefix + 'timers.target.wants/example.timer', '/dev/null'),
                                 (prefix + 'timers.target.wants/example.timer', '../different.timer'),
                                 (prefix + 'timers.target.wants/nested/example.timer', '../example.timer'),
                                 (prefix + 'example.timer', '../example.timer')]:
                self.assertIsNone(unit_relations.activation_link(target, link))

    def test_declared_deployment_origin_is_not_conflated_with_historical_installer_or_runtime(self):
        item = self.unit('perfil-sessao.service')
        contract = item['responsibilities']
        origin = contract['deployment_origin']
        self.assertEqual(origin['status'], 'declared')
        self.assertEqual(origin['candidates'][0]['manager'], 'manage')
        self.assertEqual(origin['candidates'][0]['manifest'], 'manifests/files.json')
        self.assertEqual(origin['candidates'][0]['kind'], 'full-fragment')
        self.assertEqual(origin['historical_creator'], 'unverified')
        self.assertEqual(origin['effective_content'], 'unverified')
        self.assertEqual(contract['installation_origin']['status'], 'unknown')
        mask = self.unit('swaync.service')['responsibilities']['deployment_origin']
        self.assertEqual(mask['candidates'][0]['kind'], 'mask-link')
        self.assertEqual(self.unit('dms.service')['responsibilities']['deployment_origin']['status'], 'not-declared')

    def test_partial_and_dynamic_units_do_not_become_full_deployment_origins(self):
        base = dict(id='home:example', target='.config/systemd/user/example.service', source='domains/services/unit',
                    manager='manage', declarative=True, desired={})
        self.assertEqual(service_contracts.deployment_origin([dict(base, desired=dict(install_policy='replace'))])['status'], 'declared')
        for desired in (dict(json_keys=['Description']), dict(ini_keys=True), dict(install_policy='toml-fragment'),
                        dict(install_policy='create-only')):
            with self.subTest(desired=desired):
                self.assertEqual(service_contracts.deployment_origin([dict(base, desired=desired)])['status'], 'not-declared')
        self.assertEqual(service_contracts.deployment_origin([base, dict(base, id='other')])['status'], 'ambiguous')

    def test_logical_lines_ignore_comment_blocks_and_preserve_reset_and_evidence(self):
        text = '[Unit]\nAfter=old.service\nAfter=\nAfter=first.service \\\n# comment in continuation\n; another comment\n second.service\nDescription=old\nDescription=\nDescription=Selected \\\n# ignored\n source\n[Service]\nEnvironment=PRIVATE_NOT_EXPORTED\nExecStart=/private/command\n'
        self.assertEqual([r['unit'] for r in unit_relations.parse(text)], ['first.service', 'second.service'])
        with patch.object(service_contracts, 'regular_source') as source:
            source.return_value.read_text.return_value = text
            result = service_contracts.description(Path('/unused'), {'source': 'reviewed.service'})
        self.assertEqual(result['value'], 'Selected  source')
        self.assertEqual(result['evidence']['text'], 'Description=Selected \\')
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assertNotIn('ExecStart', json.dumps(result))
