"""Public-only PEM boundaries and OpenSSL validation; synthetic, disposable identities."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core.security_center import certificates, service_credentials
from workstation_core.security_center.audit import Reader


class PublicCertificateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = tempfile.TemporaryDirectory(prefix='public-cert-fixture-')
        cls.addClassCleanup(cls.fixture.cleanup)
        directory = Path(cls.fixture.name)
        subprocess.run(['/usr/bin/openssl', 'req', '-x509', '-newkey', 'ed25519', '-noenc', '-days', '2',
                        '-subj', '/CN=synthetic.example', '-keyout', str(directory / 'key'), '-out', str(directory / 'cert.crt')],
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       env=dict(PATH='/usr/bin:/bin', OPENSSL_CONF='/dev/null'), timeout=10, check=True, umask=0o077)
        cls.pem = (directory / 'cert.crt').read_bytes()

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='public-cert-reading-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.path = self.root / 'selected.cert'
        self.path.write_bytes(self.pem)
        self.path.chmod(0o600)

    def test_never_reads_a_byte_after_the_public_end_marker_even_in_combined_legacy_file(self):
        sentinel = b'\n-----BEGIN ' + b'PRIVATE KEY-----\nPRIVATE-SENTINEL\n'
        self.path.write_bytes(self.pem + sentinel)
        cutoff = self.pem.index(certificates.END) + len(certificates.END)
        native = os.read
        consumed = bytearray()
        def read(fd, size):
            self.assertLess(len(consumed), cutoff, 'Must never prefetch following private material')
            data = native(fd, size)
            consumed.extend(data)
            return data
        with patch('os.read', side_effect=read):
            pem, metadata = certificates.public_pem(self.path)
        self.assertEqual(len(consumed), cutoff)
        self.assertFalse(metadata['following_content_read'])
        self.assertNotIn(b'PRIVATE-SENTINEL', pem)
        observed = certificates.inspect(self.path, Reader())
        self.assertEqual(observed['status'], 'confirmed')
        self.assertNotIn('PRIVATE-SENTINEL', json.dumps(observed))
        self.assertFalse(observed['data']['private_material_read'])

    def test_private_first_block_is_rejected_before_any_private_body_byte_or_openssl(self):
        header = b'-----BEGIN ' + b'PRIVATE KEY-----\n'
        self.path.write_bytes(header + b'PRIVATE-SENTINEL\n')
        native, consumed = os.read, bytearray()
        def read(fd, size):
            self.assertLess(len(consumed), len(header))
            data = native(fd, size)
            consumed.extend(data)
            return data
        with patch('os.read', side_effect=read):
            observed = certificates.inspect(self.path, lambda *a, **k: self.fail('No native parser for private material'))
        self.assertEqual(observed['status'], 'unknown')
        self.assertNotIn('PRIVATE-SENTINEL', json.dumps(observed))

    def test_symlink_hardlink_key_suffix_and_fifo_are_refused_without_reading(self):
        alias = self.root / 'alias.cert'
        alias.symlink_to(self.path)
        with patch('os.read', side_effect=AssertionError('Unsafe file must not be read')):
            self.assertEqual(certificates.inspect(alias, Reader())['status'], 'unknown')
            self.assertEqual(certificates.inspect(self.root / 'private.key', Reader())['status'], 'unknown')
            alias.unlink()
            os.link(self.path, alias)
            self.assertEqual(certificates.inspect(alias, Reader())['status'], 'unknown')
            alias.unlink()
            os.mkfifo(alias)
            self.assertEqual(certificates.inspect(alias, Reader())['status'], 'unknown')

    def test_live_native_metadata_fingerprint_and_time_are_scoped_not_tls_trust(self):
        observed = certificates.inspect(self.path, Reader())
        self.assertEqual(observed['status'], 'confirmed')
        data = observed['data']
        self.assertEqual(len(data['sha256_fingerprint']), 64)
        self.assertEqual(data['validity'], 'within-validity')
        self.assertEqual(data['trust_chain'], 'not-checked')
        self.assertEqual(data['deployed_consumer'], 'not-checked')
        before = certificates.inspect(self.path, Reader(), now=datetime(2000, 1, 1, tzinfo=timezone.utc))
        after = certificates.inspect(self.path, Reader(), now=datetime(2100, 1, 1, tzinfo=timezone.utc))
        self.assertEqual(before['data']['validity'], 'not-yet-valid')
        self.assertEqual(after['data']['validity'], 'expired')

    def test_read_only_native_contract_rejects_signing_private_inputs_and_provider_injection(self):
        self.assertTrue(Reader.allowed('openssl', certificates.OPTIONS, self.pem.decode()))
        self.assertFalse(Reader.allowed('openssl', certificates.OPTIONS, self.pem.decode() + 'PRIVATE-SENTINEL'))
        self.assertFalse(Reader.allowed('openssl', certificates.OPTIONS + ('-provider', 'custom'), self.pem.decode()))
        self.assertFalse(Reader.allowed('openssl', ('pkey', '-in', 'private.key'), None))
        result = subprocess.CompletedProcess([], 0, stdout='', stderr='')
        with patch.dict(os.environ, OPENSSL_CONF='PRIVATE-CONFIG-SENTINEL', OPENSSL_MODULES='PRIVATE-MODULE-SENTINEL'), \
                patch('subprocess.run', return_value=result) as run:
            Reader()('openssl', *certificates.OPTIONS, public_input=self.pem.decode())
        env = run.call_args.kwargs['env']
        self.assertEqual(env['OPENSSL_CONF'], '/dev/null')
        self.assertNotIn('PRIVATE-', json.dumps(env))

    def test_compare_requires_exact_reviewed_tls_fingerprint_and_never_authorizes_revocation(self):
        from test_security_metadata_operations import identity
        observed = certificates.inspect(self.path, Reader())
        row = identity(type='tls', fingerprint=observed['data']['sha256_fingerprint'])
        result = certificates.compare(row, observed)
        self.assertTrue(result['public_fingerprint_matches'])
        self.assertFalse(result['remote_or_service_access_verified'])
        self.assertFalse(result['revocation_authorized'])
        result = certificates.compare(dict(row, fingerprint='0' * 64), observed)
        self.assertFalse(result['public_fingerprint_matches'])
        self.assertEqual(certificates.compare(identity(), observed)['status'], 'not-checked')

    def test_service_native_contract_cannot_query_environment_or_credential_values(self):
        arguments = service_credentials.query_arguments('user', 'fixture.service')
        self.assertTrue(Reader.allowed('systemctl', arguments, None))
        with patch('subprocess.run', side_effect=AssertionError('No sensitive getter')):
            for prop in ('Environment', 'SetCredential', 'LoadCredential', 'SetCredentialEncrypted'):
                with self.subTest(prop=prop), self.assertRaises(ValueError):
                    Reader()('systemctl', '--user', '--no-pager', '--no-ask-password', 'show', '--property=' + prop, 'fixture.service')

    def test_declared_service_audit_exports_only_presence_and_selected_metadata(self):
        source = self.root / 'domains/services/files/fixture.service'
        source.parent.mkdir(parents=True)
        source.write_text('[Unit]\nAfter=network-online.target\n[Service]\n'
                          'SetCredential=fixture:PRIVATE-SENTINEL\nEnvironmentFile=/PRIVATE-CONFIG\n')
        manifests = self.root / 'manifests'
        manifests.mkdir()
        (manifests / 'system.json').write_text(json.dumps({'files': [dict(path='/etc/systemd/system/fixture.service',
            source=str(source.relative_to(self.root)))], 'groups': {'fixture': {
                'enable': ['fixture.socket'], 'disable': ['disabled.service'], 'restart': [{'unit': 'fixture.service'}]}}}))
        (manifests / 'files.json').write_text('{"files": []}')
        calls = []
        def reader(*args):
            calls.append(args)
            return 0, 'LoadState=loaded\nActiveState=inactive\nEnvironment=PRIVATE-SENTINEL\nSetCredential=PRIVATE-KEY\n'
        report = service_credentials.collect(self.root, reader)
        self.assertEqual(len(calls), 3)
        text = json.dumps(report)
        self.assertNotIn('PRIVATE-SENTINEL', text)
        self.assertNotIn('/PRIVATE-CONFIG', text)
        self.assertNotIn('PRIVATE-KEY', text)
        row = report['data']['services'][0]
        self.assertEqual(row['credential_directive_presence']['SetCredential'], 1)
        self.assertEqual(row['declared_relations']['After'], ['network-online.target'])
        self.assertEqual(row['declared_controls'], [{'group': 'fixture', 'control': 'restart'}])
        socket = next(r for r in report['data']['services'] if r['unit'] == 'fixture.socket')
        self.assertEqual(socket['source_kind'], 'unit-control-only')
        self.assertEqual(socket['source'], 'manifests/system.json')
        self.assertFalse(report['data']['complete_host_credential_inventory'])
        calls.clear()
        report = service_credentials.collect(self.root, reader, deadline=0)
        self.assertFalse(calls)
        self.assertEqual(report['data']['services'][0]['runtime_status'], 'not-checked')

    def test_candidate_directory_lists_metadata_only_and_never_follows_links_or_reads_keys(self):
        folder = self.root / 'etc/cockpit/ws-certs.d'
        folder.mkdir(parents=True)
        (folder / 'fixture.cert').write_text('NOT-READ-DURING-LISTING')
        (folder / 'fixture.key').write_text('PRIVATE-SENTINEL')
        (folder / 'alias.cert').symlink_to(folder / 'fixture.key')
        with patch('builtins.open', side_effect=AssertionError('No file contents during listing')):
            report = service_credentials.certificate_candidates(self.root)
        self.assertEqual([Path(r['path']).name for r in report['candidates']], ['fixture.cert'])
        self.assertFalse(report['candidates'][0]['content_read'])
        self.assertNotIn('PRIVATE-SENTINEL', json.dumps(report))

    def test_cli_selection_is_explicit_and_alternate_home_cannot_read_host_certificates(self):
        import argparse
        from workstation_core.security_center.cli import add_parsers, certificate_query, handle
        parser = argparse.ArgumentParser()
        add_parsers(parser.add_subparsers(dest='command'))
        args = parser.parse_args(['security', 'certificates', '--target-home', str(self.root),
                                  '--public-certificate', str(self.path), '--json'])
        with patch('workstation_core.experience.runtime.require_normal_user'), patch('builtins.print') as output:
            self.assertEqual(handle(args, self.root), 0)
        result = json.loads(output.call_args.args[0])
        self.assertEqual(result['certificate']['status'], 'confirmed')
        self.assertFalse(result['credentials_changed'])
        self.assertEqual(certificate_query(self.root, self.root, None)['certificate']['status'], 'not-checked')
        with self.assertRaises(ValueError):
            certificate_query(self.root, self.root, Path('/etc/cockpit/ws-certs.d/fixture.cert'))
        args = parser.parse_args(['security', 'audit', '--public-certificate', str(self.path)])
        with patch('workstation_core.experience.runtime.require_normal_user'), self.assertRaises(ValueError):
            handle(args, self.root)


if __name__ == '__main__':
    unittest.main()
