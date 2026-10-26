"""Private metadata, concurrent worktrees and evidence; no authenticator operations."""
import argparse
import json
import os
from pathlib import Path
import pwd
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core.security_center.model import digest
from workstation_core.security_center.registry import Registry, authority, metadata_file, review


class SecurityRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='sysworkspace-metadata-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = Registry(self.root / 'private-registry')
        self.scans = []

    def row(self, **changes):
        return dict(dict(id='human-ssh', type='ssh-fido2', purpose='SSH fixture', owner='personal',
                    fingerprint=None, provider='native FIDO2', state='reviewed', reviewed_at=None,
                    rotation='loss-or-compromise', dependencies=[], destinations=['fixture-server']), **changes)

    def record(self, request):
        proposal = self.store.preview(request)
        return self.store.record(request, proposal['token'], scanner=lambda *v: self.scans.append(v))

    def identity(self, **changes):
        return self.record(dict(action='identity', metadata=self.row(**changes)))

    def rotation(self):
        self.identity()
        result = self.record(dict(action='rotation', credential_id='human-ssh', reason='review', reference=None))
        return next(iter(result['state']['rotations']))

    def event(self, operation, **changes):
        data = dict(stage='validate', destination='fixture-server', result='reported-success',
                    proof_reference='local/security/synthetic-test.json', proof_sha256='0' * 64)
        return dict(action='evidence', operation_id=operation, evidence=dict(data, **changes))

    def test_queries_and_previews_do_not_create_state_or_mutate_inputs(self):
        self.assertEqual(self.store.read()['revision'], 0)
        request = dict(action='identity', metadata=self.row())
        proposal = self.store.preview(request)
        self.assertEqual(proposal, self.store.preview(request))
        self.assertFalse(self.store.directory.exists())
        proposal['state']['credentials']['human-ssh']['destinations'].append('other')
        self.assertEqual(request['metadata']['destinations'], ['fixture-server'])

    def test_revision_publication_is_private_and_stale_tokens_fail_before_writes(self):
        request = dict(action='identity', metadata=self.row())
        preview = self.store.preview(request)
        saved = self.record(request)
        first = self.store.directory / '00000001.json'
        original = first.read_bytes()
        self.assertEqual(first.stat().st_mode & 0o777, 0o600)
        self.assertEqual(first.parent.stat().st_mode & 0o777, 0o700)
        with self.assertRaises(ValueError):
            self.store.record(request, preview['token'], scanner=lambda *v: None)
        self.assertEqual(self.store.read(), saved)
        self.identity(purpose='Changed purpose')
        self.assertEqual(first.read_bytes(), original)
        self.assertEqual(self.store.read()['revision'], 2)

    def test_secret_scanner_failure_prevents_even_lock_creation(self):
        request = dict(action='identity', metadata=self.row())
        token = self.store.preview(request)['token']
        def reject(*args):
            raise ValueError('Synthetic scanner rejection')
        with self.assertRaises(ValueError):
            self.store.record(request, token, scanner=reject)
        self.assertFalse(self.store.directory.exists())

    def test_graph_refuses_unknown_dependencies_and_cycles(self):
        with self.assertRaises(ValueError):
            self.identity(dependencies=['unknown'])
        self.identity()
        self.record(dict(action='identity', metadata=self.row(id='backup', dependencies=['human-ssh'])))
        with self.assertRaises(ValueError):
            self.identity(dependencies=['backup'])
        self.assertEqual(self.store.read()['revision'], 2)

    def test_native_stages_never_execute_and_evidence_never_grants_authority(self):
        operation = self.rotation()
        with patch('subprocess.run', side_effect=AssertionError('No native operations')):
            data = self.record(self.event(operation))
            data = self.record(self.event(operation, stage='recovery', destination=None))
        row = data['state']['rotations'][operation]
        state = review(row, data['state']['credentials']['human-ssh'])
        self.assertEqual(state['destinations_pending'], [])
        self.assertTrue(state['independent_recovery_reported'])
        self.assertFalse(state['revocation_authorized'])
        self.assertFalse(state['execution_supported'])
        self.assertTrue(all(not event['verified_by_sysworkspace'] for event in row['events']))
        self.assertTrue(all(not event['authorization_granted'] for event in row['events']))
        self.assertFalse(row['plan']['execution_supported'])
        self.assertTrue(all(not step['execution_supported'] for step in row['plan']['stages']))

    def test_unknown_destination_and_forged_verification_cannot_enter_ledger(self):
        operation = self.rotation()
        for changes in ({'destination': 'outside-selection'}, {'verified_by_sysworkspace': True},
                        {'proof_reference': 'local/../private-key'}, {'proof_sha256': 'not-a-hash'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.record(self.event(operation, **changes))

    def test_later_failed_attestation_reopens_destination_review(self):
        operation = self.rotation()
        self.record(self.event(operation))
        result = self.record(self.event(operation, result='reported-failure'))
        row = result['state']['rotations'][operation]
        self.assertEqual(review(row, self.row())['destinations_pending'], ['fixture-server'])

    def test_restore_only_metadata_retains_all_evidence_and_marks_plan_stale(self):
        self.identity(purpose='Original purpose')
        operation = self.record(dict(action='rotation', credential_id='human-ssh', reason='loss', reference=None))
        key = next(iter(operation['state']['rotations']))
        result = self.record(self.event(key))
        previous = result['state']['rotations']
        self.identity(purpose='Later purpose')
        self.assertTrue(review(previous[key], self.row(purpose='Later purpose'))['metadata_changed'])
        result = self.record(dict(action='restore-metadata', revision=1))
        self.assertEqual(result['state']['credentials']['human-ssh']['purpose'], 'Original purpose')
        self.assertEqual(result['state']['rotations'], previous)
        self.assertFalse(result['credentials_changed'])

    def test_lock_contention_does_not_overwrite_another_writer(self):
        request = dict(action='identity', metadata=self.row())
        token = self.store.preview(request)['token']
        with self.store.locked(), self.assertRaises(ValueError):
            Registry(self.store.directory).record(request, token, scanner=lambda *v: None)
        self.assertEqual(self.store.read()['revision'], 0)

    def test_unpublished_failure_preserves_prior_revision_and_is_retryable(self):
        self.identity()
        request = dict(action='identity', metadata=self.row(purpose='changed'))
        token = self.store.preview(request)['token']
        with patch('manage.atomic_file', side_effect=OSError('Synthetic storage failure')), self.assertRaises(OSError):
            self.store.record(request, token, scanner=lambda *v: None)
        self.assertEqual(self.store.read()['revision'], 1)
        self.assertEqual(self.store.preview(request)['token'], token)

    def test_published_but_unacknowledged_write_is_detectable_without_replaying(self):
        from manage import atomic_file
        request = dict(action='identity', metadata=self.row())
        token = self.store.preview(request)['token']
        def publish_then_fail(*args, **kwargs):
            atomic_file(*args, **kwargs)
            raise OSError('Synthetic acknowledgement failure')
        with patch('manage.atomic_file', side_effect=publish_then_fail), self.assertRaises(OSError):
            self.store.record(request, token, scanner=lambda *v: None)
        self.assertEqual(self.store.read()['revision'], 1)
        with self.assertRaises(ValueError):
            self.store.record(request, token, scanner=lambda *v: None)

    def test_symlinks_hardlinks_and_public_metadata_are_not_read(self):
        source = self.root / 'metadata.json'
        source.write_text(json.dumps(self.row()))
        source.chmod(0o644)
        with self.assertRaises(ValueError):
            metadata_file(source)
        source.chmod(0o600)
        link = self.root / 'alias.json'
        link.symlink_to(source)
        with self.assertRaises((ValueError, OSError)):
            metadata_file(link)
        link.unlink()
        os.link(source, link)
        with self.assertRaises(ValueError):
            metadata_file(source)
        link.unlink()
        source.write_text('{"id":"first","id":"second"}')
        with self.assertRaises(ValueError):
            metadata_file(source)

    def test_missing_revision_or_modified_chain_is_a_failure_not_an_empty_registry(self):
        self.identity()
        self.identity(purpose='changed')
        first = self.store.directory / '00000001.json'
        value = json.loads(first.read_text())
        value['state']['credentials']['human-ssh']['purpose'] = 'tampered'
        first.write_text(json.dumps(value))
        with self.assertRaises(ValueError):
            self.store.read()
        first.unlink()
        with self.assertRaises(ValueError):
            self.store.read()

    def test_main_and_linked_worktree_share_one_authority_without_creating_it(self):
        subprocess.run(['git', 'init', '--quiet', str(self.root)], check=True)
        (self.root / '.gitignore').write_text('local/\n')
        linked = self.root / 'linked'
        # Synthetic repository has no commits or signing; orphan worktree is enough.
        subprocess.run(['git', '-C', str(self.root), 'worktree', 'add', '--quiet', '--orphan', '-b',
                        'fixture', str(linked)], check=True)
        expected = self.root / 'local/security-center'
        self.assertEqual(authority(self.root), expected)
        self.assertEqual(authority(linked), expected)
        self.assertFalse(expected.exists())
        self.assertEqual(digest(Registry(expected).read()), digest(Registry.for_repository(linked).read()))

    def test_cli_preview_and_confirmation_only_record_selected_metadata(self):
        from workstation_core.security_center.cli import add_parsers, handle
        parser = argparse.ArgumentParser()
        add_parsers(parser.add_subparsers(dest='command'))
        source = self.root / 'identity.json'
        source.write_text(json.dumps(self.row()))
        source.chmod(0o600)
        selection = ['security', 'registry', '--target-home', pwd.getpwuid(os.getuid()).pw_dir,
                     '--metadata', str(source), '--json']
        with patch('workstation_core.experience.runtime.require_normal_user'), \
                patch.object(Registry, 'for_repository', return_value=self.store), \
                patch('workstation_core.experience.operations.scan_projection') as scanner, \
                patch('builtins.print') as output:
            self.assertEqual(handle(parser.parse_args(selection), self.root), 0)
            token = json.loads(output.call_args.args[0])['token']
            self.assertFalse(self.store.directory.exists())
            self.assertEqual(handle(parser.parse_args(selection + ['--confirm', token]), self.root), 0)
            data = json.loads(output.call_args.args[0])
            self.assertEqual(data['revision'], 1)
            self.assertEqual(data['state']['credentials'], {'human-ssh': self.row()})
            self.assertEqual(scanner.call_count, 2)
        self.assertFalse(data['credentials_changed'])

    def test_cli_does_not_silently_ignore_out_of_scope_selectors(self):
        from workstation_core.security_center.cli import add_parsers, handle
        parser = argparse.ArgumentParser()
        add_parsers(parser.add_subparsers(dest='command'))
        cases = [('audit', '--confirm', '0' * 64), ('registry', '--kind', 'tls'),
                 ('registry', '--credential', 'human-ssh'), ('rotations', '--operation', 'unknown'),
                 ('keys', '--algorithm', 'ecdsa-sk')]
        with patch('workstation_core.experience.runtime.require_normal_user'):
            for arguments in cases:
                args = parser.parse_args(['security', *arguments])
                with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                    handle(args, self.root)

    def test_generated_metadata_integrity_hash_passes_the_real_pinned_scanner(self):
        import security_setup
        try:
            security_setup.checked_binary('gitleaks')
        except (OSError, ValueError):
            self.skipTest('Requires the existing optional pinned scanner setup')
        from workstation_core.experience.operations import scan_projection
        request = dict(action='identity', metadata=self.row())
        self.store.record(request, self.store.preview(request)['token'], scanner=scan_projection)
        request = dict(action='rotation', credential_id='human-ssh', reason='review', reference=None)
        result = self.store.record(request, self.store.preview(request)['token'], scanner=scan_projection)
        operation = next(iter(result['state']['rotations'].values()))
        self.assertEqual(operation['metadata_sha256'], digest(self.row()))
        self.assertFalse(operation['execution_supported'])


if __name__ == '__main__':
    unittest.main()
