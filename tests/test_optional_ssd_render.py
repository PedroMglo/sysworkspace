"""Ansible renders a private reconstruction candidate, without adopting host mounts."""
import copy
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, coverage, generated_units, queries

ROOT = Path(__file__).resolve().parents[1]
PLAYBOOK = 'automation/ansible/render-optional-ssd.yml'
RECIPE = 'domains/storage/recipes/optional-ssd'
FILES = ('sdisk-ssd-ext-attach.service', '85-sdisk-ssd-ext-attach.rules', 'sdisk-ssd-ext-attach')


class ReconstructionSourceTests(unittest.TestCase):
    def test_central_cli_previews_synthetic_fixture_and_requires_a_real_renderer_on_execution(self):
        with patch.object(queries.subprocess, 'run') as run, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(ws.main(['test', '--environment', 'ansible-render', '--scenario', 'optional-ssd', '--json']), 0)
        run.assert_not_called()
        data = json.loads(out.getvalue())
        self.assertFalse(data['execute'])
        self.assertEqual(data['environment_delta'], {'SYSWORKSPACE_REQUIRE_ANSIBLE':'1'})
        with patch.object(queries.subprocess, 'run') as run, redirect_stdout(io.StringIO()):
            self.assertEqual(ws.main(['test', '--environment', 'ansible-render', '--execute']), 0)
        self.assertEqual(run.call_args.kwargs['env']['SYSWORKSPACE_REQUIRE_ANSIBLE'], '1')
        for args in (['--candidate', '/private/params.json'], ['--build'], ['--execute', '--json']):
            with patch.object(queries.subprocess, 'run') as run, self.assertRaises(ValueError):
                ws.main(['test', '--environment', 'ansible-render', *args])
            run.assert_not_called()

    def test_reference_paths_do_not_become_deployment_or_change_source_coverage(self):
        # This checks candidate references alone, independently of the later
        # explicit native-preservation decision. A template is never ownership.
        read_authoritative = catalog.read
        def candidates_only(root, name):
            value = read_authoritative(root, name)
            if name == 'catalog':
                value['relations'] = [r for r in value['relations']
                                      if r['relation'] != 'unit-manual-preservation-authority']
            return value
        self.enterContext(patch.object(catalog, 'read', side_effect=candidates_only))
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline query')):
            data = catalog.build()
            before = coverage.report(ws.ROOT)
            paths = coverage.paths(ws.ROOT, data, resource='optional-ssd')
        self.assertEqual(paths['resources'], [])
        self.assertEqual(len(paths['reconstruction_sources']), 3)
        for row in paths['reconstruction_sources']:
            self.assertFalse(row['deployment'])
            self.assertFalse(row['native_path_verified'])
            self.assertEqual(row['classification'], 'MANUAL')
            self.assertEqual(row['manager'], 'external')
            self.assertTrue(row['source'].startswith(RECIPE + '/templates/'))
        component = catalog.resolve(data, 'optional-ssd')
        self.assertFalse(component['declarative'])
        with self.assertRaisesRegex(ValueError, 'no declared HOME targets'):
            queries.home_plan_selection(ws.ROOT, 'optional-ssd')
        self.assertEqual(coverage.paths(ws.ROOT, data, resource='optional-ssd', domain='security')['reconstruction_sources'], [])
        original = catalog.read
        def without_refs(root, name):
            value = original(root, name)
            if name == 'catalog':
                for entry in value['components']:
                    entry.pop('reconstruction_sources', None)
            return value
        with patch.object(catalog, 'read', side_effect=without_refs):
            after = coverage.report(ws.ROOT)
        self.assertEqual(before['sources'], after['sources'])
        self.assertEqual(before['unique_sources'], after['unique_sources'])
        self.assertEqual(before['pending'], after['pending'])
        with patch.object(generated_units, 'load', return_value=None):
            without_snapshot = catalog.build()
        component = catalog.resolve(without_snapshot, 'optional-ssd')
        self.assertFalse(component['declarative'])
        self.assertNotIn('generator-input:/etc/fstab', catalog.members(without_snapshot, component['id']))
        edge, = [e for e in without_snapshot['relations'] if e['source'] == 'service:system:sdisk-ssd-ext-attach.service'
                 and e['relation'] == 'mount-target-reference']
        self.assertFalse(edge['effective'])

    def test_reference_metadata_rejects_private_escapes_duplicate_targets_and_competing_owners(self):
        original = catalog.read
        mutations = [lambda c: c.update(manager='system', classification='MANAGED'),
            lambda c: c['reconstruction_sources'][0].update(source='/private/PRIVATE_SENTINEL'),
            lambda c: c['reconstruction_sources'][0].update(target='/etc/../private'),
            lambda c: c['reconstruction_sources'][0].update(token='PRIVATE_SENTINEL'),
            lambda c: c['reconstruction_sources'].append(copy.deepcopy(c['reconstruction_sources'][0]))]
        for change in mutations:
            def changed(root, name):
                value = original(root, name)
                if name == 'catalog':
                    component = next(c for c in value['components'] if c['id'] == 'optional-ssd')
                    change(component)
                return value
            with patch.object(catalog, 'read', side_effect=changed), self.assertRaises(ValueError):
                catalog.build()

    def test_playbook_can_only_prepare_local_candidates_and_does_not_select_project_mounts(self):
        play, = yaml.safe_load((ROOT / PLAYBOOK).read_text())
        self.assertEqual(play['hosts'], 'localhost')
        self.assertEqual(play['connection'], 'local')
        self.assertFalse(play['become'])
        self.assertFalse(play['gather_facts'])
        allowed = {'ansible.builtin.assert', 'ansible.builtin.stat', 'ansible.builtin.file', 'ansible.builtin.template'}
        for task in play['tasks']:
            modules = [key for key in task if key.startswith('ansible.')]
            self.assertEqual(len(modules), 1)
            self.assertIn(modules[0], allowed)
            self.assertNotIn('become', task)
            self.assertNotIn('notify', task)
            self.assertNotIn('check_mode', task)
        render = next(t for t in play['tasks'] if 'ansible.builtin.template' in t)
        args = render['ansible.builtin.template']
        self.assertTrue(args['dest'].startswith('{{ optional_ssd_candidate_dir }}/'))
        self.assertEqual(args['mode'], '0600')
        self.assertFalse(args['follow'])
        self.assertFalse(args['unsafe_writes'])
        self.assertTrue(args['backup'])
        self.assertTrue(render['no_log'])
        self.assertFalse(render['diff'])
        self.assertIn('env -i', args['validate'])
        self.assertIn(' -n %s', args['validate'])
        example = json.loads((ROOT / RECIPE / 'parameters.example.json').read_text())
        self.assertEqual(example['optional_ssd']['account_mounts'], [])
        text = '\n'.join(path.read_text() for path in (ROOT / RECIPE / 'templates').iterdir())
        self.assertNotIn('vfoc', text)
        self.assertNotIn('MOSAIC', text)
        self.assertNotIn(str(Path.home()), text)
        self.assertFalse(re.search(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', text))


class AnsibleRenderIntegrationTests(unittest.TestCase):
    def test_real_renderer_idempotence_private_backups_check_and_rejection_boundaries(self):
        tool = next((p for p in (ROOT / '.venv/ansible/bin/ansible-playbook',
                                Path('/tmp/sysworkspace-ansible/bin/ansible-playbook')) if p.is_file()), None)
        if tool is None:
            if os.environ.get('SYSWORKSPACE_REQUIRE_ANSIBLE') == '1':
                self.fail('The requested real render test requires the pinned optional Ansible environment')
            self.skipTest('Optional pinned Ansible environment unavailable; CI Python 3.14 installs it')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            playbook = root / PLAYBOOK
            playbook.parent.mkdir(parents=True)
            shutil.copy2(ROOT / PLAYBOOK, playbook)
            recipe = root / RECIPE
            shutil.copytree(ROOT / RECIPE, recipe)
            local = root / 'local'
            local.mkdir(mode=0o700)
            parameters = local / 'parameters.json'
            data = json.loads((recipe / 'parameters.example.json').read_text())
            def write_params(value):
                parameters.write_text(json.dumps(value))
                parameters.chmod(0o600)
            write_params(data)
            config = root / 'ansible.cfg'
            config.write_text('[defaults]\nretry_files_enabled=False\nstdout_callback=default\n')
            env = dict(os.environ, ANSIBLE_CONFIG=str(config), ANSIBLE_NOCOLOR='1',
                ANSIBLE_LOCAL_TEMP=str(root / 'ansible-local'), ANSIBLE_REMOTE_TEMP=str(root / 'ansible-remote'))
            command = [str(tool), '-i', 'localhost,', str(playbook), '-e', '@' + str(parameters)]
            def run(*extra, success=True):
                process = subprocess.run([*command, *extra], cwd=root, env=env,
                                         capture_output=True, text=True, timeout=90)
                output = process.stdout + process.stderr
                self.assertEqual(process.returncode == 0, success, output)
                self.assertNotIn(data['optional_ssd']['uuid'], output)
                self.assertNotIn(data['optional_ssd']['user_home'], output)
                return output
            run('--syntax-check')
            run()
            candidate = local / 'optional-ssd-rendered'
            self.assertEqual(candidate.stat().st_mode & 0o777, 0o700)
            before = {name: (candidate / name).read_bytes() for name in FILES}
            shellcheck = shutil.which('shellcheck')
            if shellcheck:
                result = subprocess.run([shellcheck, '--severity=warning', str(candidate / 'sdisk-ssd-ext-attach')],
                                        capture_output=True, text=True, timeout=20)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            identities = {name: (candidate / name).stat().st_ino for name in FILES}
            for name, content in before.items():
                self.assertIn(data['optional_ssd']['uuid'].encode(), content)
                self.assertEqual((candidate / name).stat().st_mode & 0o777, 0o600)
            self.assertNotIn(data['optional_ssd']['user_home'].encode(), before['sdisk-ssd-ext-attach'])
            self.assertRegex(run(), r'changed=0\b')
            self.assertRegex(run('--check', '--diff'), r'changed=0\b')
            self.assertEqual({name: (candidate / name).read_bytes() for name in FILES}, before)
            self.assertEqual({name: (candidate / name).stat().st_ino for name in FILES}, identities)
            data['optional_ssd'].update(uuid='22222222-2222-4222-8222-222222222222', account_mounts=['fixture-output'])
            write_params(data)
            run()
            self.assertIn((data['optional_ssd']['user_home'] + '/fixture-output').encode(),
                          (candidate / 'sdisk-ssd-ext-attach').read_bytes())
            backups = [p for p in candidate.iterdir() if p.name not in FILES]
            self.assertEqual(len(backups), 3)
            self.assertEqual({hashlib.sha256(p.read_bytes()).hexdigest() for p in backups},
                             {hashlib.sha256(v).hexdigest() for v in before.values()})
            self.assertTrue(all(p.stat().st_mode & 0o777 == 0o600 for p in backups))
            current = {name: (candidate / name).read_bytes() for name in FILES}
            for change in (dict(uuid='invalid'), dict(account_mounts=['../escape']), dict(user_home='/root')):
                bad = copy.deepcopy(data)
                bad['optional_ssd'].update(change)
                write_params(bad)
                run(success=False)
                self.assertEqual({name: (candidate / name).read_bytes() for name in FILES}, current)
            write_params(data)
            target = candidate / FILES[0]
            preserved = target.with_suffix('.preserved')
            target.rename(preserved)
            private_fixture = root / 'unrelated-file'
            private_fixture.write_text('PRIVATE_SENTINEL')
            target.symlink_to(private_fixture)
            before_names = {p.name for p in candidate.iterdir()}
            run(success=False)
            self.assertTrue(target.is_symlink())
            self.assertEqual(private_fixture.read_text(), 'PRIVATE_SENTINEL')
            self.assertEqual({p.name for p in candidate.iterdir()}, before_names)
            target.unlink()
            preserved.replace(target)
            candidate.rename(local / 'preserved-candidates')
            victim = root / 'unrelated'
            victim.mkdir()
            sentinel = victim / 'sentinel'
            sentinel.write_text('unchanged')
            candidate.symlink_to(victim, target_is_directory=True)
            run(success=False)
            self.assertEqual(list(victim.iterdir()), [sentinel])
            self.assertEqual(sentinel.read_text(), 'unchanged')


if __name__ == '__main__':
    unittest.main()
