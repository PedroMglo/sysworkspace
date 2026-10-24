"""Only a guarded disposable guest may install the signed test-runtime artifact."""
from contextlib import contextmanager
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import vm_common as vm
import vm_guest as guest
import vm_runtime as runtime

RUN_ID = '1' * 32


@contextmanager
def fixture():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        source = vm.ROOT / 'automation/testing/runtime-packages.json'
        manifest = json.loads(source.read_text())
        raw = b'public runtime RPM fixture'
        manifest['packages'][0].update(size=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        path = root / 'automation/testing/runtime-packages.json'
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(manifest))
        value = manifest['packages'][0]
        artifact = root / 'local/runtime' / value['filename']
        artifact.parent.mkdir(parents=True)
        artifact.write_bytes(raw)
        yield root, value, raw, artifact


class VmRuntimeTests(unittest.TestCase):
    def test_manifest_refuses_unpinned_sources_duplicates_and_malformed_fields(self):
        original = json.loads((vm.ROOT / 'automation/testing/runtime-packages.json').read_text())
        for field, value in [('url', 'https://example.org/private'), ('filename', '../private.rpm'),
                             ('sha256', 'unverified'), ('size', True), ('evra', '$(command)'),
                             ('name', 'other-package')]:
            with fixture() as (root, _, _, _):
                data = copy.deepcopy(original)
                data['packages'][0][field] = value
                (root / 'automation/testing/runtime-packages.json').write_text(json.dumps(data))
                with self.subTest(field=field), self.assertRaises(ValueError):
                    runtime.packages(root)
        with fixture() as (root, value, _, _):
            path = root / 'automation/testing/runtime-packages.json'
            for data in (dict(schema=True, packages=[value]), dict(schema=1, packages=[value, value]),
                         dict(schema=1, packages=None)):
                path.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    runtime.packages(root)

    def test_artifact_hash_type_and_symlinks_fail_before_signature_or_install(self):
        with fixture() as (root, value, raw, artifact):
            self.assertEqual(runtime.verified_bytes(artifact, value), raw)
            artifact.write_bytes(b'x' * len(raw))
            with self.assertRaises(ValueError):
                runtime.verified_bytes(artifact, value)
            artifact.unlink()
            artifact.symlink_to(root / 'private.rpm')
            with self.assertRaises(ValueError):
                runtime.verified_bytes(artifact, value)

    def test_host_signature_verification_is_readonly_and_requires_the_expected_fingerprint(self):
        execute = Mock(return_value='digests OK')
        with self.assertRaisesRegex(ValueError, 'signature'):
            runtime.signature(Path('/public/artifact.rpm'), 'ABCD', execute)
        command = execute.call_args.args[0]
        self.assertEqual(command[0], '/usr/bin/rpmkeys')
        self.assertIn('--checksig', command)
        self.assertNotIn('--import', command)
        self.assertNotIn('--initdb', command)
        execute.return_value = 'Header OpenPGP signature, key fingerprint: abcd: OK'
        runtime.signature(Path('/public/artifact.rpm'), 'ABCD', execute)

    def test_unverified_cache_and_missing_artifacts_do_not_download_or_query_rpm(self):
        with fixture() as (root, _, _, _), patch.object(vm, 'environment', return_value={}), \
                patch.object(vm, 'fetch') as fetch, patch.object(vm, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'missing'):
                runtime.prepare(root, root / 'cache')
            fetch.assert_not_called()
            run.assert_not_called()

    def test_install_refuses_host_before_reading_artifacts_or_running_a_process(self):
        with patch.object(runtime, 'packages', side_effect=AssertionError('No package read')), \
                patch.object(guest, 'execute') as execute:
            with self.assertRaisesRegex(ValueError, 'only runs'):
                runtime.install(RUN_ID)
            with self.assertRaisesRegex(ValueError, 'only runs'):
                guest.check(RUN_ID, 'bootstrap-runtime')
        execute.assert_not_called()

    def test_guest_bootstrap_uses_a_pinned_snapshot_offline_dnf_and_removes_artifact(self):
        with fixture() as (root, value, raw, artifact):
            observed = []
            def execute(command):
                observed.append(command)
                if '--checksig' in command:
                    self.assertEqual(Path(command[-1]).read_bytes(), raw)
                    self.assertEqual(Path(command[-1]).stat().st_mode & 0o777, 0o600)
                    artifact.write_bytes(b'changed original after snapshot')
                    return 'key fingerprint: abcd: OK'
                if command[0] == '/usr/bin/dnf':
                    self.assertIn('--disablerepo=*', command)
                    self.assertIn('--setopt=localpkg_gpgcheck=1', command)
                    self.assertEqual(Path(command[-1]).read_bytes(), raw)
                if '-q' in command:
                    return value['evra']
                if command[0] == '/usr/bin/python3':
                    return '0.13.2'
                return ''
            with patch.object(guest, 'guard') as guard, patch.object(guest, 'ROOT', root), \
                    patch.object(vm, 'environment', return_value=dict(certificate_source='public.asc', signer_fingerprint='ABCD')), \
                    patch.object(guest, 'execute', side_effect=execute):
                result = runtime.install(RUN_ID)
            guard.assert_called_once_with(RUN_ID, root_phase=True)
            self.assertTrue(result['offline_local_packages'])
            self.assertTrue(result['runtime_packages'][0]['signature_verified'])
            self.assertFalse(artifact.exists())
            snapshot = next(Path(c[-1]) for c in observed if '--checksig' in c)
            self.assertFalse(snapshot.parent.exists())

    def test_failed_signature_never_installs_and_preserves_the_staged_artifact(self):
        with fixture() as (root, _, _, artifact), patch.object(guest, 'guard'), patch.object(guest, 'ROOT', root), \
                patch.object(vm, 'environment', return_value=dict(certificate_source='public.asc', signer_fingerprint='ABCD')), \
                patch.object(guest, 'execute', return_value='digests OK') as execute:
            with self.assertRaisesRegex(ValueError, 'signature'):
                runtime.install(RUN_ID)
            self.assertFalse(any(c.args[0][0] == '/usr/bin/dnf' for c in execute.call_args_list))
            self.assertTrue(artifact.exists())
