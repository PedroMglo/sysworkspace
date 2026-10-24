"""A generic KeePassXC bootstrap must never replace private local startup intent."""
import contextlib
import copy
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
import manage
from workstation_core import autostart_policy, catalog, service_contracts

TARGET = '.config/autostart/org.keepassxc.KeePassXC.desktop'


class PrivateAutostartTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name) / 'account'
        self.home.mkdir()
        self.path = self.home / TARGET
        self.output = io.StringIO()
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(contextlib.redirect_stdout(self.output))
        self.stack.enter_context(contextlib.redirect_stderr(self.output))

    def private_startup(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text('[Desktop Entry]\nType=Application\nExec=keepassxc --minimized "PRIVATE_SELECTION"\nHidden=true\n')
        self.path.chmod(0o600)

    def test_existing_startup_and_mode_survive_plan_apply_and_capture_without_private_text_read(self):
        self.private_startup()
        before = self.path.read_bytes()
        read = Path.read_text
        def public_text(path, *args, **kwargs):
            if path == self.path:
                raise AssertionError('Private startup is not a capture input')
            return read(path, *args, **kwargs)
        with patch.object(Path, 'read_text', public_text):
            self.assertEqual(manage.plan(self.home, 'original', [TARGET]), [])
            self.assertIsNone(manage.apply(self.home, 'original', [TARGET]))
            manage.capture(self.home, write=True, targets=[TARGET])
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertNotIn('PRIVATE_SELECTION', self.output.getvalue())
        self.assertFalse((self.home / '.local/state/hyprland-setup/backups').exists())

    def test_new_home_has_generic_bootstrap_and_rollback_without_application_execution(self):
        run = subprocess.run
        def metadata_only(argv, *args, **kwargs):
            self.assertEqual(argv[0], '/usr/sbin/matchpathcon')
            return run(argv, *args, **kwargs)
        with patch.object(subprocess, 'run', metadata_only):
            backup = manage.apply(self.home, 'portable', [TARGET])
            self.assertIsNotNone(backup)
            self.assertIn('Exec=/usr/bin/keepassxc --minimized', self.path.read_text())
            self.assertNotIn('PRIVATE_SELECTION', self.path.read_text())
            self.assertEqual(self.path.stat().st_mode & 0o777, 0o644)
            self.assertIsNone(manage.apply(self.home, 'portable', [TARGET]))
            manage.rollback(self.home, backup)
        self.assertFalse(self.path.exists())

    def test_new_private_selection_blocks_rollback_without_force(self):
        backup = manage.apply(self.home, 'original', [TARGET])
        self.path.write_text('[Desktop Entry]\nExec=keepassxc "PRIVATE_SELECTION"\n')
        with self.assertRaisesRegex(ValueError, 'Changed after installation'):
            manage.rollback(self.home, backup)
        self.assertIn('PRIVATE_SELECTION', self.path.read_text())

    def test_links_and_special_files_are_preserved_without_following_or_bootstrapping(self):
        external = self.home.parent / 'private.desktop'
        external.write_text('PRIVATE_SELECTION')
        self.path.parent.mkdir(parents=True)
        for kind in ('link', 'fifo'):
            if kind == 'link':
                self.path.symlink_to(external)
            else:
                os.mkfifo(self.path)
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                manage.apply(self.home, 'original', [TARGET])
            self.path.unlink()
        self.assertEqual(external.read_text(), 'PRIVATE_SELECTION')

    def test_catalog_exposes_bootstrap_without_claiming_current_activation_policy(self):
        data = catalog.build()
        resource = catalog.resolve(data, 'home:' + TARGET)
        self.assertEqual(resource['classification'], 'DYNAMIC')
        self.assertEqual(resource['installation_policy'], 'create-only')
        self.assertFalse(resource['desired']['capture'])
        self.assertEqual(resource['source'], 'domains/security/seeds/autostart/org.keepassxc.KeePassXC.desktop')
        with patch.object(autostart_policy, 'regular_source', side_effect=AssertionError('Bootstrap is not current intent')):
            self.assertFalse(autostart_policy.declared(manage.ROOT, resource)['available'])
        # Its generated service is still observable; a seed cannot prove the local input.
        service = catalog.resolve(data, 'service:user:app-org.keepassxc.KeePassXC@autostart.service')
        self.assertFalse(service['generated_input_policy_review']['complete'])
        retained = service['generated_input_preservation_review']
        self.assertTrue(retained['complete_in_published_scope'])
        self.assertEqual(retained['manager_scope'], 'initial-creation-only')
        self.assertEqual(retained['existing_input_authority'], resource['desired']['application_writer'])
        self.assertEqual(retained['desired_activation'], 'not-declared-for-existing-input')
        self.assertFalse(retained['effective'])
        self.assertFalse(any(x['kind'] == 'xdg-autostart-source-policy'
                             for x in service['responsibilities']['activation']['declared']))
        self.assertNotIn('PRIVATE_SELECTION', json.dumps(resource))

    def test_retention_requires_existing_private_bootstrap_declaration_and_generator_metadata(self):
        data = catalog.build()
        resource = catalog.resolve(data, 'home:' + TARGET)
        service = catalog.resolve(data, 'service:user:app-org.keepassxc.KeePassXC@autostart.service')
        generation = service['responsibilities']['generation']
        for change in (dict(capture=True), dict(application_writer=''), dict(install_policy='replace'),
                       dict(link='/PRIVATE/selection')):
            changed = copy.deepcopy(resource)
            changed['desired'].update(change)
            with self.subTest(change=change):
                self.assertIsNone(autostart_policy.bootstrap_preservation(generation, changed))
        for change in (dict(fresh=False), dict(scope='system'), dict(documented_generators=[])):
            with self.subTest(change=change):
                self.assertIsNone(autostart_policy.bootstrap_preservation(dict(generation, **change), resource))

    def test_stale_generation_reprojection_removes_private_retention_from_unit_and_input(self):
        data = catalog.build()
        resources = {r['id']: r for r in data['resources']}
        item = resources['service:user:app-org.keepassxc.KeePassXC@autostart.service']
        source = resources['home:' + TARGET]
        self.assertIn('input_preservation_policy', source)
        item['published_generation']['fresh'] = False
        service_contracts.annotate(manage.ROOT, resources, data['relations'])
        self.assertNotIn('generated_input_preservation_review', item)
        self.assertNotIn('input_preservation_policy', source)
        self.assertFalse(item['generated_input_policy_review']['complete'])


if __name__ == '__main__':
    unittest.main()
