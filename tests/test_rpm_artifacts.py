"""Review exact public RPM candidates without installing or reading app state."""
import contextlib
import copy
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
import review_rpm_artifact as reviewer
import workstation as ws
from workstation_core import catalog, coverage, manual_apps


class RpmArtifactTests(unittest.TestCase):
    def recipe(self, raw=b'pinned RPM test fixture'):
        value = json.loads((ws.ROOT / 'domains/development/recipes/dbeaver-rpm.json').read_text())
        value['artifact'].update(size=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        return value

    def test_review_queries_a_private_snapshot_and_cleans_it_without_installation(self):
        raw = b'pinned RPM test fixture'
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / 'supplied.rpm'
            artifact.write_bytes(raw)
            observed = []
            def backend(command, **kwargs):
                snapshot = Path(command[-1])
                observed.append(snapshot)
                artifact.write_bytes(b'concurrently replaced original')
                self.assertEqual(snapshot.read_bytes(), raw)
                self.assertEqual(snapshot.stat().st_mode & 0o777, 0o600)
                self.assertNotEqual(snapshot, artifact)
                self.assertEqual(command[:3], ['/usr/bin/rpm', '--noplugins', '--rcfile'])
                self.assertIn('/usr/lib/rpm/macros', command)
                self.assertIn('-qp', command)
                self.assertNotIn('--install', command)
                self.assertEqual(kwargs['stdin'], subprocess.DEVNULL)
                self.assertEqual(kwargs['env'], {'PATH': '/usr/bin', 'HOME': str(snapshot.parent), 'LC_ALL': 'C'})
                self.assertEqual(kwargs['cwd'], snapshot.parent)
                return subprocess.CompletedProcess(command, 0, 'dbeaver-ce\n0:26.1.4-stable.x86_64\n', '')
            with patch.object(reviewer.subprocess, 'run', side_effect=backend) as run:
                result = reviewer.review(ws.ROOT, self.recipe(raw), artifact)
            run.assert_called_once()
            self.assertTrue(result['verified'])
            for field in ('installed', 'signature_verified', 'installed_bytes_verified', 'historical_origin_proven'):
                self.assertFalse(result[field])
            self.assertTrue(all(not p.parent.exists() for p in observed))

    def test_hash_size_and_special_file_fail_before_any_backend(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            wrong = root / 'wrong.rpm'
            raw = b'pinned RPM test fixture'
            cases = [(wrong, b'x' * len(raw)), (wrong, b'too short')]
            for artifact, content in cases:
                artifact.write_bytes(content)
                with self.subTest(content=content), patch.object(reviewer.subprocess, 'run') as run, self.assertRaises(ValueError):
                    reviewer.review(ws.ROOT, self.recipe(raw), artifact)
                run.assert_not_called()
            fifo = root / 'fifo.rpm'
            os.mkfifo(fifo)
            with patch.object(reviewer.subprocess, 'run') as run, self.assertRaises(ValueError):
                reviewer.review(ws.ROOT, self.recipe(raw), fifo)
            run.assert_not_called()

    def test_input_and_parent_symlinks_are_refused_without_following_private_data(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            private = root / 'private.rpm'
            private.write_bytes(b'PRIVATE_SENTINEL')
            link = root / 'link.rpm'
            link.symlink_to(private)
            alias = root / 'alias'
            alias.symlink_to(root, target_is_directory=True)
            for artifact in (link, alias / 'private.rpm'):
                with self.subTest(artifact=artifact), patch.object(reviewer.subprocess, 'run') as run, self.assertRaises((ValueError, OSError)):
                    reviewer.review(ws.ROOT, self.recipe(), artifact)
                run.assert_not_called()
            self.assertEqual(private.read_bytes(), b'PRIVATE_SENTINEL')

    def test_rpm_rejection_wrong_header_and_timeout_are_not_success_and_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / 'fixture.rpm'
            raw = b'pinned RPM test fixture'
            artifact.write_bytes(raw)
            for code, stdout in [(1, ''), (0, 'other\n0:26.1.4-stable.x86_64\n'),
                                 (0, 'dbeaver-ce\n0:26.1.4-stable.aarch64\n'),
                                 (0, 'dbeaver-ce\n0:26.1.4-stable.x86_64\nextra\n')]:
                with self.subTest(code=code, stdout=stdout), patch.object(reviewer.subprocess, 'run',
                        return_value=subprocess.CompletedProcess([], code, stdout, 'PRIVATE_SENTINEL')) as run, self.assertRaises(ValueError) as error:
                    reviewer.review(ws.ROOT, self.recipe(raw), artifact)
                self.assertNotIn('PRIVATE_SENTINEL', str(error.exception))
                self.assertFalse(Path(run.call_args.args[0][-1]).parent.exists())
            with patch.object(reviewer.subprocess, 'run', side_effect=subprocess.TimeoutExpired('rpm', 30)) as run, self.assertRaises(subprocess.TimeoutExpired):
                reviewer.review(ws.ROOT, self.recipe(raw), artifact)
            self.assertFalse(Path(run.call_args.args[0][-1]).parent.exists())

    def test_contract_refuses_unpinned_authenticated_or_executable_recipe_fields(self):
        mutations = [('artifact', 'sha256', None), ('artifact', 'size', True),
                     ('artifact', 'size', 513 * 1024 * 1024), ('artifact', 'url', 'http://example.org/a.rpm'),
                     ('artifact', 'url', 'https://user:secret@example.org/a.rpm'),
                     ('artifact', 'checksum_source', 'https://example.org/\nprivate'),
                     ('rpm', 'evra', '$(command)'), ('rpm', 'name', '../other'),
                     ('install', 'script', 'unreviewed')]
        for section, key, value in mutations:
            recipe = self.recipe()
            recipe[section][key] = value
            with self.subTest(section=section, key=key), self.assertRaises(ValueError):
                manual_apps.contract(ws.ROOT, recipe)
        for key, value in [('reviewed_at', '2026-02-30'), ('procedure', '../private.md'),
                           ('limitations', []), ('application', '../other'), ('schema', 2)]:
            recipe = self.recipe()
            recipe[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                manual_apps.contract(ws.ROOT, recipe)

    def test_json_preview_does_not_read_missing_artifact_or_launch_backend(self):
        for name in ('dbeaver', 'docker-sbx'):
            with self.subTest(name=name), patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(ws.main(['prepare', name, '--rpm', '/missing/input.rpm', '--json']), 0)
            result = json.loads(output.getvalue())
            self.assertFalse(result['execute'])
            self.assertEqual(result['command'][:3], ['/usr/bin/python3', '-I', str(ws.ROOT / 'scripts/review_rpm_artifact.py')])
            self.assertNotIn('--apply', result['command'])
            run.assert_not_called()

    def test_write_and_target_home_are_refused_before_any_process(self):
        for options in (['--write'], ['--target-home', '/tmp/another-account']):
            with self.subTest(options=options), patch.object(ws.subprocess, 'run') as run, self.assertRaises(ValueError):
                ws.main(['prepare', 'dbeaver', '--rpm', '/missing/input.rpm', *options])
            run.assert_not_called()

    def test_standalone_command_refuses_unregistered_recipe_before_reading_it(self):
        with patch.object(reviewer, 'review') as review, self.assertRaisesRegex(ValueError, 'registered'):
            reviewer.main(['--recipe', 'local/private-unregistered.json', '--rpm', '/missing/input.rpm'])
        review.assert_not_called()

    def test_standalone_registered_command_uses_the_catalog_recipe(self):
        with patch.object(reviewer, 'review', return_value={'verified': True}) as review, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(reviewer.main(['--recipe', 'domains/development/recipes/dbeaver-rpm.json',
                                            '--rpm', '/explicit/candidate.rpm']), 0)
        self.assertEqual(json.loads(output.getvalue()), {'verified': True})
        self.assertEqual(review.call_args.args[1]['application'], 'dbeaver')
        self.assertEqual(review.call_args.args[2], Path('/explicit/candidate.rpm'))

    def test_a_preparation_recipe_cannot_be_claimed_by_another_application(self):
        read = catalog.read
        def conflicting(root, name):
            value = read(root, name)
            if name == 'applications':
                value['applications'].append(dict(id='fixture', name='Fixture', packages=[], targets=[],
                    provenance=['domains/development/recipes/dbeaver-rpm.json']))
            return value
        with patch.object(catalog, 'read', side_effect=conflicting), self.assertRaisesRegex(ValueError, 'registered owner'):
            catalog.build()

    def test_candidates_do_not_adopt_packages_expand_deployment_or_close_reviews(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline only')):
            data = catalog.build()
        for app, package, domain in [('dbeaver', 'dbeaver-ce', 'development'), ('docker-sbx', 'docker-sbx', 'containers')]:
            with self.subTest(app=app):
                observed = catalog.resolve(data, 'observed-package:' + package)
                candidate = observed['manual_artifact_candidates'][0]
                recipe = catalog.resolve(data, candidate['resource'])
                self.assertEqual(observed['manager'], 'none')
                self.assertEqual(observed['classification'], 'MANUAL')
                self.assertNotIn('desired', observed)
                self.assertFalse(recipe['declarative'])
                self.assertEqual(recipe['manual_installation']['mode'], 'rpm-artifact-review')
                self.assertEqual(catalog.resolve(data, 'app:' + app)['domain'], domain)
                self.assertNotIn(observed['id'], catalog.members(data, 'app:' + app))
                edge = next(e for e in data['relations'] if e['source'] == recipe['id'] and e['target'] == observed['id'])
                self.assertFalse(edge['effective'])
        read = catalog.read
        def without_candidates(root, name):
            value = read(root, name)
            if name == 'applications':
                value = copy.deepcopy(value)
                value['applications'] = [app for app in value['applications'] if app['id'] not in ('dbeaver', 'docker-sbx')]
            return value
        after = coverage.report(ws.ROOT)
        with patch.object(catalog, 'read', side_effect=without_candidates):
            before = coverage.report(ws.ROOT)
            before_data = catalog.build()
        self.assertEqual(before['pending']['owner_review'], after['pending']['owner_review'])
        self.assertEqual(before['sources'] + 2, after['sources'])
        self.assertEqual({r['id'] for r in before_data['resources'] if r['declarative']},
                         {r['id'] for r in data['resources'] if r['declarative']})
