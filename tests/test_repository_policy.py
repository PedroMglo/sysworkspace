"""Use the mature DNF resolver without exporting configuration dumps or writing policies."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import audit, catalog, coverage, repository_policy as policy, verification


def row(name='example', **changes):
    return dict(id=name, enabled=True, excludes_disabled=False, priority=99, exclude_pkgs=['driver*'], include_pkgs=[],
                pkg_gpgcheck=True, repo_gpgcheck=False, **changes)


def response(rows=None):
    return SimpleNamespace(returncode=0, stdout=json.dumps([row()] if rows is None else rows), stderr='PRIVATE_SENTINEL')


class RepositoryPolicyTests(unittest.TestCase):
    def test_selection_rejects_globs_urls_paths_options_and_bounds_before_running(self):
        self.assertEqual(policy.selection(['example', 'example']), ['example'])
        for values in (['*'], ['https://PRIVATE_SENTINEL'], ['/etc/example'], ['--help'], [None], 'example', ['a'] * 129):
            with self.subTest(values=values), patch.object(policy.subprocess, 'run') as run, self.assertRaises(ValueError):
                policy.collect(values)
            run.assert_not_called()

    def test_sandbox_has_no_writable_native_tree_network_plugins_or_environment(self):
        command = policy.sandbox_command(['example'])
        self.assertEqual(command[:5], ['/usr/bin/bwrap', '--ro-bind', '/', '/', '--unshare-all'])
        self.assertIn('--clearenv', command)
        self.assertIn('--new-session', command)
        self.assertEqual(command[-2:], ['--worker', 'example'])
        self.assertIn('/usr/bin/python3', command)
        self.assertIn('-I', command)
        self.assertNotIn('sudo', command)
        self.assertNotIn('--share-net', command)
        self.assertNotIn('--bind', command)

    def test_library_calls_only_configuration_apis_and_selected_nonsecret_getters(self):
        main = Mock(spec=['get_plugins_option', 'get_cachedir_option', 'get_persistdir_option', 'get_logdir_option', 'get_disable_excludes_option'])
        main.get_disable_excludes_option.return_value.get_value.return_value = ['main']
        sack = Mock(spec=['create_repos_from_system_configuration'])
        base = Mock(spec=['load_config', 'get_config', 'setup', 'get_repo_sack'])
        base.get_config.return_value = main
        base.get_repo_sack.return_value = sack
        mapping = dict(enabled=True, priority=99, excludepkgs=['driver*'], includepkgs=[], pkg_gpgcheck=True, repo_gpgcheck=False)
        selected = Mock(spec=['get_' + name + '_option' for name in mapping])
        for name, value in mapping.items():
            getattr(selected, 'get_' + name + '_option').return_value.get_value.return_value = value
        repo = Mock(spec=['get_id', 'get_config'])
        repo.get_id.return_value = 'example'
        repo.get_config.return_value = selected
        ignored = Mock(spec=['get_id', 'get_config'])
        ignored.get_id.return_value = 'other'
        ignored.get_config.side_effect = AssertionError('Unselected configuration must not be exported')
        self.assertEqual(policy.library_rows(lambda: base, lambda _: [ignored, repo], ['example']), [row()])
        base.load_config.assert_called_once_with()
        base.setup.assert_called_once_with()
        sack.create_repos_from_system_configuration.assert_called_once_with()
        main.get_plugins_option.return_value.set.assert_called_once_with(False)
        for name, value in (('cachedir', '/tmp/dnf-cache'), ('persistdir', '/tmp/dnf-state'), ('logdir', '/tmp/dnf-log')):
            getattr(main, 'get_' + name + '_option').return_value.set.assert_called_once_with(value)

    def test_schema_never_accepts_extra_secret_fields_types_or_ambiguous_rows(self):
        variants = [dict(row(), password='PRIVATE_SENTINEL'), dict(row(), enabled='yes'),
                    dict(row(), priority=True), dict(row(), exclude_pkgs=['https://PRIVATE_SENTINEL']),
                    dict(row(), include_pkgs=['x'] * 257)]
        for value in variants:
            with self.subTest(value=value), self.assertRaises(ValueError):
                policy.validate([value])
        for rows in ([row(), row()], [row()] * 257, {}, [None]):
            with self.assertRaises(ValueError):
                policy.validate(rows)

    def test_complete_query_distinguishes_absent_repository_and_normalizes_pattern_order(self):
        current = dict(row(), exclude_pkgs=['b*', 'a*', 'b*'])
        run = Mock(return_value=response([current]))
        result = policy.collect(['example', 'missing'], run=run)
        self.assertTrue(result['complete'])
        self.assertEqual(result['missing'], ['missing'])
        self.assertEqual(result['repositories'][0]['exclude_pkgs'], ['a*', 'b*'])
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assertEqual(run.call_args.kwargs['stdin'], subprocess.DEVNULL)
        self.assertEqual(run.call_args.kwargs['env'], {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'})

    def test_query_errors_unexpected_responses_and_limits_are_unknown_without_raw_errors(self):
        results = [SimpleNamespace(returncode=1, stdout='PRIVATE_SENTINEL', stderr='PRIVATE_SENTINEL'),
                   SimpleNamespace(returncode=0, stdout='PRIVATE_SENTINEL', stderr=''),
                   SimpleNamespace(returncode=0, stdout='x' * (policy.LIMIT + 1), stderr=''),
                   response([row('unselected')]), response([dict(row(), token='PRIVATE_SENTINEL')])]
        for result in results:
            report = policy.collect(['example'], run=Mock(return_value=result))
            self.assertFalse(report['complete'])
            self.assertIsNone(report['repositories'])
            self.assertIsNone(report['missing'])
            self.assertNotIn('PRIVATE', json.dumps(report))
        for error in (FileNotFoundError('PRIVATE_SENTINEL'), subprocess.TimeoutExpired('PRIVATE_SENTINEL', 15)):
            self.assertFalse(policy.collect(['example'], run=Mock(side_effect=error))['complete'])

    def test_audit_does_not_mark_failed_library_query_available(self):
        failed = policy.collect(run=Mock(side_effect=FileNotFoundError))
        with patch.object(policy, 'collect', return_value=failed):
            result = audit.collect(Path('/unused'), ['rpm_repository_policy'])
        self.assertFalse(result['sections']['rpm_repository_policy']['available'])

    def test_definitions_derive_only_explicit_source_and_keep_physical_migration_contract(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('No live query in catalog')):
            data = catalog.build()
        entry = catalog.resolve(data, 'system:' + policy.TARGET)
        self.assertEqual(entry['source'], 'domains/packages/files' + policy.TARGET)
        self.assertEqual(entry['domain'], 'packages')
        self.assertEqual(entry['desired']['group'], 'network')
        self.assertEqual(entry['desired']['mode'], '0o644')
        checks = [r for r in data['resources'] if r.get('verifier') == 'dnf-repository-option']
        self.assertEqual({r['repository'] for r in checks}, {'terra', 'cuda-fedora44-x86_64'})
        self.assertTrue(all(r['evidence'][0]['resource'] == 'system:' + policy.TARGET for r in checks))
        for check in checks:
            paths = coverage.paths(ws.ROOT, data, resource=check['id'])
            self.assertEqual({r['resource'] for r in paths['resources']}, {'system:' + policy.TARGET})
        inputs = catalog.resolve(data, 'component:dnf-inputs')
        self.assertFalse(inputs['declarative'])
        self.assertEqual(inputs['manager'], 'external')

    def test_unsupported_desired_syntax_is_refused_instead_of_partially_verified(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'policy.repo'
            manifest = dict(files=[dict(path=policy.TARGET, source='policy.repo', group='network')])
            for text in ('[x]\nenabled=1\n', '[DEFAULT]\nexcludepkgs=x\n[x]\n', '[x]\nexcludepkgs=x\nexcludepkgs=y\n',
                         '[x]\nexcludepkgs=https://PRIVATE_SENTINEL\n'):
                source.write_text(text)
                with self.assertRaises(ValueError):
                    policy.definitions(root, manifest)

    def test_verification_distinguishes_mismatch_absence_and_unavailable(self):
        resource = dict(repository='example', desired=['driver*'], verifier='dnf-repository-option')
        variants = [(response(), 'ok'), (response([dict(row(), exclude_pkgs=['driver*', 'vendor*'])]), 'ok'),
                    (response([dict(row(), excludes_disabled=True)]), 'drift'),
                    (response([dict(row(), exclude_pkgs=['other*'])]), 'drift'),
                    (response([]), 'excluded'), (SimpleNamespace(returncode=1, stdout='PRIVATE_SENTINEL'), 'unknown')]
        for current, expected in variants:
            with patch.object(policy.subprocess, 'run', return_value=current):
                result = verification.observe(resource, ws.ROOT)
            self.assertEqual(result['status'], expected)
            self.assertNotIn('PRIVATE', json.dumps(result))

    def test_cli_json_check_and_private_output_do_not_mutate_desired_sources(self):
        result = policy.collect(['example'], run=Mock(return_value=response()))
        for complete, missing, code in ((True, [], 0), (True, ['example'], 2), (False, None, 2)):
            with tempfile.TemporaryDirectory() as temporary:
                output = Path(temporary) / 'report.json'
                value = dict(result, complete=complete, missing=missing)
                with patch.object(policy, 'collect', return_value=value), contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(ws.main(['repositories', '--id', 'example', '--json', '--check', '--output', str(output)]), code)
                self.assertEqual(json.loads(out.getvalue()), value)
                self.assertEqual(json.loads(output.read_text()), value)
                self.assertEqual(output.stat().st_mode & 0o777, 0o600)


class NativeLibraryPrecedenceTests(unittest.TestCase):
    def test_real_libdnf_resolves_overrides_in_readonly_network_isolated_fixture(self):
        if not Path('/usr/bin/bwrap').is_file():
            self.skipTest('Bubblewrap unavailable in this test environment')
        exists = subprocess.run(['/usr/bin/python3', '-I', '-c',
                                 'import libdnf5.base; import libdnf5.repo'], capture_output=True)
        if exists.returncode:
            self.skipTest('System Python libdnf5 bindings unavailable in this test environment')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            dnf, repos, share = (root / name for name in ('dnf', 'repos', 'share'))
            for path in (dnf / 'repos.override.d', repos, share / 'repos.override.d'):
                path.mkdir(parents=True)
            (dnf / 'dnf.conf').write_text('[main]\n')
            (repos / 'fixture.repo').write_text('[example]\nname=Fixture\nbaseurl=https://invalid.invalid/\nexcludepkgs=vendor*\n')
            override = dnf / 'repos.override.d/99-config_manager.repo'
            override.write_text('[example]\nexcludepkgs=reviewed*,driver*\n')
            (share / 'repos.override.d/20-vendor.repo').write_text('[example]\nexcludepkgs=other*\n')
            command = policy.sandbox_command(['example'])
            position = command.index('--unshare-all')
            command[position:position] = ['--ro-bind', str(dnf), '/etc/dnf', '--ro-bind', str(repos), '/etc/yum.repos.d',
                                         '--ro-bind', str(share), '/usr/share/dnf5']
            for value, expected, disabled, status in [('reviewed*,driver*', ['driver*', 'other*', 'reviewed*', 'vendor*'], '', 'ok'),
                    (',driver*,reviewed*', ['driver*', 'reviewed*'], '', 'ok'), (',other*', ['other*'], '', 'drift'),
                    ('driver*', ['driver*', 'other*', 'vendor*'], 'examp*', 'drift'),
                    ('driver*', ['driver*', 'other*', 'vendor*'], '*', 'drift'),
                    ('driver*', ['driver*', 'other*', 'vendor*'], 'main', 'ok')]:
                override.write_text('[example]\nexcludepkgs=' + value + '\n')
                (dnf / 'dnf.conf').write_text('[main]\ndisable_excludes=' + disabled + '\n')
                before = {p: p.read_bytes() for p in root.rglob('*') if p.is_file()}
                result = subprocess.run(command, capture_output=True, text=True, timeout=15)
                if result.returncode and any(s in result.stderr for s in ('Operation not permitted', 'Permission denied')):
                    self.skipTest('Bubblewrap namespaces unavailable in this test environment')
                self.assertEqual(result.returncode, 0, result.stderr)
                rows = policy.validate(json.loads(result.stdout))
                self.assertEqual(rows[0]['exclude_pkgs'], expected)
                snapshot = dict(complete=True, missing=[], repositories=rows)
                with patch.object(policy, 'collect', return_value=snapshot):
                    self.assertEqual(policy.observe(dict(repository='example', desired=['driver*']))['status'], status)
                self.assertEqual({p: p.read_bytes() for p in root.rglob('*') if p.is_file()}, before)


if __name__ == '__main__':
    unittest.main()
