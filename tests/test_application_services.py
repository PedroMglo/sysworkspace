"""Application service handoff must preserve native outputs and journal recovery."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import manage
import workstation as ws
from workstation_core import application_services as services, catalog, coverage

ROOT = manage.ROOT
UNIT = '.config/systemd/user/openlogi-agent.service'
LINK = '.config/systemd/user/graphical-session.target.wants/openlogi-agent.service'
DROPIN = UNIT + '.d/session-lifetime.conf'
CONFIG = '.config/openlogi/config.toml'
ID = 'service:user:openlogi-agent.service'


class ApplicationServiceTests(unittest.TestCase):
    def setUp(self):
        self.apps = json.loads((ROOT / 'manifests/applications.json').read_text())['applications']
        self.files = json.loads(manage.MANIFEST.read_text())
        self.app = next(a for a in self.apps if a['id'] == 'perifericos')
        self.policy = self.app['service_policies'][0]

    def test_reviewed_policy_derives_preference_from_git_and_keeps_unknown_runtime_origin_and_extra_configuration(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline only')):
            data = catalog.build()
        item = catalog.resolve(data, ID)
        contract = item['responsibilities']
        self.assertEqual(contract['configuration']['base_fragment']['manager'], 'application')
        self.assertEqual(contract['configuration']['resources'],
                         [dict(resource='home:' + DROPIN, role='drop-in', manager='manage')])
        self.assertEqual(contract['configuration']['remaining_configuration'], 'unknown')
        self.assertEqual(contract['installation_origin']['status'], 'unknown')
        self.assertEqual(contract['runtime']['observed'], 'unknown')
        intent = contract['activation']['declared'][0]
        self.assertTrue(intent['desired'])
        self.assertEqual(intent['resource'], 'home:' + CONFIG)
        self.assertEqual(intent['key'], ['app_settings', 'launch_at_login'])
        self.assertEqual(intent['manager'], 'application')
        self.assertFalse(intent['effective'])
        self.assertNotIn('desired', item)
        review = contract['declaration_review']
        self.assertTrue(review['complete_in_scope'])
        self.assertEqual(review['source']['kind'], 'application-policy')
        self.assertEqual(review['historical_installer'], 'unverified')
        self.assertNotIn('installation-origin', coverage.review_resource(item)['review_dimensions'])
        self.assertNotIn(ID, {r['resource'] for r in coverage.report(ws.ROOT)['review_resources']})
        self.assertEqual(catalog.resolve(data, 'openlogi')['procedure'], 'domains/hardware/OPENLOGI.md')

    def test_paths_find_the_activation_input_and_profile_without_expanding_deployment_members(self):
        data = catalog.build()
        before = catalog.members(data, ID)
        self.assertEqual(before, {ID, 'home:' + DROPIN})
        result = coverage.paths(ROOT, data, 'portable', resource=ID)
        rows = {r['resource']: r for r in result['resources']}
        self.assertEqual(set(rows), {'home:' + DROPIN, 'home:' + CONFIG})
        self.assertIn('/portable/fragments/', rows['home:' + CONFIG]['source'])
        self.assertTrue(any(r['relation'] == 'activation-input' for r in result['source_references']))
        self.assertEqual(catalog.members(data, ID), before)

    def test_invalid_or_duplicate_policy_fields_references_targets_and_keys_fail_closed(self):
        variants = [dict(scope='system'), dict(unit='../other.service'), dict(unit='other.timer'),
                    dict(preference_target='.config/private'), dict(preference_key=['schema_version']),
                    dict(preference_key=['app_settings', 'appearance']), dict(preference_key=[]),
                    dict(preference_key=['missing']), dict(procedure='../private.md'),
                    dict(references=['https://user:secret@example.org']), dict(reason=''),
                    dict(reviewed_at='2026-02-30'), dict(unreviewed=True)]
        for fields in variants:
            app = copy.deepcopy(self.app)
            app['service_policies'][0].update(fields)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                services.policies(ROOT, [app], self.files['files'])
        duplicate = copy.deepcopy(self.app)
        duplicate['service_policies'].append(copy.deepcopy(self.policy))
        with self.assertRaisesRegex(ValueError, 'Multiply owned'):
            services.policies(ROOT, [duplicate], self.files['files'])
        entries = copy.deepcopy(self.files['files'])
        next(e for e in entries if e['target'] == CONFIG)['install_policy'] = 'replace'
        with self.assertRaisesRegex(ValueError, 'partial TOML'):
            services.policies(ROOT, [self.app], entries)

    def test_static_unit_mask_or_activation_declarations_conflict_with_application_writer_policy(self):
        policies = services.policies(ROOT, [self.app], self.files['files'])
        original = catalog.resolve(catalog.build(), ID)
        for role in ('fragment', 'mask', 'activation'):
            item = copy.deepcopy(original)
            if role == 'activation':
                item['responsibilities']['activation']['declared'] = [dict(manager='manage', kind='wants-link')]
            else:
                item['responsibilities']['activation']['declared'] = []
                item['responsibilities']['configuration']['resources'].append(dict(role=role, manager='manage'))
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, 'writer conflicts'):
                services.project({ID: item}, [], policies)

    def test_apply_and_capture_leave_retired_unit_and_link_untouched_in_a_temporary_home(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            home = root / 'account'
            target = home / UNIT
            target.parent.mkdir(parents=True)
            original = b'# application unit fixture; not executed\n'
            target.write_bytes(original)
            link = home / LINK
            link.parent.mkdir()
            link.symlink_to('../openlogi-agent.service')
            manifest = root / 'files.json'
            manifest.write_text(json.dumps(self.files))
            # Use actual current sources in ROOT; all writes are under temporary home.
            with patch.object(manage, 'MANIFEST', manifest), contextlib.redirect_stdout(io.StringIO()):
                backup = manage.apply(home, 'portable')
                self.assertIsNotNone(backup)
                self.assertIsNone(manage.apply(home, 'portable'))
                with self.assertRaisesRegex(ValueError, 'Undeclared HOME targets'):
                    manage.capture(home, write=True, targets=[UNIT])
                manage.rollback(home, backup)
            self.assertEqual(target.read_bytes(), original)
            self.assertEqual(link.readlink(), Path('../openlogi-agent.service'))

    def test_new_install_does_not_create_or_enable_the_application_unit(self):
        with tempfile.TemporaryDirectory() as temporary, contextlib.redirect_stdout(io.StringIO()):
            home = Path(temporary)
            manage.apply(home, 'portable')
            self.assertFalse((home / UNIT).exists())
            self.assertFalse((home / LINK).is_symlink())
            self.assertTrue((home / DROPIN).is_file())
            self.assertTrue((home / CONFIG).is_file())

    def test_rollback_of_a_historical_unit_and_activation_link_works_without_current_declarations(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            home = root / 'account'
            home.mkdir()
            source = root / 'legacy-unit'
            source.write_text('# inert historical unit fixture\n')
            old = dict(files=[dict(target=UNIT, source='legacy-unit', mode='0o644', capture=True)],
                       symlinks=[dict(target=LINK, link='../openlogi-agent.service')])
            manifest = root / 'files.json'
            manifest.write_text(json.dumps(old))
            with patch.object(manage, 'ROOT', root), patch.object(manage, 'MANIFEST', manifest), \
                    patch.object(manage, 'home_source', return_value=source), contextlib.redirect_stdout(io.StringIO()):
                target = home / UNIT
                target.parent.mkdir(parents=True)
                target.write_text('# original local unit fixture\n')
                backup = manage.apply(home, 'original')
                manifest.write_text(json.dumps(dict(files=[], symlinks=[])))
                manage.rollback(home, backup)
            self.assertEqual(target.read_text(), '# original local unit fixture\n')
            self.assertFalse((home / LINK).is_symlink())

    def test_later_application_edits_still_block_historical_rollback(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            home = root / 'account'
            home.mkdir()
            source = root / 'legacy-unit'
            source.write_text('# historical unit fixture\n')
            manifest = root / 'files.json'
            manifest.write_text(json.dumps(dict(files=[dict(target=UNIT, source='legacy-unit', mode='0o644')], symlinks=[])))
            with patch.object(manage, 'ROOT', root), patch.object(manage, 'MANIFEST', manifest), \
                    patch.object(manage, 'home_source', return_value=source), contextlib.redirect_stdout(io.StringIO()):
                backup = manage.apply(home, 'original')
                manifest.write_text(json.dumps(dict(files=[], symlinks=[])))
                target = home / UNIT
                target.write_text('# later independent application edit\n')
                with self.assertRaises(ValueError):
                    manage.rollback(home, backup)
            self.assertEqual(target.read_text(), '# later independent application edit\n')
