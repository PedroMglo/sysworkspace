"""Pinned archive review stays read-only and never becomes deployment authority."""
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import review_archive_artifact as reviewer
import workstation as ws
from workstation_core import catalog, coverage, manual_apps


class ArchiveArtifactTests(unittest.TestCase):
    def recipe(self, raw=b'public archive fixture', member=b'public executable fixture'):
        value = json.loads((ws.ROOT / 'domains/services/recipes/ollama-release.json').read_text())
        value['artifact'].update(size=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        value['archive']['member'].update(size=len(member), sha256=hashlib.sha256(member).hexdigest())
        return value

    def test_only_pinned_private_snapshot_reaches_parser_and_temporary_is_removed(self):
        raw, member = b'public archive fixture', b'public executable fixture'
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / 'supplied.tar.zst'
            artifact.write_bytes(raw)
            def backend(directory, snapshot, path, size, *, archive_format):
                self.assertEqual(archive_format, 'tar.zst')
                self.assertNotEqual(snapshot, artifact)
                self.assertEqual(snapshot.read_bytes(), raw)
                self.assertEqual(snapshot.stat().st_mode & 0o777, 0o600)
                artifact.write_bytes(b'concurrent replacement')
                return member
            with patch.object(reviewer, 'member', side_effect=backend) as read:
                result = reviewer.review(ws.ROOT, self.recipe(raw, member), artifact)
            self.assertTrue(result['verified'])
            self.assertFalse(read.call_args.args[0].exists())
            for field in ('installed', 'signature_verified', 'native_bundle_verified', 'historical_origin_proven'):
                self.assertFalse(result[field])

    def test_wrong_hash_size_or_symlinks_and_fifo_fail_before_archive_parser(self):
        raw = b'public archive fixture'
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            artifact = root / 'candidate'
            link = root / 'link'
            link.symlink_to(artifact)
            alias = root / 'alias'
            alias.symlink_to(root, target_is_directory=True)
            fifo = root / 'pipe'
            os.mkfifo(fifo)
            for target, content in [(artifact, b'x' * len(raw)), (artifact, b'x'),
                                    (link, raw), (alias / 'candidate', raw), (fifo, raw)]:
                artifact.write_bytes(content)
                with self.subTest(target=target, content=content), patch.object(reviewer, 'member') as read, \
                        self.assertRaises((ValueError, OSError)):
                    reviewer.review(ws.ROOT, self.recipe(raw), target)
                read.assert_not_called()

    def test_header_must_name_one_regular_exact_member_before_reading_payload(self):
        valid = b'-rwxr-xr-x 0/0 3 2026-01-01 00:00:00 bin/ollama\n'
        for header in [b'', valid * 2, valid.replace(b'-rwx', b'lrwx'),
                       valid.replace(b' 3 ', b' 4 '), valid.replace(b'bin/ollama', b'../bin/ollama'),
                       valid.replace(b' 0/0 ', b' owner/group ')]:
            with self.subTest(header=header), patch.object(reviewer, 'capture', return_value=header) as capture, \
                    self.assertRaises(ValueError):
                reviewer.member(Path('/temporary'), Path('/snapshot'), 'bin/ollama', 3)
            self.assertEqual(capture.call_count, 1)
        with patch.object(reviewer, 'capture', side_effect=[valid, b'app']) as capture:
            self.assertEqual(reviewer.member(Path('/temporary'), Path('/snapshot'), 'bin/ollama', 3), b'app')
        self.assertIn('--to-stdout', capture.call_args.args[2])

    def test_correct_archive_digest_does_not_excuse_a_wrong_member_digest_or_size(self):
        with tempfile.TemporaryDirectory() as temporary:
            artifact = Path(temporary) / 'candidate'
            artifact.write_bytes(b'public archive fixture')
            for payload in (b'wrong', b'x' * len(b'public executable fixture')):
                with self.subTest(payload=payload), patch.object(reviewer, 'member', return_value=payload), \
                        self.assertRaisesRegex(ValueError, 'member hash or size'):
                    reviewer.review(ws.ROOT, self.recipe(), artifact)

    def test_parser_is_networkless_bounded_and_oversize_or_failure_terminates_it(self):
        trusted = SimpleNamespace(st_uid=0, st_mode=stat.S_IFREG | 0o755)
        for output, code in [(b'abc', 0), (b'abcd', 0), (b'', 1)]:
            process = Mock(stdout=io.BytesIO(output))
            process.wait.return_value = code
            process.poll.return_value = None
            with self.subTest(output=output, code=code), patch.object(reviewer.Path, 'stat', return_value=trusted), \
                    patch.object(reviewer.subprocess, 'Popen', return_value=process) as launch:
                if output == b'abc':
                    self.assertEqual(reviewer.capture(Path('/temporary'), Path('/snapshot'), ['--list'], 'bin/ollama', 3), output)
                else:
                    with self.assertRaises(ValueError):
                        reviewer.capture(Path('/temporary'), Path('/snapshot'), ['--list'], 'bin/ollama', 3)
            argv = launch.call_args.args[0]
            for option in ('--unshare-all', '--clearenv', '--cap-drop', '--as=536870912', '--cpu=40'):
                self.assertIn(option, argv)
            self.assertNotIn('--share-net', argv)
            self.assertNotIn('--dev-bind', argv)
            self.assertEqual(argv[-2:], ['--', 'bin/ollama'])
            self.assertIn('/usr/share', argv)
            self.assertEqual(launch.call_args.kwargs['stdin'], subprocess.DEVNULL)
            self.assertEqual(launch.call_args.kwargs['stderr'], subprocess.DEVNULL)
            self.assertTrue(process.stdout.closed)
            process.terminate.assert_called_once()

    def test_untrusted_tool_or_parser_timeout_fails_without_exporting_diagnostics(self):
        with patch.object(reviewer.Path, 'stat', return_value=SimpleNamespace(st_uid=1000, st_mode=stat.S_IFREG | 0o755)), \
                patch.object(reviewer.subprocess, 'Popen') as launch, self.assertRaises(ValueError):
            reviewer.capture(Path('/temporary'), Path('/snapshot'), [], 'bin/ollama', 1)
        launch.assert_not_called()
        with tempfile.TemporaryDirectory() as temporary:
            artifact = Path(temporary) / 'candidate'
            artifact.write_bytes(b'public archive fixture')
            with patch.object(reviewer, 'member', side_effect=subprocess.TimeoutExpired('tar', 70)) as read, \
                    self.assertRaises(subprocess.TimeoutExpired):
                reviewer.review(ws.ROOT, self.recipe(), artifact)
            self.assertFalse(read.call_args.args[0].exists())

    def test_contract_refuses_paths_formats_unbounded_and_unpinned_inputs(self):
        for path in ('/bin/ollama', '../bin/ollama', 'bin//ollama', './bin/ollama', 'bin/-option', 'bin/ollama\n'):
            recipe = self.recipe()
            recipe['archive']['member']['path'] = path
            with self.subTest(path=path), self.assertRaises(ValueError):
                manual_apps.contract(ws.ROOT, recipe)
        mutations = [('artifact', 'size', 2 * 1024**3 + 1), ('artifact', 'size', True),
                     ('artifact', 'sha256', 'unverified'), ('artifact', 'url', 'https://user:password@example.org/a'),
                     ('archive', 'format', 'zip'), ('install', 'script', 'unreviewed')]
        for section, key, value in mutations:
            recipe = self.recipe()
            recipe[section][key] = value
            with self.subTest(section=section, key=key), self.assertRaises(ValueError):
                manual_apps.contract(ws.ROOT, recipe)
        for key, value in [('size', 128 * 1024**2 + 1), ('size', False), ('sha256', None)]:
            recipe = self.recipe()
            recipe['archive']['member'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                manual_apps.contract(ws.ROOT, recipe)

    def test_gzip_review_passes_only_the_closed_format_to_the_bounded_native_parser(self):
        recipe = self.recipe()
        recipe['archive']['format'] = 'tar.gz'
        spec = manual_apps.contract(ws.ROOT, recipe)
        self.assertEqual(spec['archive_format'], 'tar.gz')
        with tempfile.TemporaryDirectory() as temporary:
            artifact = Path(temporary) / 'candidate.tar.gz'
            artifact.write_bytes(b'public archive fixture')
            with patch.object(reviewer, 'member', return_value=b'public executable fixture') as member:
                self.assertTrue(reviewer.review(ws.ROOT, recipe, artifact)['verified'])
            self.assertEqual(member.call_args.kwargs, {'archive_format': 'tar.gz'})
        process = Mock(stdout=io.BytesIO(b'abc'))
        process.wait.return_value = 0
        process.poll.return_value = 0
        trusted = SimpleNamespace(st_uid=0, st_mode=stat.S_IFREG | 0o755)
        with patch.object(reviewer.Path, 'stat', return_value=trusted), \
                patch.object(reviewer.subprocess, 'Popen', return_value=process) as launch:
            self.assertEqual(reviewer.capture(Path('/temporary'), Path('/snapshot'), ['--list'],
                                              'lazydocker', 3, archive_format='tar.gz'), b'abc')
        argv = launch.call_args.args[0]
        self.assertIn('--gzip', argv)
        self.assertNotIn('--zstd', argv)
        self.assertIn('/work/artifact.tar.gz', argv)
        for option in ('--unshare-all', '--clearenv', '--cap-drop', '--as=536870912', '--cpu=40'):
            self.assertIn(option, argv)
        with patch.object(reviewer.subprocess, 'Popen') as launch, self.assertRaises(ValueError):
            reviewer.capture(Path('/temporary'), Path('/snapshot'), [], 'lazydocker', 1, archive_format='zip')
        launch.assert_not_called()

    def test_gzip_member_keeps_duplicate_and_link_header_rejections_before_any_payload(self):
        valid = b'-rwxr-xr-x 0/0 3 2026-01-01 00:00:00 lazydocker\n'
        for header in (valid * 2, valid.replace(b'-rwx', b'lrwx'), b''):
            with self.subTest(header=header), patch.object(reviewer, 'capture', return_value=header) as capture, \
                    self.assertRaises(ValueError):
                reviewer.member(Path('/temporary'), Path('/snapshot'), 'lazydocker', 3, archive_format='tar.gz')
            self.assertEqual(capture.call_count, 1)
            self.assertEqual(capture.call_args.kwargs, {'archive_format': 'tar.gz'})

    def test_command_preview_and_legacy_alias_never_open_artifact_or_run_backend(self):
        for flag in ('--artifact', '--rpm'):
            with patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(ws.main(['prepare', 'ollama', flag, '/missing/candidate.tar.zst', '--json']), 0)
            result = json.loads(output.getvalue())
            self.assertFalse(result['execute'])
            self.assertEqual(result['command'][2], str(ws.ROOT / 'scripts/review_archive_artifact.py'))
            self.assertEqual(result['command'][-2:], ['--artifact', '/missing/candidate.tar.zst'])
            run.assert_not_called()
        for options in (['--write'], ['--target-home', '/tmp/other-account']):
            with patch.object(ws.subprocess, 'run') as run, self.assertRaises(ValueError):
                ws.main(['prepare', 'ollama', '--artifact', '/missing/candidate', *options])
            run.assert_not_called()

    def test_standalone_reviewer_only_reads_one_registered_recipe(self):
        with patch.object(reviewer, 'review') as review, self.assertRaisesRegex(ValueError, 'registered'):
            reviewer.main(['--recipe', 'local/private.json', '--artifact', '/missing/candidate'])
        review.assert_not_called()
        with patch.object(reviewer, 'review', return_value={'verified': True}) as review, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(reviewer.main(['--recipe', 'domains/services/recipes/ollama-release.json',
                                           '--artifact', '/explicit/candidate']), 0)
        self.assertEqual(review.call_args.args[1]['application'], 'ollama')

    def test_catalog_locates_external_runtime_without_new_deployment_or_closed_reviews(self):
        data = catalog.build()
        component = catalog.resolve(data, 'ollama')
        self.assertEqual(component['classification'], 'EXTERNAL')
        self.assertIn('system-group:ollama', catalog.members(data, component['id']))
        recipe = catalog.resolve(data, 'recipe:domains/services/recipes/ollama-release.json')
        self.assertEqual(recipe['classification'], 'MANUAL')
        self.assertFalse(recipe['declarative'])
        self.assertEqual(recipe['manual_installation']['mode'], 'archive-artifact-review')
        app = next(a for a in catalog.read(ws.ROOT, 'applications')['applications'] if a['id'] == 'ollama')
        self.assertEqual(app['packages'], [])
        self.assertEqual(app['targets'], [])
        read = catalog.read
        def without_candidate(root, name):
            value = copy.deepcopy(read(root, name))
            if name == 'applications':
                value['applications'] = [a for a in value['applications'] if a['id'] != 'ollama']
            elif name == 'catalog':
                value['components'] = [c for c in value['components'] if c['id'] != 'ollama']
            return value
        after = coverage.report(ws.ROOT)
        with patch.object(catalog, 'read', side_effect=without_candidate):
            before = coverage.report(ws.ROOT)
            baseline = catalog.build()
        self.assertEqual(before['pending'], after['pending'])
        self.assertEqual({r['id'] for r in baseline['resources'] if r['declarative']},
                         {r['id'] for r in data['resources'] if r['declarative']})


if __name__ == '__main__':
    unittest.main()
