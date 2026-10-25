"""Application adoption in disposable Git/HOME; no native package writes."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from test_experience import git, synthetic_repository
from workstation_core import catalog
from workstation_core.experience.applications import Applications, MANIFEST, observe
from workstation_core.experience.model import Context
from workstation_core.experience.read_service import ReadService
from workstation_core.package_selection import exact, specification, validate_requirements


class ApplicationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.root, self.home = base / 'repo', base / 'home'
        self.root.mkdir()
        self.home.mkdir()
        self.path = self.root / MANIFEST
        self.path.parent.mkdir()
        self.manifest = dict(grupos={
            'base': dict(omissao=True, pacotes=['base-package']),
            'apps': dict(omissao=False, pacotes=['existing']),
            'manual': dict(manual=True, omissao=False, pacotes=['private-workload'])},
            sistema=['distribution-package'], manual_packages=['private-workload'], installed=[])
        self.path.write_text(json.dumps(self.manifest, indent=2) + '\n')
        self.revision = synthetic_repository(self.root, [MANIFEST])
        self.service = ReadService(Context(self.root, self.home), factory=lambda root: dict(resources=[], relations=[]))
        self.observation = dict(package='example', installed=True, manager='dnf-rpm',
            version='0:1.2-3.fc44.x86_64', repository='updates', reason='User')
        self.observer = lambda name: dict(self.observation, package=name)
        self.scans = []
        self.operations = Applications(self.service, observer=self.observer,
            scanner=lambda path, text: self.scans.append((path, text)))
        self.request = ('example', 'permanent', 'apps', 'exact', 'Aplicação pessoal')

    def evaluate(self):
        return self.operations.evaluate(*self.request)

    def adopt(self):
        plan = self.evaluate()
        return self.operations.adopt(*self.request, plan['token'])

    def use_live_catalog(self):
        """Public manifest graph with only this disposable package intent replaced."""
        public_root = Path(__file__).resolve().parents[1]
        read = catalog.read
        self.manifest = read(public_root, 'packages')
        self.path.write_text(json.dumps(self.manifest, indent=2) + '\n')
        self.revision = synthetic_repository(self.root, [MANIFEST])
        self.catalog_builds = 0
        def selected(root, name):
            return json.loads(self.path.read_text()) if name == 'packages' else read(root, name)
        def factory(root):
            self.catalog_builds += 1
            with patch.object(catalog, 'read', side_effect=selected):
                return catalog.build(public_root)
        self.service.factory = factory

    def test_adopt_refreshes_search_by_declared_purpose_without_per_key_rebuild(self):
        self.use_live_catalog()
        self.service.initialize()
        self.assertNotIn('package:example', {r['id'] for r in self.service.search('Aplicação pessoal')})
        self.adopt()
        self.assertFalse(self.service.cache_current)
        with self.assertRaisesRegex(ValueError, 'invalidado'):
            self.service.search('Aplicação pessoal')
        self.service.initialize()
        self.assertEqual(self.catalog_builds, 2)
        for query in ('Aplicação pessoal', 'pessoal', 'example'):
            self.assertIn('package:example', {r['id'] for r in self.service.search(query)})
        self.assertEqual(self.catalog_builds, 2)
        self.assertEqual(self.service.resources['package:example']['purpose'], 'Aplicação pessoal')
        self.assertEqual(self.service.resources['package:example']['version_requirement']['evra'], self.observation['version'])
        self.assertEqual(self.service.git['changes'][0]['path'], MANIFEST)

    def test_explicit_refresh_rebuilds_external_proposals_and_failed_read_stays_stale(self):
        self.use_live_catalog()
        self.adopt()
        self.service.initialize()
        updated = json.loads(self.path.read_text())
        updated['requirements']['example']['purpose'] = 'Leitura de documentos pessoais'
        self.path.write_text(json.dumps(updated))
        self.service.overview(refresh=True)
        self.assertIn('package:example', {r['id'] for r in self.service.search('documentos pessoais')})
        self.assertNotIn('package:example', {r['id'] for r in self.service.search('Aplicação pessoal')})
        self.service.invalidate()
        with patch.object(self.service, 'factory', side_effect=ValueError('Invalid manifest')):
            with self.assertRaises(ValueError):
                self.service.initialize()
        self.assertFalse(self.service.cache_current)
        with self.assertRaises(ValueError):
            self.service.search('documentos pessoais')
        self.service.initialize()
        self.assertTrue(self.service.cache_current)

    def test_read_only_plan_is_exact_and_keeps_capture_observational(self):
        index, content = (self.root / '.git/index').read_bytes(), self.path.read_bytes()
        plan = self.evaluate()
        self.assertTrue(plan['supported'])
        self.assertIn('0:1.2-3.fc44.x86_64', plan['diff'])
        self.assertNotIn('base-package', [line[1:] for line in plan['diff'].splitlines() if line.startswith('+')])
        self.assertFalse(plan['machine_changed'])
        self.assertEqual(plan['observation'], self.observation)
        self.assertEqual(self.path.read_bytes(), content)
        self.assertEqual((self.root / '.git/index').read_bytes(), index)
        self.assertFalse((self.home / '.local').exists())

    def test_experiment_and_project_never_probe_or_promote(self):
        with patch.object(self.operations, 'observer', side_effect=AssertionError('Project/experiment probed')):
            for intent in ('experimental', 'project'):
                plan = self.operations.evaluate('example', intent)
                self.assertFalse(plan['supported'])
                self.assertIsNone(plan['token'])
                with self.assertRaises(ValueError):
                    self.operations.adopt('example', intent, 'apps', 'exact', '', 'not-a-plan')
        self.assertEqual(json.loads(self.path.read_text()), self.manifest)

    def test_adopt_and_version_review_preserve_unrelated_index_and_no_install(self):
        (self.root / 'tracked').write_text('other session staged\n')
        git(self.root, 'add', '--', 'tracked')
        (self.root / 'tracked').write_text('other session worktree\n')
        index = (self.root / '.git/index').read_bytes()
        result = self.adopt()
        updated = json.loads(self.path.read_text())
        self.assertEqual(updated['grupos']['apps']['pacotes'], ['existing', 'example'])
        self.assertEqual(updated['installed'], [])
        self.assertEqual(updated['requirements']['example']['evra'], self.observation['version'])
        self.assertEqual(result['versioning'], 'pending')
        self.assertEqual((self.root / '.git/index').read_bytes(), index)
        review = self.operations.version_review('example')
        self.assertEqual(review['paths'], [MANIFEST])
        self.assertEqual(review['unrelated_proposals'], 1)
        self.assertFalse(review['index_conflict'])
        self.assertEqual(git(self.root, 'rev-parse', 'HEAD').strip().decode(), self.revision)

    def test_version_review_rejects_another_application_or_unrelated_manifest_change(self):
        self.adopt()
        with self.assertRaises(ValueError):
            self.operations.version_review('another')
        updated = json.loads(self.path.read_text())
        updated['installed'] = [dict(name='example', evra='not-an-intention')]
        self.path.write_text(json.dumps(updated))
        with self.assertRaisesRegex(ValueError, 'além desta aplicação'):
            self.operations.version_review('example')

    def test_capture_version_change_or_manifest_change_invalidates_confirmation(self):
        plan = self.evaluate()
        self.observation['version'] = '0:2.0-1.fc44.x86_64'
        with self.assertRaisesRegex(ValueError, 'mudou'):
            self.operations.adopt(*self.request, plan['token'])
        self.assertNotIn('requirements', json.loads(self.path.read_text()))
        plan = self.evaluate()
        self.path.write_text(self.path.read_text() + '\n')
        with self.assertRaisesRegex(ValueError, 'propostas locais'):
            self.operations.adopt(*self.request, plan['token'])

    def test_staged_same_file_work_preserved_and_manual_base_or_absent_not_adopted(self):
        initial = self.path.read_bytes()
        self.path.write_bytes(initial + b'\n')
        git(self.root, 'add', '--', MANIFEST)
        self.path.write_bytes(initial)
        with self.assertRaisesRegex(ValueError, 'staged'):
            self.evaluate()
        git(self.root, 'reset', '-q', 'HEAD', '--', MANIFEST)
        for package, group in [('private-workload', 'manual'), ('distribution-package', 'apps'), ('existing', 'base')]:
            with self.assertRaises(ValueError):
                self.operations.evaluate(package, 'permanent', group, 'follow-repositories', 'Purpose')
        with patch.object(self.operations, 'observer', return_value=dict(self.observation, installed=False)):
            with self.assertRaisesRegex(ValueError, 'instalação é um percurso separado'):
                self.evaluate()

    def test_safe_names_versions_and_requirement_validation(self):
        for bad in ('--allowerasing', 'example*', '/usr/bin/example', 'pkg;whoami', 'name\n'):
            with self.assertRaises(ValueError):
                self.operations.evaluate(bad, 'project')
        self.assertEqual(exact(self.manifest, ['existing']), (['existing'], ['apps']))
        with self.assertRaises(ValueError):
            exact(self.manifest, ['private-workload'])
        for requirement in [dict(version_policy='exact', evra='--bad', purpose='Purpose'),
                            dict(version_policy='follow-repositories', evra='0:1-1.x86_64', purpose='Purpose'),
                            dict(version_policy='exact', evra='0:1-1.x86_64', purpose='')]:
            manifest = deepcopy(self.manifest)
            manifest['requirements'] = {'existing': requirement}
            with self.assertRaises(ValueError):
                validate_requirements(manifest)
        requirements = {'existing': dict(version_policy='exact', evra='0:2-1.x86_64', purpose='Purpose')}
        self.assertEqual(specification('existing', requirements, {'existing': '0:1-1.x86_64'}, True), 'existing-0:2-1.x86_64')

    def test_observer_cross_checks_rpm_and_dnf_without_writes_or_network(self):
        output = 'example\t1.2-3.fc44.x86_64\tupdates\tUser\n'
        with patch('packages.installed_versions', return_value={'example': '0:1.2-3.fc44.x86_64'}), \
                patch('packages.run', return_value=subprocess.CompletedProcess([], 0, output, '')) as run:
            result = observe('example')
            self.assertEqual(result['repository'], 'updates')
            self.assertIn('--cacheonly', run.call_args.args[0])
            self.assertEqual(run.call_args.args[0][-1], 'example')
        with patch('packages.installed_versions', return_value={}), \
                patch('packages.run', return_value=subprocess.CompletedProcess([], 0, '', '')):
            self.assertIsNone(observe('example')['installed'])
        with patch('packages.installed_versions', return_value={'example': '0:1-1.x86_64'}), \
                patch('packages.run', return_value=subprocess.CompletedProcess([], 0, '', '')):
            with self.assertRaisesRegex(ValueError, 'não concordam'):
                observe('example')


if __name__ == '__main__':
    unittest.main()
