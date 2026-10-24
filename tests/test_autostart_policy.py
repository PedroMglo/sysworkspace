"""Declared autostart input policy is independent of generated output and runtime."""
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import autostart_policy, catalog, coverage, generated_units as gen, sandbox


def generation(fresh=True, generator='systemd-xdg-autostart-generator', provider='metadata-confirmed'):
    name = 'app-Coucou@autostart.service'
    target = '.config/autostart/Coucou.desktop'
    metadata = dict(Id=name, Names=name, FragmentPath=f'/run/user/{os.getuid()}/systemd/generator/{name}',
                    SourcePath=str(Path.home() / target), UnitFileState='generated', Transient='no',
                    NeedDaemonReload='no' if fresh else 'yes', Documentation='man:' + generator + '(8)')
    row = gen.observe('user', name, metadata, Path.home(), dict(resources=[dict(
        id='home:' + target, kind='home', target=target)]))
    row['documented_generators'][0].update(package='systemd' if provider == 'metadata-confirmed' else None,
                                         provider_status=provider)
    return dict(schema=1, scope=gen.SCOPE, captured_at='2026-10-21T00:00:00+00:00',
                scopes=dict(system=dict(enumeration_available=True, listed_generated=0),
                            user=dict(enumeration_available=True, listed_generated=1)),
                complete_in_supported_scope=True, fresh=fresh, units=[row], limitations=gen.LIMITATIONS)


class AutostartPolicyTests(unittest.TestCase):
    def resource(self):
        return dict(id='home:.config/autostart/example.desktop', kind='home', manager='manage',
                    declarative=True, source='domains/desktop/home/example.desktop',
                    target='.config/autostart/example.desktop', desired={}, overrides=[])

    def parse(self, text):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            resource = self.resource()
            path = root / resource['source']
            path.parent.mkdir(parents=True)
            path.write_bytes(text if isinstance(text, bytes) else text.encode())
            with patch.object(ws.subprocess, 'run', side_effect=AssertionError('No autostart or condition execution')):
                return autostart_policy.declared(root, resource)

    def test_literal_default_source_intent_keeps_constraints_unexecuted_and_unexpanded(self):
        text = '[Desktop Entry]\nType=Application\nExec=@HOME@/bin/example %U\nOnlyShowIn=GNOME;\nTryExec=example\nX-GNOME-Autostart-enabled=true\n'
        result = self.parse(text)
        self.assertTrue(result['available'])
        self.assertEqual(result['intent'], 'conditional-autostart-request')
        self.assertEqual(result['keys']['Exec'], '@HOME@/bin/example %U')
        self.assertEqual(result['constraints'], {'OnlyShowIn': 'GNOME;', 'TryExec': 'example'})
        self.assertFalse(result['effective'])
        self.assertEqual(result['profile'], 'original')
        self.assertEqual(result['source_sha256'], hashlib.sha256(text.encode()).hexdigest())
        self.assertEqual(result['validation'], ['sysworkspace', 'drift', '--component', self.resource()['id']])
        self.assertEqual(result['change_plan'], ['sysworkspace', 'plan', '--layer', 'home', '--home-target', self.resource()['target']])

    def test_suppression_keys_need_no_exec_and_do_not_claim_current_absence(self):
        for key in ('Hidden', 'X-systemd-skip'):
            result = self.parse('[Desktop Entry]\nType=Application\n' + key + '=true\n')
            self.assertTrue(result['available'])
            self.assertEqual(result['intent'], 'suppressed-by-declared-key')
            self.assertEqual(result['suppressed_by'], [key])
            self.assertFalse(result['effective'])
        self.assertEqual(self.parse('[Desktop Entry]\nType=Application\nExec=example\n')['intent'], 'autostart-request')

    def test_ambiguous_or_unsupported_syntax_stays_unreviewed_without_echoing_values(self):
        cases = ['[Desktop Entry]\nType=Application\nExec=PRIVATE_SENTINEL\nExec=other\n',
                 '[Desktop Entry]\nType=Application\nExec=example\nHidden=True\n',
                 '[Desktop Entry]\nType=Application\nExec=example\nOnlyShowIn=GNOME;\nNotShowIn=Hyprland;\n',
                 '[Desktop Entry]\nType=Application\nExec=example\n continued PRIVATE_SENTINEL\n',
                 '[DEFAULT]\nExec=PRIVATE_SENTINEL\n[Desktop Entry]\nType=Application\n',
                 '[Desktop Entry]\nType=Link\nURL=PRIVATE_SENTINEL\n', b'\xff', 'x' * (64 * 1024 + 1)]
        for text in cases:
            with self.subTest(text=str(text)[:70]):
                result = self.parse(text)
                self.assertFalse(result['available'])
                self.assertNotIn('PRIVATE_SENTINEL', json.dumps(result))

    def test_partial_dynamic_link_and_profile_sources_are_not_promoted_or_read(self):
        original = self.resource()
        variants = []
        for field in ('ini_keys', 'json_keys', 'link'):
            variant = copy.deepcopy(original)
            variant['desired'][field] = True
            variants.append(variant)
        for policy in ('create-only', 'toml-fragment'):
            variant = copy.deepcopy(original)
            variant['desired']['install_policy'] = policy
            variants.append(variant)
        variants += [dict(original, declarative=False), dict(original, overrides=['profiles/portable/other.desktop']),
                     dict(original, manager='external'), dict(original, target='.config/not-autostart/example.desktop')]
        with patch.object(autostart_policy, 'regular_source', side_effect=AssertionError('No unsupported source read')):
            for variant in variants:
                self.assertFalse(autostart_policy.declared(Path('/unused'), variant)['available'])

    def test_real_declared_inputs_keep_home_manager_and_scoped_intent_without_runtime_claims(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline only')):
            data = catalog.build()
        reviewed = [r for r in data['resources'] if r.get('generated_input_policy_review', {}).get('complete')]
        self.assertEqual(len(reviewed), 4)
        for resource in reviewed:
            self.assertEqual(resource['classification'], 'DYNAMIC')
            self.assertFalse(resource['declarative'])
            self.assertEqual(resource['manager'], 'none')
            self.assertNotIn('desired', resource)
            value = resource['responsibilities']['generation']
            self.assertEqual(value['remaining_input_configuration'], 'none-in-declared-source')
            policy = value['input_policy']
            self.assertEqual(catalog.resolve(data, policy['resource'])['manager'], 'manage')
            self.assertEqual(resource['responsibilities']['runtime']['observed'], 'unknown')
            self.assertEqual(resource['generated_input_policy_review']['effective_input_content'], 'unverified')
            self.assertEqual(resource['generated_input_policy_review']['generator_execution'], 'unverified')
            self.assertTrue(any(i['kind'] == 'xdg-autostart-source-policy' for i in resource['responsibilities']['activation']['declared']))

    def test_stale_unconfirmed_or_different_generator_metadata_keeps_review_open(self):
        identifier = 'service:user:app-Coucou@autostart.service'
        partial, multiple = generation(), generation()
        partial['units'][0]['metadata_complete'] = partial['complete_in_supported_scope'] = False
        multiple['units'][0]['documented_generators'].append(dict(
            name='zram-generator', package='systemd', provider_status='metadata-confirmed'))
        for snapshot in (generation(fresh=False), generation(provider='unconfirmed'),
                         generation(generator='zram-generator'), partial, multiple):
            with self.subTest(snapshot=snapshot['units'][0]), patch.object(gen, 'load', return_value=snapshot):
                data = catalog.build()
                report = coverage.report(ws.ROOT)
            unit = catalog.resolve(data, identifier)
            self.assertFalse(unit['generated_input_policy_review']['complete'])
            review = next(r for r in report['review_resources'] if r['resource'] == identifier)
            self.assertEqual(review['review_dimensions'], ['generated-metadata-review'])
            self.assertEqual(review['declared_input_policy']['manager'], 'manage')

    def test_paths_locates_reported_input_without_expanding_membership_or_unrelated_edges(self):
        data = catalog.build()
        identifier = 'service:user:app-Coucou@autostart.service'
        before = catalog.members(data, identifier)
        data['relations'].append(dict(source=identifier, target='home:.zshrc',
                                     relation='generated-from', confidence='confirmed'))
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline only')):
            result = coverage.paths(ws.ROOT, data, resource=identifier)
        self.assertEqual([r['resource'] for r in result['resources']], ['home:.config/autostart/Coucou.desktop'])
        self.assertEqual(result['source_references'][0]['relation'], 'generated-from')
        self.assertEqual(catalog.members(data, identifier), before)
        self.assertNotIn('home:.config/autostart/Coucou.desktop', before)
        self.assertNotIn('home:.zshrc', {r['resource'] for r in result['resources']})
        self.assertEqual(coverage.paths(ws.ROOT, data, resource=identifier, domain='hardware')['resources'], [])

    def test_changing_the_input_to_a_partial_contract_reopens_its_policy_review(self):
        read = catalog.read
        def partial(root, name):
            value = read(root, name)
            if name == 'files':
                entry = next(e for e in value['files'] if e['target'] == '.config/autostart/Coucou.desktop')
                entry['ini_keys'] = True
            return value
        before = coverage.report(ws.ROOT)
        with patch.object(catalog, 'read', side_effect=partial):
            after = coverage.report(ws.ROOT)
        self.assertEqual(after['pending']['owner_review'], before['pending']['owner_review'] + 1)
        self.assertIn('service:user:app-Coucou@autostart.service', {r['resource'] for r in after['review_resources']})

    @unittest.skipUnless(Path('/usr/lib/systemd/systemd-xdg-autostart-condition').is_file()
                         and Path('/usr/bin/bwrap').is_file(), 'Native systemd condition helper and sandbox unavailable')
    def test_native_condition_helper_handles_literal_desktop_names_in_a_synthetic_sandbox(self):
        helper = '/usr/lib/systemd/systemd-xdg-autostart-condition'
        # The native helper accepts colon-separated sets, not desktop-file syntax.
        cases = [('Hyprland', '', 'Hyprland', 1), ('GNOME', '', 'Hyprland', 0),
                 ('Hyprland', 'GNOME', '', 1), ('GNOME', 'GNOME', '', 0)]
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / 'account').mkdir()
            for current, only, excluded, expected in cases:
                with self.subTest(current=current, only=only, excluded=excluded):
                    command = sandbox.command(directory) + ['--setenv', 'XDG_CURRENT_DESKTOP', current,
                        '--', helper, only, excluded]
                    result = subprocess.run(command, capture_output=True, text=True,
                                            stdin=subprocess.DEVNULL, timeout=10, check=False)
                    self.assertEqual(result.stderr, '')
                    self.assertEqual(result.returncode, expected)
