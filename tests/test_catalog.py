"""Catalog queries stay offline, preserve authority and reject stale relations."""
import contextlib
import io
import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, coverage


class CatalogTests(unittest.TestCase):
    def test_greeter_view_derives_group_files_and_preserves_existing_package_query(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline declarations only')):
            data = catalog.build()
            view = catalog.inspect(data, 'greeter')
            mapping = coverage.paths(ws.ROOT, data, resource='greeter')
        system_files = catalog.read(ws.ROOT, 'system')['files']
        expected = {'system:' + row['path'] for row in system_files if row['group'] == 'session'}
        resources = {r['id']: r for r in view['resources']}
        self.assertEqual({r['id'] for r in view['resources'] if r['kind'] == 'system'}, expected)
        self.assertEqual(len(expected), 6)
        self.assertEqual(view['resource']['manager'], 'system')
        self.assertEqual(view['resource']['procedure'], 'domains/desktop/README.md')
        self.assertEqual({row['resource'] for row in mapping['resources']}, expected)
        self.assertTrue(all(row['manager'] == 'system' for row in mapping['resources']))
        self.assertEqual(resources['system:/etc/pam.d/greetd']['domain'], 'security')
        self.assertEqual(resources['package:greetd']['manager'], 'packages')
        self.assertEqual(resources['package:gdm']['manager'], 'packages')
        self.assertFalse(any(r['kind'] == 'home' for r in view['resources']))
        self.assertEqual(catalog.resolve(data, 'greetd')['id'], 'package:greetd')

    def test_external_ai_local_reference_preserves_host_management_and_workload_boundaries(self):
        from workstation_core import coverage
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline reference only')):
            data = catalog.build()
            view = catalog.inspect(data, 'ai-local')
            mapping = coverage.paths(ws.ROOT, data, resource='ai-local')
        component = view['resource']
        self.assertEqual(component['manager'], 'external')
        self.assertEqual(component['classification'], 'EXTERNAL')
        self.assertFalse(component['declarative'])
        self.assertEqual(component['procedure'], 'domains/containers/AI-LOCAL.md')
        bridge = catalog.resolve(data, 'service:user:ai-local-ollama-unix-bridge.service')
        self.assertEqual(bridge['manager'], 'none')
        self.assertNotIn('desired', bridge)
        self.assertEqual(bridge['responsibilities']['configuration']['remaining_configuration'], 'unknown')
        owned = catalog.resolve(data, 'system:/etc/systemd/system/ollama.service.d/override.conf')
        self.assertEqual(owned['manager'], 'system')
        self.assertEqual(owned['desired']['group'], 'ollama')
        base = catalog.resolve(data, 'system:/etc/systemd/system/ollama.service')
        self.assertEqual(base['manager'], 'system')
        self.assertEqual(base['desired']['group'], 'ollama-service')
        self.assertFalse(base['desired']['capture'])
        self.assertEqual(catalog.resolve(data, 'system-group:ollama-service')['selection'], 'explicit')
        self.assertEqual([r['resource'] for r in mapping['resources']], [base['id'], owned['id']])
        self.assertEqual(mapping['external_locations'][0]['target'], '/etc/systemd/system/ollama.service.d/90-ai-local.conf')
        self.assertIsNone(mapping['external_locations'][0]['source'])
        self.assertFalse(any(r.get('source', '').startswith(('.local/', '/home/')) for r in view['resources']))

    def test_pet_interface_resolves_reviewed_sources_without_assuming_native_provenance(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline')):
            data = catalog.build()
            view = catalog.inspect(data, 'component:pet-desktop')
        self.assertEqual(view['resource']['manager'], 'manage')
        self.assertEqual(view['resource']['procedure'], 'domains/automation/README.md')
        resources = {r['id']: r for r in view['resources']}
        helper = resources['home:.local/bin/pet-desktop']
        self.assertEqual(helper['source'], 'domains/automation/home/.local/bin/pet-desktop')
        self.assertFalse(helper['desired']['capture'])
        self.assertIn('package:wtype', resources)
        self.assertIn('package:wlrctl', resources)
        binary = catalog.resolve(data, 'binary:pet-desktop')
        self.assertEqual(binary['observed'], 'unknown')

    def test_vpn_backend_procedure_and_boot_unit_do_not_adopt_activation(self):
        data = catalog.build()
        view = catalog.inspect(data, 'protonvpn')
        self.assertEqual(view['resource']['procedure'], 'domains/networking/VPN.md')
        unit = next(r for r in view['resources'] if r['id'] == 'service:system:proton-vpn-kill-switch-boot.service')
        self.assertEqual(unit['manager'], 'none')
        self.assertEqual(unit['classification'], 'OBSERVED')
        self.assertFalse(unit['declarative'])
        self.assertEqual(unit['responsibilities']['activation']['declared'], [])

    def test_whole_file_observations_resolve_to_the_existing_home_identity(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline')):
            data = catalog.build()
        ids = {r['id'] for r in data['resources']}
        for name in ('projetos.example.toml', 'user-dirs.dirs'):
            with self.subTest(name=name):
                alias = 'observed-config:' + name
                canonical = 'home:.config/' + name
                item = catalog.resolve(data, alias)
                self.assertIs(item, catalog.resolve(data, canonical))
                self.assertNotIn(alias, ids)
                self.assertEqual(item['manager'], 'manage')
                self.assertTrue(item['declarative'])
                self.assertEqual(item['observed'], 'unknown')
                self.assertEqual(item['published_configuration_observation']['name'], name)
                self.assertIn(alias, item['query_aliases'])
                self.assertEqual(catalog.dependencies(data, alias), catalog.dependencies(data, canonical))

    def test_partial_private_and_link_observations_keep_separate_unadopted_identities(self):
        real = catalog.read
        for case in ('ini', 'empty-json-selection', 'dms-rules', 'dms-layout', 'link', 'declared-descendant', 'private-state', 'workloads', 'bootstrap'):
            def read(root, name):
                value = real(root, name)
                if name == 'files':
                    entry = next(r for r in value['files'] if r['target'] == '.config/projetos.example.toml')
                    if case == 'ini':
                        entry['ini_keys'] = True
                    elif case == 'empty-json-selection':
                        entry['json_keys'] = []
                    elif case == 'dms-rules':
                        entry['dms_window_rules'] = True
                    elif case == 'dms-layout':
                        entry['dms_layout_state'] = True
                    elif case == 'link':
                        value['files'].remove(entry)
                        value['symlinks'].append(dict(target=entry['target'], domain=entry['domain'], link='/private'))
                    elif case == 'declared-descendant':
                        value['files'].append(dict(entry, target=entry['target'] + '/child'))
                    elif case == 'bootstrap':
                        entry.update(install_policy='create-only', capture=False, application_writer='Fixture generator')
                if name == 'observed/coverage' and case in ('private-state', 'workloads'):
                    next(r for r in value['configurations'] if r['name'] == 'projetos.example.toml')['kind'] = case
                return value
            with self.subTest(case=case), patch.object(catalog, 'read', side_effect=read):
                item = catalog.resolve(catalog.build(), 'observed-config:projetos.example.toml')
                self.assertEqual(item['id'], 'observed-config:projetos.example.toml')
                self.assertEqual(item['manager'], 'none')
                self.assertFalse(item['declarative'])
                self.assertNotIn('desired', item)

    def test_application_outputs_have_bootstrap_scope_without_static_content_ownership(self):
        data = catalog.build()
        view = catalog.inspect(data, 'dms')
        self.assertEqual(view['resource']['id'], 'component:dms')
        self.assertIn('home:.config/hypr/dms/binds-user.lua', {r['id'] for r in view['resources']})
        user = catalog.resolve(data, 'home:.config/hypr/dms/binds-user.lua')
        self.assertTrue(user['declarative'])
        self.assertTrue(user['desired']['capture'])
        self.assertEqual(user['classification'], 'MANAGED')
        observed = catalog.resolve(data, 'observed-config:hypr')
        scopes = observed['configuration_responsibilities']['resources']
        for name in ('cursor', 'colors'):
            identifier = 'home:.config/hypr/dms/' + name + '.lua'
            item = catalog.resolve(data, identifier)
            self.assertEqual(item['classification'], 'DYNAMIC')
            self.assertFalse(item['declarative'])
            self.assertEqual(item['manager'], 'manage')
            self.assertEqual(item['installation_policy'], 'create-only')
            self.assertTrue(item['application_writer'].startswith('DankMaterialShell'))
            self.assertEqual(next(r['scope'] for r in scopes if r['resource'] == identifier), 'bootstrap-file')
            self.assertTrue(item['source'].startswith('domains/desktop/seeds/'))
        self.assertEqual(catalog.resolve(data, 'home:.config/hypr/dms/layout.lua')['classification'], 'MANAGED')

    def test_dux_alias_preserves_component_identity_membership_and_migration_procedure(self):
        data = catalog.build()
        canonical, alias = catalog.inspect(data, 'dms'), catalog.inspect(data, 'dux')
        self.assertEqual(canonical, alias)
        self.assertEqual(alias['resource']['id'], 'component:dms')
        self.assertEqual(alias['resource']['procedure'], 'domains/desktop/README.md')
        self.assertEqual(len([r for r in data['resources'] if r['id'] == 'component:dms']), 1)
        self.assertNotIn('component:dux', {r['id'] for r in data['resources']})
        old = catalog.resolve(data, 'observed-config:DankMaterialShell')
        self.assertEqual(old['configuration_responsibilities']['resources'], [])
        self.assertFalse(old['declarative'])
        self.assertEqual(len([e for e in data['relations'] if e['source'] == old['id']
                              and e['relation'] == 'legacy-namespace-alias-observed']), 1)
        self.assertEqual(len([e for e in data['relations'] if e['source'] == 'component:dms'
                              and e['relation'] == 'namespace-defined-by']), 1)
        report = coverage.report(ws.ROOT)
        self.assertIn({'alias': 'component:dux', 'resource': 'component:dms',
                       'authority': 'manifests/catalog.json'}, report['component_query_aliases'])
        self.assertNotIn('component:dux', {row['alias'] for row in report['configuration_query_aliases']})

    def test_component_query_aliases_reject_invalid_scopes_types_and_collisions(self):
        real = catalog.read
        for aliases in ('component:dux', [None], ['package:dms'], ['component:bad name'],
                        ['component:dux', 'component:dux'], ['component:dms']):
            def read(root, name):
                value = real(root, name)
                if name == 'catalog':
                    next(c for c in value['components'] if c['id'] == 'dms')['query_aliases'] = aliases
                return value
            with self.subTest(aliases=aliases), patch.object(catalog, 'read', side_effect=read), self.assertRaises(ValueError):
                catalog.build()

    def test_duplicate_observed_identity_cannot_silently_create_duplicate_aliases(self):
        real = catalog.read
        def read(root, name):
            value = real(root, name)
            if name == 'observed/coverage':
                value['configurations'].append(next(r for r in value['configurations'] if r['name'] == 'user-dirs.dirs'))
            return value
        with patch.object(catalog, 'read', side_effect=read), self.assertRaises(ValueError):
            catalog.build()

    def test_new_whole_file_identity_needs_no_component_specific_code(self):
        real = catalog.read
        def read(root, name):
            value = real(root, name)
            if name == 'files':
                entry = next(r for r in value['files'] if r['target'] == '.config/projetos.example.toml')
                value['files'].append(dict(entry, target='.config/new-example.toml'))
            elif name == 'observed/coverage':
                value['configurations'].append(dict(name='new-example.toml', kind='managed-subset', reason='Fixture'))
            return value
        with patch.object(catalog, 'read', side_effect=read):
            item = catalog.resolve(catalog.build(), 'observed-config:new-example.toml')
        self.assertEqual(item['id'], 'home:.config/new-example.toml')
        self.assertEqual(item['source'], 'domains/development/home/.config/projetos.example.toml')

    def test_observed_package_explains_review_without_declaring_installation(self):
        data = catalog.build()
        item = catalog.resolve(data, 'observed-package:dbeaver-ce')
        self.assertEqual(item['classification'], 'MANUAL')
        self.assertEqual(item['manager'], 'none')
        self.assertEqual(item['documentation'], 'domains/packages/OBSERVED.md')
        self.assertEqual(item['purpose'], item['observation']['reason'])
        self.assertFalse(item['declarative'])
        self.assertNotIn('desired', item)

    def test_derived_sources_and_ownership(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline')):
            data = catalog.build()
        ids = {r['id'] for r in data['resources']}
        self.assertEqual(len(ids), len(data['resources']))
        result = catalog.inspect(data, 'routing')
        entry = next(r for r in result['resources'] if r['id'] == 'system:/usr/local/sbin/proton-tailscale-routing')
        self.assertEqual(entry['manager'], 'system')
        self.assertEqual(entry['source'], 'domains/networking/files/usr/local/sbin/proton-tailscale-routing')
        self.assertEqual(entry['observed'], 'unknown')
        service = catalog.resolve(data, 'service:system:proton-tailscale-routing.service')
        self.assertEqual(service['domain'], 'networking')
        self.assertTrue(any(r['classification'] == 'OBSERVED' for r in data['resources']))
        self.assertFalse(any(r['id'].startswith('tool:python') for r in data['resources']))

    def test_unknown_members_and_stale_evidence_are_errors(self):
        real = catalog.read
        for mutation, error in [('member', 'Unknown relation'), ('evidence', 'Stale evidence')]:
            def read(root, name):
                value = real(root, name)
                if name == 'catalog':
                    if mutation == 'member':
                        value['components'][0]['resources'].append('system:/missing')
                    else:
                        value['relations'][0]['evidence']['text'] = 'nonexistent reviewed evidence'
                return value
            with patch.object(catalog, 'read', side_effect=read), self.assertRaisesRegex(ValueError, error):
                catalog.build()

    def test_graph_cycles_terminate_and_preserve_types(self):
        data = catalog.build()
        result = catalog.dependencies(data, 'tailscale')
        self.assertLess(len(result['relations']), len(data['relations']))
        self.assertIn('before', {r['relation'] for r in result['relations']})
        self.assertIn('wants', {r['relation'] for r in result['relations']})
        incoming = catalog.dependencies(data, 'protonvpn', reverse=True)
        self.assertIn('component:routing', {r['id'] for r in incoming['resources']})
        self.assertTrue(catalog.mermaid(result).startswith('flowchart LR'))

    def test_dependencies_do_not_adopt_their_resources(self):
        data = catalog.build()
        own = catalog.members(data, 'component:tailscale')
        self.assertIn('package:tailscale', own)
        self.assertNotIn('home:.config/Proton/VPN/settings.json', own)

    def test_manual_package_and_recipe_have_explicit_installation_ownership(self):
        data = catalog.build()
        resource = catalog.resolve(data, 'package:coucou')
        self.assertEqual(resource['classification'], 'MANUAL')
        self.assertEqual(resource['manager'], 'external')
        self.assertFalse(resource['declarative'])
        result = catalog.inspect(data, 'coucou')
        self.assertTrue(any(r['source'] == 'app:coucou' and r['relation'] == 'manual-provenance'
                            for r in result['relations']))

    def test_observed_services_and_managed_dropins_do_not_declare_enablement(self):
        data = catalog.build()
        result = catalog.inspect(data, 'service:user:dms.service')
        service = result['resource']
        self.assertEqual(service['classification'], 'OBSERVED')
        self.assertFalse(service['declarative'])
        self.assertNotIn('desired', service)
        self.assertIn('home:.config/systemd/user/dms.service.d/10-hyprland.conf',
                      {r['id'] for r in result['resources']})
        self.assertEqual(service['observed'], 'unknown')
        self.assertIn('published_observation', service)

    def test_list_and_inspect_json_are_offline(self):
        for command in (['inspect', 'tailscale', '--json'], ['list', 'packages', '--json'], ['list', 'checks', '--json'], ['docs', '--json']):
            with patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(ws.main(command), 0)
            data = json.loads(output.getvalue())
            self.assertTrue(data)
            run.assert_not_called()
            if command[:2] == ['list', 'packages']:
                self.assertIn('package:tailscale', {r['id'] for r in data['resources']})
            if command[:2] == ['list', 'checks']:
                self.assertTrue(all(r['kind'] == 'verification' for r in data['resources']))
                self.assertIn('check:routing', {r['id'] for r in data['resources']})

    def test_recovery_preview_never_executes(self):
        for command in (['rollback', '--layer', 'system'], ['recover'],
                        ['rollback', '--layer', 'home', '--backup', '/tmp/backup', '--json']):
            with patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ws.main(command), 0)
            run.assert_not_called()
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, 'requires --backup'):
            ws.main(['rollback', '--layer', 'home'])

    def test_recovery_delegates_arguments_to_legacy_manager(self):
        with patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
            ws.main(['recover', '--execute'])
        argv = run.call_args.args[0]
        self.assertEqual(argv[1:], [str(ws.ROOT / 'scripts/system.py'), 'recover'])
        self.assertTrue(run.call_args.kwargs['check'])

    def test_doctor_distinguishes_legacy_runtime_review_from_interrupted_recovery(self):
        import system
        with patch.object(system, 'last_transaction', return_value={
                'status': 'recovered', 'recovery_warnings': ['Legacy boot history requires runtime review']}), \
                patch.object(ws.manage, 'history', return_value=[]), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['doctor', '--json']), 0)
        result = json.loads(output.getvalue())
        self.assertFalse(result['recovery_required'])
        self.assertTrue(result['runtime_review_required'])
        self.assertTrue(result['recovery_warnings'])

    def test_management_document_links_resolve(self):
        paths = [ws.ROOT / 'README.md', *(ws.ROOT / 'docs').rglob('*.md'),
                 *(ws.ROOT / 'domains').rglob('*.md'), *(ws.ROOT / 'automation').rglob('README.md')]
        for path in paths:
            for target in re.findall(r'\]\(([^)]+)\)', path.read_text()):
                if '://' in target or target.startswith('#'):
                    continue
                self.assertTrue((path.parent / target.split('#')[0]).exists(), (path, target))
