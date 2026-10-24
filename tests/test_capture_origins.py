"""Native package metadata must preserve uncertainty, epochs and old baselines."""
import contextlib
import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import capture_inventory as capture
import packages
import workstation


class PackageOriginCaptureTests(unittest.TestCase):
    def test_reviewed_dispositions_cannot_outlive_their_installation_reason_evidence(self):
        decision = dict(pattern='example', kind='external-native', reason='Reviewed metadata only',
                        installation_reason='External User')
        self.assertEqual(capture.classify_package('example', {}, [decision], 'External User')['kind'], 'external-native')
        for reason in ('User', 'None', 'unknown'):
            with self.subTest(reason=reason):
                self.assertEqual(capture.classify_package('example', {}, [decision], reason)['kind'], 'review')

    def test_discovery_keeps_unknown_requests_for_review_without_promoting_them(self):
        requested = [dict(name='example-' + str(i), reason=reason)
                     for i, reason in enumerate(('User', 'None', 'External User', 'Future Reason', 'Group'))]
        data = dict(requested=dict(available=True, data=requested),
                    paths=dict(available=True, data={'.config': [], '.local/bin': []}))
        self.assertEqual(workstation.discoveries(data)['packages'], ['example-' + str(i) for i in range(4)])

    def test_inventory_reuses_the_no_symlink_boundary_before_listing_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / 'home'
            outside = Path(directory) / 'private'
            home.mkdir()
            outside.mkdir()
            (outside / 'PRIVATE_VALUE').touch()
            (home / '.config').symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError) as raised:
                workstation.collect_paths(home)
            self.assertNotIn('PRIVATE_VALUE', str(raised.exception))
            (home / '.config').unlink()
            self.assertEqual(workstation.collect_paths(home)['.config'], [])

    def build(self, text='', reason='User', version='0:1-1.x86_64', configurations=()):
        observed = dict(platform='Fedora fixture',
            paths=dict(available=True, data={'.config': configurations, '.local/bin': []}))
        for key in ('rpm', 'requested', 'flatpak', 'system_units', 'user_units'):
            observed[key] = dict(available=True, data=[])
        observed['rpm']['data'] = [dict(name='example', arch='x86_64', evra=version)]
        observed['requested']['data'] = [dict(name='example', arch='x86_64', reason=reason)]
        manifest = dict(grupos={}, sistema=[])
        with patch.object(workstation, 'inventory', return_value=observed), \
                patch.object(workstation, 'query', return_value=text), \
                patch.object(packages, 'load', return_value=manifest):
            return capture.build()

    def test_authenticated_application_directories_are_names_only_and_sensitive(self):
        names = ('Codex', 'Antigravity', 'google-chrome-for-testing', '.semgrep')
        result = self.build(configurations=names)
        rows = json.loads(result['coverage.json'])['configurations']
        self.assertEqual({row['name'] for row in rows}, set(names))
        self.assertTrue(all(row['kind'] == 'private-state' for row in rows))

    def test_private_audio_and_shared_preferences_publish_only_sensitive_metadata(self):
        result = self.build(configurations=('pulse', 'dconf'))
        rows = json.loads(result['coverage.json'])['configurations']
        self.assertEqual({row['name'] for row in rows}, {'pulse', 'dconf'})
        self.assertTrue(all(row['kind'] == 'private-state' for row in rows))
        self.assertTrue(all(set(row) == {'name', 'kind', 'reason'} for row in rows))

    def test_a_declared_safe_preference_cannot_downgrade_a_sensitive_namespace(self):
        decisions = capture.policy()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'manifests').mkdir()
            (root / 'manifests/files.json').write_text(json.dumps(dict(files=[
                dict(target='.config/pulse/client.conf')])))
            with patch.object(capture, 'ROOT', root), patch.object(capture, 'policy', return_value=decisions):
                result = self.build(configurations=('pulse',))
        row, = json.loads(result['coverage.json'])['configurations']
        self.assertEqual(row['kind'], 'private-state')

    def test_opaque_origin_is_not_relabelled_as_fedora_and_unknown_is_not_a_dependency(self):
        result = self.build('example\t1-1.x86_64\t' + 'a' * 32 + '\tUser\n')
        self.assertNotIn('\tfedora\t', result['rpm.tsv'])
        self.assertIn('\tinstaller-origin-unconfirmed\tUser\treview', result['rpm.tsv'])
        for reason in ('None', 'unknown', 'External User', 'Future Reason'):
            with self.subTest(reason=reason):
                result = self.build(reason=reason)
                self.assertIn('\tunknown\tunknown\treview', result['rpm.tsv'])
                self.assertEqual(json.loads(result['coverage.json'])['requested_packages'][0]['kind'], 'review')

    def test_only_explicit_dependency_reasons_are_classified_as_dependencies(self):
        for reason in ('Dependency', 'Weak Dependency', 'Group'):
            with self.subTest(reason=reason):
                result = self.build('example\t1-1.x86_64\tupdates\t' + reason + '\n', reason=reason)
                self.assertIn('\tdistribution-dependency', result['rpm.tsv'])
                self.assertEqual(json.loads(result['coverage.json'])['requested_packages'], [])

    def test_epochs_are_joined_without_losing_real_repository_ids(self):
        for version in ('0:1-1.x86_64', '3:1-1.x86_64'):
            with self.subTest(version=version):
                query_version = version.removeprefix('0:')
                result = self.build('example\t' + query_version + '\tupdates\tUser\n', version=version)
                self.assertIn('\tupdates\tUser\treview', result['rpm.tsv'])

    def test_malformed_or_conflicting_origin_metadata_aborts_without_private_output(self):
        for text in ('PRIVATE_VALUE\n', 'example\t1-1.x86_64\tupdates\tUser\n'
                     'example\t1-1.x86_64\tother\tUser\n'):
            with self.subTest(text=text):
                with self.assertRaises(ValueError) as raised:
                    self.build(text)
                self.assertNotIn('PRIVATE_VALUE', str(raised.exception))

    def test_package_capture_preserves_sources_and_object_when_dnf_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest, origins = Path(directory) / 'packages.json', Path(directory) / 'origins.tsv'
            original = dict(grupos={'test': dict(pacotes=['example'])}, installed=[], captured='old')
            manifest.write_text(json.dumps(original))
            origins.write_text('original origins\n')
            working = copy.deepcopy(original)
            failed = subprocess.CompletedProcess(['dnf'], 1, 'partial output\n', 'PRIVATE_VALUE')
            with patch.object(packages, 'MANIFEST', manifest), patch.object(packages, 'ORIGINS', origins), \
                    patch.object(packages, 'installed_versions', return_value={'example': '0:1-1.x86_64'}), \
                    patch.object(packages, 'run', return_value=failed) as run, \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(packages.cmd_capture(working), 1)
            self.assertEqual(working, original)
            self.assertEqual(json.loads(manifest.read_text()), original)
            self.assertEqual(origins.read_text(), 'original origins\n')
            self.assertNotIn('PRIVATE_VALUE', output.getvalue())
            self.assertIn('--cacheonly', run.call_args.args[0])

    def test_package_capture_does_not_disguise_installer_origins_or_rewrite_package_names(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest, origins = Path(directory) / 'packages.json', Path(directory) / 'origins.tsv'
            data = dict(grupos={'test': dict(pacotes=['example'])}, installed=[])
            query = subprocess.CompletedProcess(['dnf'], 0, 'example\t1-1.x86_64\tanaconda\n', '')
            with patch.object(packages, 'MANIFEST', manifest), patch.object(packages, 'ORIGINS', origins), \
                    patch.object(packages, 'installed_versions', return_value={'example': '0:1-1.x86_64'}), \
                    patch.object(packages, 'run', return_value=query), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(packages.cmd_capture(data), 0)
            self.assertIn('example\t1-1.x86_64\tinstaller-origin-unconfirmed\n', origins.read_text())

    def test_successful_but_partial_or_invalid_queries_preserve_both_capture_artifacts(self):
        for response in ('', 'PRIVATE_VALUE\n', 'other\t1-1.x86_64\tupdates\n',
                         'example\t1-1.x86_64\tupdates\nexample\t1-1.x86_64\tother\n'):
            with self.subTest(response=response), tempfile.TemporaryDirectory() as directory:
                manifest, origins = Path(directory) / 'packages.json', Path(directory) / 'origins.tsv'
                original = dict(grupos={'test': dict(pacotes=['example'])}, installed=[])
                manifest.write_text(json.dumps(original))
                origins.write_text('original origins\n')
                working = copy.deepcopy(original)
                query = subprocess.CompletedProcess(['dnf'], 0, response, '')
                with patch.object(packages, 'MANIFEST', manifest), patch.object(packages, 'ORIGINS', origins), \
                        patch.object(packages, 'installed_versions', return_value={'example': '0:1-1.x86_64'}), \
                        patch.object(packages, 'run', return_value=query), contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(packages.cmd_capture(working), 1)
                self.assertEqual(working, original)
                self.assertEqual(json.loads(manifest.read_text()), original)
                self.assertEqual(origins.read_text(), 'original origins\n')
                self.assertNotIn('PRIVATE_VALUE', output.getvalue())
