"""Coverage, systemd evidence and tool metadata must stay explicit and private."""
import contextlib
from collections import defaultdict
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


@contextlib.contextmanager
def unreviewed_private_observation():
    """Keep unknown-state checks independent of decisions about real applications."""
    read = catalog.read
    def fixture(root, name):
        value = read(root, name)
        if name == 'observed/coverage':
            value['configurations'].append(dict(name='TestPrivateUnreviewedFixtureNamespace',
                kind='private-state', reason='Synthetic private observation with no reviewed policy'))
        return value
    with patch.object(catalog, 'read', side_effect=fixture):
        yield 'observed-config:TestPrivateUnreviewedFixtureNamespace'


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
        caches = []

        def query(argv):
            self.assertIn('--offline', argv)
            self.assertIn('--logs-max=0', argv)
            self.assertIn('--no-update-notifier', argv)
            cache = Path(argv[argv.index('--cache') + 1])
            self.assertTrue(cache.is_dir())
            caches.append(cache)
            return json.dumps({'dependencies': {'example': {'version': '1.0', 'path': 'PRIVATE_VALUE'}}})

        self.assertEqual(tool_state.npm(Path('/unused'), query), {'example': {'version': '1.0'}})
        self.assertFalse(caches[0].exists())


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
    def test_verifier_paths_use_only_confirmed_input_relations_without_expanding_membership(self):
        data = catalog.build()
        for query, targets in [
                ('check:sysctl:vm.swappiness', {'system:/etc/sysctl.d/99-swappiness.conf'}),
                ('check:routing', {'system:/usr/local/sbin/proton-tailscale-routing'}),
                ('check:firewalld:tailscale:permanent', {'system:/etc/firewalld/zones/tailscale.xml'})]:
            with self.subTest(query=query), patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline')):
                before = catalog.members(data, query)
                result = coverage.paths(ws.ROOT, data, resource=query)
                self.assertEqual({r['resource'] for r in result['resources']}, targets)
                self.assertEqual({r['source'] for r in result['source_references']}, targets)
                self.assertTrue(all(r['target'] == query and r['relation'] == 'validated-by'
                                    for r in result['source_references']))
                self.assertEqual(catalog.members(data, query), before)
                self.assertFalse(targets & before, 'A path query must not alter deployment selection')
        result = coverage.paths(ws.ROOT, data, resource='check:routing', domain='security')
        self.assertEqual(result['resources'], [])
        self.assertEqual(result['source_references'], [])

    def test_unrelated_dependency_does_not_become_a_verifier_input_path(self):
        data = catalog.build()
        for relation, confidence in [('after', 'confirmed'), ('validated-by', 'inferred')]:
            data['relations'].append(dict(source='home:.zshrc', target='check:sysctl:vm.swappiness',
                                          relation=relation, confidence=confidence, evidence='fixture'))
        result = coverage.paths(ws.ROOT, data, resource='check:sysctl:vm.swappiness')
        self.assertEqual([r['resource'] for r in result['resources']], ['system:/etc/sysctl.d/99-swappiness.conf'])

    def test_partial_configuration_navigation_uses_declared_scope_without_adopting_the_remainder(self):
        data = catalog.build()
        for name, domain, remaining, manager in [
                ('Proton', 'networking', 'application-local', 'external'),
                ('baloofilerc', 'storage', 'application-local', 'external'),
                ('openlogi', 'hardware', 'application-local', 'external')]:
            with self.subTest(name=name):
                resource = catalog.resolve(data, 'observed-config:' + name)
                self.assertEqual(resource['domain'], domain)
                self.assertEqual(resource['domain_basis'], 'declared-configuration-subset')
                responsibilities = resource['configuration_responsibilities']
                self.assertTrue(responsibilities['resources'])
                self.assertEqual(responsibilities['remaining_configuration'], remaining)
                self.assertTrue(all(r['manager'] == 'manage' for r in responsibilities['resources']))
                self.assertEqual(resource['manager'], manager)
                self.assertFalse(resource['declarative'])
                self.assertNotIn('desired', resource)

    def test_shared_domain_policy_preserves_mixed_subsets_and_private_unknowns(self):
        with unreviewed_private_observation() as unreviewed:
            data = catalog.build()
        mixed = catalog.resolve(data, 'observed-config:systemd')
        self.assertGreater(len(mixed['declared_configuration_domains']), 1)
        self.assertEqual(mixed['domain_basis'], 'declared-application-local-policy')
        self.assertEqual(mixed['domain'], 'services')
        responsibilities = mixed['configuration_responsibilities']
        self.assertEqual(responsibilities['remaining_configuration'], 'application-local')
        self.assertGreater(len({r['domain'] for r in responsibilities['resources']}), 1)
        self.assertIn('not live creator', responsibilities['remaining_configuration_policy']['scope'])
        private = catalog.resolve(data, unreviewed)
        self.assertEqual(private['classification'], 'SENSITIVE')
        self.assertEqual(private['configuration_responsibilities']['resources'], [])
        self.assertEqual(private['configuration_responsibilities']['remaining_configuration'], 'unknown')
        self.assertEqual(private['manager'], 'none')
        self.assertFalse(private['declarative'])
        self.assertNotIn('desired', private)
        preserved = catalog.resolve(data, 'observed-config:Codex')
        self.assertEqual(preserved['classification'], 'SENSITIVE')
        self.assertEqual(preserved['configuration_responsibilities']['remaining_configuration'], 'application-local')
        self.assertFalse(preserved['declarative'])

    def test_exact_file_aliases_do_not_inflate_owner_review_or_source_counts(self):
        data = coverage.report(ws.ROOT)
        aliases = {row['alias']: row['resource'] for row in data['configuration_query_aliases']}
        for name in ('user-dirs.dirs', 'projetos.example.toml'):
            self.assertEqual(aliases['observed-config:' + name], 'home:.config/' + name)
            self.assertNotIn('observed-config:' + name, {r['resource'] for r in data['review_resources']})
        mapping = coverage.paths(ws.ROOT, catalog.build())['resources']
        source_ids = [row['resource'] for row in mapping]
        for alias, canonical in aliases.items():
            self.assertNotIn(alias, source_ids)
            self.assertEqual(source_ids.count(canonical), 1)
        sources = defaultdict(set)
        for row in mapping:
            sources[row['source']].add(row['resource'])
        shared = {source: resources for source, resources in sources.items() if len(resources) > 1}
        self.assertEqual(shared, {
            'domains/automation/home/.codex/AGENTS.md': {
                'home:.codex/AGENTS.md', 'home:.copilot/copilot-instructions.md', 'home:.gemini/GEMINI.md'},
            'domains/desktop/seeds/gtk/dank-colors.css': {
                'home:.config/gtk-3.0/dank-colors.css', 'home:.config/gtk-4.0/dank-colors.css'},
        })
        self.assertEqual(data['sources'] - data['unique_sources'], sum(len(ids) - 1 for ids in shared.values()))

    def test_manual_installation_provenance_is_visible_without_becoming_desired_state(self):
        data = catalog.build()
        view = catalog.inspect(data, 'coucou')
        recipes = [r for r in view['resources'] if r['kind'] == 'provenance']
        self.assertEqual(len(recipes), 1)
        self.assertEqual(recipes[0]['source'], 'domains/desktop/recipes/coucou-fork.json')
        self.assertEqual(recipes[0]['classification'], 'MANUAL')
        self.assertFalse(recipes[0]['declarative'])
        self.assertNotIn('desired', recipes[0])
        mapping = coverage.paths(ws.ROOT, data)['resources']
        self.assertEqual([row['resource'] for row in mapping if row['source'] == recipes[0]['source']],
                         [recipes[0]['id']])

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
        with unreviewed_private_observation() as unreviewed:
            data = coverage.report(ws.ROOT)
        self.assertEqual(len(data['review_resources']), data['pending']['owner_review'])
        self.assertIn(unreviewed, {r['resource'] for r in data['review_resources']})

    def test_service_review_separates_known_configuration_and_link_intent_from_unknown_origin(self):
        data = coverage.report(ws.ROOT)
        item = catalog.resolve(catalog.build(), 'service:user:protonvpn-app.service')
        service = coverage.review_resource(item)
        self.assertEqual(service['configuration_managers'], ['manage'])
        self.assertEqual(service['activation_managers'], ['manage'])
        self.assertNotIn('activation-intent', service['review_dimensions'])
        self.assertNotIn('installation-origin', service['review_dimensions'])
        self.assertTrue(service['declaration_review']['complete_in_scope'])
        self.assertNotIn(item['id'], {r['resource'] for r in data['review_resources']})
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
