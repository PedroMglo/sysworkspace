"""Workstation inventory must preserve uncertainty, private state and restoration boundaries."""
from repo_sources import source as repo_source
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import manage
import capture_inventory
import workstation as ws


def snapshot(**sections):
    data = {'schema': 1, 'profile': 'original'}
    for key in ('rpm', 'requested', 'flatpak', 'user_units', 'system_units', 'managed'):
        data[key] = {'available': True, 'data': sections.get(key, [])}
    return data


class WorkstationTests(unittest.TestCase):
    def test_published_inventory_omits_transient_scopes_but_snapshots_keep_them(self):
        units = [{'unit': 'dms.service', 'state': 'enabled'},
                 {'unit': 'app-private-123.scope', 'state': 'transient'},
                 {'unit': 'app-example@autostart.service', 'state': 'generated'}]
        observed = snapshot(user_units=units)
        observed.update(platform='Fedora test', paths={'available': True, 'data': {'.config': [], '.local/bin': []}})
        with patch.object(ws, 'inventory', return_value=observed), patch.object(ws, 'query', return_value=''):
            first = capture_inventory.build()
            units[1]['unit'] = 'app-private-987.scope'
            second = capture_inventory.build()
        self.assertEqual(first, second)
        published = json.loads(first['services.json'])['user']
        self.assertEqual([r['unit'] for r in published], ['dms.service', 'app-example@autostart.service'])
        self.assertEqual(len(observed['user_units']['data']), 3)

    def test_failed_collector_is_not_an_empty_installation(self):
        before = snapshot(rpm=[{'name': 'keepassxc', 'arch': 'x86_64', 'evra': '1'}])
        after = snapshot()
        after['rpm'] = {'available': False, 'data': None, 'error': 'rpm failed'}
        result = ws.diff_snapshots(before, after)['rpm']
        self.assertFalse(result['available'])
        self.assertNotIn('removed', result)

    def test_package_diff_keeps_architectures_and_multiple_kernels(self):
        before = snapshot(rpm=[{'name': 'lib', 'arch': arch, 'evra': '1'} for arch in ('i686', 'x86_64')]
                          + [{'name': 'kernel', 'arch': 'x86_64', 'evra': v} for v in ('1', '2')])
        after = snapshot(rpm=[{'name': 'lib', 'arch': 'x86_64', 'evra': '2'}]
                         + [{'name': 'kernel', 'arch': 'x86_64', 'evra': v} for v in ('2', '3')])
        result = ws.diff_snapshots(before, after)['rpm']
        self.assertEqual(len(result['removed']), 1)
        self.assertEqual(result['removed'][0][0]['arch'], 'i686')
        kernels = next(row for row in result['changed'] if row['key'][0] == 'kernel')
        self.assertEqual([row['evra'] for row in kernels['before']], ['1', '2'])
        self.assertEqual([row['evra'] for row in kernels['after']], ['2', '3'])

    def test_flatpak_installations_are_distinct(self):
        app = {'id': 'org.example.App', 'scope': 'system', 'branch': 'stable', 'arch': 'x86_64'}
        result = ws.diff_snapshots(snapshot(flatpak=[app]),
                                   snapshot(flatpak=[dict(app, scope='user')]))['flatpak']
        self.assertEqual(len(result['added']), 1)
        self.assertEqual(len(result['removed']), 1)

    def test_incompatible_profile_cannot_look_like_configuration_drift(self):
        after = snapshot()
        after['profile'] = 'portable'
        with self.assertRaisesRegex(ValueError, 'mesmo perfil'):
            ws.diff_snapshots(snapshot(), after)

    def test_failed_command_reports_failure_without_echoing_private_output(self):
        result = ws.subprocess.CompletedProcess(['rpm'], 1, 'private output', 'private error')
        with patch.object(ws.subprocess, 'run', return_value=result):
            value = ws.section(ws.collect_rpm)
        self.assertFalse(value['available'])
        self.assertNotIn('private', json.dumps(value))

    def test_snapshot_write_refuses_symlink_destination(self):
        with tempfile.TemporaryDirectory() as temp:
            outside = Path(temp) / 'outside'
            outside.write_text('keep')
            destination = Path(temp) / 'alias'
            destination.symlink_to(outside)
            with self.assertRaisesRegex(ValueError, 'symlink'):
                ws.write_json(destination, {})
            self.assertEqual(outside.read_text(), 'keep')

    def test_apply_needs_an_explicit_layer(self):
        with patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                ws.main(['apply'])
        self.assertEqual(error.exception.code, 2)
        run.assert_not_called()

    def test_wrong_layer_selectors_fail_before_commands_or_managers_including_json(self):
        options = [(['--grupo', 'rede'], 'system'), (['--grupo', 'apps'], 'home'),
                   (['--todos'], 'flatpak'), (['--todos'], 'system'),
                   (['--system-group', 'network'], 'packages'), (['--system-group', 'power'], 'home'),
                   (['--tool-kind', 'uv'], 'system'), (['--tool-kind', 'npm'], 'packages'),
                   (['--profile', 'portable'], 'system')]
        for action in ('plan', 'apply', 'capture'):
            for selected, layer in options:
                for json_output in ([], ['--json']):
                    with self.subTest(action=action, selected=selected, layer=layer, json=json_output), \
                            patch.object(ws, 'commands', side_effect=AssertionError('No delegation')), \
                            patch.object(ws.subprocess, 'run', side_effect=AssertionError('No manager')), \
                            contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
                        ws.main([action, '--layer', layer, *selected, *json_output])
                    self.assertEqual(raised.exception.code, 2)

    def test_alternate_home_cannot_suggest_isolation_for_live_system_or_package_layers(self):
        for action in ('plan', 'apply', 'capture'):
            for layers in (['system'], ['packages'], ['tooling'], ['flatpak'], ['home', 'system']):
                argv = [action, '--target-home', '/tmp/fixture-only-account', '--json']
                argv += [argument for layer in layers for argument in ('--layer', layer)]
                with self.subTest(action=action, layers=layers), \
                        patch.object(ws.subprocess, 'run', side_effect=AssertionError('No manager')), \
                        patch.object(ws, 'commands', side_effect=AssertionError('No delegation')), \
                        contextlib.redirect_stderr(io.StringIO()) as error, self.assertRaises(SystemExit):
                    ws.main(argv)
                self.assertIn('does not isolate other layers', error.getvalue())

    def test_unimplemented_capture_selection_and_non_capture_write_are_rejected(self):
        for layer, selected in [('packages', ['--grupo', 'rede']), ('packages', ['--todos']),
                                ('tooling', ['--tool-kind', 'uv'])]:
            with self.subTest(layer=layer, selected=selected), \
                    patch.object(ws.subprocess, 'run', side_effect=AssertionError('No capture')), \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                ws.main(['capture', '--layer', layer, '--write', *selected])
        for action in ('plan', 'apply'):
            with self.subTest(action=action), patch.object(ws.subprocess, 'run') as run, \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                ws.main([action, '--layer', 'home', '--write'])
            run.assert_not_called()

    def test_explicit_multi_layer_selectors_and_manual_package_group_survive_forwarding(self):
        args = ['apply', '--layer', 'packages', '--layer', 'system', '--layer', 'tooling',
                '--grupo', 'hardware-nvidia', '--todos', '--system-group', 'journald', '--tool-kind', 'uv', '--json']
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Preview only')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(args), 0)
        report = json.loads(output.getvalue())
        self.assertFalse(report['execute'])
        packages, system, tooling = report['commands']
        self.assertEqual(packages[-3:], ['--todos', '--grupo', 'hardware-nvidia'])
        self.assertEqual(system[-2:], ['--group', 'journald'])
        self.assertEqual(tooling[-2:], ['--kind', 'uv'])
        # The package manager keeps its own default/manual group policy.
        manifest = ws.packages.load()
        self.assertNotIn('hardware-nvidia', ws.packages.select(manifest, [], True))
        self.assertIn('hardware-nvidia', ws.packages.select(manifest, ['hardware-nvidia'], True))

    def test_isolated_home_keeps_its_profile_and_target_without_running_other_layers(self):
        for action in ('plan', 'apply', 'capture'):
            with self.subTest(action=action), patch.object(ws.subprocess, 'run') as run, \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(ws.main([action, '--layer', 'home', '--target-home', '/tmp/fixture-account',
                                          '--profile', 'portable', '--home-target', '.local/bin/rede', '--json']), 0)
            command, = json.loads(output.getvalue())['commands']
            self.assertIn('manage.py', command[1])
            self.assertEqual(command[command.index('--profile') + 1], 'portable')
            self.assertEqual(command[command.index('--target-home') + 1], '/tmp/fixture-account')
            self.assertEqual(command[-2:], ['--target', '.local/bin/rede'])
            run.assert_not_called()

    def test_capture_preview_executes_nothing(self):
        with patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ws.main(['capture']), 0)
        run.assert_not_called()

    def test_orchestrator_json_previews_never_run_a_manager(self):
        for action in ('plan', 'apply', 'capture'):
            with self.subTest(action=action), patch.object(ws.subprocess, 'run') as run, \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(ws.main([action, '--layer', 'home', '--home-target', '.local/bin/rede', '--json']), 0)
            data = json.loads(output.getvalue())
            self.assertFalse(data['execute'])
            self.assertIn('no manager runs', data['scope'])
            self.assertEqual(len(data['commands']), 1)
            self.assertEqual(data['commands'][0][-2:], ['--target', '.local/bin/rede'])
            self.assertEqual(data['commands'][0][2], action)
            run.assert_not_called()

    def test_json_and_write_are_rejected_before_any_manager_runs(self):
        for action in ('plan', 'apply', 'capture'):
            with self.subTest(action=action), patch.object(ws.subprocess, 'run') as run, \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                ws.main([action, '--layer', 'home', '--json', '--write'])
            self.assertEqual(error.exception.code, 2)
            run.assert_not_called()

    def test_component_home_plan_json_resolves_only_declared_targets_without_running_managers(self):
        with patch.object(ws.subprocess, 'run') as run, patch.object(
                ws.manage, 'items', side_effect=AssertionError('No live target inspection')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(ws.main(['plan', '--component', 'mime', '--layer', 'home', '--json']), 0)
        preview = json.loads(output.getvalue())
        self.assertFalse(preview['execute'])
        self.assertEqual(preview['catalog_selection']['resource'], 'component:mime')
        self.assertEqual(preview['catalog_selection']['home_targets'],
                         ['.config/hyprland-mimeapps.list', '.config/mimeapps.list'])
        command, = preview['commands']
        self.assertEqual(command[2], 'plan')
        self.assertEqual(command[-4:], ['--target', '.config/hyprland-mimeapps.list', '--target', '.config/mimeapps.list'])
        run.assert_not_called()

    def test_component_plan_can_only_narrow_targets_and_delegates_to_the_existing_home_manager(self):
        args = ['plan', '--component', 'mime', '--layer', 'home']
        with patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ws.main([*args, '--home-target', '.config/mimeapps.list']), 0)
        command = run.call_args.args[0]
        self.assertEqual(command[2], 'plan')
        self.assertEqual(command[-2:], ['--target', '.config/mimeapps.list'])
        with patch.object(ws.subprocess, 'run') as run, self.assertRaisesRegex(ValueError, 'outside'):
            ws.main([*args, '--home-target', '.config/Proton/VPN/settings.json'])
        run.assert_not_called()

    def test_component_plan_rejects_empty_undeclared_or_other_layers_before_any_manager(self):
        for argv in (['plan', '--component', 'mime'],
                     ['plan', '--component', 'mime', '--layer', 'system'],
                     ['apply', '--component', 'mime', '--layer', 'home'],
                     ['capture', '--component', 'mime', '--layer', 'home']):
            with self.subTest(argv=argv), patch.object(ws.subprocess, 'run') as run, \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                ws.main(argv)
            run.assert_not_called()
        for resource in ('observed-config:rclone', 'component:does-not-exist', ''):
            with self.subTest(resource=resource), patch.object(ws.subprocess, 'run') as run, self.assertRaises(ValueError):
                ws.main(['plan', '--component', resource, '--layer', 'home'])
            run.assert_not_called()

    def test_explicit_apply_without_json_keeps_its_execution_contract(self):
        with patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ws.main(['apply', '--layer', 'home', '--home-target', '.local/bin/rede']), 0)
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.args[0][-2:], ['--target', '.local/bin/rede'])
        self.assertTrue(run.call_args.kwargs['check'])

    def test_adoption_preview_does_not_write_or_install(self):
        with tempfile.TemporaryDirectory() as temp:
            manifest = Path(temp) / 'packages.json'
            original = {'grupos': {'apps': {'pacotes': [], 'descricao': 'Apps'}}, 'sistema': []}
            manifest.write_text(json.dumps(original))
            with patch.object(ws.packages, 'MANIFEST', manifest), contextlib.redirect_stdout(io.StringIO()):
                ws.track_package('example', 'apps', None, False)
            self.assertEqual(json.loads(manifest.read_text()), original)
            with self.assertRaisesRegex(ValueError, 'Nome de pacote'):
                ws.track_package('--installroot=/tmp/other', 'apps', None, True)

    def test_ini_fragment_cannot_capture_keepass_private_identity(self):
        fragment = (repo_source('.config/keepassxc/keepassxc.ini')).read_text()
        live = fragment + '\n[KeeShare]\nOwn=PRIVATE_IDENTITY\n[Browser]\nCustomProxyLocation=PRIVATE_PATH\n'
        captured = manage.ini_capture(live, fragment)
        self.assertNotIn('PRIVATE', captured)
        self.assertNotIn('[KeeShare]', captured)
        merged = manage.ini_merge(live, fragment)
        self.assertIn('Own=PRIVATE_IDENTITY', merged)
        self.assertIn('CustomProxyLocation=PRIVATE_PATH', merged)


if __name__ == '__main__':
    unittest.main()


class CommandLineHelpTests(unittest.TestCase):
    def test_every_command_is_described_in_main_help(self):
        parser = ws.build_parser()
        subs = next(a for a in parser._actions if isinstance(a, __import__('argparse')._SubParsersAction))
        described = {action.dest for action in subs._choices_actions if action.help}
        self.assertEqual(sorted(set(subs.choices) - described), [])

    def test_drift_summary_is_readable_and_hides_excluded_rows(self):
        from workstation_core import queries
        data = dict(scope=dict(profile='original', package_groups=['base'], system_groups=['session'], component=None),
                    summary=dict(ok=2, drift=1, unknown=0, excluded=1),
                    resources=[dict(resource='home:a', status='drift', reason='content', current=None),
                               dict(resource='tool:x', status='excluded', reason='Manual origin', current=None)])
        text = queries.render_drift(data)
        self.assertNotIn('{', text)
        self.assertIn('DIFERENTE home:a', text)
        self.assertNotIn('tool:x', text)
