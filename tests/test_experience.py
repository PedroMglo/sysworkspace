"""Task queries preserve uncertainty, checkout identity, private data and Git index."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation
import manage
from workstation_core import catalog
from workstation_core.experience.model import Context, safe_text
from workstation_core.experience.read_service import ReadService, git_state, registered_repository
from workstation_core.experience import runtime

ROOT = Path(__file__).resolve().parents[1]


def git(root, *args, input=None):
    return subprocess.run(['git', '-C', str(root), *args], input=input, capture_output=True,
                          check=True).stdout


def synthetic_repository(root, paths=()):
    """Only disposable Git plumbing; no real commit, hook or signing policy changes."""
    git(root, 'init', '-q')
    (root / 'tracked').write_text('approved\n')
    git(root, 'add', '--', 'tracked', *paths)
    tree = git(root, 'write-tree').strip().decode()
    body = (f'tree {tree}\nauthor Fixture <fixture@example.invalid> 1 +0000\n'
            'committer Fixture <fixture@example.invalid> 1 +0000\n\nFixture baseline\n').encode()
    revision = git(root, 'hash-object', '-t', 'commit', '-w', '--stdin', input=body).strip().decode()
    git(root, 'update-ref', 'HEAD', revision)
    return revision


class ExperienceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = catalog.build(ROOT)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.service = ReadService(Context(ROOT, self.home), factory=lambda root: self.data)
        self.service.initialize()

    def test_natural_search_finds_integration_and_mistyped_tailnet(self):
        results = self.service.search('VPN')
        self.assertTrue({'component:tailscale', 'component:protonvpn', 'component:routing'} <= {r['id'] for r in results})
        for query in ('som', 'discos', 'arranque', 'atalhos', 'proton-tailscale-routing', '/etc/firewalld'):
            with self.subTest(query=query):
                self.assertTrue(self.service.search(query))
        approximate = self.service.search('tailscle')
        self.assertTrue(any(r['id'] == 'component:tailscale' and r['approximate'] for r in approximate))
        with self.assertRaises(ValueError):
            self.service.component('tailscle')

    def test_search_never_recollects_host_or_rebuilds_catalog(self):
        with patch.object(self.service, 'factory', side_effect=AssertionError('Rebuilt')):
            for query in ('VPN', 'v', 'Tailscale', ''):
                self.service.search(query)
        overview = self.service.overview()
        self.assertEqual(overview['machine_observation']['status'], 'not-observed')
        self.assertIsNone(overview['confirmed_problems'])
        self.assertIsNone(overview['unavailable_checks'])

    def test_component_preserves_verified_relation_direction_and_sources(self):
        tailscale = self.service.component('tailscale')
        routing = self.service.component('routing')
        self.assertIn('Não verificado', tailscale['machine_state'])
        self.assertTrue(any(r['id'] == 'component:routing' for r in tailscale['relations']))
        self.assertTrue(any(r['id'] == 'component:protonvpn' and r['raw_relation'] == 'uses-routing-table'
                            for r in routing['relations']))
        self.assertTrue(all(r['confidence'] and r['evidence'] for r in tailscale['relations']))
        self.assertTrue(any('proton-tailscale-routing' in r['source'] for r in tailscale['sources']))

    def test_coucou_mochi_shared_input_hold_blocks_guided_write_without_hiding_drift(self):
        from workstation_core.experience.operations import HomeOperations
        identifier = 'home:.config/hypr/conf/binds.lua'
        held = self.service.resources[identifier]
        self.assertEqual(held['classification'], 'MANAGED')
        self.assertTrue(held['declarative'])
        self.assertIn('guided_write_hold', held)
        with self.assertRaisesRegex(ValueError, 'Coucou/Mochi'):
            HomeOperations(self.service).resource(identifier)
        comparison = self.service.changes(identifier)
        self.assertEqual(comparison['findings'][0]['category'], 'difference')
        self.assertNotIn('guided_write_hold', self.service.resources['home:.config/kitty/kitty.conf'])

    def test_selective_differences_are_decisions_not_global_problems_and_export_no_content(self):
        resource = next(r for r in self.data['resources'] if r['kind'] == 'home' and r['id'].endswith('.config/kitty/kitty.conf'))
        target = self.home / resource['target']
        target.parent.mkdir(parents=True)
        target.write_text('private-data-must-not-leak\n')
        result = self.service.changes(resource['id'])
        self.assertEqual(result['compared'], 1)
        self.assertEqual(result['findings'][0]['category'], 'difference')
        self.assertIn('content', result['findings'][0]['dimensions'])
        self.assertNotIn('private-data-must-not-leak', json.dumps(result))
        self.assertEqual(target.read_text(), 'private-data-must-not-leak\n')

    def test_unreadable_target_is_unknown_and_external_parent_not_followed(self):
        identifier = 'home:.config/kitty/kitty.conf'
        with patch.object(manage, 'items', side_effect=PermissionError):
            data = self.service.changes(identifier)
        self.assertEqual(data['findings'][0]['category'], 'unknown')
        self.assertEqual(data['findings'][0]['confidence'], 'unknown')
        selected = self.service.changes('ai-local')
        self.assertEqual(selected['findings'][0]['category'], 'excluded')
        self.assertNotIn('compared', selected)

    def test_registry_symlink_is_not_followed(self):
        registry = self.home / '.config/sysworkspace/repository'
        registry.parent.mkdir(parents=True)
        outside = self.home / 'private'
        outside.write_text('/private/location\n')
        registry.symlink_to(outside)
        self.assertIsNone(registered_repository(self.home))
        registry.unlink()
        registry.write_text(str(ROOT) + '\n')
        self.assertEqual(registered_repository(self.home), str(ROOT))

    def test_terminal_controls_and_bidi_are_literal_and_markup_is_not_interpreted(self):
        result = safe_text('\x1b]52;c;secret\x07\x1b[31m[red]payload[/red]\u202e\r\x00')
        self.assertNotIn('\x1b', result)
        self.assertNotIn('\u202e', result)
        self.assertIn('[red]payload[/red]', result)
        self.assertIn('\\u202e', result)
        self.assertIn('\\u000d', result)
        self.assertIn('[texto truncado]', safe_text('x' * 20, limit=10))

    def test_no_tty_default_and_legacy_json_contract(self):
        output = io.StringIO()
        with patch('sys.stdin.isatty', return_value=False), contextlib.redirect_stdout(output):
            self.assertEqual(workstation.main([]), 0)
        self.assertIn('Checkout:', output.getvalue())
        self.assertNotIn('usage:', output.getvalue())
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(workstation.main(['apply', '--layer', 'home', '--json']), 0)
        legacy = json.loads(output.getvalue())
        self.assertEqual(legacy['execute'], False)
        self.assertIn('Commands only', legacy['scope'])

    def test_excluded_component_human_query_does_not_assume_a_file_target(self):
        with patch.object(manage, 'items', side_effect=AssertionError('Excluded native read')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(workstation.main(['changes', '--component', 'ai-local']), 0)
        self.assertIn('Preservado', output.getvalue())

    def test_no_args_tty_dispatches_to_optional_ui_and_help_does_not_install(self):
        with patch('sys.stdin.isatty', return_value=True), patch('sys.stdout.isatty', return_value=True), \
                patch.object(runtime, 'launch', return_value=0) as launch:
            self.assertEqual(workstation.main([]), 0)
            launch.assert_called_once()
        with patch.object(runtime, 'setup', side_effect=AssertionError('Install by help')), \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as error:
            workstation.main(['ui', '--help'])
        self.assertEqual(error.exception.code, 0)

    def test_ui_environment_is_optional_isolated_and_refuses_external_redirection(self):
        self.assertEqual(runtime.required_version(ROOT), '8.2.8')
        (self.home / '.venv').mkdir()
        (self.home / '.venv/ui').symlink_to(ROOT / '.venv/ui')
        with self.assertRaises(ValueError):
            runtime.environment(self.home)

    def test_missing_or_mismatched_transitive_ui_dependency_has_explicit_repair_path(self):
        with patch.object(runtime, 'version', return_value='unsupported'):
            missing = runtime.dependency_mismatches(ROOT)
        self.assertIn('textual', missing)
        self.assertIn('rich', missing)

    def test_explicit_setup_installs_only_project_environment_and_pinned_scanners(self):
        interpreter = self.home / '.venv/ui/bin/python'
        interpreter.parent.mkdir(parents=True)
        interpreter.write_text('fixture interpreter')
        with patch.object(runtime.os, 'geteuid', return_value=1000), \
                patch.object(runtime.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
            runtime.setup(self.home)
        calls = [call.args[0] for call in run.call_args_list]
        self.assertEqual(calls[0][0], str(interpreter))
        self.assertIn('--require-hashes', calls[0])
        self.assertNotIn('--user', calls[0])
        self.assertEqual(calls[-1][-1], str(self.home / 'scripts/security_setup.py'))

    def test_root_ui_and_setup_refuse_before_dependencies_readers_or_processes(self):
        with patch.object(runtime.os, 'geteuid', return_value=0), \
                patch.object(runtime, 'environment', side_effect=AssertionError('Environment opened as root')), \
                patch.object(runtime.subprocess, 'run', side_effect=AssertionError('Process started as root')):
            with self.assertRaisesRegex(ValueError, 'utilizador normal'):
                runtime.setup(self.home)
            with self.assertRaisesRegex(ValueError, 'sem sudo'):
                runtime.launch(self.service.context)


class GitReadTests(unittest.TestCase):
    def test_read_preserves_index_and_separates_approved_staged_and_unstaged(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            revision = synthetic_repository(root)
            (root / 'unrelated').write_text('staged\n')
            git(root, 'add', '--', 'unrelated')
            (root / 'tracked').write_text('proposal\n')
            (root / 'new').write_text('new\n')
            index = root / '.git/index'
            before = (hashlib.sha256(index.read_bytes()).hexdigest(), index.stat().st_mtime_ns)
            with patch.dict(os.environ, {'GIT_DIR': '/unavailable-git', 'GIT_INDEX_FILE': '/unavailable-index'}):
                result = git_state(root)
            after = (hashlib.sha256(index.read_bytes()).hexdigest(), index.stat().st_mtime_ns)
            self.assertEqual(before, after)
            self.assertEqual(result['revision'], revision)
            changes = {row['path']: row for row in result['changes']}
            self.assertTrue(changes['unrelated']['staged'])
            self.assertFalse(changes['unrelated']['unstaged'])
            self.assertTrue(changes['tracked']['unstaged'])
            self.assertTrue(changes['new']['untracked'])

    def test_unavailable_git_never_means_clean(self):
        with tempfile.TemporaryDirectory() as temp:
            result = git_state(Path(temp))
        self.assertFalse(result['available'])
        self.assertIsNone(result['changes'])
