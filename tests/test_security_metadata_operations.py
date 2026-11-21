"""Confirm exact private metadata proposals, never native credentials or factors."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core.security_center.metadata_operations import MetadataOperations
from workstation_core.security_center.registry import Registry


def identity(**changes):
    return dict(dict(id='fixture-ssh', type='ssh', purpose='SSH fixture', owner='personal', provider='unknown',
        fingerprint=None, state='observed', reviewed_at=None, rotation='loss-or-compromise',
        dependencies=[], destinations=['fixture-server']), **changes)


class SecurityMetadataOperationsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='security-metadata-ops-')
        self.addCleanup(self.temp.cleanup)
        self.store = Registry(Path(self.temp.name) / 'registry')
        self.scans = []
        self.operations = MetadataOperations(self.store, scanner=lambda *v: self.scans.append(v))

    def prepare(self, **changes):
        return self.operations.prepare(dict(action='identity', metadata=identity(**changes)), self.store.read()['digest'])

    def test_prepare_cancel_and_explicit_confirmation_only_write_selected_private_metadata(self):
        plan = self.prepare()
        self.assertIn('Finalidade', plan['summary'])
        self.assertIn('SSH fixture', plan['summary'])
        self.assertFalse(self.store.directory.exists())
        with self.assertRaises(ValueError):
            self.operations.execute(plan, False)
        result = self.operations.execute(plan, True)
        self.assertEqual(result['revision'], 1)
        self.assertTrue(result['verified_metadata'])
        self.assertFalse(result['credentials_changed'])
        self.assertEqual(self.store.read()['state']['credentials'], {'fixture-ssh': identity()})

    def test_identical_metadata_are_idempotent_without_new_files_or_revision(self):
        self.operations.execute(self.prepare(), True)
        before = {p.name: p.read_bytes() for p in self.store.directory.iterdir()}
        plan = self.prepare()
        self.assertFalse(plan['proposal']['changed'])
        self.assertIn('Sem diferenças', plan['summary'])
        result = self.operations.execute(plan, True)
        self.assertEqual(result['status'], 'unchanged')
        self.assertEqual(result['revision'], 1)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.store.directory.iterdir()})

    def test_other_writer_invalidates_the_loaded_selection_and_later_confirmation(self):
        base = self.store.read()['digest']
        first = self.prepare()
        self.operations.execute(self.prepare(owner='other-role'), True)
        with self.assertRaises(ValueError):
            self.operations.prepare(dict(action='identity', metadata=identity()), base)
        with self.assertRaises(ValueError):
            self.operations.execute(first, True)
        self.assertEqual(self.store.read()['state']['credentials']['fixture-ssh']['owner'], 'other-role')

    def test_tampering_with_a_prepared_request_is_rejected(self):
        plan = self.prepare()
        plan['proposal']['request']['metadata']['purpose'] = 'changed after review'
        with self.assertRaises(ValueError):
            self.operations.execute(plan, True)
        self.assertFalse(self.store.directory.exists())

    def test_secret_rejection_is_before_preview_or_persistent_write(self):
        def reject(*args):
            raise ValueError('Synthetic secret rejection; values omitted')
        operations = MetadataOperations(self.store, scanner=reject)
        with self.assertRaises(ValueError):
            operations.prepare(dict(action='identity', metadata=identity()), None)
        self.assertFalse(self.store.directory.exists())

    def test_recovery_preview_lists_removed_metadata_and_preserves_all_rotation_events(self):
        self.operations.execute(self.prepare(), True)
        request = dict(action='rotation', credential_id='fixture-ssh', reason='loss', reference=None)
        plan = self.operations.prepare(request, self.store.read()['digest'])
        self.assertIn('Criar, distribuir', plan['summary'])
        self.operations.execute(plan, True)
        self.operations.execute(self.prepare(id='another-fixture'), True)
        before = self.store.read()
        plan = self.operations.prepare(dict(action='restore-metadata', revision=1), before['digest'])
        self.assertIn('another-fixture · retirar dos metadados', plan['summary'])
        self.assertIn('todos os planos/provas atuais', plan['summary'])
        result = self.operations.execute(plan, True)
        after = self.store.read()
        self.assertEqual(set(after['state']['credentials']), {'fixture-ssh'})
        self.assertEqual(before['state']['rotations'], after['state']['rotations'])
        self.assertFalse(result['native_execution'])


if __name__ == '__main__':
    unittest.main()
