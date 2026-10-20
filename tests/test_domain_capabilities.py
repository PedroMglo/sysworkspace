"""Coverage, systemd evidence and tool metadata must stay explicit and private."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import audit_extra, catalog, coverage, tool_state, unit_relations


class UnitRelationsTests(unittest.TestCase):
    def test_section_reset_continuation_and_unresolved_specifiers(self):
        text = '[Unit]\nAfter=old.service\nAfter=\nAfter=network.target \\\n tailscaled.service\nWants=worker@%i.service\n[Service]\nAfter=not-a-dependency.service\n'
        rows = unit_relations.parse(text)
        self.assertEqual([r['unit'] for r in rows], ['network.target', 'tailscaled.service', 'worker@%i.service'])
        self.assertTrue(all(r['resolvable'] for r in rows[:2]))
        self.assertFalse(rows[2]['resolvable'])

    def test_source_relations_are_not_effective_runtime_assertions(self):
        data = catalog.build()
        rows = [r for r in data['relations'] if r.get('scope') == 'declared-source']
        self.assertTrue(rows)
        for row in rows:
            self.assertFalse(row['effective'])
            source = ws.ROOT / row['evidence']['path']
            self.assertIn(row['evidence']['text'], source.read_text())


class ToolMetadataTests(unittest.TestCase):
    def test_vscode_contains_only_id_and_version_and_rejects_external_parent(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            path = home / '.vscode/extensions/extensions.json'
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps([{'identifier': {'id': 'Publisher.Extension'}, 'version': '1.2',
                                          'private': 'PRIVATE_VALUE'}]))
            self.assertEqual(tool_state.vscode(home), {'publisher.extension': {'version': '1.2'}})
            outside = home / 'outside'
            path.parent.rename(outside)
            (home / '.vscode/extensions').symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'symlink'):
                tool_state.vscode(home)

    def test_uv_drops_direct_urls_and_does_not_promote_manual_origin(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            base = home / '.local/share/uv/tools/example'
            base.mkdir(parents=True)
            (base / 'uv-receipt.toml').write_text('[tool]\nrequirements = [{name="example", url="https://example.invalid/PRIVATE_VALUE"}]\n')
            site = base / 'lib/python3.14/site-packages'
            site.mkdir(parents=True)
            with patch.object(tool_state.tooling, 'distributions', return_value=[{'name': 'example', 'version': '1.0'}]):
                data = tool_state.uv(home)
            self.assertEqual(data, {'example': {'version': '1.0', 'registry': 'manual'}})
            self.assertNotIn('PRIVATE', json.dumps(data))

    def test_npm_omits_paths_and_authentication_fields(self):
        def query(argv):
            return json.dumps({'dependencies': {'example': {'version': '1.0', 'path': 'PRIVATE_VALUE'}}})
        self.assertEqual(tool_state.npm(Path('/unused'), query), {'example': {'version': '1.0'}})


class ExtendedHostTests(unittest.TestCase):
    def test_mounts_never_export_credential_or_source_options(self):
        raw = {'filesystems': [{'target': '/mnt/example', 'fstype': 'cifs',
                                'options': 'rw,password=PRIVATE_VALUE,credentials=/private,noexec'}]}
        data = audit_extra.mounts(lambda argv: json.dumps(raw), True)
        self.assertEqual(data, [{'target': '/mnt/example', 'fstype': 'cifs', 'selected_options': ['noexec', 'rw']}])
        self.assertNotIn('PRIVATE', json.dumps(data))

    def test_boot_arguments_are_allowlisted(self):
        selected = audit_extra.boot_policy.arguments('root=UUID=PRIVATE_VALUE password=PRIVATE_VALUE audit=1 quiet')
        report = {'efi': {'present': False}, 'sources': {'runtime': {'available': True, 'exists': True, 'data': selected}},
                  'complete_in_supported_scope': False}
        with patch.object(audit_extra.boot_policy, 'collect', return_value=report):
            data = audit_extra.kernel_policy()
        self.assertEqual(data['selected_arguments'], {'audit': '1', 'quiet': True})
        self.assertNotIn('PRIVATE', json.dumps(data))


class CoverageTests(unittest.TestCase):
    def test_manual_installation_provenance_is_visible_without_becoming_desired_state(self):
        data = catalog.build()
        view = catalog.inspect(data, 'coucou')
        recipes = [r for r in view['resources'] if r['kind'] == 'provenance']
        self.assertEqual(len(recipes), 1)
        self.assertEqual(recipes[0]['source'], 'domains/desktop/recipes/coucou-fork.json')
        self.assertEqual(recipes[0]['classification'], 'MANUAL')
        self.assertFalse(recipes[0]['declarative'])
        self.assertNotIn('desired', recipes[0])
        report = coverage.report(ws.ROOT)
        self.assertEqual(report['sources'] - report['unique_sources'], 2)

    def test_observed_directories_locate_only_declared_children_without_adopting_private_state(self):
        data = catalog.build()
        view = catalog.inspect(data, 'observed-config:Code')
        self.assertEqual(view['resource']['configuration_coverage'], 'partial')
        self.assertFalse(view['resource']['declarative'])
        self.assertIn('home:.config/Code/User/settings.json', {r['id'] for r in view['resources']})
        for resource in view['resources']:
            if resource['kind'] == 'home':
                self.assertTrue(resource['target'].startswith('.config/Code/'))
        self.assertEqual(catalog.resolve(data, 'observed-config:BraveSoftware')['configuration_coverage'], 'not-adopted')

    def test_pending_resources_explain_counts_without_adopting_observed_configuration(self):
        data = coverage.report(ws.ROOT)
        self.assertEqual(len(data['review_resources']), data['pending']['owner_review'])
        self.assertIn('observed-config:BraveSoftware', {r['resource'] for r in data['review_resources']})

    def test_service_review_separates_known_configuration_and_link_intent_from_unknown_origin(self):
        data = coverage.report(ws.ROOT)
        service = next(r for r in data['review_resources'] if r['resource'] == 'service:user:protonvpn-app.service')
        self.assertEqual(service['configuration_managers'], ['manage'])
        self.assertEqual(service['activation_managers'], ['manage'])
        self.assertNotIn('activation-intent', service['review_dimensions'])
        self.assertIn('installation-origin', service['review_dimensions'])
        self.assertGreater(data['service_responsibilities']['activation_declared'], 0)
        self.assertEqual(data['service_responsibilities']['runtime_state'], 'not-verified')

    def test_all_supported_sources_and_profiles_are_in_real_domains(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline')):
            data = coverage.report(ws.ROOT)
        self.assertTrue(data['supported_sources_in_domains'])
        self.assertEqual(data['legacy_sources'], [])
        self.assertEqual(data['profile_variants'], 3)
        self.assertEqual({r['domain'] for r in data['domains']}, set(catalog.DOMAINS))
        self.assertFalse(data['complete'])
        self.assertGreater(data['pending']['owner_review'], 0)

    def test_paths_use_current_checkout_and_portable_profile(self):
        data = catalog.build()
        result = coverage.paths(ws.ROOT, data, 'portable', 'home:.config/hypr/conf/ecras.lua')
        self.assertEqual(result['resources'][0]['source'], 'domains/hardware/profiles/portable/home/.config/hypr/conf/ecras.lua')
        self.assertTrue(result['resources'][0]['absolute_source'].startswith(str(ws.ROOT)))
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['paths', 'tailscale', '--json']), 0)
        rows = json.loads(output.getvalue())['resources']
        self.assertTrue(any(r['resource'] == 'repository:tailscale.repo' for r in rows))

    def test_live_coverage_preserves_unavailable_probes(self):
        expected = coverage.audit.probes(Path('/unused'))
        observed = {'sections': {name: {'available': name != 'nft_tables'} for name in expected}}
        with patch.object(coverage.audit, 'collect', return_value=observed):
            result = coverage.report(ws.ROOT, True)
        self.assertFalse(result['live_audit_complete'])
        row = next(r for r in result['domains'] if r['domain'] == 'networking')
        self.assertFalse(row['probes']['nft_tables'])

    def test_live_coverage_preserves_partial_metadata_even_when_every_probe_returns(self):
        observed = {'sections': {name: {'available': True} for name in coverage.audit.probes(Path('/unused'))}}
        observed['sections']['boot_policy']['complete_in_supported_scope'] = False
        with patch.object(coverage.audit, 'collect', return_value=observed):
            value = coverage.report(ws.ROOT, True)
        self.assertFalse(value['live_audit_complete'])
        self.assertTrue(value['pending']['live_observations_unverified'])
