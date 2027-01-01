import argparse
import contextlib
import io
import json
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import service_health as health


class HealthTests(unittest.TestCase):
    def test_transitions_and_oneshot_are_not_backup_proof(self):
        base = dict(Id='fixture.service', LoadState='loaded', ActiveState='inactive',
                    SubState='dead', Result='success', NRestarts='1000')
        self.assertEqual(health.service(base)['reasons'], [])
        self.assertFalse(health.service(base)['backup_proven'])
        self.assertIn('auto-restart', health.service(dict(base, SubState='auto-restart'))['reasons'])
        self.assertIn('failed-or-dependency', health.service(dict(base, Result='dependency'))['reasons'])
        self.assertEqual(health.service(base)['state'], 'no-current-failure')

    def test_condition_skips_and_uninstalled_references_are_not_failures(self):
        base = dict(Id='pif-api.service', LoadState='loaded', ActiveState='inactive',
                    SubState='dead', Result='exec-condition', NRestarts='0')
        self.assertEqual(health.service(base)['reasons'], [])
        self.assertEqual(health.service(base)['state'], 'skipped-by-condition')
        self.assertIn('failed-or-dependency', health.service(dict(base, ActiveState='failed'))['reasons'])
        missing = dict(base, Id='ypbind.service', LoadState='not-found', Result='success')
        self.assertEqual(health.service(missing)['state'], 'not-installed')
        self.assertIn('unavailable', health.service(dict(missing, LoadState='bad-setting'))['reasons'])
        self.assertIn('unavailable', health.service(dict(missing, ActiveState='active'))['reasons'])

    def test_owner_is_evidence_not_application_status_or_management_authority(self):
        base = dict(Id='fixture.service', LoadState='loaded', ActiveState='failed',
                    SubState='failed', Result='exit-code', NRestarts='0')
        unknown = health.service(base)
        self.assertEqual((unknown['owner'], unknown['ownership']), ('unknown', 'unknown'))
        host = health.service(base, {'fixture.service'})
        self.assertEqual(host['ownership'], 'host-declared-fragment')
        project_unit = dict(base, Id='pdkp-fixture.service')
        project = health.service(project_unit)
        self.assertEqual(project['ownership'], 'project-name-hint')
        integration = health.service(project_unit, {'pdkp-fixture.service'})
        self.assertEqual(integration['ownership'], 'host-declared-fragment')
        for row in (unknown, host, project):
            self.assertEqual(row['state'], 'attention')
            self.assertEqual(row['management'], 'observe-only')
            self.assertEqual(row['application_health'], 'not-assessed')

    def test_backup_local_without_offsite_and_recovery(self):
        row = dict(id='fixture', local_verified=True, offsite_verified=False, restore_verified=True, overdue=False)
        self.assertEqual(health.backup(row)['reasons'], ['offsite_verified'])
        self.assertEqual(health.backup(dict(row, offsite_verified=True))['state'], 'verified')
        self.assertEqual(health.backup(dict(row, local_verified=False, overdue=True))['state'], 'attention')
        with self.assertRaises(ValueError):
            health.backup(dict(row, local_verified='yes'))

    def test_unavailable_and_complete_sources(self):
        with patch.object(health, 'command', side_effect=OSError):
            self.assertFalse(health.collect('user')['available'])
        properties = 'Id=fixture.service\nLoadState=loaded\nActiveState=active\nSubState=running\nResult=success\nNRestarts=0\n'
        with patch.object(health, 'command', side_effect=['[{"unit":"fixture.service"}]', properties]) as run:
            self.assertTrue(health.collect('user')['available'])
            self.assertIn('--no-ask-password', run.call_args.args[0])
        with patch.object(health, 'command', side_effect=['[{"unit":"fixture.service"}]', '']):
            self.assertFalse(health.collect('user')['available'])

    def test_default_output_is_readable_and_json_is_opt_in(self):
        failed = health.service(dict(Id='fixture.service', LoadState='loaded', ActiveState='failed',
                                     SubState='failed', Result='exit-code', NRestarts='0'))
        sources = [dict(scope='user', available=True, services=[failed]), dict(scope='system', available=False, services=None)]
        for as_json in (False, True):
            out = io.StringIO()
            args = argparse.Namespace(scope='both', backup_summary=None, json=as_json)
            with patch.object(health, 'collect', side_effect=sources), contextlib.redirect_stdout(out):
                self.assertEqual(health.handle(args), 1)
            if as_json:
                self.assertEqual(json.loads(out.getvalue())['sources'], sources)
            else:
                self.assertNotIn('{', out.getvalue())
                self.assertIn('fixture.service', out.getvalue())
                self.assertIn('systemctl --user status fixture.service', out.getvalue())
                self.assertIn('Sistema: INDISPONÍVEL', out.getvalue())
