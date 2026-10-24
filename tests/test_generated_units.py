"""Generated outputs, reported inputs and documented generators have distinct ownership."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, coverage, drift, generated_units as gen, ownership, queries


def metadata(scope='system', name='data.mount', source='/etc/fstab', generator='systemd-fstab-generator'):
    base = '/run/systemd' if scope == 'system' else '/run/user/' + str(os.getuid()) + '/systemd'
    return dict(Id=name, Names=name, FragmentPath=base + '/generator/' + name, SourcePath=source,
                UnitFileState='generated', Transient='no', NeedDaemonReload='no',
                Documentation='man:' + generator + '(8) https://PRIVATE_DOCUMENTATION')


def snapshot(rows):
    return dict(schema=1, scope=gen.SCOPE, captured_at='2026-10-20T00:00:00+00:00',
        scopes={s: dict(enumeration_available=True, listed_generated=sum(r['scope'] == s for r in rows)) for s in ('system', 'user')},
        complete_in_supported_scope=all(r['metadata_complete'] and r['confirmed_generated'] for r in rows),
        fresh=all(r['fresh'] is True for r in rows), units=sorted(rows, key=lambda r: (r['scope'], r['unit'])), limitations=gen.LIMITATIONS)


class GeneratedUnitsTests(unittest.TestCase):
    def declarations(self):
        return {'resources': [{'id': 'home:.config/autostart/Coucou.desktop', 'kind': 'home',
                               'target': '.config/autostart/Coucou.desktop'}]}

    def observe(self, fields=None):
        return gen.observe('system', 'data.mount', fields or metadata(), Path('/account'), self.declarations())

    def test_generated_output_and_input_are_confirmed_from_separate_properties(self):
        row = self.observe()
        self.assertTrue(row['confirmed_generated'])
        self.assertEqual(row['phase'], 'normal')
        self.assertEqual(row['input']['path'], '/etc/fstab')
        self.assertEqual(row['documented_generators'][0]['name'], 'systemd-fstab-generator')
        self.assertNotIn('PRIVATE', json.dumps(row))

    def test_input_references_separate_declared_account_global_and_unmanaged_account_sources(self):
        home = Path('/account')
        cases = [('/account/.config/autostart/Coucou.desktop', 'declared-account-autostart'),
                 ('/account/.config/autostart/other.desktop', 'account-autostart'),
                 ('/etc/xdg/autostart/example.desktop', 'system-autostart')]
        with patch.object(Path, 'read_text', side_effect=AssertionError('No input reads')):
            for source, kind in cases:
                result = gen.input_reference(source, home, self.declarations())
                self.assertEqual(result['kind'], kind)
                if kind == 'declared-account-autostart':
                    self.assertEqual(result['resource'], 'home:.config/autostart/Coucou.desktop')
                elif kind == 'account-autostart':
                    self.assertIsNone(result['path'])
                    self.assertIsNone(result['resource'])

    def test_private_project_paths_urls_and_environment_are_not_retained(self):
        fields = metadata(source='/private/PROJECT/config', generator='not-a-known-generator')
        fields['Environment'] = 'PRIVATE_CREDENTIAL'
        result = self.observe(fields)
        self.assertEqual(result['input']['kind'], 'external-uninspected')
        self.assertEqual(result['documented_generators'], [])
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assertNotIn('/private', json.dumps(result))

    def test_empty_source_is_not_an_invented_input_for_a_documented_generator(self):
        result = self.observe(metadata(source='', generator='zram-generator'))
        self.assertEqual(result['input']['kind'], 'not-reported')
        self.assertIsNone(result['input']['path'])
        self.assertEqual(result['documented_generators'][0]['name'], 'zram-generator')

    def test_unit_identity_scope_and_fragment_must_agree_and_transient_is_not_persistent_generation(self):
        for key, value in [('Id', 'other.mount'), ('UnitFileState', 'enabled'), ('Transient', 'yes'),
                           ('FragmentPath', '/private/generator/data.mount'),
                           ('FragmentPath', '/run/systemd/generator.fake/data.mount')]:
            fields = metadata()
            fields[key] = value
            self.assertFalse(self.observe(fields)['confirmed_generated'])
        with self.assertRaises(ValueError):
            gen.identity('user', '../private.service')
        self.assertEqual(gen.runtime_phase('user', 'one.service', '/run/user/999999/systemd/generator/one.service'), 'unconfirmed')

    def test_missing_metadata_is_unknown_and_reload_pending_remains_visible_without_reload(self):
        self.assertFalse(gen.observe('system', 'data.mount', None, Path('/account'), self.declarations())['available'])
        fields = metadata()
        fields.pop('SourcePath')
        self.assertFalse(self.observe(fields)['metadata_complete'])
        fields = metadata()
        fields['NeedDaemonReload'] = 'yes'
        result = self.observe(fields)
        self.assertTrue(result['metadata_complete'])
        self.assertFalse(result['fresh'])
        self.assertFalse(gen.publishable(snapshot([result]))['fresh'])

    def test_collector_reuses_metadata_and_queries_only_approved_global_paths(self):
        adapter = SimpleNamespace(section=ws.section, collect_units=lambda user: [] if user else [{'unit': 'data.mount', 'state': 'generated'}])
        fields = metadata(source='/private/PROJECT/source')
        with patch.object(ownership, 'unit_metadata', side_effect=lambda scope, names: {'data.mount': fields} if names else {}), \
                patch.object(ownership, 'rpm_provider', return_value={'package': 'systemd', 'summary': 'PRIVATE_SUMMARY'}) as rpm:
            result = gen.collect(adapter, self.declarations(), Path('/account'))
        self.assertEqual(rpm.call_args_list, [unittest.mock.call(gen.GENERATORS['systemd-fstab-generator'])])
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assertEqual(gen.validate(result), result)

    def test_failed_scope_or_provider_and_one_missing_unit_keep_partial_results(self):
        def listing(user):
            if user:
                raise ValueError('PRIVATE_ERROR')
            return [{'unit': 'data.mount', 'state': 'generated'}, {'unit': 'other.mount', 'state': 'generated'}]
        adapter = SimpleNamespace(section=ws.section, collect_units=listing)
        with patch.object(ownership, 'unit_metadata', return_value={'data.mount': metadata()}), \
                patch.object(ownership, 'rpm_provider', side_effect=ValueError('PRIVATE_SECRET')):
            value = gen.collect(adapter, self.declarations())
        self.assertFalse(value['complete_in_supported_scope'])
        self.assertEqual(len(value['units']), 2)
        self.assertTrue(value['units'][0]['available'])
        self.assertFalse(value['units'][1]['available'])
        self.assertNotIn('PRIVATE', json.dumps(value))
        with self.assertRaisesRegex(ValueError, 'baseline preserved'):
            gen.publishable(value)

    def test_selection_limits_duplicates_and_unsafe_names_fail_before_metadata_queries(self):
        with patch.object(ownership, 'unit_metadata', side_effect=AssertionError('No metadata query')):
            for names in (['data.mount'] * 2, ['../private.service'], [str(i) + '.service' for i in range(gen.MAX_UNITS + 1)]):
                adapter = SimpleNamespace(section=ws.section, collect_units=lambda user: [] if user else [dict(unit=n, state='generated') for n in names])
                with self.assertRaises(ValueError):
                    gen.collect(adapter, self.declarations())

    def test_public_schema_rejects_extra_fields_private_paths_and_inconsistent_flags(self):
        original = snapshot([self.observe()])
        variants = []
        for key, value in [('available', False), ('phase', 'unconfirmed'), ('fresh', 1), ('metadata_complete', 1)]:
            data = copy.deepcopy(original)
            data['units'][0][key] = value
            variants.append(data)
        data = copy.deepcopy(original)
        data['units'][0]['input']['path'] = '/private/PROJECT'
        variants.append(data)
        data = copy.deepcopy(original)
        data['units'][0]['private'] = 'PRIVATE_TOKEN'
        variants.append(data)
        data = copy.deepcopy(original)
        data['unexpected'] = 'PRIVATE'
        variants.append(data)
        data = copy.deepcopy(original)
        data['schema'] = True
        variants.append(data)
        for data in variants:
            with self.assertRaises(ValueError):
                gen.validate(data)
        self.assertEqual(gen.validate(original), original)
        with self.assertRaises(ValueError):
            gen.publishable(snapshot([]))

    def test_snapshot_loader_refuses_external_leaf_parent_and_oversized_data(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / gen.RELATIVE
            path.parent.mkdir(parents=True)
            path.symlink_to(root / 'PRIVATE')
            with self.assertRaises(ValueError):
                gen.load(root)
            path.unlink()
            os.mkfifo(path)
            with self.assertRaises(ValueError):
                gen.load(root)
            path.unlink()
            path.write_text(' ' * (2 * 1024 * 1024 + 1))
            with self.assertRaises(ValueError):
                gen.load(root)
            path.unlink()
            path.parent.rmdir()
            path.parent.symlink_to(root / 'private-directory')
            with self.assertRaises(ValueError):
                gen.load(root)

    def test_catalog_derives_dynamic_output_and_separate_input_and_generator_nodes(self):
        row = self.observe()
        row['documented_generators'][0].update(package='systemd', provider_status='metadata-confirmed')
        with patch.object(gen, 'load', return_value=snapshot([row])):
            data = catalog.build()
            report = coverage.report(ws.ROOT)
        unit = catalog.resolve(data, 'service:system:data.mount')
        self.assertEqual(unit['classification'], 'DYNAMIC')
        self.assertFalse(unit['declarative'])
        self.assertNotIn('desired', unit)
        self.assertNotIn('origin_owner', unit)
        self.assertEqual(unit['responsibilities']['installation_origin']['status'], 'generated-output-observed')
        edges = [r for r in data['relations'] if r['source'] == unit['id']]
        self.assertEqual({r['relation'] for r in edges}, {'generated-from', 'documents-generator'})
        self.assertEqual(catalog.resolve(data, 'generator-input:/etc/fstab')['classification'], 'MANUAL')
        self.assertNotIn(unit['id'], {r['resource'] for r in report['review_resources']})
        review = unit['generated_input_preservation_review']
        self.assertEqual(review['manager'], 'manual-native')
        self.assertEqual(review['desired_mounts'], 'not-declared')
        self.assertFalse(review['effective'])
        self.assertIsNone(catalog.resolve(data, 'generator-input:/etc/fstab')['provider_metadata']['package'])

    def test_declared_autostart_reference_does_not_transfer_ownership_or_membership(self):
        row = gen.observe('user', 'app-Coucou@autostart.service', metadata('user', 'app-Coucou@autostart.service',
            str(Path.home() / '.config/autostart/Coucou.desktop'), 'systemd-xdg-autostart-generator'), Path.home(), self.declarations())
        with patch.object(gen, 'load', return_value=snapshot([row])), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('No runtime query')):
            data = catalog.build()
            members = catalog.members(data, 'service:user:app-Coucou@autostart.service')
            result = drift.collect(ws, Path('/unused'), 'portable', component='service:user:app-Coucou@autostart.service')
        self.assertNotIn('home:.config/autostart/Coucou.desktop', members)
        self.assertEqual(len(result['resources']), 1)
        self.assertEqual(result['resources'][0]['status'], 'excluded')
        self.assertTrue(catalog.resolve(data, 'home:.config/autostart/Coucou.desktop')['declarative'])

    def test_generated_observation_does_not_demote_an_existing_declarative_service(self):
        row = gen.observe('system', 'proton-tailscale-routing.service', metadata(name='proton-tailscale-routing.service'), Path('/account'), self.declarations())
        with patch.object(gen, 'load', return_value=snapshot([row])):
            item = catalog.resolve(catalog.build(), 'service:system:proton-tailscale-routing.service')
        self.assertEqual(item['classification'], 'MANAGED')
        self.assertTrue(item['declarative'])
        self.assertEqual(item['desired'], 'enable')

    def test_shared_generator_provider_edges_are_deduplicated_and_not_unit_rpm_origins(self):
        rows = [self.observe(), gen.observe('system', 'other.mount', metadata(name='other.mount'), Path('/account'), self.declarations())]
        for row in rows:
            row['documented_generators'][0].update(package='systemd', provider_status='metadata-confirmed')
        with patch.object(gen, 'load', return_value=snapshot(rows)):
            data = catalog.build()
        edges = [r for r in data['relations'] if r['source'] == 'generator:systemd-fstab-generator' and r['relation'] == 'provided-by']
        self.assertEqual(len(edges), 1)

    def test_cli_capture_writes_only_generated_observations_and_preserves_baseline_on_failure(self):
        data = snapshot([self.observe()])
        args = SimpleNamespace(command='generated', write=True, output=None, json=True, check=False)
        adapter = SimpleNamespace(ROOT=Path('/repository'), write_json=Mock())
        with patch.object(catalog, 'build', return_value={}), patch.object(gen, 'collect', return_value=data), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(queries.handle(args, adapter), 0)
        self.assertEqual(adapter.write_json.call_args.args[0], adapter.ROOT / gen.RELATIVE)
        adapter.write_json.reset_mock()
        data['complete_in_supported_scope'] = False
        with patch.object(catalog, 'build', return_value={}), patch.object(gen, 'collect', return_value=data), \
                self.assertRaises(ValueError):
            queries.handle(args, adapter)
        adapter.write_json.assert_not_called()

    def test_cli_check_rejects_stale_metadata_without_reloading_or_requesting_authentication(self):
        data = snapshot([self.observe()])
        data['units'][0]['fresh'] = data['fresh'] = False
        with patch.object(gen, 'collect', return_value=data), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('No commands')), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ws.main(['generated', '--check', '--json']), 2)
            self.assertEqual(ws.main(['generated', '--json']), 0)

    def test_coverage_preserves_stale_generation_metadata_as_pending_even_when_input_is_reported(self):
        row = self.observe()
        row['fresh'] = False
        with patch.object(gen, 'load', return_value=snapshot([row])):
            value = coverage.report(ws.ROOT)
        self.assertEqual(value['generated_units']['metadata_stale'], 1)
        self.assertEqual(value['pending']['generated_metadata_stale'], 1)
        self.assertFalse(value['complete'])

    def test_metadata_api_selects_only_public_properties_and_disables_ask_password(self):
        result = subprocess.CompletedProcess([], 0, '\n'.join(k + '=' + v for k, v in metadata().items()) + '\nEnvironment=PRIVATE\n')
        with patch.object(ownership, 'execute', return_value=result) as execute:
            rows = ownership.unit_metadata('system', ['data.mount'])
        self.assertNotIn('Environment', rows['data.mount'])
        self.assertIn('--no-ask-password', execute.call_args.args[0])
