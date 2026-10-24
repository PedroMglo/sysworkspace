"""Security policies are exercised with synthetic data and isolated repositories."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import security_policy as policy
import security_setup as setup
import security_gate as gate


class ContentPolicyTests(unittest.TestCase):
    def test_private_paths_are_rejected(self):
        for name in ['home/.ssh/config', 'home/.gnupg/key', 'home/.local/share/keyrings/login',
                     'home/.env', 'home/.env.production', 'home/vault.KDBX', '../escape', '/absolute',
                     'home/backup.keyx', 'home/certificate.p12']:
            with self.subTest(name=name):
                self.assertTrue(policy.content_issues(name, b'example'))

    def test_examples_and_public_keys_are_allowed(self):
        for name in ['home/.env.example', 'packages/keys/RPM-GPG-KEY-example', 'docs/SECURITY.md']:
            self.assertEqual(policy.content_issues(name, b'public information'), [])

    def test_binary_pulse_credentials_are_blocked_by_path_without_a_text_signature(self):
        synthetic = bytes(range(256))
        for name in ('domains/desktop/home/.config/pulse/cookie', 'archive/home/.pulse/cookie',
                     'home/.pulse-cookie', 'some-xdg-root/pulse/cookie'):
            with self.subTest(name=name):
                self.assertIn('PulseAudio authentication cookie path is forbidden',
                              policy.content_issues(name, synthetic))
        for name in ('domains/desktop/home/.config/pulse/client.conf', 'docs/pulse-cookie.md',
                     'tests/fixtures/cookie.txt'):
            self.assertEqual(policy.content_issues(name, b'public example'), [])

    def test_private_key_in_disguised_file_is_rejected(self):
        data = b'-----BEGIN ' + b'OPENSSH PRIVATE KEY-----\nsynthetic'
        self.assertTrue(policy.content_issues('innocent.txt', data))

    def test_keeshare_identity_in_preferences_is_rejected(self):
        data = b'<Private' + b'Key>synthetic-identity</PrivateKey>'
        self.assertTrue(policy.content_issues('home/keepassxc.ini', data))

    def test_empty_keeshare_public_template_is_allowed(self):
        self.assertEqual(policy.content_issues('home/keepassxc.ini', b'<PrivateKey></PrivateKey>'), [])

    def test_renamed_vault_is_rejected(self):
        self.assertTrue(policy.content_issues('innocent.bin', bytes.fromhex('03d9a29a') + b'fake'))


WORKFLOW = '''name: Example
on: [push, pull_request]
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@0000000000000000000000000000000000000000
        with:
          persist-credentials: false
      - run: python scripts/check.py
'''


class WorkflowPolicyTests(unittest.TestCase):
    def test_safe_workflow(self):
        self.assertEqual(policy.workflow_issues(WORKFLOW), [])

    def test_mutable_actions_are_rejected(self):
        self.assertTrue(policy.workflow_issues(WORKFLOW.replace('0' * 40, 'v7')))

    def test_persisted_credentials_are_rejected(self):
        self.assertTrue(policy.workflow_issues(WORKFLOW.replace('persist-credentials: false', 'persist-credentials: true')))

    def test_write_permissions_are_rejected(self):
        self.assertTrue(policy.workflow_issues(WORKFLOW.replace('contents: read', 'contents: write')))

    def test_privileged_events_are_rejected(self):
        for event in ['pull_request_target', 'workflow_run']:
            self.assertTrue(policy.workflow_issues(WORKFLOW.replace('pull_request', event)))

    def test_event_shell_injection_is_rejected(self):
        text = WORKFLOW.replace('python scripts/check.py', 'echo "${{ github.event.pull_request.title }}"')
        self.assertTrue(policy.workflow_issues(text))

    def test_secrets_are_rejected(self):
        text = WORKFLOW.replace('python scripts/check.py', 'echo "${{ secrets.EXAMPLE }}"')
        self.assertTrue(policy.workflow_issues(text))

    def test_missing_timeout_is_rejected(self):
        self.assertTrue(policy.workflow_issues(WORKFLOW.replace('    timeout-minutes: 5\n', '')))


class ManifestPolicyTests(unittest.TestCase):
    def fixtures(self):
        return {'manifests/assets.json': b'[]',
                'manifests/observed/coverage.json': b'{"requested_packages": []}'}

    def test_renaming_a_source_cannot_adopt_a_pulse_authentication_target(self):
        for target in ('.config/pulse/cookie', '.pulse/cookie', '.pulse-cookie'):
            for collection in ('files', 'symlinks'):
                files = self.fixtures()
                manifest = dict(files=[], symlinks=[])
                manifest[collection] = [dict(target=target, **(
                    dict(source='public-looking.txt', capture=False) if collection == 'files'
                    else dict(link='public-looking.txt')))]
                files['manifests/files.json'] = json.dumps(manifest).encode()
                with self.subTest(target=target, collection=collection):
                    self.assertIn('manifests/files.json: PulseAudio authentication cookie target is forbidden',
                                  policy.manifest_issues(files))
        files = self.fixtures()
        files['manifests/system.json'] = json.dumps(dict(files=[
            dict(path='/var/lib/pulse/.config/pulse/cookie', source='innocent.txt')])).encode()
        self.assertIn('manifests/system.json: PulseAudio authentication cookie target is forbidden',
                      policy.manifest_issues(files))

    def test_unsigned_repositories_are_rejected(self):
        files = self.fixtures()
        files['packages/repos/example.repo'] = b'[example]\ngpgcheck=0\nbaseurl=https://example.org/\n'
        self.assertTrue(policy.manifest_issues(files))

    def test_unsigned_http_repository_is_rejected(self):
        files = self.fixtures()
        files['packages/repos/example.repo'] = b'[example]\ngpgcheck=1\nbaseurl=http://example.org/\n'
        self.assertTrue(policy.manifest_issues(files))

    def test_signed_https_repository_is_allowed(self):
        files = self.fixtures()
        files['packages/repos/example.repo'] = b'[example]\ngpgcheck=1\nbaseurl=https://example.org/\n'
        self.assertEqual(policy.manifest_issues(files), [])

    def test_declared_dnf_override_inherits_but_cannot_disable_signatures(self):
        files = self.fixtures()
        name = 'domains/networking/files/etc/dnf/repos.override.d/example.repo'
        files['manifests/system.json'] = json.dumps({'files': [
            {'path': '/etc/dnf/repos.override.d/example.repo', 'source': name}]}).encode()
        files[name] = b'[example]\nexcludepkgs=example*\n'
        self.assertEqual(policy.manifest_issues(files), [])
        files[name] += b'gpgcheck=0\n'
        self.assertTrue(policy.manifest_issues(files))
        files[name] = b'[example]\nbaseurl=https://example.org/\n'
        self.assertTrue(policy.manifest_issues(files))

    def test_repository_policy_applies_after_domain_migration(self):
        files = self.fixtures()
        files['domains/packages/repos/example.repo'] = b'[example]\ngpgcheck=0\n'
        self.assertTrue(policy.manifest_issues(files))

    def test_asset_escape_is_rejected(self):
        files = self.fixtures()
        files['manifests/assets.json'] = json.dumps([{'path': '../outside', 'sha256': '0' * 64}]).encode()
        self.assertTrue(policy.manifest_issues(files))

    def test_unreviewed_requested_package_is_rejected(self):
        files = self.fixtures()
        files['manifests/observed/coverage.json'] = b'{"requested_packages": [{"kind":"review", "reason":""}]}'
        self.assertTrue(policy.manifest_issues(files))

    def test_index_is_scanned_even_if_worktree_is_clean(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            subprocess.run(['git', 'init', '-q', repo], check=True)
            path = repo / 'settings.txt'
            path.write_bytes(b'<Private' + b'Key>synthetic</PrivateKey>')
            subprocess.run(['git', '-C', repo, 'add', 'settings.txt'], check=True)
            path.write_text('safe worktree\n')
            with patch.object(policy, 'ROOT', repo):
                self.assertTrue(policy.content_issues('settings.txt', policy.git_files(True)['settings.txt']))
                self.assertFalse(policy.content_issues('settings.txt', policy.git_files(False)['settings.txt']))


class NativeToolTests(unittest.TestCase):
    def fixture(self, kind=tarfile.REGTYPE, name='scanner', copies=1):
        blob = b'synthetic scanner; never executed'
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode='w:gz') as archive:
            member = tarfile.TarInfo(name)
            member.type = kind
            member.size = len(blob) if kind == tarfile.REGTYPE else 0
            member.linkname = '../../outside' if kind == tarfile.SYMTYPE else ''
            for _ in range(copies):
                archive.addfile(member, io.BytesIO(blob) if member.size else None)
        data = stream.getvalue()
        return data, {'archive_sha256': hashlib.sha256(data).hexdigest(),
                      'binary_sha256': hashlib.sha256(blob).hexdigest()}

    def test_verified_regular_member_can_be_read(self):
        data, spec = self.fixture()
        self.assertTrue(setup.payload(data, 'scanner', spec))

    def test_exact_nested_regular_member_uses_both_hashes_without_extracting(self):
        data, spec = self.fixture(name='scanner-v1/scanner')
        spec['member'] = 'scanner-v1/scanner'
        with patch.object(tarfile.TarFile, 'extract', side_effect=AssertionError('No filesystem extraction')), \
                patch.object(tarfile.TarFile, 'extractall', side_effect=AssertionError('No filesystem extraction')):
            self.assertTrue(setup.payload(data, 'scanner', spec))
        wrong = dict(spec, binary_sha256='0' * 64)
        with self.assertRaises(ValueError):
            setup.payload(data, 'scanner', wrong)

    def test_member_path_cannot_redirect_or_select_another_executable(self):
        data, spec = self.fixture()
        for member in ('/scanner', '../scanner', 'dir/../scanner', './scanner', 'dir//scanner',
                       'dir/other', 'dir\\scanner', '', None):
            with self.subTest(member=member), self.assertRaises(ValueError):
                setup.payload(data, 'scanner', dict(spec, member=member))

    def test_duplicate_and_nested_symlink_members_are_not_accepted_as_programs(self):
        for kind, copies in ((tarfile.REGTYPE, 2), (tarfile.SYMTYPE, 1)):
            data, spec = self.fixture(kind=kind, name='scanner-v1/scanner', copies=copies)
            spec['member'] = 'scanner-v1/scanner'
            with self.subTest(kind=kind, copies=copies), self.assertRaises(ValueError):
                setup.payload(data, 'scanner', spec)

    def test_archive_digest_mismatch_is_rejected(self):
        data, spec = self.fixture()
        with self.assertRaises(ValueError):
            setup.payload(data + b'altered', 'scanner', spec)

    def test_binary_digest_mismatch_is_rejected(self):
        data, spec = self.fixture()
        spec['binary_sha256'] = '0' * 64
        with self.assertRaises(ValueError):
            setup.payload(data, 'scanner', spec)

    def test_symlink_member_is_rejected_without_extraction(self):
        data, spec = self.fixture(tarfile.SYMTYPE)
        with self.assertRaises(ValueError):
            setup.payload(data, 'scanner', spec)

    def test_missing_binary_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(setup, 'BIN', Path(temp)):
            with self.assertRaises(ValueError):
                setup.checked_binary('scanner', {'binary_sha256': '0' * 64})

    def test_security_gate_uses_checked_shellcheck_for_both_consumers_and_has_no_path_fallback(self):
        with patch.object(gate, 'correctness'), patch.object(gate, 'python_sources', return_value=['fixture.py']), \
                patch.object(gate, 'scanner', side_effect=lambda name: '/fixture/venv/' + name), \
                patch.object(gate.security_setup, 'checked_binary', side_effect=lambda name: '/verified/' + name), \
                patch.object(gate, 'run') as run:
            gate.code()
        actionlint, = [c.args for c in run.call_args_list if c.args[0] == '/verified/actionlint']
        self.assertIn('-shellcheck=/verified/shellcheck', actionlint)
        self.assertTrue(any(c.args[0] == '/verified/shellcheck' for c in run.call_args_list))
        with patch.object(gate, 'correctness'), patch.object(gate, 'python_sources', return_value=['fixture.py']), \
                patch.object(gate, 'scanner', return_value='/fixture/scanner'), patch.object(gate, 'run'), \
                patch.object(gate.security_setup, 'checked_binary', side_effect=ValueError('Unverified project cache')), \
                self.assertRaises(ValueError):
            gate.code()


@unittest.skipUnless((setup.BIN / 'gitleaks').is_file(), 'native integration runs in security CI after setup')
class GitleaksIntegrationTests(unittest.TestCase):
    def scan(self, extra=''):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'files'
            target = source / 'manifests/observed/rpm.tsv'
            target.parent.mkdir(parents=True)
            target.write_text('# synthetic inventory\nlibyubikey\t0:1.13-27.fc44.x86_64\tx86_64\tfedora\tDependency\tdistribution-dependency\n' + extra)
            report = root / 'report.json'
            result = subprocess.run([setup.checked_binary('gitleaks'), 'dir', str(source),
                '--config', str(setup.ROOT / '.gitleaks.toml'), '--redact=100', '--no-banner',
                '--no-color', '--ignore-gitleaks-allow', '--report-format', 'json',
                '--report-path', str(report)], capture_output=True, text=True, timeout=30)
            findings = json.loads(report.read_text()) if report.exists() else []
            return result.returncode, findings

    def test_exact_rpm_metadata_exception(self):
        status, findings = self.scan()
        self.assertEqual(status, 0)
        self.assertEqual(findings, [])

    def test_installer_origin_metadata_label_keeps_the_same_narrow_exception(self):
        rows = ''.join(name + '\t0:1.13-27.fc44.x86_64\tx86_64\tinstaller-origin-unconfirmed'
                       '\tDependency\tdistribution-dependency\n' for name in ('stoken-libs', 'volume_key-libs'))
        status, findings = self.scan(rows)
        self.assertEqual(status, 0)
        self.assertEqual(findings, [])

    def test_a_secret_appended_to_an_installer_metadata_row_is_not_exempted(self):
        synthetic = ''.join(chr(65 + (i * 17) % 26) + chr(97 + (i * 7) % 26) for i in range(20)) + '79315'
        status, findings = self.scan('stoken-libs\t0:1.13-27.fc44.x86_64\tx86_64\tinstaller-origin-unconfirmed'
                                    '\tDependency\tdistribution-dependency\tapi_key = "' + synthetic + '"\n')
        self.assertEqual(status, 1)
        self.assertTrue(any(row['RuleID'] == 'generic-api-key' for row in findings))

    def test_secret_on_another_line_in_same_inventory_still_fails(self):
        synthetic = ''.join(chr(65 + (index * 17) % 26) + chr(97 + (index * 7) % 26) for index in range(20)) + '79315'
        status, findings = self.scan('api_key = "' + synthetic + '"\n')
        self.assertEqual(status, 1)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]['RuleID'], 'generic-api-key')


if __name__ == '__main__':
    unittest.main()
