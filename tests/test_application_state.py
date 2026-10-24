"""A reviewed preservation policy owns no private bytes or new deployment scope."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import application_state, catalog, coverage


def policy(**fields):
    return dict(name='Example', reason='Preserve local application state',
                references=['https://example.org/documentation'], reviewed_at='2026-10-21', **fields)


def app(entries=None, identifier='example'):
    return dict(id=identifier, local_config_namespaces=[policy()] if entries is None else entries)


class ApplicationStateTests(unittest.TestCase):
    def test_persistent_environment_and_desktop_remainders_preserve_all_subset_contracts(self):
        names = {'desktop-doctor', 'environment.d', 'hypr', 'quickshell', 'matugen'}
        original = application_state.policies
        def previous(*args, **kwargs):
            return {key: value for key, value in original(*args, **kwargs).items() if key not in names}
        private_home = Path('/UNUSED_PRIVATE_HOME')
        native_open = Path.open
        def public_sources_only(path, *args, **kwargs):
            if path.is_relative_to(private_home):
                raise AssertionError('No private HOME reads')
            return native_open(path, *args, **kwargs)
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline metadata only')), \
                patch.object(Path, 'home', return_value=private_home), \
                patch.object(Path, 'open', public_sources_only):
            with patch.object(application_state, 'policies', side_effect=previous):
                before, before_coverage = catalog.build(), coverage.report(ws.ROOT)
            after, after_coverage = catalog.build(), coverage.report(ws.ROOT)
        self.assertEqual({r['resource'] for r in before_coverage['review_resources']}
                         - {r['resource'] for r in after_coverage['review_resources']},
                         {'observed-config:' + name for name in names})
        self.assertEqual(after_coverage['pending']['owner_review'], before_coverage['pending']['owner_review'] - 5)
        for kind in ('service', 'package', 'executable-name'):
            self.assertEqual({r['resource'] for r in before_coverage['review_resources'] if r['kind'] == kind},
                             {r['resource'] for r in after_coverage['review_resources'] if r['kind'] == kind})
        self.assertEqual(before_coverage['sources'], after_coverage['sources'])
        self.assertEqual({r['id']: r for r in before['resources'] if r['declarative']},
                         {r['id']: r for r in after['resources'] if r['declarative']})
        for name, domain in [('desktop-doctor', 'hardware'), ('environment.d', 'system'),
                             ('hypr', 'desktop'), ('quickshell', 'desktop'), ('matugen', 'desktop')]:
            with self.subTest(name=name):
                item, prior = catalog.resolve(after, 'observed-config:' + name), catalog.resolve(before, 'observed-config:' + name)
                self.assertEqual((item['manager'], item['domain']), ('external', domain))
                self.assertEqual(item['classification'], prior['classification'])
                self.assertFalse(item['declarative'])
                self.assertNotIn('desired', item)
                self.assertEqual(item['configuration_responsibilities']['resources'],
                                 prior['configuration_responsibilities']['resources'])

    def test_shared_namespace_consultation_never_selects_a_generator_or_private_environment(self):
        from workstation_core import queries
        data = catalog.build()
        selected = queries.home_plan_selection(ws.ROOT, 'account-environment')['home_targets']
        self.assertEqual(selected, ['.config/environment.d/50-config-layout.conf'])
        source = catalog.resolve(data, 'home:' + selected[0])
        self.assertEqual((source['manager'], source['domain']), ('manage', 'system'))
        self.assertEqual(set(queries.home_plan_selection(ws.ROOT, 'diagnostico')['home_targets']),
                         {'.local/bin/desktop-doctor', '.config/desktop-doctor/hardware.json'})
        with self.assertRaisesRegex(ValueError, 'no declared HOME targets'):
            queries.home_plan_selection(ws.ROOT, 'desktop-session-state')
        result = coverage.paths(ws.ROOT, data, resource='desktop-session-state')
        self.assertEqual(result['resources'], [])
        self.assertEqual({r['namespace'] for r in result['application_local_locations']},
                         {'hypr', 'quickshell', 'matugen'})
        self.assertTrue(all(r['source'] is None and not r['deployment'] and not r['native_path_verified']
                            for r in result['application_local_locations']))
        for name in ('hypr', 'quickshell', 'matugen'):
            row = catalog.resolve(data, 'observed-config:' + name)
            self.assertIn('not live creator', row['configuration_responsibilities']['remaining_configuration_policy']['scope'])

    def test_shared_toolkit_and_platform_policies_close_exactly_four_namespace_reviews(self):
        names = {'gtk-3.0', 'gtk-4.0', 'systemd', 'sysworkspace'}
        original = application_state.policies
        def previous(*args, **kwargs):
            return {key: value for key, value in original(*args, **kwargs).items() if key not in names}
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline metadata only')):
            with patch.object(application_state, 'policies', side_effect=previous):
                before, before_coverage = catalog.build(), coverage.report(ws.ROOT)
            after, after_coverage = catalog.build(), coverage.report(ws.ROOT)
        self.assertEqual({r['resource'] for r in before_coverage['review_resources']}
                         - {r['resource'] for r in after_coverage['review_resources']},
                         {'observed-config:' + name for name in names})
        self.assertEqual(after_coverage['pending']['owner_review'], before_coverage['pending']['owner_review'] - 4)
        self.assertEqual({r['resource'] for r in before_coverage['review_resources'] if r['kind'] == 'service'},
                         {r['resource'] for r in after_coverage['review_resources'] if r['kind'] == 'service'})
        self.assertEqual(before_coverage['sources'], after_coverage['sources'])
        self.assertEqual({r['id']: r for r in before['resources'] if r['declarative']},
                         {r['id']: r for r in after['resources'] if r['declarative']})
        for name, domain in [('gtk-3.0', 'desktop'), ('gtk-4.0', 'desktop'),
                             ('systemd', 'services'), ('sysworkspace', 'automation')]:
            with self.subTest(name=name):
                item = catalog.resolve(after, 'observed-config:' + name)
                prior = catalog.resolve(before, item['id'])
                self.assertEqual(item['manager'], 'external')
                self.assertEqual(item['domain'], domain)
                self.assertEqual(item['classification'], prior['classification'])
                self.assertFalse(item['declarative'])
                self.assertNotIn('desired', item)
                self.assertEqual(item['configuration_responsibilities']['resources'],
                                 prior['configuration_responsibilities']['resources'])

    def test_shared_preservation_does_not_select_external_units_or_override_subset_writers(self):
        from workstation_core import queries
        data = catalog.build()
        gtk = queries.home_plan_selection(ws.ROOT, 'gtk-settings')['home_targets']
        self.assertEqual(set(gtk), {'.config/gtk-3.0/dank-colors.css', '.config/gtk-4.0/dank-colors.css',
                                   '.config/gtk-4.0/gtk.css'})
        for target in ('.config/gtk-3.0/dank-colors.css', '.config/gtk-4.0/dank-colors.css'):
            item = catalog.resolve(data, 'home:' + target)
            self.assertEqual(item['manager'], 'manage')
            self.assertEqual(item['installation_policy'], 'create-only')
            self.assertIn('Dux', item['application_writer'])
        selected = queries.home_plan_selection(ws.ROOT, 'sysworkspace')['home_targets']
        self.assertEqual(set(selected), {'.local/bin/sysworkspace', '.config/sysworkspace/repository'})
        pointer = catalog.resolve(data, 'home:.config/sysworkspace/repository')
        self.assertTrue(pointer['desired']['repository_template'])
        self.assertFalse(pointer['desired']['capture'])
        self.assertFalse(catalog.resolve(data, 'home:.local/bin/sysworkspace')['desired']['capture'])
        for name in ('systemd-user', 'sysworkspace-account'):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'no declared HOME targets'):
                queries.home_plan_selection(ws.ROOT, name)
        unit = catalog.resolve(data, 'home:.config/systemd/user/perfil-sessao.service')
        self.assertEqual((unit['manager'], unit['domain']), ('manage', 'hardware'))
        paths = coverage.paths(ws.ROOT, data, resource='systemd-user')
        self.assertEqual(paths['resources'], [])
        row, = paths['application_local_locations']
        self.assertEqual(row['namespace'], 'systemd')
        self.assertFalse(row['deployment'])
        self.assertFalse(row['native_path_verified'])

    def test_unknown_application_metadata_cannot_silently_claim_an_unsupported_link(self):
        read = catalog.read
        for field in ('components', 'target', 'local_config_namespace'):
            def unsupported(root, name):
                value = read(root, name)
                if name == 'applications':
                    value['applications'][0][field] = ['PRIVATE_VALUE']
                return value
            with self.subTest(field=field), patch.object(catalog, 'read', side_effect=unsupported), \
                    patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline only')), \
                    self.assertRaisesRegex(ValueError, 'Unsupported application metadata') as error:
                catalog.build()
            self.assertNotIn('PRIVATE', str(error.exception))

    def test_session_editor_and_device_policies_close_only_five_remainder_reviews(self):
        names = {'nvim', 'uwsm', 'xdg-desktop-portal', 'cava', 'solaar'}
        original = application_state.policies
        def previous(*args, **kwargs):
            return {name: value for name, value in original(*args, **kwargs).items() if name not in names}
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('No live commands')):
            after = catalog.build()
            after_coverage = coverage.report(ws.ROOT)
            with patch.object(application_state, 'policies', side_effect=previous):
                before = catalog.build()
                before_coverage = coverage.report(ws.ROOT)
        self.assertEqual({r['resource'] for r in before_coverage['review_resources']} -
                         {r['resource'] for r in after_coverage['review_resources']},
                         {'observed-config:' + name for name in names})
        self.assertEqual(after_coverage['pending']['owner_review'], before_coverage['pending']['owner_review'] - 5)
        self.assertEqual(before_coverage['sources'], after_coverage['sources'])
        self.assertEqual({r['id'] for r in before['resources'] if r['declarative']},
                         {r['id'] for r in after['resources'] if r['declarative']})
        for name, domain in [('nvim', 'development'), ('uwsm', 'desktop'),
                             ('xdg-desktop-portal', 'desktop'), ('cava', 'desktop'), ('solaar', 'hardware')]:
            with self.subTest(name=name):
                item = catalog.resolve(after, 'observed-config:' + name)
                self.assertEqual(item['manager'], 'external')
                self.assertEqual(item['domain'], domain)
                self.assertEqual(item['classification'], catalog.resolve(before, item['id'])['classification'])
                self.assertFalse(item['declarative'])
                self.assertNotIn('desired', item)
                self.assertEqual(item['configuration_responsibilities']['resources'],
                                 catalog.resolve(before, item['id'])['configuration_responsibilities']['resources'])

    def test_reviewed_remainders_do_not_expand_home_plans_or_create_package_requirements(self):
        from workstation_core import queries
        data = catalog.build()
        for query, targets in [('nvim', ['.config/nvim/colors/dms.lua', '.config/nvim/lua/lualine/themes/dms.lua']),
                               ('uwsm', ['.config/uwsm/env-hyprland']),
                               ('desktop-portals', ['.config/xdg-desktop-portal/hyprland-portals.conf'])]:
            with self.subTest(query=query):
                self.assertEqual(set(queries.home_plan_selection(ws.ROOT, query)['home_targets']), set(targets))
                row, = coverage.paths(ws.ROOT, data, resource=query)['application_local_locations']
                self.assertFalse(row['deployment'])
                self.assertFalse(row['native_path_verified'])
        app = catalog.resolve(data, 'cava')
        self.assertEqual(catalog.members(data, app['id']), {app['id']})
        with self.assertRaisesRegex(ValueError, 'no declared HOME targets'):
            queries.home_plan_selection(ws.ROOT, 'cava')
        self.assertEqual(catalog.resolve(data, 'home:.config/nvim/colors/dms.lua')['desired']['install_policy'], 'create-only')

    def test_global_tool_state_decisions_close_only_the_three_namespace_reviews(self):
        names = {'.semgrep', 'pypoetry', 'bruno'}
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline metadata only')):
            data = catalog.build()
            after = coverage.report(ws.ROOT)
        for name, app_id, classification in [('.semgrep', 'semgrep', 'SENSITIVE'),
                                             ('pypoetry', 'poetry', 'OBSERVED'),
                                             ('bruno', 'bruno', 'SENSITIVE')]:
            with self.subTest(name=name):
                observed = catalog.resolve(data, 'observed-config:' + name)
                self.assertEqual(observed['classification'], classification)
                self.assertEqual(observed['manager'], 'external')
                self.assertNotIn('desired', observed)
                self.assertEqual(observed['configuration_responsibilities']['remaining_configuration_policy']
                                 ['application'], 'app:' + app_id)
                app_data = next(a for a in catalog.read(ws.ROOT, 'applications')['applications'] if a['id'] == app_id)
                self.assertEqual(app_data['packages'], [])
                self.assertEqual(app_data['targets'], [])
        self.assertEqual(catalog.resolve(data, 'tool:uv:semgrep')['manager'], 'tooling')
        original = application_state.policies
        def without_three(*args, **kwargs):
            return {name: value for name, value in original(*args, **kwargs).items() if name not in names}
        with patch.object(application_state, 'policies', side_effect=without_three):
            baseline = catalog.build()
            before = coverage.report(ws.ROOT)
        self.assertEqual({r['resource'] for r in before['review_resources']} - {r['resource'] for r in after['review_resources']},
                         {'observed-config:' + name for name in names})
        self.assertEqual(before['sources'], after['sources'])
        self.assertEqual({r['id'] for r in baseline['resources'] if r['declarative']},
                         {r['id'] for r in data['resources'] if r['declarative']})

    def test_local_paths_are_symbolic_policies_without_deployment_or_membership_expansion(self):
        from workstation_core import queries
        data = catalog.build()
        for query, name in [('semgrep', '.semgrep'), ('poetry', 'pypoetry'), ('bruno', 'bruno')]:
            chosen = catalog.members(data, 'component:' + query)
            with patch.object(Path, 'home', side_effect=AssertionError('No HOME resolution')):
                result = coverage.paths(ws.ROOT, data, resource=query)
            row, = result['application_local_locations']
            self.assertEqual(row['account_relative_target'], '.config/' + name)
            self.assertEqual(row['anchor'], 'HOME')
            self.assertIsNone(row['source'])
            self.assertFalse(row['native_path_verified'])
            self.assertFalse(row['deployment'])
            self.assertEqual(row['policy_origin'], 'manifests/applications.json')
            self.assertEqual(catalog.members(data, 'component:' + query), chosen)
            with self.assertRaisesRegex(ValueError, 'no declared HOME targets'):
                queries.home_plan_selection(ws.ROOT, query)
        result = coverage.paths(ws.ROOT, data, resource='observed-config:kdeglobals')
        self.assertEqual(result['application_local_locations'][0]['scope_kind'], 'unselected-fields')
        self.assertEqual(result['resources'][0]['manager'], 'manage')
        self.assertTrue(all(row['domain'] == 'security' for row in coverage.paths(ws.ROOT, data, domain='security')
                            ['application_local_locations']))

    def test_namespace_policy_paths_do_not_invent_missing_native_observations(self):
        read = catalog.read
        def without_observations(root, name):
            value = read(root, name)
            if name == 'observed/coverage':
                value['configurations'] = [r for r in value['configurations'] if r['name'] not in ('.semgrep', 'bruno', 'pypoetry')]
            return value
        with patch.object(catalog, 'read', side_effect=without_observations):
            data = catalog.build()
            for query in ['semgrep', 'bruno', 'poetry']:
                row, = coverage.paths(ws.ROOT, data, resource=query)['application_local_locations']
                self.assertIsNone(row['observed_resource'])
                self.assertIsNone(row['observed_classification'])
                self.assertFalse(row['native_path_verified'])

    def test_validation_is_offline_and_does_not_invent_live_writer_or_integrity(self):
        applications = [app()]
        original = copy.deepcopy(applications)
        with patch('builtins.open', side_effect=AssertionError('no application state reads')):
            result = application_state.policies(applications, set())
        self.assertEqual(applications, original)
        self.assertEqual(result['Example']['application'], 'app:example')
        self.assertIn('not live creator', result['Example']['scope'])
        self.assertEqual(result['Example']['origin'], 'manifests/applications.json')

    def test_invalid_names_fields_dates_reasons_and_references_are_rejected(self):
        changes = [dict(name=value) for value in ('..', '.', '../private', '/private', 'a/b', '', '*', None)]
        changes += [dict(reason=''), dict(reason=' '), dict(reason='x' * 2049),
                    dict(reviewed_at='2026-02-30'), dict(reviewed_at='2026-1-1'),
                    dict(reviewed_at=None), dict(references=[]), dict(references='https://example.org')]
        changes += [dict(references=[value]) for value in
                    ('file:///private', 'http://example.org', 'https://user:password@example.org',
                     'https://@example.org', 'https:///missing', 'https://example.org/\nprivate', None)]
        changes += [dict(references=['https://example.org', 'https://example.org'])]
        for change in changes:
            entry = policy()
            entry.update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                application_state.policies([app([entry])], set())
        for entries in (None, {}, [None], [dict(policy(), unreviewed_field=True)]):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                application_state.policies([dict(id='example', local_config_namespaces=entries)], set())

    def test_two_applications_cannot_claim_the_same_remaining_namespace(self):
        for applications in ([app([policy(), policy()])], [app(), app(identifier='another')]):
            with self.subTest(applications=applications), self.assertRaisesRegex(ValueError, 'multiply owned'):
                application_state.policies(applications, set())

    def test_complete_declared_file_cannot_be_reclassified_as_a_local_namespace(self):
        with self.assertRaisesRegex(ValueError, 'complete declared file'):
            application_state.policies([app()], {'.config/Example'})
        self.assertIn('Example', application_state.policies([app()], {'.config/Example/preferences.json'}))

    def test_partial_file_remainder_requires_a_declared_selection_contract(self):
        with self.assertRaisesRegex(ValueError, 'must be declared'):
            application_state.policies([app()], set(), partial_targets={'.config/Example'})
        with patch('builtins.open', side_effect=AssertionError('no preference content reads')):
            entry = application_state.policies([app()], {'.config/Example'},
                                                partial_targets={'.config/Example'})['Example']
        self.assertEqual(entry['scope_kind'], 'unselected-fields')
        self.assertEqual(application_state.policies([app()], set())['Example']['scope_kind'],
                         'remaining-namespace')
        with self.assertRaisesRegex(ValueError, 'fields'):
            application_state.policies([app([dict(policy(), scope_kind='unselected-fields')])],
                                       {'.config/Example'})

    def test_kde_remainder_preserves_manifest_owner_and_does_not_expand_selection(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline only')):
            data = catalog.build()
        for name in ('dolphinrc', 'kdeglobals', 'kservicemenurc', 'baloofilerc', 'konsolerc'):
            with self.subTest(name=name):
                observed = catalog.resolve(data, 'observed-config:' + name)
                declared = catalog.resolve(data, 'home:.config/' + name)
                contract = observed['configuration_responsibilities']
                self.assertEqual(contract['remaining_configuration'], 'application-local')
                self.assertEqual(contract['remaining_configuration_policy']['scope_kind'], 'unselected-fields')
                self.assertEqual(declared['manager'], 'manage')
                self.assertEqual(declared['classification'], 'MANAGED')
                self.assertTrue(declared['desired']['ini_keys'])
                self.assertEqual(contract['resources'][0]['scope'], 'ini-keys')
                self.assertEqual(catalog.members(data, observed['id']), {observed['id'], declared['id']})
                self.assertNotIn('desired', observed)
        # MIME is shared: only the remaining fields receive an administrative policy.
        for name in ('mimeapps.list', 'hyprland-mimeapps.list'):
            self.assertEqual(catalog.resolve(data, 'observed-config:' + name)
                             ['configuration_responsibilities']['remaining_configuration'], 'application-local')

    def test_shared_mime_query_does_not_select_handlers_or_transfer_ownership(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline projection only')):
            data = catalog.build()
        selected = catalog.members(data, 'component:mime')
        self.assertEqual(selected, {'component:mime', 'home:.config/mimeapps.list', 'home:.config/hyprland-mimeapps.list'})
        for name in ('mimeapps.list', 'hyprland-mimeapps.list'):
            item = catalog.resolve(data, 'observed-config:' + name)
            policy = item['configuration_responsibilities']['remaining_configuration_policy']
            self.assertEqual(policy['scope_kind'], 'unselected-fields')
            self.assertEqual(policy['application'], 'app:documentos')
            self.assertEqual(catalog.resolve(data, 'home:.config/' + name)['manager'], 'manage')
        self.assertNotIn('package:okular', selected)

    def test_network_private_and_qt_remainders_preserve_existing_contracts_without_adoption(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline projection only')):
            data = catalog.build()
        for name in ('Proton', 'rclone', 'qt5ct', 'qt6ct'):
            item = catalog.resolve(data, 'observed-config:' + name)
            self.assertEqual(item['manager'], 'external')
            self.assertNotIn('desired', item)
            self.assertEqual(item['configuration_responsibilities']['remaining_configuration'], 'application-local')
            for child in item['configuration_responsibilities']['resources']:
                self.assertEqual(child['manager'], 'manage')
        self.assertEqual(catalog.resolve(data, 'observed-config:rclone')['classification'], 'SENSITIVE')
        selected = catalog.members(data, 'component:qt-settings')
        self.assertNotIn('package:qt5ct', selected)
        self.assertEqual(len([r for r in data['resources'] if r['id'] in selected and r['kind'] == 'home']), 4)
        self.assertEqual(catalog.resolve(data, 'observed-config:qt6ct')
                         ['configuration_responsibilities']['resources'][0]['scope'], 'file')

    def test_toml_preferences_keep_home_owner_and_do_not_adopt_the_application_namespace(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline only')):
            data = catalog.build()
        for name in ('atuin', 'openlogi'):
            declared = catalog.resolve(data, 'home:.config/' + name + '/config.toml')
            observed = catalog.resolve(data, 'observed-config:' + name)
            self.assertEqual(declared['manager'], 'manage')
            self.assertEqual(declared['comparison_scope'], 'toml-keys')
            self.assertEqual(declared['initial_metadata_paths'], declared['desired']['toml_initial_keys'])
            self.assertEqual(observed['manager'], 'external')
            self.assertNotIn('desired', observed)
            resources = observed['configuration_responsibilities']['resources']
            self.assertTrue(any(r['resource'] == declared['id'] and r['scope'] == 'toml-keys' for r in resources))
            self.assertEqual(catalog.members(data, observed['id']), {observed['id'], declared['id']})

    def test_json_remainder_scope_is_derived_from_home_manifest_without_new_writer(self):
        read = catalog.read
        def partial_json(root, name):
            value = read(root, name)
            if name == 'files':
                value['files'].append(dict(target='.config/Example', source='fixture-unused.json',
                                           json_keys=['selected'], domain='desktop'))
            elif name == 'applications':
                value['applications'].append(dict(app(), name='Fixture', packages=[], targets=[]))
            elif name == 'observed/coverage':
                value['configurations'].append(dict(name='Example', kind='managed-subset', reason='Fixture'))
            return value
        with patch.object(catalog, 'read', side_effect=partial_json):
            data = catalog.build()
        entry = catalog.resolve(data, 'observed-config:Example')
        self.assertEqual(entry['configuration_responsibilities']['resources'][0]['scope'], 'json-keys')
        self.assertEqual(entry['configuration_responsibilities']['remaining_configuration_policy']
                         ['scope_kind'], 'unselected-fields')
        self.assertEqual(catalog.resolve(data, 'home:.config/Example')['manager'], 'manage')

    def test_dux_policy_does_not_invent_missing_observations_or_change_component_members(self):
        data = catalog.build()
        self.assertEqual(catalog.resolve(data, 'dms')['id'], 'component:dms')
        for name in ('dms', 'dsearch'):
            self.assertNotIn('observed-config:' + name, {r['id'] for r in data['resources']})
        for name in ('DankMaterialShell', 'danksearch', 'dgop', 'htop'):
            observed = catalog.resolve(data, 'observed-config:' + name)
            self.assertEqual(observed['configuration_responsibilities']['remaining_configuration'], 'application-local')
            self.assertEqual(catalog.members(data, observed['id']), {observed['id']})
        read = catalog.read
        def without_policies(root, name):
            value = read(root, name)
            if name == 'applications':
                for application in value['applications']:
                    application.pop('local_config_namespaces', None)
            return value
        with patch.object(catalog, 'read', side_effect=without_policies):
            before = catalog.build()
        self.assertEqual(catalog.members(before, 'component:dms'), catalog.members(data, 'component:dms'))

    def test_real_catalog_preserves_managed_preferences_and_sensitive_classification(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline only')):
            data = catalog.build()
        for name, identifier in [('Code', 'vscode'), ('keepassxc', 'keepassxc'), ('BraveSoftware', 'brave')]:
            item = catalog.resolve(data, 'observed-config:' + name)
            contract = item['configuration_responsibilities']
            self.assertEqual(item['manager'], 'external')
            self.assertFalse(item['declarative'])
            self.assertNotIn('desired', item)
            self.assertEqual(contract['remaining_configuration'], 'application-local')
            self.assertEqual(contract['remaining_configuration_policy']['application'], 'app:' + identifier)
            for declared in contract['resources']:
                self.assertEqual(declared['manager'], 'manage')
                self.assertEqual(catalog.resolve(data, declared['resource'])['manager'], 'manage')
        self.assertEqual(catalog.resolve(data, 'observed-config:BraveSoftware')['classification'], 'SENSITIVE')
        self.assertTrue(catalog.resolve(data, 'home:.config/Code/User/settings.json')['desired']['json_keys'])

    def test_local_state_relation_does_not_expand_deployment_or_transfer_package_ownership(self):
        data = catalog.build()
        identifier = 'observed-config:Code'
        selected = catalog.members(data, identifier)
        self.assertEqual(selected, {identifier, 'home:.config/Code/User/settings.json'})
        self.assertNotIn('app:vscode', selected)
        self.assertNotIn('package:code', selected)
        edge = next(e for e in data['relations'] if e['source'] == identifier and e['relation'] == 'local-state-policy')
        self.assertFalse(edge['effective'])
        self.assertEqual(edge['scope'], 'declared-application-policy')

    def test_removing_a_policy_reopens_only_the_remaining_responsibility_review(self):
        read = catalog.read
        def with_unknown_fixture(root, name):
            value = read(root, name)
            if name == 'observed/coverage':
                value['configurations'].append(dict(name='TestUnreviewedFixtureNamespace',
                    kind='local-state', reason='Synthetic observation with no reviewed policy'))
            return value
        def without_policy(root, name):
            value = with_unknown_fixture(root, name)
            if name == 'applications':
                for application in value['applications']:
                    if application['id'] in ('keepassxc', 'vscode', 'brave', 'virtualizacao'):
                        application.pop('local_config_namespaces', None)
            return value
        with patch.object(catalog, 'read', side_effect=without_policy):
            before = coverage.report(ws.ROOT)
        with patch.object(catalog, 'read', side_effect=with_unknown_fixture):
            after = coverage.report(ws.ROOT)
        before_ids = {r['resource'] for r in before['review_resources']}
        after_ids = {r['resource'] for r in after['review_resources']}
        self.assertEqual(before_ids - after_ids, {'observed-config:Code', 'observed-config:keepassxc',
                                               'observed-config:Yubico', 'observed-config:BraveSoftware',
                                               'observed-config:containers', 'observed-config:libvirt',
                                               'observed-config:gnome-boxes', 'observed-config:virt-viewer'})
        remaining = {r['resource'] for r in after['review_resources']}
        self.assertIn('observed-config:TestUnreviewedFixtureNamespace', remaining)
        self.assertNotIn('observed-config:environment.d', remaining)
        self.assertNotIn('observed-config:systemd', remaining)
        self.assertNotIn('observed-config:Code', remaining)
        self.assertNotIn('observed-config:keepassxc', remaining)
        self.assertNotIn('observed-config:BraveSoftware', remaining)
        self.assertEqual(before['sources'], after['sources'])
        self.assertEqual(before['unique_sources'], after['unique_sources'])

    def test_administrative_policies_preserve_private_state_without_deployment_or_home_reads(self):
        private_home = Path('/UNUSED_PRIVATE_HOME')
        native_open = Path.open
        def public_sources_only(path, *args, **kwargs):
            if path.is_relative_to(private_home):
                raise AssertionError('No private HOME content reads')
            return native_open(path, *args, **kwargs)
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline only')), patch.object(
                Path, 'home', return_value=private_home), patch.object(Path, 'open', public_sources_only):
            data = catalog.build()
        for name, owner in [('arkrc', 'documentos'), ('okularrc', 'documentos'),
                            ('okularpartrc', 'documentos'), ('Yubico', 'keepassxc'),
                            ('containers', 'virtualizacao'), ('libvirt', 'virtualizacao'),
                            ('gnome-boxes', 'virtualizacao'), ('virt-viewer', 'virtualizacao')]:
            with self.subTest(name=name):
                resource = catalog.resolve(data, 'observed-config:' + name)
                responsibilities = resource['configuration_responsibilities']
                self.assertEqual(resource['manager'], 'external')
                self.assertNotIn('desired', resource)
                self.assertFalse(resource['declarative'])
                self.assertEqual(responsibilities['remaining_configuration_policy']['application'], 'app:' + owner)
                self.assertEqual(responsibilities['remaining_configuration_policy']['scope_kind'], 'remaining-namespace')
                self.assertEqual(responsibilities['resources'], [])
                self.assertEqual(catalog.members(data, resource['id']), {resource['id']})
                if owner == 'virtualizacao':
                    self.assertEqual(resource['domain'], 'containers')
                    self.assertEqual(resource['classification'], 'OBSERVED' if name == 'virt-viewer' else 'EXTERNAL')
        runtime_files = {r['id'] for r in catalog.inspect(data, 'containers')['resources'] if r['kind'] in ('home', 'system')}
        self.assertEqual(runtime_files, {'system:/etc/docker/daemon.json',
                                        'system:/etc/udev/rules.d/99-sandisk-extreme-libvirt.rules'})
        identity = catalog.resolve(data, 'observed-config:Yubico')
        self.assertEqual(identity['classification'], 'SENSITIVE')
        self.assertEqual(identity['domain'], 'security')
        self.assertEqual(identity['domain_basis'], 'declared-application-local-policy')
        self.assertEqual(catalog.resolve(data, 'system:/etc/pam.d/sudo-yubikey')['manager'], 'system')

    def test_application_domain_only_replaces_unreviewed_fallback_not_declared_subset_domain(self):
        policy = application_state.policies([dict(app(), domain='security')], set())['Example']
        for basis, expected in [('unreviewed-fallback', 'security'), ('declared-configuration-subset', 'automation')]:
            resource = dict(id='observed-config:Example', domain='automation', domain_basis=basis,
                            classification='SENSITIVE', configuration_responsibilities={})
            application_state.project(resource, policy, [])
            self.assertEqual(resource['domain'], expected)
            self.assertEqual(resource['classification'], 'SENSITIVE')

    def test_declaring_an_unobserved_namespace_does_not_invent_an_installed_resource(self):
        read = catalog.read
        def unobserved(root, name):
            value = read(root, name)
            if name == 'applications':
                value['applications'][0]['local_config_namespaces'].append(dict(policy(), name='UnobservedFixture'))
            return value
        with patch.object(catalog, 'read', side_effect=unobserved):
            data = catalog.build()
        self.assertNotIn('observed-config:UnobservedFixture', {r['id'] for r in data['resources']})
