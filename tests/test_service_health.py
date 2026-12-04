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
